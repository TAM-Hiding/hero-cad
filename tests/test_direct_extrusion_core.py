"""Exact bilateral and persistent multi-output extrusion boundaries."""
from copy import deepcopy
from dataclasses import replace
from math import pi
import pytest
from OCP.BRepCheck import BRepCheck_Analyzer
from hero_cad.attachments import identify_face
from hero_cad.booleans import bounds
from hero_cad.document import Document
from hero_cad.features import BoxParameters, ExtrudeParameters, Feature, FeatureError
from hero_cad.geometry import volume
from hero_cad.persistence import serialize, deserialize
from hero_cad.profiles import regions
from hero_cad.sketch import Circle, Rectangle


def sketch(entities, plane='XY', document=None):
    d = document or Document()
    sid = d.add_sketch(plane)
    d.add_entities(sid, entities)
    return d, sid


def selected(d, sid):
    return tuple(r.reference for r in regions(d.feature(sid).parameters))


@pytest.mark.parametrize('plane,axis,sense',[('XY',2,1),('XZ',1,-1),('YZ',0,1)])
@pytest.mark.parametrize('extent,distance,distance2,span',[
    ('distance',7,0,(0,7)),('distance',-7,0,(-7,0)),
    ('symmetric',10,0,(-5,5)),('two_sides',7,3,(-3,7)),
    ('two_sides',0,3,(-3,0)),('two_sides',3,0,(0,3))])
def test_bilateral_exact_bounds_volume_and_reopen(tmp_path,plane,axis,sense,extent,distance,distance2,span):
    entity = Rectangle(2,3,4,5)
    d, sid = sketch((entity,),plane)
    eid = d.add_extrusion(sid,entity.id,distance=distance,extent=extent,distance2=distance2)
    solid = d.solid_shapes[eid]
    assert BRepCheck_Analyzer(solid).IsValid()
    assert volume(solid) == pytest.approx(20*(span[1]-span[0]),rel=1e-11)
    expected = sorted((span[0]*sense,span[1]*sense))
    assert bounds(solid)[2*axis:2*axis+2] == pytest.approx(expected,abs=1e-7)
    path = tmp_path/'bilateral.hcad'
    d.save(path)
    loaded = Document.load(path)
    assert loaded.features == d.features
    assert volume(loaded.solid_shapes[eid]) == pytest.approx(volume(solid),rel=1e-11)
    assert serialize(d.features)['version'] == (20 if extent in ('symmetric','two_sides') else 19)


def test_disconnected_new_outputs_names_history_parameters_and_metadata(tmp_path):
    circles = (Circle(-10,0,2),Circle(10,0,3),Circle(30,0,1))
    d,sid = sketch(circles)
    before, history = d.features,len(d._undo)
    primary = d.add_multi_extrusion(sid,selected(d,sid),8)
    outputs = tuple(f for f in d.features if f.id in d.active_body_ids)
    assert len(outputs) == 3
    assert [f.type for f in outputs] == ['extrude','extrude_part','extrude_part']
    assert [d.body_name(f.id) for f in outputs] == ['Body 1','Body 2','Body 3']
    assert len(d._undo) == history+1
    assert volume(d.shape) == pytest.approx(14*pi*8,rel=1e-11)
    assert all(BRepCheck_Analyzer(d.solid_shapes[f.id]).IsValid() for f in outputs)
    ids = tuple(f.id for f in outputs)
    accepted = d.features
    d.undo(); assert d.features == before
    d.redo(); assert d.features == accepted and d.active_body_ids == set(ids)
    second = outputs[1].id
    d.set_body_name(second,'Shaft')
    d.set_body_visibility(second,False)
    d.update_entity(sid,replace(circles[1],radius=3.5))
    assert d.active_body_ids == set(ids)
    assert d.body_name(second) == 'Shaft' and not d.body_visible(second)
    assert d.feature(primary).parameters.component_profiles
    path = tmp_path/'multi.hcad'; d.save(path)
    loaded = Document.load(path)
    assert loaded.features == d.features
    assert loaded.active_body_ids == set(ids)
    assert loaded.body_name(second) == 'Shaft' and not loaded.body_visible(second)
    assert loaded.feature(sid).parameters.entities == (circles[0],replace(circles[1],radius=3.5),circles[2])


