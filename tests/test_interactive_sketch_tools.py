"""Exact construction math and transient tool state, independent of the camera."""
from dataclasses import replace
from math import pi,cos,sin,radians

import pytest
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from hero_cad.document import Document
from hero_cad.geometry import volume
from hero_cad.profiles import regions
from hero_cad.sketch import Arc,Line,Rectangle
from hero_cad.tools import ToolController,ToolEvent,three_point_arc


def tool(name,construction=False):
    result=ToolController()
    result.construction=construction
    result.set_tool(name)
    return result


def event(controller,phase,point):
    return controller.handle(ToolEvent(phase,point))


@pytest.mark.parametrize('corner',[(20,30),(-20,30),(20,-30),(-20,-30)])
def test_center_rectangle_preview_and_full_numeric_dimensions_preserve_center(corner):
    center=(3.125,-4.25)
    c=tool('center_rectangle',True)
    event(c,'press',center)
    event(c,'move',corner)
    assert c.tool.dimension_values()=={'Width':2*abs(corner[0]-center[0]),'Depth':2*abs(corner[1]-center[1])}
    assert c.preview[0]==c.preview[-1]
    width,height=30.123456789123,20.234567891234
    c.tool.set_dimension('Width',width)
    c.tool.set_dimension('Depth',height)
    rectangle=event(c,'release',corner)
    assert type(rectangle) is Rectangle and rectangle.construction
    assert rectangle.width==width and rectangle.height==height
    assert rectangle.x+rectangle.width/2==pytest.approx(center[0],abs=1e-14)
    assert rectangle.y+rectangle.height/2==pytest.approx(center[1],abs=1e-14)
    assert not c.preview and c.tool.stage=='start'


@pytest.mark.parametrize('points,sweep',[
    (((1,0),(-1,0),(0,1)),180),(((1,0),(-1,0),(0,-1)),-180),
    (((1,0),(0,1),(-1,0)),-270),(((1,0),(0,-1),(-1,0)),270),
    (((1,0),(0,1),(2**-.5,2**-.5)),90),
])
def test_three_point_analytic_arc_chooses_through_point_minor_major_and_direction(points,sweep):
    arc=three_point_arc(*points,construction=True)
    assert arc.radius==pytest.approx(1)
    assert (arc.x,arc.y)==pytest.approx((0,0),abs=1e-14)
    assert arc.sweep==pytest.approx(sweep)
    assert arc.endpoints[0]==pytest.approx(points[0])
    assert arc.endpoints[1]==pytest.approx(points[1])
    assert arc.construction


def test_three_point_relative_solution_handles_large_local_offset_and_exact_typed_through_coordinates():
    c=tool('three_point_arc')
    first,last=(800000.0,700000.0),(800010.0,700000.0)
    event(c,'press',first)
    event(c,'press',last)
    event(c,'move',(800004.,700003.))
    assert type(c.tool.preview_entity) is Arc
    c.tool.set_dimension('Through U',800005.)
    c.tool.set_dimension('Through V',700005.)
    arc=event(c,'press',(800004.,700003.))
    assert (arc.x,arc.y,arc.radius)==pytest.approx((800005.,700000.,5.))
    assert arc.sweep==pytest.approx(-180)


@pytest.mark.parametrize('through',[(0,0),(10,0),(5,0),(5,1e-13)])
def test_degenerate_three_point_arc_never_finishes_or_leaves_valid_preview(through):
    c=tool('three_point_arc')
    event(c,'press',(0,0));event(c,'press',(10,0))
    event(c,'move',(5,5))
    assert c.tool.preview_entity is not None
    assert event(c,'press',through) is None
    assert c.error and c.tool.stage=='through'
    assert c.tool.preview_entity is None and not c.preview
    assert type(event(c,'press',(5,5))) is Arc  # Recover without reselecting the tool.


