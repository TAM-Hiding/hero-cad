"""Body-local origins and saved global poses retain exact model semantics."""
from dataclasses import replace
import json
import pytest
from OCP.BRepCheck import BRepCheck_Analyzer
from hero_cad.booleans import bounds
from hero_cad.document import Document
from hero_cad.features import BoxParameters, FeatureError
from hero_cad.geometry import volume
from hero_cad.persistence import deserialize, serialize
from hero_cad.profiles import regions
from hero_cad.sketch import Circle, Rectangle
from hero_cad.transforms import BodySpatial, RigidPose, current_body


def body(document, owner):
    return current_body(document,owner)


def test_storing_renaming_updating_and_deleting_positions_do_not_regenerate(monkeypatch):
    d = Document(BoxParameters(2,3,4))
    owner = d.features[0].id
    shape = d.shape
    monkeypatch.setattr(d,'_regenerate',lambda *a,**k:(_ for _ in ()).throw(AssertionError('metadata regenerated')))
    first = d.set_saved_position(owner)
    second = d.set_saved_position(owner)
    assert [p.name for p in d.saved_positions(owner)] == ['Origin 1','Origin 2']
    d.rename_saved_position(owner,first,'Installed')
    d.set_saved_position(owner,position_id=second,name='Service')
    assert d.saved_positions(owner)[0].id == first
    assert d.saved_positions(owner)[1].id == second
    d.delete_saved_position(owner,first)
    assert [p.name for p in d.saved_positions(owner)] == ['Service']
    assert d.shape is shape and d.dirty
    d.undo()
    assert [p.name for p in d.saved_positions(owner)] == ['Installed','Service']
    d.redo()
    assert [p.name for p in d.saved_positions(owner)] == ['Service']


def test_transform_native_roundtrip_identity_name_visibility_and_edit_history(tmp_path):
    d = Document(BoxParameters(2,3,4))
    owner = d.features[0].id
    d.set_body_name(owner,'Lever')
    d.set_body_visibility(owner,False)
    before = d.features
    pose = RigidPose((12.123456789012345,-8.25,4.00000000000017)).rotated('Z',37.12345678912)
    moved = d.transform_body(owner,pose)
    assert d.body_pose(moved) == pose
    assert d.body_initial_pose(moved) == RigidPose()
    assert d.body_identity(moved) == owner
    assert d.body_name(moved) == 'Lever' and not d.body_visible(moved)
    assert d.active_body_ids == {moved}
    assert volume(d.solid_shapes[moved]) == pytest.approx(24,rel=1e-12)
    assert BRepCheck_Analyzer(d.solid_shapes[moved]).IsValid()
    d.undo()
    assert d.features == before and d.active_body_ids == {owner}
    d.redo()
    assert d.body_pose(moved) == pose
    position = d.set_saved_position(moved,'Service')
    path = tmp_path/'rigid.hcad'
    d.save(path)
    payload = json.loads(path.read_text())
    assert payload['version'] == 20
    loaded = Document.load(path)
    assert loaded.features == d.features
    assert loaded.body_pose(moved) == pose
    assert loaded.saved_positions(moved)[0].id == position
    assert loaded.body_name(moved) == 'Lever' and not loaded.body_visible(moved)
    assert bounds(loaded.solid_shapes[moved]) == pytest.approx(bounds(d.solid_shapes[moved]),abs=1e-11)
    feature = loaded.feature(moved)
    target_pose = pose.translated((2,0,0),'local').rotated('X',-17,space='local')
    loaded.replace_feature(replace(feature,parameters=replace(feature.parameters,pose=target_pose)))
    assert loaded.body_pose(moved) == target_pose
    assert loaded.body_identity(moved) == owner


