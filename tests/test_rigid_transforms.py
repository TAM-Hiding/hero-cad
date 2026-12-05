"""Rigid placements are exact analytic geometry, independent of UI or camera."""
from dataclasses import replace
from math import isclose
import pytest
from OCP.BRepCheck import BRepCheck_Analyzer
from hero_cad.booleans import bounds
from hero_cad.face_history import primitive_lineage
from hero_cad.geometry import make_box, volume
from hero_cad.sketch import PLANES, PlaneFrame, new_id
from hero_cad.transforms import (BodySpatial, RigidPose, SavedPosition,
    TransformParameters, deserialize_pose, deserialize_spatial,
    deserialize_transform, serialize_pose, serialize_spatial,
    serialize_transform, transform_result)


def test_world_local_rotation_and_axis_translation_conventions():
    original = RigidPose((10.,20.,30.))
    z = original.rotated('Z',90)
    assert z.translation == original.translation
    assert z.vector((1.,0.,0.)) == pytest.approx((0.,1.,0.),abs=1e-14)
    assert z.translated((5.,0.,0.),'world').translation == (15.,20.,30.)
    assert z.translated((5.,0.,0.),'local').translation == pytest.approx((10.,25.,30.))
    world = z.rotated('X',90,space='world')
    local = z.rotated('X',90,space='local')
    assert world.vector((0.,0.,1.)) == pytest.approx((0.,-1.,0.),abs=1e-14)
    assert local.vector((0.,0.,1.)) == pytest.approx((1.,0.,0.),abs=1e-14)
    about_world = original.rotated('Z',90,pivot=(0.,0.,0.))
    assert about_world.translation == pytest.approx((-20.,10.,30.))


def test_pose_composition_inverse_and_matrix_use_one_authority():
    a = RigidPose((7.2,-18.5,3.)).rotated('Y',37).rotated('Z',-19)
    b = RigidPose((-2.,9.25,6.)).rotated('X',-61)
    point = (12.3,-8.,6.5)
    assert a.compose(b).point(point) == pytest.approx(a.point(b.point(point)),abs=1e-12)
    assert a.inverse().point(a.point(point)) == pytest.approx(point,abs=1e-12)
    matrix = a.matrix4
    assert tuple(sum(matrix[i][j]*point[j] for j in range(3))+matrix[i][3] for i in range(3)) == pytest.approx(a.point(point),abs=1e-12)
    assert matrix[3] == (0.,0.,0.,1.)
    native = a.native()
    from OCP.gp import gp_Pnt
    assert gp_Pnt(*point).Transformed(native).Coord() == pytest.approx(a.point(point),abs=1e-12)


@pytest.mark.parametrize('frame',list(PLANES.values())+[
    PlaneFrame('FACE',(71.,-26.,8.),(.6,.8,0.),(-.8,.6,0.))])
def test_defined_frame_uses_creator_axes_instead_of_bounding_box(frame):
    pose = RigidPose.from_frame(frame)
    assert pose.translation == frame.origin
    assert pose.vector((1.,0.,0.)) == pytest.approx(frame.u,abs=1e-14)
    assert pose.vector((0.,1.,0.)) == pytest.approx(frame.v,abs=1e-14)
    assert pose.vector((0.,0.,1.)) == pytest.approx(frame.normal,abs=1e-14)


@pytest.mark.parametrize('bad',[
    lambda:RigidPose([0,0,0]),lambda:RigidPose((float('nan'),0,0)),
    lambda:RigidPose((False,0,0)),lambda:RigidPose(rotation=(0,0,0,0)),
    lambda:RigidPose(rotation=(1,1,0,0)),
    lambda:TransformParameters(new_id(),RigidPose((1000001,0,0))),
    lambda:SavedPosition('',RigidPose()),lambda:SavedPosition('bad\nname',RigidPose()),
    lambda:BodySpatial(RigidPose(),[]),lambda:RigidPose().rotated('W',20),
    lambda:RigidPose().rotated('X',float('inf')),lambda:RigidPose().translated((1,2,3),'camera'),
])
def test_rigid_parameters_reject_invalid_or_nonfinite_values(bad):
    with pytest.raises(ValueError):
        bad()


def test_strict_native_pose_and_saved_position_roundtrip_preserve_all_digits():
    pose = RigidPose((1.2345678901234567,-2.00000000000017,3.)).rotated('Z',19.123456789123)
    saved = SavedPosition('Installed',pose)
    metadata = BodySpatial(RigidPose(),(saved,))
    assert deserialize_pose(serialize_pose(pose)) == pose
    assert deserialize_spatial(serialize_spatial(metadata)) == metadata
    parameters = TransformParameters(new_id(),pose)
    assert deserialize_transform(serialize_transform(parameters)) == parameters
    with pytest.raises(ValueError):
        deserialize_pose({**serialize_pose(pose),'matrix':[]})
    with pytest.raises(ValueError):
        deserialize_spatial({'initial_pose':serialize_pose(pose),'positions':[{'name':'bad','pose':serialize_pose(pose)}]})
    with pytest.raises(ValueError):
        BodySpatial(RigidPose(),(saved,saved))


