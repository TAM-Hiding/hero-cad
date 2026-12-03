"""Exact outside-source curved termination: near side, complete profile, safe Join."""
from dataclasses import replace
from math import pi, sqrt
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeBox
from OCP.GeomAbs import GeomAbs_Sphere, GeomAbs_Cylinder
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Trsf, gp_Vec, gp_Pnt, gp_Dir, gp_Ax1, gp_Ax2
from hero_cad.booleans import OperationError, bounds, combine, run
from hero_cad.document import Document
from hero_cad.geometry import volume
from hero_cad.housing_geometry import extrude_to_face, shell, _faces
from hero_cad.profiles import regions
from hero_cad.sketch import Arc, Circle, Line, SketchParameters
from test_housing_geometry import circle


def moved(shape, transform):
    return BRepBuilderAPI_Transform(shape, transform, True).Shape()


def annulus(outer=20, inner=15, z=52):
    parameters=SketchParameters('XY',(Circle(0,0,outer),Circle(0,0,inner)))
    face=next(region.face for region in regions(parameters) if region.hole_ids)
    transform=gp_Trsf();transform.SetTranslation(gp_Vec(0,0,z))
    return TopoDS.Face_s(moved(face,transform))


def collar_volume(radius=50.8, outer=20, inner=15, z=52):
    return pi*z*(outer**2-inner**2)-2*pi/3*((radius**2-inner**2)**1.5-(radius**2-outer**2)**1.5)


def adaptive_volume(shape):
    # Trimmed cylindrical caps need OCCT's adaptive integration overload;
    # the default fixed quadrature changes slightly when the cap is fused.
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    properties=GProp_GProps()
    BRepGProp.VolumeProperties_s(shape,properties,1e-10,False,False)
    return properties.Mass()


@pytest.mark.parametrize('rotation',[0,.61])
@pytest.mark.parametrize('hollow',[False,True])
def test_spherical_external_annulus_near_side_exact_volume_join_and_cavity(rotation,hollow):
    outer=BRepPrimAPI_MakeSphere(50.8).Shape()
    cavity=BRepPrimAPI_MakeSphere(47.8).Shape()
    body=shell(outer,3) if hollow else outer
    profile=annulus()
    transform=gp_Trsf();transform.SetRotation(gp_Ax1(gp_Pnt(0,0,0),gp_Dir(0,1,0)),rotation)
    transform.SetTranslationPart(gp_Vec(7,-9,11))
    outer,cavity,body,profile=(moved(shape,transform) for shape in (outer,cavity,body,profile))
    profile=TopoDS.Face_s(profile)
    direction=gp_Vec(0,0,-1).Transformed(transform).Coord()
    face=max((f for f in _faces(body) if BRepAdaptor_Surface(f).GetType()==GeomAbs_Sphere),
             key=lambda f:BRepAdaptor_Surface(f).Sphere().Radius())
    tool=extrude_to_face(profile,direction,face)
    assert BRepCheck_Analyzer(tool).IsValid()
    assert volume(tool)==pytest.approx(collar_volume(),rel=1e-9)
    assert volume(run(BRepAlgoAPI_Common,tool,outer))==pytest.approx(0,abs=1e-7)
    assert volume(run(BRepAlgoAPI_Common,tool,cavity))==pytest.approx(0,abs=1e-7)
    caps=[f for f in _faces(tool) if BRepAdaptor_Surface(f).GetType()==GeomAbs_Sphere]
    assert len(caps)>=1
    if not rotation:
        assert min(bounds(f)[4] for f in caps)==pytest.approx(11+sqrt(50.8**2-20**2),abs=1e-6)
        assert max(bounds(f)[5] for f in caps)==pytest.approx(11+sqrt(50.8**2-15**2),abs=1e-6)
        assert bounds(tool)[4]>11  # Far-side exterior must never be retained.
    joined=combine('join',body,(tool,))
    assert BRepCheck_Analyzer(joined).IsValid()
    assert volume(joined)==pytest.approx(volume(body)+collar_volume(),rel=1e-8)
    if hollow:
        assert volume(run(BRepAlgoAPI_Common,joined,cavity))==pytest.approx(0,abs=1e-7)


@pytest.mark.parametrize('kind',['away','miss','incomplete','grazing','tangent','on_surface'])
def test_external_sphere_ambiguous_incomplete_and_grazing_inputs_fail(kind):
    face=_faces(BRepPrimAPI_MakeSphere(50.8).Shape())[0]
    x,r,z,direction={'away':(0,2,60,(0,0,1)), 'miss':(60,2,60,(0,0,-1)),
                     'incomplete':(49.8,2,60,(0,0,-1)), 'grazing':(0,50.8,60,(0,0,-1)),
                     'tangent':(52.8,2,60,(0,0,-1)), 'on_surface':(0,2,50.8,(0,0,-1))}[kind]
    with pytest.raises(OperationError):
        extrude_to_face(circle(x,0,r,z),direction,face)


def test_external_sphere_respects_selected_trim_and_does_not_jump_to_far_face():
    sphere=BRepPrimAPI_MakeSphere(50.8).Shape()
    upper=run(BRepAlgoAPI_Common,sphere,BRepPrimAPI_MakeBox(gp_Pnt(-60,-60,0),120,120,60).Shape())
    face=next(f for f in _faces(upper) if BRepAdaptor_Surface(f).GetType()==GeomAbs_Sphere)
    assert volume(extrude_to_face(annulus(),(0,0,-1),face))==pytest.approx(collar_volume(),rel=1e-9)
    with pytest.raises(OperationError,match='trimmed'):
        extrude_to_face(annulus(z=-52),(0,0,1),face)


