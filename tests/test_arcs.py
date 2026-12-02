from hero_cad.features import BoxParameters
"""Exact open circular arcs, closed semicircle profiles, and snap provenance."""
from dataclasses import replace
from math import pi
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.GeomAbs import GeomAbs_Circle
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopoDS import TopoDS
from hero_cad.arrangement import shapes
from hero_cad.document import Document
from hero_cad.geometry import make_sketch, volume
from hero_cad.profiles import regions
from hero_cad.sketch import Arc, Circle, Line, SketchParameters
from hero_cad.ui.curve_display import display_points, segment_count
from hero_cad.ui.model_references import sketch_references
from hero_cad.ui.snapping import snap_point


def area(face):
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face,props)
    return props.Mass()


def semicircle(radius=10, start=0, sweep=180):
    arc = Arc(0,0,radius,start,sweep)
    a,b = arc.endpoints
    return arc,Line(*b,*a)


@pytest.mark.parametrize('start,sweep',[(0,180),(90,180),(22,-180),(-140,270),(350,40)])
def test_exact_open_arc_endpoints_and_analytic_kernel(start,sweep):
    arc = Arc(12,15,5,start,sweep)
    sketch = SketchParameters('XY',(arc,))
    result = make_sketch(sketch)
    assert BRepCheck_Analyzer(result).IsValid()
    edge, = shapes(result,TopAbs_EDGE,TopoDS.Edge_s)
    curve = BRepAdaptor_Curve(edge)
    assert curve.GetType() == GeomAbs_Circle
    assert curve.Circle().Radius() == 5
    assert curve.LastParameter()-curve.FirstParameter() == pytest.approx(abs(sweep)*pi/180)
    assert not regions(sketch)  # An open arc must not fill its chord implicitly.
    path = display_points(arc,segment_count(arc,20))
    assert path[0] == pytest.approx(arc.endpoints[0],abs=1e-12)
    assert path[-1] == pytest.approx(arc.endpoints[1],abs=1e-12)
    assert all((x-12)**2+(y-15)**2 == pytest.approx(25,abs=1e-10) for x,y in path)


@pytest.mark.parametrize('plane',['XY','XZ','YZ'])
@pytest.mark.parametrize('sweep',[180,-180])
def test_semicircle_area_extrusion_and_entity_integrity(plane,sweep):
    entities = semicircle(sweep=sweep)
    sketch = SketchParameters(plane,entities)
    region, = regions(sketch)
    assert area(region.face) == pytest.approx(50*pi,rel=1e-10)
    assert BRepCheck_Analyzer(region.face).IsValid()
    doc = Document(BoxParameters())
    sid = doc.add_sketch(plane)
    for entity in entities:
        doc.add_entity(sid,entity)
    eid = doc.add_extrusion(sid,regions(doc.feature(sid).parameters)[0].outer_id,distance=3)
    assert volume(doc.solid_shapes[eid]) == pytest.approx(150*pi,rel=1e-10)
    assert doc.feature(sid).parameters.entities == entities
    doc.undo()
    assert not any(f.id == eid for f in doc.features)
    doc.redo()
    assert volume(doc.solid_shapes[eid]) == pytest.approx(150*pi,rel=1e-10)


def test_annular_semicircle_stays_analytic_and_references_follow_radius_edit():
    outer,inner = Arc(0,0,10,0,180),Arc(0,0,8,0,180)
    entities = (outer,inner,Line(8,0,10,0),Line(-10,0,-8,0))
    sketch = SketchParameters('XY',entities)
    region, = regions(sketch)
    assert area(region.face) == pytest.approx(18*pi,rel=1e-10)
    assert set(region.region_sources) == {e.id for e in entities}
    doc = Document(BoxParameters())
    sid = doc.add_sketch('XY')
    for entity in entities:
        doc.add_entity(sid,entity)
    eid = doc.add_extrusion(sid,region.outer_id,distance=4)
    assert volume(doc.solid_shapes[eid]) == pytest.approx(72*pi,rel=1e-10)
    # Scaling all connected coordinates coherently retains boundary topology.
    updated = (replace(outer,radius=12),replace(inner,radius=9.6),
               replace(entities[2],x1=9.6,x2=12),replace(entities[3],x1=-12,x2=-9.6))
    feature = doc.feature(sid)
    doc.replace_feature(replace(feature,parameters=replace(feature.parameters,entities=updated)))
    assert volume(doc.solid_shapes[eid]) == pytest.approx(72*pi*1.44,rel=1e-10)


def test_arc_construction_exclusion_and_endpoint_snap_targets():
    arc = Arc(4,5,3,0,180,construction=True)
    sketch = SketchParameters('XY',(arc,Circle(4,5,2)))
    region, = regions(sketch)
    assert area(region.face) == pytest.approx(4*pi)
    refs = sketch_references((arc,))
    project = lambda p:tuple(c*20 for c in p)
    for point in arc.endpoints:
        result = snap_point(point,project(point),project,1,origin=False,grid=False,model=refs)
        assert result.target == 'ENDPOINT'
        assert result.entity_id == arc.id
        assert result.point == point
    result = snap_point((4,8),project((4,8)),project,1,origin=False,grid=False,model=refs)
    assert result.target == 'SKETCH CURVE'
    assert result.point == pytest.approx((4,8),abs=1e-12)
    # The other half-circle isn't a valid boundary target.
    result = snap_point((4,2),project((4,2)),project,1,origin=False,grid=False,model=refs)
    assert result.target == 'FREE'


@pytest.mark.parametrize('kwargs',[{'radius':0},{'radius':-1},{'sweep':0},{'sweep':360},
                                  {'sweep':-360},{'start':float('nan')},{'sweep':True},
                                  {'construction':1},{'radius':1e-6,'sweep':1e-6}])
def test_invalid_arcs_fail_before_document_mutation(kwargs):
    values = dict(x=0,y=0,radius=5)
    values.update(kwargs)
    with pytest.raises(ValueError):
        Arc(**values)


def test_arc_native_roundtrip_and_construction_conversion(tmp_path):
    arc,chord = semicircle(7)
    d = Document(BoxParameters())
    sid = d.add_sketch('XY')
    d.add_entity(sid,arc)
    d.add_entity(sid,chord)
    before = d.feature(sid).parameters.entities
    d.toggle_construction(sid,(arc.id,))
    converted = d.feature(sid).parameters.entities[0]
    assert converted.construction and converted.id == arc.id
    assert converted.endpoints == arc.endpoints
    assert not regions(d.feature(sid).parameters)
    path = tmp_path/'construction-arc.hcad'
    d.save(path)
    reopened = Document.load(path)
    assert reopened.features == d.features
    reopened.toggle_construction(sid,(arc.id,))
    assert reopened.feature(sid).parameters.entities == before
    assert len(regions(reopened.feature(sid).parameters)) == 1
    reopened.undo()
    assert reopened.feature(sid).parameters.entities[0].construction
    reopened.redo()
    assert reopened.feature(sid).parameters.entities == before
