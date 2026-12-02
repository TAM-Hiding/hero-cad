"""Construction designation is uniform across stored sketch primitive families."""
from dataclasses import asdict,replace
import json
import pytest
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from PySide6.QtCore import Qt
from hero_cad.document import Document
from hero_cad.profiles import regions
from hero_cad.sketch import Arc,Circle,Line,Rectangle,SketchParameters,Slot,diagonal_rectangle,edge_rectangle,slot_from_centers
from hero_cad.tools import ToolController,ToolEvent
from hero_cad.ui.model_references import sketch_references


FAMILIES = (Line(2,3,8,7),Rectangle(2,3,8,6,21),Circle(2,3,4),Arc(2,3,4,20,160),Slot(2,3,4,12,21))


def dimensions(entity):
    return {key:value for key,value in asdict(entity).items() if key not in ('id','construction')}


@pytest.mark.parametrize('entity',FAMILIES,ids=lambda e:type(e).__name__)
def test_conversion_preserves_identifiers_dimensions_and_snap_targets(entity):
    d = Document()
    sid = d.add_sketch('XY')
    d.add_entity(sid,entity)
    references = sketch_references((entity,))
    d.toggle_construction(sid,(entity.id,))
    converted, = d.feature(sid).parameters.entities
    assert converted.construction and converted.id == entity.id
    assert dimensions(converted) == dimensions(entity)
    assert converted.points == entity.points
    assert sketch_references((converted,)) == references
    d.undo()
    assert d.feature(sid).parameters.entities == (entity,)
    d.redo()
    assert d.feature(sid).parameters.entities == (converted,)
    d.toggle_construction(sid,(entity.id,))
    assert d.feature(sid).parameters.entities == (entity,)


@pytest.mark.parametrize('entity',FAMILIES,ids=lambda e:type(e).__name__)
def test_construction_family_native_roundtrip(entity,tmp_path):
    d = Document()
    sid = d.add_sketch('XY')
    converted = replace(entity,construction=True)
    d.add_entity(sid,converted)
    path = tmp_path/'construction.hcad'
    d.save(path)
    loaded = Document.load(path)
    assert loaded.features == d.features
    result, = loaded.feature(sid).parameters.entities
    assert result.construction and result.id == entity.id
    assert dimensions(result) == dimensions(entity)
    if isinstance(entity,(Rectangle,Slot)):
        assert json.loads(path.read_text())['version'] == 19


@pytest.mark.parametrize('factory',[Rectangle,Slot])
@pytest.mark.parametrize('flag',[1,None,'yes'])
def test_new_construction_flags_remain_strict_booleans(factory,flag):
    args = (2,3,4,5)
    with pytest.raises(ValueError,match='boolean'):
        factory(*args,construction=flag)


@pytest.mark.parametrize('helper,args',[(diagonal_rectangle,((2,3),(8,9))),
                                      (edge_rectangle,((2,3),(6,6),(10,2))),
                                      (slot_from_centers,((2,3),(8,9),2))])
def test_parameter_helpers_preserve_geometry_when_designating_construction(helper,args):
    normal = helper(*args)
    construction = helper(*args,construction=True)
    assert not normal.construction and construction.construction
    assert dimensions(normal) == dimensions(construction)


def draw(controller,name,shift=False):
    controller.set_tool(name)
    controller.handle(ToolEvent('press',(2,3),shift))
    if name == 'line':
        return controller.handle(ToolEvent('press',(8,7)))
    if name == 'rectangle' and shift:
        controller.handle(ToolEvent('press',(8,3)))
        controller.handle(ToolEvent('move',(8,7)))
        return controller.handle(ToolEvent('press',(8,7)))
    controller.handle(ToolEvent('move',(8,7)))
    result = controller.handle(ToolEvent('release',(8,7)))
    if name == 'slot' or name == 'circle' and shift:
        controller.handle(ToolEvent('move',(14,3)))
        result = controller.handle(ToolEvent('press',(14,3)))
    return result


@pytest.mark.parametrize('name,shift',[('line',False),('rectangle',False),('rectangle',True),
                                       ('circle',False),('circle',True),('slot',False)])
def test_construction_tools_commit_flags_and_keep_mode_across_stages(name,shift):
    controller = ToolController()
    controller.construction = True
    result = draw(controller,name,shift)
    assert result is not None and result.construction
    assert controller.construction and controller.tool.stage == 'start'
    # Switching tools preserves the mode, turning it off affects only new entities.
    next_entity = draw(controller,'line')
    assert next_entity.construction
    controller.construction = False
    ordinary = draw(controller,name,shift)
    assert not ordinary.construction
    assert dimensions(result) == dimensions(ordinary)
    assert result.construction


def test_construction_rectangles_and_slots_do_not_create_or_split_profiles():
    outer = Rectangle(-20,-20,40,40)
    construction = (Rectangle(-10,-10,20,20,construction=True),Slot(-8,0,4,16,construction=True))
    sketch = SketchParameters('XY',(outer,*construction))
    region, = regions(sketch)
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(region.face,props)
    assert props.Mass() == pytest.approx(1600)
    assert len(regions(SketchParameters('XY',construction))) == 0
    # Source parameters survive evaluation; exact reference acquisition is retained.
    refs = sketch_references(construction)
    assert refs.points and refs.midpoints and refs.lines and refs.arcs
    assert sketch.entities == (outer,*construction)


@pytest.mark.parametrize('tool',['Rectangle','Slot'])
def test_qt_construction_creation_preview_and_selection_remain_dashed(qtbot,tool):
    import numpy as np
    from test_sketch_ui import window,enter,pixel,hover
    from test_sketch_visibility import capture,cyan
    w = window(qtbot,empty=True)
    assert not w.document.features
    sid = enter(w)
    v,s = w.viewport,w.viewport.sketch
    frame = w.document.feature(sid).parameters.frame
    w.snap_grid_action.setChecked(False)
    w.snap_origin_action.setChecked(False)
    w.construction_action.setChecked(True)
    w.tool_choice.setCurrentText(tool)
    a,b = (-8,-4),((-8,-2) if tool == 'Slot' else (8,4))
    qtbot.mousePress(v,Qt.LeftButton,pos=pixel(v,frame.to_world(a)))
    hover(v,pixel(v,frame.to_world(b)))
    assert v.sketch.preview_actor.GetVisibility()
    assert v.sketch.preview_mapper.GetInput().GetNumberOfLines() > 4
    qtbot.mouseRelease(v,Qt.LeftButton,pos=pixel(v,frame.to_world(b)))
    if tool == 'Slot':
        c = (8,-4)
        hover(v,pixel(v,frame.to_world(c)))
        assert v.sketch.preview_mapper.GetInput().GetNumberOfLines() > 4
        qtbot.mouseClick(v,Qt.LeftButton,pos=pixel(v,frame.to_world(c)))
    entity, = w.document.feature(sid).parameters.entities
    assert entity.construction
    assert s.controller.construction and s.construction_mode
    assert not regions(w.document.feature(sid).parameters)
    assert s.foreground_mapper.GetInput().GetNumberOfLines() > 4
    assert s.hit_mesh.GetNumberOfLines() == 1  # Dashed display, continuous exact pick path.
    s.select_entity(None)
    assert s.foreground_actor.GetVisibility()
    assert np.count_nonzero(cyan(capture(v))) > 30
    s.select_entity(entity.id)
    assert s.highlight_mapper.GetInput().GetNumberOfLines() > 4
    w.finish_sketch()
    assert not s.construction_mode and not s.controller.construction