def test_external_cylinder_annulus_is_curved_and_joins_without_entering_material():
    outer=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0,0,-30),gp_Dir(0,0,1)),20,60).Shape()
    body=shell(outer,3)
    profile=annulus(5,3,0)
    transform=gp_Trsf();transform.SetRotation(gp_Ax1(gp_Pnt(0,0,0),gp_Dir(0,1,0)),pi/2)
    transform.SetTranslationPart(gp_Vec(25,0,0))
    profile=TopoDS.Face_s(moved(profile,transform))
    face=max((f for f in _faces(body) if BRepAdaptor_Surface(f).GetType()==GeomAbs_Cylinder),
             key=lambda f:BRepAdaptor_Surface(f).Cylinder().Radius())
    tool=extrude_to_face(profile,(-1,0,0),face)
    assert BRepCheck_Analyzer(tool).IsValid()
    assert volume(run(BRepAlgoAPI_Common,tool,outer))==pytest.approx(0,abs=1e-7)
    assert bounds(tool)[0]==pytest.approx(sqrt(20**2-5**2),abs=2e-7)
    assert bounds(tool)[1]==pytest.approx(25,abs=2e-7)
    joined=combine('join',body,(tool,))
    assert adaptive_volume(joined)==pytest.approx(adaptive_volume(body)+adaptive_volume(tool),rel=1e-9)
    assert BRepCheck_Analyzer(joined).IsValid()


@pytest.mark.parametrize('kind',['away','silhouette','trim','parallel','far_patch'])
def test_external_cylinder_rejects_incomplete_grazing_and_unselected_near_cap(kind):
    cylinder=BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0,0,-30),gp_Dir(0,0,1)),20,60).Shape()
    if kind=='far_patch':
        cylinder=run(BRepAlgoAPI_Common,cylinder,BRepPrimAPI_MakeBox(gp_Pnt(0,-30,-40),30,60,80).Shape())
    face=next(f for f in _faces(cylinder) if BRepAdaptor_Surface(f).GetType()==GeomAbs_Cylinder)
    if kind=='parallel':
        profile=circle(25,0,2,80)
        direction=(0,0,-1)
    else:
        profile=annulus(20 if kind=='silhouette' else 5,3,0)
        transform=gp_Trsf();transform.SetRotation(gp_Ax1(gp_Pnt(0,0,0),gp_Dir(0,1,0)),pi/2)
        transform.SetTranslationPart(gp_Vec(-25 if kind=='far_patch' else 25,0,31 if kind=='trim' else 0))
        profile=TopoDS.Face_s(moved(profile,transform))
        direction=(1,0,0) if kind in ('away','far_patch') else (-1,0,0)
    with pytest.raises(OperationError):
        extrude_to_face(profile,direction,face)


def housing_document():
    document=Document()
    sid=document.add_sketch('XZ')
    arc=Arc(0,0,50.8,-90,180)
    diameter=Line(0,50.8,0,-50.8)
    document.add_entities(sid,(arc,diameter))
    profile=regions(document.feature(sid).parameters)[0].reference
    body=document.add_revolve(sid,profile,diameter.id)
    body=document.add_shell(body,3)
    document.set_body_name(body,'Housing')
    plane=document.add_offset_plane('plane:XY',52)
    sid=document.add_plane_sketch(plane)
    outer,inner=Circle(0,0,20),Circle(0,0,15)
    document.add_entities(sid,(outer,inner))
    profile=next(r.reference for r in regions(document.feature(sid).parameters) if r.hole_ids)
    reference=next(ref for ref,_,_ in document.surface_targets()
                   if ref.parent_id==body and ref.surface=='sphere' and ref.outward)
    return document,body,plane,sid,profile,reference


def test_external_collar_document_native_regeneration_undo_and_failed_update_atomic(tmp_path):
    document,body,plane,sid,profile,reference=housing_document()
    previous=volume(document.solid_shapes[body])
    result=document.add_multi_extrusion(sid,(profile,),operation='join',target_id=body,
                                        extent='to_face',direction=-1,termination=reference)
    assert document.active_body_ids=={result}
    assert document.body_name(result)=='Housing'
    assert all(status.valid for status in document.statuses.values())
    assert volume(document.shape)==pytest.approx(previous+collar_volume(),rel=1e-8)
    document.save(tmp_path/'external-collar.hcad')
    loaded=Document.load(document.path)
    assert loaded.features==document.features
    assert volume(loaded.shape)==pytest.approx(volume(document.shape),rel=1e-9)
    feature=loaded.feature(plane)
    loaded.replace_feature(replace(feature,parameters=replace(feature.parameters,offset=55)))
    assert volume(loaded.shape)==pytest.approx(previous+collar_volume(z=55),rel=1e-8)
    loaded.undo()
    assert loaded.features==document.features
    loaded.redo()
    assert all(status.valid for status in loaded.statuses.values())
    before=loaded.features,loaded.shape,tuple(loaded._undo),loaded.path
    feature=loaded.feature(result)
    with pytest.raises(ValueError):
        loaded.replace_feature(replace(feature,parameters=replace(feature.parameters,direction=1)))
    assert (loaded.features,loaded.shape,tuple(loaded._undo),loaded.path)==before