def test_adjacent_arrangement_cells_are_fused_one_body():
    d,sid = sketch((Circle(0,0,5),Circle(6,0,5)))
    refs = selected(d,sid)
    assert len(refs) == 3
    eid = d.add_multi_extrusion(sid,refs,4)
    assert d.active_body_ids == {eid}
    assert not any(f.type == 'extrude_part' for f in d.features)
    assert BRepCheck_Analyzer(d.solid_shapes[eid]).IsValid()
    assert 100*pi < volume(d.solid_shapes[eid]) < 200*pi


def test_multiple_tools_join_common_target_without_mutual_contact_and_cut():
    d = Document(BoxParameters(30,20,5))
    target = d.features[0].id
    sid = d.add_face_sketch(d.face_reference(d.face_maps[target]['+Z']))
    d.add_entities(sid,(Circle(6,10,2),Circle(24,10,2)))
    eid = d.add_multi_extrusion(sid,selected(d,sid),7,operation='join',target_id=target)
    assert d.active_body_ids == {eid}
    assert volume(d.shape) == pytest.approx(3000+56*pi,rel=1e-11)
    cut_sid = d.add_sketch('XY')
    d.add_entities(cut_sid,(Circle(6,10,2),Circle(24,10,2)))
    cut = d.add_multi_extrusion(cut_sid,selected(d,cut_sid),3,operation='cut',target_id=eid)
    assert d.active_body_ids == {cut}
    assert volume(d.shape) == pytest.approx(3000+32*pi,rel=1e-11)


def test_output_source_disappearance_recovers_without_reassigning_bodies():
    a,b = Circle(-10,0,2),Circle(10,0,2)
    d,sid = sketch((a,b))
    primary = d.add_multi_extrusion(sid,selected(d,sid),5)
    ids = d.active_body_ids
    d.update_entity(sid,replace(a,construction=True))
    assert not d.statuses[primary].valid
    assert not d.active_body_ids
    d.undo(); assert d.active_body_ids == ids and all(s.valid for s in d.statuses.values())
    d.redo(); assert not d.active_body_ids
    d.update_entity(sid,a); assert d.active_body_ids == ids


def test_output_topology_merging_is_unresolved_and_does_not_reassign():
    a,b = Rectangle(-10,0,4,4),Rectangle(10,0,4,4)
    d,sid = sketch((a,b))
    primary = d.add_multi_extrusion(sid,selected(d,sid),5)
    before = d.features
    ids = d.active_body_ids
    # Selected legacy reference becomes ambiguous; the prior model stays intact.
    with pytest.raises(FeatureError):
        d.update_entity(sid,replace(b,x=-6))
    assert d.features == before and d.active_body_ids == ids


def test_delete_primary_retains_no_orphan_outputs_but_protects_dependencies():
    d,sid = sketch((Circle(-10,0,2),Circle(10,0,2)))
    eid = d.add_multi_extrusion(sid,selected(d,sid),5)
    part = next(f.id for f in d.features if f.type == 'extrude_part')
    with pytest.raises(ValueError,match='originating'):
        d.delete(features=(part,))
    before = d.features
    d.delete(features=(eid,))
    assert not d.active_body_ids and not any(f.type == 'extrude_part' for f in d.features)
    d.undo(); assert d.features == before


