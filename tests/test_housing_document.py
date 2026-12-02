"""Transactional housing-feature integration, independent of widget behavior."""
from dataclasses import replace
from math import pi
import json
import pytest
from OCP.BRepCheck import BRepCheck_Analyzer
from hero_cad.document import Document
from hero_cad.features import BoxParameters, SurfaceReference
from hero_cad.geometry import volume
from hero_cad.profiles import regions
from hero_cad.sketch import Circle, Line, Rectangle
from hero_cad.manufacturing_export import export_document
from hero_cad.persistence import serialize
from hero_cad.surface_references import resolve_surface
from hero_cad.booleans import OperationError, bounds


def profile(d,sid):
    return regions(d.feature(sid).parameters)[0].reference


def revolved_cylinder(d,radius=5,height=20,angle=360,operation='new',target_id=None):
    sid = d.add_sketch('XY')
    rect,axis = Rectangle(0,0,radius,height),Line(0,-1,0,height+1,construction=True)
    d.add_entities(sid,(rect,axis))
    body = d.add_revolve(sid,profile(d,sid),axis.id,angle,operation,target_id)
    return sid,rect,axis,body


def valid(d):
    assert all(s.valid for s in d.statuses.values())
    assert all(BRepCheck_Analyzer(d.solid_shapes[i]).IsValid() for i in d.active_body_ids)


def saved_roundtrip(d,path):
    d.save(path)
    loaded = Document.load(path)
    assert loaded.features == d.features
    assert loaded.active_body_ids == d.active_body_ids
    for identifier in d.active_body_ids:
        assert volume(loaded.solid_shapes[identifier]) == pytest.approx(volume(d.solid_shapes[identifier]),rel=1e-9)
    assert not loaded.dirty
    valid(loaded)
    return loaded


@pytest.mark.parametrize('angle',[360,90,-180])
def test_revolve_parameters_regeneration_history_and_native_roundtrip(tmp_path,angle):
    d = Document(BoxParameters())
    sid,rect,axis,body = revolved_cylinder(d,angle=angle)
    assert volume(d.solid_shapes[body]) == pytest.approx(pi*25*20*abs(angle)/360,rel=1e-9)
    old_features = d.features
    d.update_entity(sid,replace(rect,width=7))
    assert volume(d.solid_shapes[body]) == pytest.approx(pi*49*20*abs(angle)/360,rel=1e-9)
    d.undo()
    assert d.features == old_features
    d.redo()
    saved_roundtrip(d,tmp_path/'revolved.hcad')
    assert json.loads((tmp_path/'revolved.hcad').read_text())['version'] == 19


@pytest.mark.parametrize('operation',['join','cut'])
def test_revolve_uses_existing_boolean_infrastructure(operation):
    d = Document(BoxParameters())
    target = d.features[0].id
    _,_,_,body = revolved_cylinder(d,operation=operation,target_id=target)
    expected = 24000+pi*25*20*.75 if operation=='join' else 24000-pi*25*20*.25
    assert volume(d.solid_shapes[body]) == pytest.approx(expected,rel=1e-8)
    assert target not in d.active_body_ids
    valid(d)


def test_revolve_cone_from_closed_line_loop(tmp_path):
    d = Document(BoxParameters())
    sid = d.add_sketch('XY')
    a,b,c = Line(0,0,5,0),Line(5,0,0,12),Line(0,12,0,0)
    axis = Line(0,-1,0,13,construction=True)
    d.add_entities(sid,(a,b,c,axis))
    body = d.add_revolve(sid,profile(d,sid),axis.id)
    assert volume(d.solid_shapes[body]) == pytest.approx(pi*25*12/3,rel=1e-9)
    saved_roundtrip(d,tmp_path/'cone.hcad')


@pytest.mark.parametrize('kind',['box','cylinder'])
@pytest.mark.parametrize('opening',[False,True])
def test_shell_inward_openings_native_and_direct_edit_rollback(tmp_path,kind,opening):
    d = Document(BoxParameters())
    if kind=='box':
        target = d.features[0].id
        expected = 24000-(34*24*(17 if opening else 14))
        normal = (0,0,1)
    else:
        _,_,_,target = revolved_cylinder(d,radius=20,height=30)
        expected = pi*(20**2*30-17**2*(27 if opening else 24))
        normal = (0,1,0)
    refs = tuple(r for r,_,_ in d.surface_targets() if r.parent_id==target and r.surface=='plane' and r.normal==pytest.approx(normal,abs=1e-10)) if opening else ()
    assert len(refs) == int(opening)
    body = d.add_shell(target,3,refs)
    assert volume(d.solid_shapes[body]) == pytest.approx(expected,rel=1e-8)
    assert bounds(d.solid_shapes[body]) == pytest.approx(bounds(d.solid_shapes[target]),abs=1e-7)
    valid(d)
    saved_roundtrip(d,tmp_path/f'{kind}-{opening}.hcad')
    state = d.features,tuple(d._undo),d.shape,d.dirty
    feature = d.feature(body)
    with pytest.raises(ValueError):
        d.replace_feature(replace(feature,parameters=replace(feature.parameters,thickness=10000)))
    assert (d.features,tuple(d._undo),d.shape,d.dirty) == state
    assert d.statuses[body].valid


