from dataclasses import replace
import json
import pytest
from hero_cad.document import Document
from hero_cad.features import BoxParameters,Feature
from hero_cad.geometry import volume
from hero_cad.sketch import Rectangle,Circle,Line,Arc
from hero_cad.profiles import regions
from hero_cad.persistence import serialize,deserialize
from hero_cad.manufacturing_export import export_document


def test_empty_sketch_plane_first_solid_native_history(tmp_path):
    d=Document()
    assert d.features==() and not d.active_body_ids
    d.save(tmp_path/'empty.hcad')
    assert Document.load(tmp_path/'empty.hcad').features==()
    with pytest.raises(ValueError,match='no current'):
        export_document(d,tmp_path/'none.step','step')
    plane=d.add_offset_plane('plane:XY',23)
    sid=d.add_plane_sketch(plane)
    rectangle=Rectangle(0,0,12,8)
    d.add_entity(sid,rectangle)
    body=d.add_extrusion(sid,rectangle.id,distance=5)
    assert volume(d.solid_shapes[body])==pytest.approx(480)
    d.set_body_name(body,'Electronics tray')
    d.save(tmp_path/'first.hcad')
    other=Document.load(tmp_path/'first.hcad')
    assert other.body_identity(body)==body and other.body_name(body)=='Electronics tray'
    assert other.feature(sid).parameters.frame.origin==(0,0,23)
    other.undo()  # reopened history intentionally starts empty
    assert other.features==d.features


def test_first_revolve_without_seed_box():
    d=Document();sid=d.add_sketch('XZ')
    arc=Arc(0,0,10,-90,180);a,b=arc.endpoints;axis=Line(*a,*b)
    d.add_entities(sid,(arc,axis))
    body=d.add_revolve(sid,regions(d.feature(sid).parameters)[0].reference,axis.id)
    assert d.active_body_ids==frozenset((body,))
    assert len([f for f in d.features if f.type=='box'])==0


def test_box_is_explicit_and_unused_legacy_deletion_is_safe(tmp_path):
    d=Document();box=d.add_box(BoxParameters(4,5,6))
    assert volume(d.shape)==120
    d.undo();assert d.features==()
    d.redo();assert d.body_name(box)=='Box 1'
    old=Document(BoxParameters());seed=old.features[0].id
    old.save(tmp_path/'old.hcad');loaded=Document.load(tmp_path/'old.hcad')
    assert len(loaded.features)==1
    loaded.delete(features=(seed,));assert loaded.features==()
    loaded.undo();assert loaded.features[0].id==seed
    attached=old.add_face_sketch(old.face_reference(old.face_maps[seed]['+Z']))
    with pytest.raises(ValueError,match='references'):
        old.delete(features=(seed,))
    assert old.feature(attached)


def test_name_visibility_keep_geometry_no_regeneration(monkeypatch,tmp_path):
    d=Document();box=d.add_box()
    shape=d.shape;solid=d.solid_shapes[box]
    monkeypatch.setattr(d,'_regenerate',lambda *a,**k:pytest.fail('Metadata must not regenerate'))
    d.set_body_name(box,'Housing')
    d.set_body_visibility((box,),False)
    assert d.shape is shape and d.solid_shapes[box] is solid
    assert d.visible_body_ids==frozenset() and d.active_body_ids==frozenset((box,))
    d.save(tmp_path/'named.hcad');loaded=Document.load(tmp_path/'named.hcad')
    assert loaded.body_name(box)=='Housing' and not loaded.body_visible(box)
    d.undo();assert d.body_visible(box)
    d.undo();assert d.body_name(box)=='Box 1'
    d.redo();assert d.body_name(box)=='Housing'


def test_identity_survives_shell_cut_join_split_and_reopen(tmp_path):
    d=Document();box=d.add_box(BoxParameters(20,20,20));d.set_body_name(box,'Housing')
    shell=d.add_shell(box,2)
    assert d.body_identity(shell)==box and d.body_name(shell)=='Housing'
    sid=d.add_sketch('XY');c=Circle(10,10,2);d.add_entity(sid,c)
    cut=d.add_extrusion(sid,c.id,distance=25,operation='cut',target_id=shell)
    assert d.body_identity(cut)==box and d.body_name(cut)=='Housing'
    sid2=d.add_sketch('YZ');r=Rectangle(-5,-5,30,30);d.add_entity(sid2,r)
    parts=d.add_split(cut,sid2,regions(d.feature(sid2).parameters)[0].reference,10)
    assert d.body_identity(parts[0])==box
    assert d.body_identity(parts[1])==parts[1]
    d.set_body_name(parts[1],'Panel')
    d.save(tmp_path/'assembly.hcad');loaded=Document.load(tmp_path/'assembly.hcad')
    assert [loaded.body_name(i) for i in parts]==['Housing','Panel']
    assert loaded.active_body_ids==frozenset(parts)