@pytest.mark.parametrize('direction',[1,-1])
def test_center_arc_continuous_pointer_sweep_supports_both_directions_and_major_arc(direction):
    c=tool('center_arc',True)
    center=(2.,3.)
    event(c,'press',center)
    event(c,'move',(7,3))
    assert c.tool.dimension_values()=={'Radius':5}
    event(c,'press',(7,3))
    for angle in (45,90,135,180,225):
        point=(center[0]+5*cos(radians(direction*angle)),center[1]+5*sin(radians(direction*angle)))
        event(c,'move',point)
    assert c.tool.dimension_values()['Sweep']==pytest.approx(direction*225)
    assert type(c.tool.preview_entity) is Arc
    arc=event(c,'press',point)
    assert arc.sweep==pytest.approx(direction*225) and arc.radius==5 and arc.construction
    assert arc.endpoints[1]==pytest.approx(point)


@pytest.mark.parametrize('sweep',[-359.25,-180,-45.123456789123,90.987654321987,180,359.25])
def test_center_arc_numerical_radius_and_signed_sweep_preserve_precision(sweep):
    c=tool('center_arc')
    event(c,'press',(0,0));event(c,'move',(3,0))
    radius=4.123456789123
    c.tool.set_dimension('Radius',radius)
    event(c,'press',(3,0))
    c.tool.set_dimension('Sweep',sweep)
    arc=event(c,'press',(2,2))
    assert arc.radius==radius and arc.sweep==sweep and arc.start==0
    assert arc.endpoints[1]==pytest.approx((radius*cos(radians(sweep)),radius*sin(radians(sweep))))


@pytest.mark.parametrize('sweep',[0,360,-360,float('nan'),float('inf'),1e-7])
def test_center_arc_invalid_numeric_sweep_is_rejected(sweep):
    c=tool('center_arc')
    event(c,'press',(0,0));event(c,'press',(5,0))
    with pytest.raises(ValueError,match='sweep'):
        c.tool.set_dimension('Sweep',sweep)
    assert not c.tool.dimensions


@pytest.mark.parametrize('name',['center_arc','three_point_arc','center_rectangle'])
def test_new_tools_cancel_transient_state_without_entities(name):
    c=tool(name)
    event(c,'press',(1,2));event(c,'move',(5,6))
    assert event(c,'cancel',(5,6)) is None
    assert c.name=='select' and c.tool is None and not c.preview


def test_interactive_semicircle_region_revolve_extrude_native_and_undo(tmp_path):
    document=Document()
    sid=document.add_sketch('XY')
    arc=three_point_arc((0,-5),(0,5),(5,0))
    diameter=Line(*arc.endpoints[1],*arc.endpoints[0])
    document.add_entities(sid,(arc,diameter))
    cells=regions(document.feature(sid).parameters)
    assert len(cells)==1
    area=GProp_GProps()
    BRepGProp.SurfaceProperties_s(cells[0].face,area)
    assert area.Mass()==pytest.approx(pi*25/2)
    body=document.add_revolve(sid,cells[0].reference,diameter.id)
    assert BRepCheck_Analyzer(document.solid_shapes[body]).IsValid()
    assert volume(document.solid_shapes[body])==pytest.approx(4*pi*125/3)
    document.save(tmp_path/'interactive-arcs.hcad')
    loaded=Document.load(document.path)
    assert loaded.features==document.features
    assert volume(loaded.solid_shapes[body])==pytest.approx(volume(document.solid_shapes[body]))
    loaded.undo()  # File load does not invent history.
    assert loaded.features==document.features
    document.undo()
    assert not document.active_body_ids
    document.redo()
    assert volume(document.solid_shapes[body])==pytest.approx(4*pi*125/3)
    second=Document();sketch=second.add_sketch('XY')
    second.add_entities(sketch,(arc,diameter))
    extrusion=second.add_extrusion(sketch,regions(second.feature(sketch).parameters)[0].outer_id,distance=3)
    assert volume(second.solid_shapes[extrusion])==pytest.approx(3*pi*25/2)
    second.toggle_construction(sketch,(arc.id,))
    assert not second.statuses[extrusion].valid
    second.undo()
    assert second.statuses[extrusion].valid