def test_bilateral_native_fields_strict_legacy_unchanged():
    entity = Circle(0,0,2)
    d,sid = sketch((entity,))
    eid = d.add_extrusion(sid,entity.id,distance=7)
    legacy = serialize(d.features)
    assert legacy['version'] == 19
    assert 'distance2' not in legacy['features'][-1]['parameters']
    assert 'component_profiles' not in legacy['features'][-1]['parameters']
    d.replace_feature(replace(d.feature(eid),parameters=replace(d.feature(eid).parameters,extent='symmetric')))
    data = serialize(d.features)
    assert data['version'] == 20 and deserialize(data) == d.features
    bad = deepcopy(data); bad['version'] = 19
    with pytest.raises(ValueError,match='schema 20'): deserialize(bad)
    for distance,distance2 in ((-1,3),(0,0),(1,-3),(1,float('nan'))):
        with pytest.raises(ValueError):
            ExtrudeParameters(sid,entity.id,distance=distance,extent='two_sides',distance2=distance2)


def test_independent_output_supports_downstream_attachment_cut_and_manufacturing(tmp_path):
    from hero_cad.manufacturing_export import export_document
    from test_manufacturing_export import read_step, read_stl
    d,sid = sketch((Circle(-10,0,2),Circle(10,0,2)))
    eid = d.add_multi_extrusion(sid,selected(d,sid),5)
    part = next(f.id for f in d.features if f.type == 'extrude_part')
    d.set_body_name(part,'Independent shaft')
    face = next(face for face in d.face_maps[part].values()
                if abs(bounds(face)[4]-5)<1e-7 and abs(bounds(face)[5]-5)<1e-7)
    attached = d.add_face_sketch(d.face_reference(face))
    b = bounds(d.solid_shapes[part])
    point = d.feature(attached).parameters.frame.to_local(((b[0]+b[1])/2,(b[2]+b[3])/2,5))
    hole = Circle(*point,.5)
    d.add_entity(attached,hole)
    cut = d.add_extrusion(attached,hole.id,distance=-2,operation='cut',target_id=part)
    assert d.body_identity(cut) == part and d.body_name(cut) == 'Independent shaft'
    feature = d.feature(eid)
    d.replace_feature(replace(feature,parameters=replace(feature.parameters,distance=8)))
    assert all(status.valid for status in d.statuses.values())
    assert d.feature(attached).parameters.frame.origin[2] == pytest.approx(8)
    assert volume(d.solid_shapes[cut]) == pytest.approx(32*pi-.5*pi,rel=1e-10)
    d.save(tmp_path/'dependent-output.hcad')
    loaded = Document.load(d.path)
    assert loaded.features == d.features
    for format_name in ('step','stl'):
        path = export_document(loaded,tmp_path/f'part.{format_name}',format_name,body_ids=(cut,))
        if format_name == 'step':
            solids = read_step(path)
            assert len(solids) == 1 and BRepCheck_Analyzer(solids[0]).IsValid()
            assert volume(solids[0]) == pytest.approx(volume(d.solid_shapes[cut]),rel=1e-10)
            assert bounds(solids[0]) == pytest.approx(bounds(d.solid_shapes[cut]),abs=1e-7)
        else:
            dimensions, material, connected = read_stl(path)
            assert connected == 1
            assert material == pytest.approx(volume(d.solid_shapes[cut]),rel=.005)
            assert dimensions == pytest.approx(bounds(d.solid_shapes[cut]),abs=.08)


def test_many_disconnected_profiles_use_exact_bounds_without_boolean_pairs(monkeypatch):
    import hero_cad.extrusion_geometry as extrusion
    calls = []
    original = extrusion.run
    def counted(operator, *args, **kwargs):
        calls.append(operator)
        return original(operator, *args, **kwargs)
    monkeypatch.setattr(extrusion, 'run', counted)
    circles = tuple(Circle(10*index,0,1) for index in range(20))
    d,sid = sketch(circles)
    before = len(d._undo)
    eid = d.add_multi_extrusion(sid,selected(d,sid),3)
    bodies = [f for f in d.features if f.id in d.active_body_ids]
    assert len(bodies) == len({d.body_identity(f.id) for f in bodies}) == 20
    assert len(d._undo) == before+1
    assert [d.body_name(f.id) for f in bodies] == [f'Body {i}' for i in range(1,21)]
    assert all(d.statuses[f.id].valid and BRepCheck_Analyzer(d.solid_shapes[f.id]).IsValid() for f in bodies)
    assert all(volume(d.solid_shapes[f.id]) == pytest.approx(3*pi,rel=1e-11) for f in bodies)
    assert volume(d.shape) == pytest.approx(60*pi,rel=1e-11)
    assert calls == []  # Neither planning nor commit tries 190 disconnected Fuse/Common pairs.


