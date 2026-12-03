from math import pi
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Common
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
from OCP.GC import GC_MakeArcOfCircle
from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Cylinder
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt
from hero_cad.booleans import OperationError, bounds, combine, run
from hero_cad.geometry import volume, make_sketch
from hero_cad.housing_geometry import revolve, shell, extrude_to_face, split_by_profile, _faces
from hero_cad.profiles import regions
from hero_cad.sketch import PLANES, SketchParameters, Rectangle


def rectangle(x,y,width,height,z=0):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon
    polygon = BRepBuilderAPI_MakePolygon()
    for point in ((x,y,z),(x+width,y,z),(x+width,y+height,z),(x,y+height,z)):
        polygon.Add(gp_Pnt(*point))
    polygon.Close()
    return BRepBuilderAPI_MakeFace(polygon.Wire()).Face()


def circle(x,y,r,z=0):
    edge = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(x,y,z),gp_Dir(0,0,1)),r)).Edge()
    return BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(edge).Wire()).Face()


def half_disk(radius,inner=0):
    bottom,mid,top = gp_Pnt(0,-radius,0),gp_Pnt(radius,0,0),gp_Pnt(0,radius,0)
    wire = BRepBuilderAPI_MakeWire()
    wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(bottom,mid,top).Value()).Edge())
    if inner:
        itop,imid,ibottom = gp_Pnt(0,inner,0),gp_Pnt(inner,0,0),gp_Pnt(0,-inner,0)
        wire.Add(BRepBuilderAPI_MakeEdge(top,itop).Edge())
        wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(itop,imid,ibottom).Value()).Edge())
        wire.Add(BRepBuilderAPI_MakeEdge(ibottom,bottom).Edge())
    else:
        wire.Add(BRepBuilderAPI_MakeEdge(top,bottom).Edge())
    return BRepBuilderAPI_MakeFace(wire.Wire()).Face()


def test_revolve_cylinder_cone_sphere_hollow_sphere_and_partial():
    for angle in (-180,90,180,360):
        result = revolve(rectangle(0,0,5,12),(0,0,0),(0,1,0),angle)
        assert BRepCheck_Analyzer(result).IsValid()
        assert volume(result) == pytest.approx(pi*25*12*abs(angle)/360,rel=1e-9)
    # Triangular linear profile generates an exact cone.
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon
    polygon = BRepBuilderAPI_MakePolygon()
    for p in ((0,0,0),(5,0,0),(0,12,0)):polygon.Add(gp_Pnt(*p))
    polygon.Close()
    cone = revolve(BRepBuilderAPI_MakeFace(polygon.Wire()).Face(),(0,0,0),(0,1,0))
    assert volume(cone) == pytest.approx(pi*25*12/3,rel=1e-9)
    sphere = revolve(half_disk(50.8),(0,0,0),(0,1,0))
    assert volume(sphere) == pytest.approx(4*pi*50.8**3/3,rel=1e-9)
    hollow = revolve(half_disk(50.8,47.8),(0,0,0),(0,1,0))
    assert volume(hollow) == pytest.approx(4*pi*(50.8**3-47.8**3)/3,rel=1e-9)
    assert bounds(hollow) == pytest.approx((-50.8,50.8,-50.8,50.8,-50.8,50.8),abs=1e-6)


@pytest.mark.parametrize('angle',[0,-361,361,float('inf'),float('nan')])
def test_revolve_invalid_angles(angle):
    with pytest.raises(OperationError):revolve(rectangle(0,0,5,12),(0,0,0),(0,1,0),angle)


def test_revolve_rejects_crossing_and_out_of_plane_axis():
    with pytest.raises(OperationError,match='crosses'):revolve(rectangle(-2,0,5,12),(0,0,0),(0,1,0))
    with pytest.raises(OperationError,match='plane'):revolve(rectangle(0,0,5,12),(0,0,1),(0,1,0))
    with pytest.raises(OperationError,match='plane'):revolve(rectangle(0,0,5,12),(0,0,0),(0,0,1))


@pytest.mark.parametrize('kind',['box','cylinder','sphere'])
def test_enclosed_shell_exact_volume_and_exterior(kind):
    target,expected = {'box':(BRepPrimAPI_MakeBox(40,30,20).Shape(),40*30*20-34*24*14),
                       'cylinder':(BRepPrimAPI_MakeCylinder(20,30).Shape(),pi*(20**2*30-17**2*24)),
                       'sphere':(BRepPrimAPI_MakeSphere(50.8).Shape(),4*pi*(50.8**3-47.8**3)/3)}[kind]
    result = shell(target,3)
    assert BRepCheck_Analyzer(result).IsValid()
    assert volume(result) == pytest.approx(expected,rel=1e-8)
    assert bounds(result) == pytest.approx(bounds(target),abs=1e-7)
    assert volume(run(BRepAlgoAPI_Common,result,target)) == pytest.approx(volume(result),rel=1e-9)
    with pytest.raises(OperationError):shell(target,1000)


@pytest.mark.parametrize('kind',['box','cylinder'])
def test_shell_opening_native(kind):
    target = BRepPrimAPI_MakeBox(40,30,20).Shape() if kind=='box' else BRepPrimAPI_MakeCylinder(20,30).Shape()
    face = max((f for f in _faces(target) if BRepAdaptor_Surface(f).GetType()==GeomAbs_Plane),key=lambda f:bounds(f)[4])
    result = shell(target,3,(face,))
    expected = 24000-34*24*17 if kind=='box' else pi*(20**2*30-17**2*27)
    assert volume(result) == pytest.approx(expected,rel=1e-8)
    assert BRepCheck_Analyzer(result).IsValid()