@pytest.mark.parametrize('value',['', '\n','x'*129,42])
def test_body_names_are_validated_without_mutation(value):
    d=Document();b=d.add_box();before=d.features
    with pytest.raises(ValueError):d.set_body_name(b,value)
    assert d.features==before


def test_dependency_reuse_and_failure_invalidation(tmp_path,monkeypatch):
    import hero_cad.document as module
    d=Document();box=d.add_box(BoxParameters(20,20,20))
    sid=d.add_sketch('XY');circle=Circle(5,5,2);d.add_entity(sid,circle)
    first=d.add_extrusion(sid,circle.id,distance=8)
    a=d.solid_shapes[box];b=d.solid_shapes[first];shape=d.shape
    calls=[];original=module.make_box
    def record(**kwargs):calls.append(kwargs);return original(**kwargs)
    monkeypatch.setattr(module,'make_box',record)
    plane=d.add_offset_plane('plane:XY',30)
    assert d.solid_shapes[box] is a and d.solid_shapes[first] is b and d.shape is shape and not calls
    d.update_entity(sid,replace(circle,radius=3))
    assert d.solid_shapes[box] is a and d.solid_shapes[first] is not b and not calls
    assert volume(d.solid_shapes[first])==pytest.approx(72*3.141592653589793)
    d.undo();assert volume(d.solid_shapes[first])==pytest.approx(32*3.141592653589793)
    ref=d.face_reference(d.face_maps[box]['+Z']);p=d.add_offset_plane(ref,5)
    child=d.add_plane_sketch(p)
    d.set_box(BoxParameters(20,20,25))
    assert d.feature(child).parameters.frame.origin[2]==30
    d.save(tmp_path/'cached.hcad');loaded=Document.load(tmp_path/'cached.hcad')
    assert loaded.features==d.features


def test_metadata_owner_fastpath_and_operation_transition(tmp_path):
    from hero_cad.features import FeatureError
    d=Document();target=d.add_box(BoxParameters(10,10,10));d.set_body_name(target,'Housing')
    sid=d.add_sketch('XY');c=Circle(5,5,2);d.add_entity(sid,c)
    created=d.add_extrusion(sid,c.id,distance=12)
    f=d.feature(created);p=replace(f.parameters,operation='join',target_id=target)
    d.replace_feature(replace(f,parameters=p,references=p.dependencies))
    assert d.body_name(created)=='Housing' and d.body_identity(created)==target
    before=d.features
    with pytest.raises(FeatureError,match='logical creation'):
        d.replace_feature(replace(d.feature(created),body_name='Wrong owner'))
    assert d.features==before
    f=d.feature(created);p=replace(f.parameters,operation='new',target_id=None)
    d.replace_feature(replace(f,parameters=p,references=p.dependencies))
    assert d.body_identity(created)==created and d.feature(created).body_name
    d.save(tmp_path/'transitions.hcad')
    assert Document.load(tmp_path/'transitions.hcad').features==d.features


def test_no_box_documents_use_new_schema_and_old_headers_rejected():
    d=Document();d.add_sketch('XY')
    data=serialize(d.features);assert data['version']==19
    data['version']=3
    with pytest.raises(ValueError,match='Legacy'):
        deserialize(data)


def test_to_face_cache_cannot_reuse_consumed_termination(tmp_path):
    from hero_cad.features import ShellParameters,SurfaceReference
    d=Document();target=d.add_box(BoxParameters(20,20,20))
    plane=d.add_offset_plane('plane:XY',25);s=d.add_plane_sketch(plane);c=Circle(10,10,2);d.add_entity(s,c)
    region=regions(d.feature(s).parameters)[0]
    ref=next(r for r,_,_ in d.surface_targets() if r.parent_id==target and r.surface=='plane' and r.normal==(0,0,1))
    result=d.add_multi_extrusion(s,(region.reference,),extent='to_face',direction=-1,termination=ref)
    shell=Feature('shell',ShellParameters(target,1),(target,))
    d.set_features(d.features[:-1]+(shell,d.features[-1]))
    assert not d.statuses[result].valid
    d.save(tmp_path/'invalidated.hcad');other=Document.load(tmp_path/'invalidated.hcad')
    assert not other.statuses[result].valid and other.features==d.features