@pytest.mark.parametrize('operation',['new','join','cut'])
def test_to_face_offset_plane_exact_boolean_direction_and_native(tmp_path,operation):
    d = Document(BoxParameters())
    target = d.features[0].id
    plane = d.add_offset_plane('plane:XY',50)
    sid = d.add_plane_sketch(plane)
    circle = Circle(10,10,2)
    d.add_entity(sid,circle)
    normal = (0,0,-1) if operation=='cut' else (0,0,1)
    ref = next(r for r,_,_ in d.surface_targets() if r.parent_id==target and r.surface=='plane' and r.normal==pytest.approx(normal,abs=1e-10))
    options = dict(extent='to_face',direction=-1,termination=ref,operation=operation)
    if operation!='new':options['target_id']=target
    body = d.add_multi_extrusion(sid,(profile(d,sid),),**options)
    expected = {'new':pi*4*30,'join':24000+pi*4*30,'cut':24000-pi*4*20}[operation]
    assert volume(d.solid_shapes[body]) == pytest.approx(expected,rel=1e-8)
    assert d.feature(sid).parameters.frame.origin == (0,0,50)
    valid(d)
    saved_roundtrip(d,tmp_path/f'toface-{operation}.hcad')
    state = d.features,tuple(d._undo),d.shape
    feature = d.feature(body)
    with pytest.raises(ValueError):
        d.replace_feature(replace(feature,parameters=replace(feature.parameters,direction=1)))
    assert (d.features,tuple(d._undo),d.shape) == state


def test_split_keeps_both_bodies_one_transaction_individual_exports_and_native(tmp_path):
    d = Document(BoxParameters())
    target = d.features[0].id
    sid = d.add_sketch('XY')
    d.add_entity(sid,Rectangle(-1,-1,21,32))
    before,undo = d.features,len(d._undo)
    panel,body = d.add_split(target,sid,profile(d,sid),30,through=True)
    assert len(d._undo) == undo+1
    assert d.active_body_ids == {panel,body}
    assert volume(d.solid_shapes[panel]) == pytest.approx(12000)
    assert volume(d.solid_shapes[body]) == pytest.approx(12000)
    valid(d)
    saved_roundtrip(d,tmp_path/'split.hcad')
    for identifier in (panel,body):
        for fmt in ('stl','step'):
            path = export_document(d,tmp_path/f'{identifier}.{fmt}',fmt,body_ids=(identifier,))
            assert path.stat().st_size > 100
    d.undo()
    assert d.features == before and d.active_body_ids == {target}
    d.redo()
    assert d.active_body_ids == {panel,body}


def test_upstream_axis_loss_preserves_unresolved_definition_and_undo_recovers(tmp_path):
    d = Document(BoxParameters())
    sid,rect,axis,body = revolved_cylinder(d)
    hollow = d.add_shell(body,1)
    state = d.features
    source = d.feature(sid)
    d.replace_feature(replace(source,parameters=replace(source.parameters,entities=(rect,))))
    assert not d.statuses[body].valid and 'axis' in d.statuses[body].error.lower()
    assert not d.statuses[hollow].valid
    assert d.feature(body).parameters.axis_id == axis.id
    d.save(tmp_path/'unresolved.hcad')
    loaded = Document.load(tmp_path/'unresolved.hcad')
    assert loaded.features == d.features and not loaded.statuses[body].valid
    d.undo()
    assert d.features == state
    valid(d)
    d.redo()
    assert not d.statuses[body].valid


def test_surface_reference_refuses_indistinguishable_cylinder_faces(tmp_path):
    d = Document(BoxParameters())
    target = d.features[0].id
    plane = d.add_offset_plane('plane:XY',20)
    sid = d.add_plane_sketch(plane)
    a,b = Circle(10,10,2),Circle(30,10,2)
    d.add_entities(sid,(a,b))
    refs = tuple(r.reference for r in regions(d.feature(sid).parameters))
    body = d.add_multi_extrusion(sid,refs,distance=5,operation='join',target_id=target)
    assert not any(r.parent_id==body and r.surface=='cylinder' for r,_,_ in d.surface_targets())
    with pytest.raises(OperationError,match='ambiguous'):
        resolve_surface(SurfaceReference(body,'cylinder'),d.solid_shapes)
    saved_roundtrip(d,tmp_path/'ambiguous-surface.hcad')


def test_ordinary_documents_retain_previous_serialization_version():
    d = Document(BoxParameters())
    before = serialize(d.features)
    assert before['version'] == 3
    sid = d.add_sketch('XY')
    circle = Circle(4,4,2)
    d.add_entity(sid,circle)
    body = d.add_extrusion(sid,circle.id,distance=3)
    d.replace_feature(replace(d.feature(body),body_name=None))  # represent a pre-naming legacy record
    assert serialize(d.features)['version'] < 18


@pytest.mark.parametrize('normal,position,changed', [((0,-1,0),-7,-7),((0,1,0),37,47)])
def test_revolved_planar_cap_offset_attachment_preserves_orientation_and_regenerates(tmp_path,normal,position,changed):
    d = Document(BoxParameters())
    source,rect,axis,target = revolved_cylinder(d,radius=20,height=30)
    _,cap,_ = next(row for row in d.surface_targets()
                  if row[0].parent_id==target and row[0].surface=='plane'
                  and row[0].normal==pytest.approx(normal,abs=1e-10))
    reference = d.face_reference(cap)
    plane = d.add_offset_plane(reference,7)
    sid = d.add_plane_sketch(plane)
    footprint = Rectangle(2,3,4,5)
    d.add_entity(sid,footprint)
    body = d.add_extrusion(sid,footprint.id,distance=4)
    frame = d.feature(sid).parameters.frame
    assert frame.normal == pytest.approx(normal,abs=1e-10)
    assert frame.origin[1] == pytest.approx(position)
    assert volume(d.solid_shapes[body]) == pytest.approx(80)
    local = d.feature(sid).parameters.entities
    d.update_entity(source,replace(rect,height=40))
    assert d.feature(sid).parameters.entities == local
    assert d.feature(sid).parameters.frame.origin[1] == pytest.approx(changed)
    valid(d)
    saved_roundtrip(d,tmp_path/'cap-offset.hcad')