def test_potentially_meeting_bounds_still_run_exact_cell_unions(monkeypatch):
    import hero_cad.extrusion_geometry as extrusion
    from math import acos, sqrt
    calls = []
    original = extrusion.run
    def counted(operator, *args, **kwargs):
        calls.append(operator)
        return original(operator, *args, **kwargs)
    monkeypatch.setattr(extrusion, 'run', counted)
    d,sid = sketch((Circle(0,0,5),Circle(6,0,5)))
    eid = d.add_multi_extrusion(sid,selected(d,sid),4)
    lens = 50*acos(.6)-3*sqrt(64)
    assert d.active_body_ids == {eid}
    assert calls
    assert volume(d.solid_shapes[eid]) == pytest.approx((50*pi-lens)*4,rel=1e-10)
    assert BRepCheck_Analyzer(d.solid_shapes[eid]).IsValid()


@pytest.mark.parametrize('mutation',['remove','duplicate','overlap','wrong_primary','wrong_parent','unknown_profile','clear_primary'])
def test_output_structure_is_validated_before_reuse_and_preserves_native_roundtrip(tmp_path,monkeypatch,mutation):
    from hero_cad.sketch import new_id
    d,sid = sketch((Circle(-10,0,2),Circle(10,0,2),Circle(30,0,2)))
    eid = d.add_multi_extrusion(sid,selected(d,sid),5)
    primary = d.feature(eid)
    parts = [row for row in d.features if row.type == 'extrude_part']
    first = parts[0]
    if mutation == 'remove':
        malformed = tuple(row for row in d.features if row.id != first.id)
    elif mutation == 'duplicate':
        malformed = (*d.features,replace(first,id=new_id(),body_name='Duplicate output'))
    elif mutation == 'overlap':
        replacement = replace(first,parameters=replace(first.parameters,profile_ids=primary.parameters.component_profiles))
        malformed = tuple(replacement if row.id == first.id else row for row in d.features)
    elif mutation == 'wrong_primary':
        replacement = replace(primary,parameters=replace(primary.parameters,component_profiles=first.parameters.profile_ids))
        malformed = tuple(replacement if row.id == eid else row for row in d.features)
    elif mutation == 'wrong_parent':
        replacement = replace(first,parameters=replace(first.parameters,extrude_id=sid),references=(sid,))
        malformed = tuple(replacement if row.id == first.id else row for row in d.features)
    elif mutation == 'unknown_profile':
        replacement = replace(first,parameters=replace(first.parameters,profile_ids=(new_id(),)))
        malformed = tuple(replacement if row.id == first.id else row for row in d.features)
    else:
        replacement = replace(primary,parameters=replace(primary.parameters,component_profiles=()))
        malformed = tuple(replacement if row.id == eid else row for row in d.features)
    path = tmp_path/'retained-outputs.hcad'
    d.save(path)
    before = d.features,d.shape,d.active_body_ids,tuple(d._undo),tuple(d._redo),d.path,d.dirty
    def forbidden(*args,**kwargs):
        pytest.fail('Output structure must be checked before any evaluation/reuse fast path')
    monkeypatch.setattr(d,'_regenerate',forbidden)
    with pytest.raises(FeatureError,match='Extrusion output'):
        d.set_features(malformed)
    assert (d.features,d.shape,d.active_body_ids,tuple(d._undo),tuple(d._redo),d.path,d.dirty) == before
    d.save(path)
    loaded = Document.load(path)
    assert loaded.features == d.features and loaded.active_body_ids == d.active_body_ids
    assert volume(loaded.shape) == pytest.approx(volume(d.shape),rel=1e-11)
    with pytest.raises(FeatureError,match='Extrusion output'):
        Document(features=malformed)
