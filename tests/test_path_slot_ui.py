"""Real sketch selection, temporary offset outlines and atomic Path Slot edits."""
import pytest
from PySide6.QtCore import Qt

from hero_cad.document import Document
from hero_cad.profiles import regions
from hero_cad.sketch import Line
from hero_cad.tools import three_point_arc
from test_sketch_ui import hover, pixel, window


def fixture(qtbot, curves):
    w = window(qtbot, empty=True)
    w.tool_island.set_collapsed(True)
    sid = w.document.add_sketch('XY')
    w.document.add_entities(sid, curves)
    w.refresh(fit=True)
    w.viewport.sketch.enter(sid)
    w.activateWindow()
    w.viewport.setFocus()
    qtbot.waitUntil(w.viewport.hasFocus)
    return w, w.path_slot_controller, sid


def test_double_click_three_point_chain_tab_edit_reopen_and_remove(qtbot, tmp_path):
    arcs = (three_point_arc((20, 0), (-20, 0), (0, 20)),
            three_point_arc((-20, 0), (8, 0), (-6, -14)),
            three_point_arc((8, 0), (-8, 0), (0, 8)))
    unrelated = Line(-18, -20, 1, -20)
    w, c, sid = fixture(qtbot, arcs + (unrelated,))
    v = w.viewport
    before = w.document.features
    undo = len(w.document._undo)
    qtbot.mouseDClick(v, Qt.LeftButton, pos=pixel(v, (0., 20., 0.)))
    assert v.sketch.entity_ids == {arc.id for arc in arcs}
    c.action.trigger()
    assert c.active and c.actor.GetVisibility() and c.mapper.GetInput().GetNumberOfLines() == 8
    assert 'construction' in c.instructions.text()
    assert w.document.features == before
    qtbot.keyClick(v, Qt.Key_Tab)
    qtbot.keyClicks(c.width, '18')
    assert not c.apply.isEnabled() and not c.actor.GetVisibility()
    qtbot.keyClick(c.width, Qt.Key_Return)
    assert c.active and w.document.features == before
    c.width.selectAll()
    qtbot.keyClicks(c.width, '2.375')
    qtbot.keyClick(c.width, Qt.Key_Return)
    assert not c.active and not c.actor.GetVisibility()
    params = w.document.feature(sid).parameters
    assert params.path_slots[0].width == 2.375
    assert all(e.construction for e in params.entities[:-1]) and params.entities[-1] == unrelated
    assert len(regions(params)) == 1
    assert len(w.document._undo) == undo + 1
    assert v.sketch.hit_mesh.GetNumberOfLines() == 4
    assert v.sketch.mapper.GetInput().GetNumberOfLines() > 8
    path = tmp_path / 'spiral.hcad'
    w.document.save(path)
    assert Document.load(path).feature(sid).parameters == params
    v.sketch.select_entity(arcs[1].id)
    c.action.trigger()
    assert c.slot == params.path_slots[0]
    c.cap.setCurrentIndex(1)
    c.width.selectAll()
    qtbot.keyClicks(c.width, '3.25')
    qtbot.mouseClick(c.apply, Qt.LeftButton)
    updated = w.document.feature(sid).parameters.path_slots[0]
    assert updated.id == params.path_slots[0].id and updated.width == 3.25 and updated.cap == 'flat'
    v.sketch.select_entity(arcs[1].id)
    c.action.trigger()
    qtbot.mouseClick(c.remove, Qt.LeftButton)
    assert not w.document.feature(sid).parameters.path_slots
    assert w.document.feature(sid).parameters.entities == params.entities
    w.undo()
    assert w.document.feature(sid).parameters.path_slots == (updated,)


def test_pointer_width_drag_and_cancel(qtbot):
    source = Line(-10, 0, 10, 0)
    w, c, sid = fixture(qtbot, (source,))
    v = w.viewport
    before = w.document.features
    v.sketch.select_entity(source.id)
    p = pixel(v, (2., 1.5, 0.))
    for mode in ('right', 'escape', 'tool'):
        c.action.trigger()
        hover(v, p)
        assert c.slot.width == pytest.approx(3., abs=.1)
        if mode == 'right':
            qtbot.mouseClick(v, Qt.RightButton, pos=p)
        if mode == 'escape':
            qtbot.keyClick(v, Qt.Key_Escape)
        if mode == 'tool':
            w.activate_tool('line')
        assert not c.active and not c.dialog.isVisible() and not c.actor.GetVisibility()
        assert w.document.features == before
    w.activate_tool('select')
    v.sketch.select_entity(source.id)
    c.action.trigger()
    qtbot.mousePress(v, Qt.LeftButton, pos=pixel(v, (0., 0., 0.)))
    qtbot.mouseRelease(v, Qt.LeftButton, pos=p)
    assert w.document.feature(sid).parameters.path_slots[0].width == pytest.approx(3., abs=.1)
    w.undo()
    assert w.document.features == before