def test_sphere_opening_by_planar_cap_shell():
    sphere = BRepPrimAPI_MakeSphere(20).Shape()
    cutter = BRepPrimAPI_MakeBox(gp_Pnt(-25,-25,15),50,50,10).Shape()
    opened = run(BRepAlgoAPI_Cut,sphere,cutter)
    cap = next(f for f in _faces(opened) if BRepAdaptor_Surface(f).GetType()==GeomAbs_Plane)
    result = shell(opened,2,(cap,))
    assert BRepCheck_Analyzer(result).IsValid()
    assert volume(result) < volume(opened)


def test_to_face_plane_exact_coverage_direction_and_trim():
    target = rectangle(-10,-10,20,20,10)
    tool = extrude_to_face(circle(0,0,2),(0,0,1),target)
    assert volume(tool) == pytest.approx(pi*4*10,rel=1e-9)
    with pytest.raises(OperationError,match='away'):extrude_to_face(circle(0,0,2),(0,0,-1),target)
    with pytest.raises(OperationError):extrude_to_face(circle(9,0,3),(0,0,1),target)


def test_spherical_to_face_from_cavity_plane_joins_shell_without_protrusion():
    outer = BRepPrimAPI_MakeSphere(50.8).Shape()
    body = shell(outer,3)
    face = min((f for f in _faces(body) if BRepAdaptor_Surface(f).GetType()==GeomAbs_Sphere),key=lambda f:BRepAdaptor_Surface(f).Sphere().Radius())
    tools = [extrude_to_face(circle(x,0,3,z=-10),(0,0,1),face) for x in (-15,15)]
    assert all(BRepCheck_Analyzer(t).IsValid() for t in tools)
    assert all(bounds(t)[5] > 44 for t in tools)
    # Curvature is real: the cap has appreciable z spread over a six-mm pillar.
    caps = [[f for f in _faces(t) if BRepAdaptor_Surface(f).GetType()==GeomAbs_Sphere][0] for t in tools]
    assert all(bounds(f)[5]-bounds(f)[4] > 1 for f in caps)
    joined = combine('join',body,tools)
    assert BRepCheck_Analyzer(joined).IsValid()
    assert volume(joined) == pytest.approx(volume(body)+sum(volume(t) for t in tools),rel=1e-8)
    assert bounds(joined) == pytest.approx(bounds(body),abs=1e-6)
    assert volume(run(BRepAlgoAPI_Cut,joined,outer)) == pytest.approx(0,abs=1e-7)
    with pytest.raises(OperationError,match='forward'):extrude_to_face(circle(0,0,2,z=-60),(0,0,-1),face)
    with pytest.raises(OperationError):extrude_to_face(circle(46,0,3),(0,0,1),face)


def test_cylindrical_to_face_is_exact_and_coplanar_axis_direction_rejected():
    cyl = BRepPrimAPI_MakeCylinder(20,30).Shape()
    side = next(f for f in _faces(cyl) if BRepAdaptor_Surface(f).GetType()==GeomAbs_Cylinder)
    from OCP.gp import gp_Trsf, gp_Ax1
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    transform = gp_Trsf();transform.SetRotation(gp_Ax1(gp_Pnt(0,0,0),gp_Dir(0,1,0)),pi/2)
    profile = BRepBuilderAPI_Transform(circle(-15,0,2),transform,True).Shape()
    from OCP.TopoDS import TopoDS
    tool = extrude_to_face(TopoDS.Face_s(profile),(1,0,0),side)
    assert BRepCheck_Analyzer(tool).IsValid()
    assert any(BRepAdaptor_Surface(f).GetType()==GeomAbs_Cylinder for f in _faces(tool))
    with pytest.raises(OperationError):extrude_to_face(circle(0,0,2,z=15),(0,0,1),side)


@pytest.mark.parametrize('kind',['box','cylinder','sphere'])
def test_split_printable_portions_conserve_volume(kind):
    target = {'box':BRepPrimAPI_MakeBox(gp_Pnt(-20,-15,-10),40,30,20).Shape(),
              'cylinder':shell(BRepPrimAPI_MakeCylinder(20,30).Shape(),2),
              'sphere':shell(BRepPrimAPI_MakeSphere(50.8).Shape(),3)}[kind]
    profile = rectangle(-80,-80,160,160,0 if kind!='cylinder' else 15)
    inside,outside = split_by_profile(target,profile,(0,0,1),100)
    assert volume(inside)+volume(outside) == pytest.approx(volume(target),rel=1e-9)
    assert volume(inside) == pytest.approx(volume(outside),rel=1e-8)
    assert all(BRepCheck_Analyzer(p).IsValid() for p in (inside,outside))


def test_split_bounded_near_panel_preserves_opposite_wall_and_rejects_multipart():
    target = shell(BRepPrimAPI_MakeSphere(50.8).Shape(),3)
    panel,body = split_by_profile(target,circle(0,0,12,z=55),(0,0,-1),15)
    assert bounds(panel)[4] > 46
    assert bounds(body)[4] == pytest.approx(-50.8,abs=1e-6)
    assert volume(panel)+volume(body) == pytest.approx(volume(target),rel=1e-9)
    with pytest.raises(OperationError):split_by_profile(target,circle(0,0,12),(0,0,1),1,through=True)