def test_saved_global_positions_recall_without_accumulated_pose_or_geometry_drift(tmp_path):
    d = Document(BoxParameters(2,3,4))
    owner = d.features[0].id
    installed = d.set_saved_position(owner,'Installed')
    service_pose = RigidPose((18.25,-7.125,9.5)).rotated('Z',37).rotated('Y',13)
    moved = d.transform_body(owner,service_pose)
    service = d.set_saved_position(moved,'Service')
    service_bounds = bounds(d.solid_shapes[moved])
    for _ in range(8):
        returned = d.recall_saved_position(owner,installed)
        assert d.body_pose(returned) == RigidPose()
        assert bounds(d.solid_shapes[returned]) == pytest.approx((0,2,0,3,0,4),abs=1e-10)
        departed = d.recall_saved_position(owner,service)
        assert d.body_pose(departed) == service_pose
        assert bounds(d.solid_shapes[departed]) == pytest.approx(service_bounds,abs=1e-10)
        assert d.body_identity(departed) == owner
        assert volume(d.solid_shapes[departed]) == pytest.approx(24,abs=1e-10)
    assert len(d.active_body_ids) == 1
    previous = d.features
    final = d.recall_saved_position(owner,installed)
    d.undo()
    assert d.features == previous
    d.redo()
    assert d.body_pose(final) == RigidPose()
    path = tmp_path/'recalled.hcad'
    d.save(path)
    loaded = Document.load(path)
    assert [p.name for p in loaded.saved_positions(final)] == ['Installed','Service']
    assert bounds(loaded.solid_shapes[final]) == pytest.approx((0,2,0,3,0,4),abs=1e-10)


def test_position_only_and_orientation_only_recall_preserve_other_components():
    d = Document(BoxParameters(2,3,4))
    owner = d.features[0].id
    saved_pose = RigidPose((10,20,30)).rotated('X',41)
    moved = d.transform_body(owner,saved_pose)
    saved = d.set_saved_position(moved,'Alternative')
    current = RigidPose((-2,9,17)).rotated('Y',-29)
    d.transform_body(owner,current)
    result = d.recall_saved_position(owner,saved,mode='position')
    assert d.body_pose(result) == replace(current,translation=saved_pose.translation)
    d.transform_body(owner,current)
    result = d.recall_saved_position(owner,saved,mode='orientation')
    assert d.body_pose(result) == replace(current,rotation=saved_pose.rotation)
    with pytest.raises(ValueError):
        d.recall_saved_position(owner,saved,mode='camera')


@pytest.mark.parametrize('second',[
    RigidPose((17,3,0)),
    RigidPose((17,3,2)).rotated('Y',31).rotated('Z',-23),
])
def test_face_sketch_and_downstream_extrusion_follow_edited_rigid_placement(second,tmp_path):
    d = Document(BoxParameters(2,3,4))
    owner = d.features[0].id
    first = RigidPose((5,0,0))
    moved = d.transform_body(owner,first)
    top = next(face for face,tokens in d.face_lineages[moved]
               if json.dumps([owner,'+Z'],separators=(',',':')) in tokens)
    reference = d.face_reference(top,point=(6,1.5,4))
    assert reference.support is not None
    assert json.loads(reference.support.root)[0] == moved
    sketch = d.add_face_sketch(reference)
    circle = Circle(.7,.8,.3)
    d.add_entity(sketch,circle)
    profile = regions(d.feature(sketch).parameters)[0].reference
    child = d.add_extrusion(sketch,profile.outer_id,profile.hole_ids,2)
    original_frame = d.feature(sketch).parameters.frame
    original_volume = volume(d.solid_shapes[child])
    feature = d.feature(moved)
    d.replace_feature(replace(feature,parameters=replace(feature.parameters,pose=second)))
    updated = d.feature(sketch).parameters
    assert updated.entities == (circle,)
    delta = second.compose(first.inverse())
    assert updated.frame.origin == pytest.approx(delta.point(original_frame.origin),abs=1e-10)
    assert updated.frame.u == pytest.approx(delta.vector(original_frame.u),abs=1e-11)
    assert all(status.valid for status in d.statuses.values())
    assert volume(d.solid_shapes[child]) == pytest.approx(original_volume,rel=1e-10)
    d.undo()
    assert d.feature(sketch).parameters.frame == original_frame
    d.redo()
    path = tmp_path/'moving-reference.hcad'
    d.save(path)
    reopened = Document.load(path)
    assert reopened.features == d.features
    assert all(status.valid for status in reopened.statuses.values())


def test_logical_ownership_saved_positions_survive_modifiers_but_are_not_copied_to_split_part():
    d = Document(BoxParameters(4,4,4))
    owner = d.features[0].id
    saved = d.set_saved_position(owner,'Installed')
    sketch = d.add_sketch('XY')
    d.add_entity(sketch,Rectangle(0,0,2,4))
    profile = regions(d.feature(sketch).parameters)[0].reference
    first,second = d.add_split(owner,sketch,profile,4)
    assert d.body_identity(first) == owner
    assert d.saved_positions(first)[0].id == saved
    assert d.body_identity(second) == second
    assert not d.saved_positions(second)
    before = d.features
    moved = d.recall_saved_position(first,saved)
    assert moved == first and d.features == before  # exact already-recalled pose is a no-op
    d.set_saved_position(second,'Other portion')
    assert len(d.saved_positions(first)) == len(d.saved_positions(second)) == 1
    assert d.saved_positions(first)[0].id != d.saved_positions(second)[0].id