def test_exact_analytic_transform_preserves_volume_and_input_with_stable_face_roots():
    shape,mapping = make_box(2,3,4,with_faces=True)
    creator,feature = new_id(),new_id()
    lineage = primitive_lineage(creator,mapping)
    pose = RigidPose((10.,20.,30.)).rotated('Z',90)
    result,faces,rows,sources = transform_result(shape,RigidPose(),pose,mapping,lineage,feature)
    assert BRepCheck_Analyzer(result).IsValid()
    assert volume(result) == pytest.approx(24.,abs=1e-11)
    assert bounds(shape) == pytest.approx((0,2,0,3,0,4),abs=1e-12)
    assert bounds(result) == pytest.approx((7,10,20,22,30,34),abs=1e-12)
    assert len(faces) == len(rows) == len(sources) == 6
    assert all(len(tokens) == 2 for _,tokens in rows)
    second_pose = RigidPose((-11.,7.,5.)).rotated('X',-37)
    result2,faces2,rows2,sources2 = transform_result(shape,RigidPose(),second_pose,mapping,lineage,feature)
    assert set(faces) == set(faces2) == set(sources) == set(sources2)
    assert all(a == b for (_,a),(_,b) in zip(rows,rows2))
    assert BRepCheck_Analyzer(result2).IsValid()


def test_opposite_extreme_world_origins_allow_finite_exact_internal_delta():
    a,b = RigidPose((-1e6,0.,0.)),RigidPose((1e6,0.,0.))
    assert b.compose(a.inverse()).translation == (2e6,0.,0.)
    assert TransformParameters(new_id(),a).pose == a
    assert TransformParameters(new_id(),b).pose == b


def test_unmapped_faces_do_not_reuse_untransported_ancestral_support():
    shape,mapping = make_box(2,3,4,with_faces=True)
    original = primitive_lineage(new_id(),mapping)
    result,faces,rows,sources = transform_result(shape,RigidPose(),RigidPose((5.,0.,0.)),{},original,new_id())
    assert not faces and not sources
    assert all(not tokens for _,tokens in rows)
    assert BRepCheck_Analyzer(result).IsValid()


@pytest.mark.parametrize('second',[
    RigidPose((17.,3.,0.)),
    RigidPose((17.,3.,2.)).rotated('Y',31).rotated('Z',-23),
])
def test_attached_frame_follows_current_root_through_coplanar_move_and_rotation(second):
    """A coplanar historical ancestor is not the moving body's local frame."""
    from types import SimpleNamespace
    from hero_cad.attachments import identify_face, resolve_attachment
    from hero_cad.features import BoxParameters
    import json
    shape,mapping = make_box(2,3,4,with_faces=True)
    creator,feature = new_id(),new_id()
    original_lineage = primitive_lineage(creator,mapping)
    original = RigidPose((5.,0.,0.))
    moved,faces,rows,sources = transform_result(shape,RigidPose(),original,mapping,original_lineage,feature)
    top_token = json.dumps([creator,'+Z'],separators=(',',':'))
    face = next(face for face,tokens in rows if top_token in tokens)
    definitions = {creator:SimpleNamespace(id=creator,type='box',parameters=BoxParameters(2,3,4)),
                   feature:SimpleNamespace(id=feature,type='transform',parameters=TransformParameters(creator,original))}
    maps = {creator:mapping,feature:faces}
    lineages = {creator:original_lineage,feature:rows}
    source_faces = {creator:mapping,feature:sources}
    reference = identify_face(face,maps,definitions,active_ids={feature},lineages=lineages,
                              source_faces=source_faces,bodies={feature:moved},point=(6.,1.5,4.))
    assert reference.support is not None
    assert json.loads(reference.support.root)[0] == feature
    before = resolve_attachment(reference,maps,definitions,lineages=lineages,source_faces=source_faces,bodies={feature:moved})
    moved2,faces2,rows2,sources2 = transform_result(shape,RigidPose(),second,mapping,original_lineage,feature)
    definitions[feature] = SimpleNamespace(id=feature,type='transform',parameters=TransformParameters(creator,second))
    after = resolve_attachment(reference,{creator:mapping,feature:faces2},definitions,
                               lineages={creator:original_lineage,feature:rows2},
                               source_faces={creator:mapping,feature:sources2},bodies={feature:moved2})
    delta = second.compose(original.inverse())
    assert after.origin == pytest.approx(delta.point(before.origin),abs=1e-11)
    assert after.u == pytest.approx(delta.vector(before.u),abs=1e-12)
    assert after.v == pytest.approx(delta.vector(before.v),abs=1e-12)


def test_tolerated_quaternion_encoding_noise_cannot_scale_point_coordinates():
    pose = RigidPose((100000.,0.,0.),(1+2e-11,0.,0.,0.))
    point = (100000.,200000.,-300000.)
    assert pose.rotation == (1.,0.,0.,0.)
    assert pose.point(point) == (200000.,200000.,-300000.)
    assert deserialize_pose(serialize_pose(pose)) == pose
