"""Real pointer/key construction through the normal viewport and popup widgets."""
import pytest
import numpy as np
from PySide6.QtCore import Qt

from hero_cad.document import Document
from hero_cad.profiles import regions
from hero_cad.sketch import Arc,Line,Rectangle
from test_sketch_ui import window,enter,click,pixel,hover
from test_sketch_editing_ui import type_dimension
from test_sketch_visibility import capture


def editing(qtbot,plane='XY'):
    w=window(qtbot,empty=True)
    sid=enter(w,plane)
    w.tool_island.set_collapsed(True)
    return w,sid,w.viewport,w.document.feature(sid).parameters.frame


def assert_preview_draws(viewport):
    assert viewport.sketch.preview_mapper.GetInput().GetNumberOfPoints()>2
    shown=capture(viewport)
    viewport.sketch.preview_actor.VisibilityOff()
    hidden=capture(viewport)
    viewport.sketch.preview_actor.VisibilityOn()
    assert np.count_nonzero(np.max(abs(shown.astype('int16')-hidden.astype('int16')),axis=2)>4)>20


@pytest.mark.parametrize('plane',['XY','XZ','YZ'])
def test_real_center_rectangle_acquires_center_types_full_dimensions_and_reopens(qtbot,tmp_path,plane):
    w,sid,v,frame=editing(qtbot,plane)
    w.document.add_entity(sid,Line(3,4,6,4,construction=True))
    w.refresh()
    v.sketch.guides.snap_grid=False
    w.construction_action.setChecked(True)
    w.tool_choice.setCurrentText('Center Rectangle')
    qtbot.mousePress(v,Qt.LeftButton,pos=pixel(v,frame.to_world((3,4))))
    assert v.sketch.controller.tool.a==(3,4)
    hover(v,pixel(v,frame.to_world((8,9))))
    assert v.sketch.preview_actor.GetVisibility()
    assert_preview_draws(v)
    before=w.document.features,tuple(w.document._undo)
    type_dimension(qtbot,v,'30.123456789123',Qt.Key_Tab)
    assert 'Depth' in v.dimensions.input.placeholderText()
    qtbot.keyClicks(v.dimensions.input,'20.234567891234')
    assert (w.document.features,tuple(w.document._undo))==before
    qtbot.keyClick(v.dimensions.input,Qt.Key_Return)
    qtbot.mouseRelease(v,Qt.LeftButton,pos=pixel(v,frame.to_world((8,9))))
    rectangle=w.document.feature(sid).parameters.entities[-1]
    assert type(rectangle) is Rectangle and rectangle.construction
    assert rectangle.width==30.123456789123 and rectangle.height==20.234567891234
    assert rectangle.x+rectangle.width/2==pytest.approx(3)
    assert rectangle.y+rectangle.height/2==pytest.approx(4)
    assert not regions(w.document.feature(sid).parameters)
    w.document.save(tmp_path/f'center-{plane}.hcad')
    assert Document.load(w.document.path).features==w.document.features
    w.undo();assert len(w.document.feature(sid).parameters.entities)==1
    w.redo();assert w.document.feature(sid).parameters.entities[-1]==rectangle


def test_real_center_arc_signed_degree_popup_preview_cancel_and_construction(qtbot,tmp_path):
    w,sid,v,frame=editing(qtbot)
    w.construction_action.setChecked(True)
    w.tool_choice.setCurrentText('Center Arc')
    click(qtbot,v,frame,(0,0))
    hover(v,pixel(v,frame.to_world((5,0))))
    assert v.dimensions.names==['Radius','Diameter']
    type_dimension(qtbot,v,'5.123456789123')
    assert v.sketch.controller.tool.stage=='sweep'
    hover(v,pixel(v,frame.to_world((0,5))))
    assert v.sketch.preview_actor.GetVisibility()
    assert_preview_draws(v)
    assert v.dimensions.names==['Sweep'] and '°' in v.dimensions.label.text()
    assert 'mm' not in v.dimensions.label.text()
    before=w.document.features
    qtbot.keyClicks(v,'-')
    assert w.document.features==before
    qtbot.keyClicks(v.dimensions.input,'180.123456789123')
    assert v.sketch.controller.tool.preview_entity.sweep==-180.123456789123
    qtbot.keyClick(v.dimensions.input,Qt.Key_Return)
    arc=w.document.feature(sid).parameters.entities[0]
    assert type(arc) is Arc and arc.construction
    assert arc.radius==5.123456789123 and arc.sweep==-180.123456789123
    assert not v.sketch.preview_actor.GetVisibility()
    w.document.save(tmp_path/'center-arc.hcad')
    assert Document.load(w.document.path).features==w.document.features
    before=w.document.features
    click(qtbot,v,frame,(10,0))
    hover(v,pixel(v,frame.to_world((15,0))))
    qtbot.keyClick(v,Qt.Key_Escape)
    assert w.document.features==before and not v.sketch.preview_actor.GetVisibility()


def test_real_three_point_arc_acquires_endpoints_numeric_through_point_and_material_region(qtbot,tmp_path):
    w,sid,v,frame=editing(qtbot)
    line=Line(5,0,-5,0)
    w.document.add_entity(sid,line);w.refresh()
    v.sketch.guides.snap_grid=False
    w.tool_choice.setCurrentText('Three-Point Arc')
    click(qtbot,v,frame,(5,0))
    hover(v,pixel(v,frame.to_world((-5,0))))
    click(qtbot,v,frame,(-5,0))
    assert v.sketch.controller.tool.a==(5,0) and v.sketch.controller.tool.b==(-5,0)
    hover(v,pixel(v,frame.to_world((0,4))))
    assert v.sketch.preview_actor.GetVisibility()
    assert_preview_draws(v)
    assert v.dimensions.names==['Through U','Through V']
    before=w.document.features
    type_dimension(qtbot,v,'0',Qt.Key_Tab)
    qtbot.keyClicks(v.dimensions.input,'5')
    assert w.document.features==before
    qtbot.keyClick(v.dimensions.input,Qt.Key_Return)
    arc=w.document.feature(sid).parameters.entities[-1]
    assert type(arc) is Arc and arc.radius==pytest.approx(5) and arc.sweep==pytest.approx(180)
    assert len(regions(w.document.feature(sid).parameters))==1
    w.document.save(tmp_path/'three-point.hcad')
    assert Document.load(w.document.path).features==w.document.features