def test_creator_frame_for_offset_and_disconnected_output_never_uses_shape_center():
    d = Document()
    plane = d.add_offset_plane('plane:XY',27)
    sketch = d.add_plane_sketch(plane)
    a,b = Circle(15,3,2),Circle(-9,-4,1)
    d.add_entities(sketch,(a,b))
    profiles = [region.reference for region in regions(d.feature(sketch).parameters)]
    primary = d.add_multi_extrusion(sketch,profiles,6)
    outputs = [f.id for f in d.features if f.id in d.active_body_ids]
    assert len(outputs) == 2
    for output in outputs:
        initial = d.body_initial_pose(output)
        assert initial.translation == (0,0,27)
        assert initial.rotation == (1,0,0,0)
        moved = d.transform_body(output,initial.translated((4,0,0)))
        assert d.body_initial_pose(moved) == initial


def test_position_metadata_validation_and_legacy_schema_are_strict():
    d = Document(BoxParameters(2,3,4))
    original = serialize(d.features)
    assert original['version'] == 3
    assert 'body_spatial' not in original['features'][0]
    assert deserialize(original) == d.features
    owner = d.features[0].id
    saved = d.set_saved_position(owner,'One')
    other = d.add_box(BoxParameters(1,1,1))
    row = d.feature(other)
    metadata = d.feature(owner).body_spatial
    before = d.features
    with pytest.raises(FeatureError):
        d.replace_feature(replace(row,body_spatial=metadata))
    assert d.features == before
    payload = serialize(d.features)
    assert payload['version'] == 20
    payload['version'] = 19
    with pytest.raises(ValueError):
        deserialize(payload)


def test_historical_pose_query_is_distinct_from_current_logical_body_pose():
    d = Document(BoxParameters(2,3,4))
    owner = d.features[0].id
    pose = RigidPose((8,9,10)).rotated('X',31)
    moved = d.transform_body(owner,pose)
    assert d.body_pose(owner) == RigidPose()
    assert d.body_pose(moved) == pose
    assert d.body_pose(current_body(d,owner)) == pose


@pytest.mark.parametrize('operation',['join','cut','shell','chamfer'])
def test_positions_remain_on_modifier_target_and_never_transfer_from_consumed_tools(operation,tmp_path):
    d = Document(BoxParameters(10,10,10))
    owner = d.features[0].id
    saved = d.set_saved_position(owner,'Installed')
    if operation in ('join','cut'):
        tool = d.add_box(BoxParameters(5,5,5))
        tool_saved = d.set_saved_position(tool,'Tool position')
        result = d.add_boolean(operation,owner,(tool,))
        assert result in d.active_body_ids and tool not in d.active_body_ids
        assert [p.id for p in d.saved_positions(result)] == [saved]
        assert [p.id for p in d.saved_positions(tool)] == [tool_saved]
        before = d.features
        with pytest.raises(ValueError,match='current body'):
            d.recall_saved_position(tool,tool_saved)
        assert d.features == before
    elif operation == 'shell':
        result = d.add_shell(owner,1)
    else:
        from test_chamfers import first_edge
        target,edge = first_edge(d,owner)
        result = d.add_chamfer(target,edge,.5)
    assert d.body_identity(result) == owner
    assert d.saved_positions(result)[0].id == saved
    assert len(d.active_body_ids) == 1
    path = tmp_path/f'position-{operation}.hcad'
    d.save(path)
    assert Document.load(path).saved_positions(result) == d.saved_positions(result)


def test_deleting_a_body_removes_its_saved_positions_and_undo_restores_them():
    d = Document(BoxParameters(2,3,4))
    owner = d.features[0].id
    saved = d.set_saved_position(owner,'Installed')
    d.delete(features=(owner,))
    assert not d.features and not d.active_body_ids
    d.undo()
    assert d.saved_positions(owner)[0].id == saved
    d.redo()
    assert not d.features


@pytest.mark.parametrize('format_name',['stl','step'])
def test_transformed_exports_preserve_exact_placement_and_document_state(format_name,tmp_path):
    from hero_cad.manufacturing_export import export_document
    d = Document(BoxParameters(2,3,4))
    owner = d.features[0].id
    pose = RigidPose((20,-7,11)).rotated('Z',37).rotated('Y',19)
    result = d.transform_body(owner,pose)
    expected = bounds(d.solid_shapes[result])
    before = d.features,tuple(d._undo),tuple(d._redo)
    path = export_document(d,tmp_path/f'moved.{format_name}',format_name,body_ids=(result,))
    if format_name == 'step':
        from OCP.STEPControl import STEPControl_Reader
        from OCP.IFSelect import IFSelect_RetDone
        reader = STEPControl_Reader()
        assert reader.ReadFile(str(path)) == IFSelect_RetDone
        assert reader.TransferRoots()
        exported = reader.OneShape()
        assert bounds(exported) == pytest.approx(expected,abs=1e-9)
        assert volume(exported) == pytest.approx(24,abs=1e-8)
        assert BRepCheck_Analyzer(exported).IsValid()
    else:
        from vtkmodules.vtkIOGeometry import vtkSTLReader
        reader = vtkSTLReader()
        reader.SetFileName(str(path))
        reader.Update()
        exported = reader.GetOutput()
        assert exported.GetNumberOfPolys() == 12
        assert exported.GetBounds() == pytest.approx(expected,abs=3e-6)
    assert (d.features,tuple(d._undo),tuple(d._redo)) == before


def test_immutable_initial_frame_cannot_be_changed_through_metadata_fast_path(tmp_path):
    d = Document(BoxParameters(2,3,4))
    owner = d.features[0].id
    moved = d.transform_body(owner,RigidPose((10,0,0)))
    row = d.feature(owner)
    before = d.features,tuple(d._undo),d.shape
    changed = replace(row.body_spatial,initial_pose=RigidPose((5,0,0)))
    for value in (changed,None):
        with pytest.raises(FeatureError,match='initial|frame|immutable'):
            d.replace_feature(replace(row,body_spatial=value))
        assert (d.features,tuple(d._undo),d.shape) == before
    path = tmp_path/'immutable-origin.hcad'
    d.save(path)
    loaded = Document.load(path)
    assert bounds(loaded.solid_shapes[moved]) == pytest.approx(bounds(d.solid_shapes[moved]),abs=1e-12)


def test_unresolved_body_retains_saved_positions_and_undo_recovers_exact_placement():
    d = Document()
    sketch = d.add_sketch('XY')
    circle = Circle(2,3,1)
    d.add_entity(sketch,circle)
    profile = regions(d.feature(sketch).parameters)[0].reference
    owner = d.add_multi_extrusion(sketch,(profile,),4)
    pose = d.body_pose(owner).translated((10,5,0)).rotated('Z',19)
    moved = d.transform_body(owner,pose)
    saved = d.set_saved_position(moved,'Installed')
    expected = bounds(d.solid_shapes[moved])
    d.toggle_construction(sketch,(circle.id,))
    assert not d.statuses[owner].valid and not d.statuses[moved].valid
    assert not d.active_body_ids
    assert d.saved_positions(owner)[0].id == saved
    with pytest.raises(ValueError,match='current body'):
        d.recall_saved_position(owner,saved)
    d.undo()
    assert d.active_body_ids == {moved}
    assert d.body_pose(moved) == pose
    assert bounds(d.solid_shapes[moved]) == pytest.approx(expected,abs=1e-10)
    assert d.saved_positions(moved)[0].id == saved


def test_first_metadata_capture_cannot_redefine_an_existing_transform_origin(tmp_path):
    from hero_cad.features import Feature
    from hero_cad.transforms import TransformParameters
    d = Document(BoxParameters(2,3,4))
    owner = d.features[0].id
    parameters = TransformParameters(owner,RigidPose((10,0,0)))
    moved = Feature('transform',parameters,parameters.dependencies)
    d.set_features(d.features+(moved,))
    row = d.feature(owner)
    assert row.body_spatial is None
    before = d.features,tuple(d._undo),d.shape
    with pytest.raises(FeatureError,match='initial|frame|immutable'):
        d.replace_feature(replace(row,body_spatial=BodySpatial(RigidPose((5,0,0)))))
    assert (d.features,tuple(d._undo),d.shape) == before
    d.set_saved_position(moved.id,'Installed')
    assert d.body_initial_pose(moved.id) == RigidPose()
    assert d.shape is before[2]
    path = tmp_path/'first-capture.hcad'
    d.save(path)
    assert bounds(Document.load(path).solid_shapes[moved.id]) == pytest.approx(bounds(d.solid_shapes[moved.id]),abs=1e-12)
