"""Real pointer/Qt coverage of unified preselection and staged cancellation."""
import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from hero_cad.document import Document
from hero_cad.features import BoxParameters
from hero_cad.geometry import volume
from hero_cad.sketch import Circle
from test_sketch_ui import click, enter, hover, pixel, window
from test_sketch_visibility import capture
from test_viewport import project


def test_smart_face_edge_hover_filter_and_no_evaluation(qtbot, monkeypatch):
    w = window(qtbot)
    v, d = w.viewport, w.document
    v.orient('Front')
    v.set_selection_mode('smart')
    before, history = d.features, tuple(d._undo)
    plain = capture(v)
    def fail(*_, **__):
        raise AssertionError('Preselection must reuse current geometry')
    monkeypatch.setattr(Document, '_regenerate', fail)
    monkeypatch.setattr(v, 'prepare_shape', fail)
    hover(v, pixel(v, (20, 0, 10)))
    assert v.preselection.current.kind == 'face'
    assert v.preselection.actor.GetVisibility()
    assert np.count_nonzero(abs(capture(v)-plain) > 5) > 200
    qtbot.mouseClick(v, Qt.LeftButton, pos=pixel(v, (20, 0, 10)))
    assert v.selection.kind == 'face'
    hover(v, pixel(v, (20, 0, 0)))
    assert v.preselection.current.kind == 'edge'
    qtbot.mouseClick(v, Qt.LeftButton, pos=pixel(v, (20, 0, 0)))
    assert v.selection.kind == 'edge'
    assert d.features == before and tuple(d._undo) == history
    v.set_selection_mode('face')
    qtbot.mouseClick(v, Qt.LeftButton, pos=pixel(v, (20, 0, .02)))
    assert v.selection.kind == 'face'
    v.set_selection_mode('edge')
    qtbot.mouseClick(v, Qt.LeftButton, pos=pixel(v, (20, 0, 10)))
    assert v.selection is None


def test_generous_smart_edges_leave_narrow_face_center_selectable(qtbot):
    w = window(qtbot)
    d, v = w.document, w.viewport
    d.set_box(BoxParameters(40, 1, 10))
    w.refresh(fit=True)
    v.orient('Top')
    v.set_selection_mode('smart')
    v.edge_tolerance_px = 20
    v.pick_at(*project(v, (20, .5, 10)))
    assert v.selection.kind == 'face'
    v.pick_at(*project(v, (20, 0, 10)))
    assert v.selection.kind == 'edge'
    v.set_selection_mode('edge')
    v.pick_at(*project(v, (20, .5, 10)))
    assert v.selection.kind == 'edge'


def test_smart_region_entity_multiselect_and_actual_extrude(qtbot, tmp_path):
    w = window(qtbot, empty=True)
    sid = enter(w)
    v, d = w.viewport, w.document
    # Deliberately select in the opposite order to UUID canonicalization.
    circles = (Circle(-6, 0, 4, id='ffffffff-ffff-4fff-8fff-ffffffffffff'),
               Circle(6, 0, 4, id='00000000-0000-4000-8000-000000000001'))
    for entity in circles:
        d.add_entity(sid, entity)
    w.refresh(fit=True)
    frame = d.feature(sid).parameters.frame
    w.finish_sketch()
    v.orient('Top')
    v.set_selection_mode('smart')
    assert not v.profiles.active and not w.profile_action.isChecked()
    hover(v, pixel(v, frame.to_world((-2, 0))))
    assert v.preselection.current.kind == 'entity'
    click(qtbot, v, frame, (-2, 0))
    assert v.sketch.entity_id == circles[0].id
    hover(v, pixel(v, frame.to_world((-6, 0))))
    assert v.preselection.current.kind == 'profile' and v.profiles.hover_actor.GetVisibility()
    click(qtbot, v, frame, (-6, 0))
    click(qtbot, v, frame, (6, 0), Qt.ShiftModifier)
    assert len(v.profiles.selections) == 2 and w.extrude_action.isEnabled()
    selected = v.profiles.selections
    w.extrude_action.trigger()
    p = w.operation_panel
    p.distance.setValue(3)
    actual = p.definition().parameters.profiles
    expected = tuple(r.reference for _, r in selected)
    assert len(actual) == len(expected) == 2
    assert frozenset(actual) == frozenset(expected)
    assert p.preview() and p.commit()
    assert len(d.active_body_ids) == 2
    assert sum(volume(d.solid_shapes[i]) for i in d.active_body_ids) == pytest.approx(96*np.pi)
    d.save(tmp_path/'smart-extrude.hcad')
    reopened = Document.load(d.path)
    assert reopened.features == d.features


def test_smart_hidden_sketch_and_occluded_edge_not_acquired(qtbot):
    w = window(qtbot)
    v = w.viewport
    v.set_selection_mode('smart')
    v.orient('Isometric')
    v.preselection.hover(*project(v, (0, 30, 10)))
    assert v.preselection.current is None or v.preselection.current.kind != 'edge'
    sid = enter(w)
    w.document.add_entity(sid, Circle(-15, -12, 3))
    w.refresh(fit=True)
    w.finish_sketch()
    w.document.set_sketch_visibility(sid, False)
    w.refresh(fit=True)
    v.orient('Top')
    v.preselection.hover(*project(v, (-15, -12, 0)))
    assert v.preselection.current is None


@pytest.mark.parametrize('name,label', [('line','Line'), ('rectangle','Rectangle'),
                                        ('circle','Circle'), ('slot','Slot'),
                                        ('center_arc','Center Arc'), ('three_point_arc','Three-Point Arc')])
@pytest.mark.parametrize('button', ['right', 'escape'])
def test_cancel_unfinished_retains_tool_then_idle_returns_select(qtbot, name, label, button):
    w = window(qtbot, empty=True)
    sid = enter(w)
    v, d = w.viewport, w.document
    frame = d.feature(sid).parameters.frame
    w.activate_tool(name)
    click(qtbot, v, frame, (2, 3))
    hover(v, pixel(v, frame.to_world((12, 9))))
    assert v.sketch.controller.tool.stage != 'start'
    before, history = d.features, tuple(d._undo)
    def cancel():
        if button == 'right':
            qtbot.mouseClick(v, Qt.RightButton, pos=pixel(v, frame.to_world((12, 9))))
        else:
            qtbot.keyClick(v, Qt.Key_Escape)
    cancel()
    assert v.sketch.controller.name == name and v.sketch.controller.tool.stage == 'start'
    assert not v.sketch.preview_actor.GetVisibility() and not v.dimensions.isVisible()
    assert v.sketch.snap_result is None
    assert d.features == before and tuple(d._undo) == history
    cancel()
    assert v.sketch.controller.name == 'select'
    assert d.features == before and tuple(d._undo) == history


def test_right_cancel_restarts_line_immediately_and_preserves_selection(qtbot):
    w = window(qtbot, empty=True)
    sid = enter(w)
    v, d = w.viewport, w.document
    frame = d.feature(sid).parameters.frame
    existing = Circle(-8, -8, 2, construction=True)
    d.add_entity(sid, existing)
    w.refresh()
    v.sketch.select_entity(existing.id)
    w.activate_tool('line')
    click(qtbot, v, frame, (1, 2))
    qtbot.mouseClick(v, Qt.RightButton, pos=pixel(v, frame.to_world((10, 9))))
    assert v.sketch.entity_ids == {existing.id}
    click(qtbot, v, frame, (2, 3))
    click(qtbot, v, frame, (10, 3))
    assert len(d.feature(sid).parameters.entities) == 2
    assert d.feature(sid).parameters.entities[0] == existing


def test_shift_navigation_does_not_cancel_or_change_sketch_frame(qtbot):
    w = window(qtbot, empty=True)
    sid = enter(w, 'XZ')
    v, d = w.viewport, w.document
    frame = d.feature(sid).parameters.frame
    w.activate_tool('line')
    click(qtbot, v, frame, (2, 3))
    tool = v.sketch.controller.tool
    before = d.features, tuple(d._undo)
    start = QPoint(v.width()//2, v.height()//2)
    end = start+QPoint(25, 20)
    qtbot.mousePress(v, Qt.RightButton, Qt.ShiftModifier, pos=start)
    event = QMouseEvent(QEvent.MouseMove, QPointF(end), QPointF(v.mapToGlobal(end)),
                        Qt.NoButton, Qt.RightButton, Qt.ShiftModifier)
    QApplication.sendEvent(v, event)
    qtbot.mouseRelease(v, Qt.RightButton, Qt.ShiftModifier, pos=end)
    assert v.sketch.controller.tool is tool and tool.stage == 'end'
    assert d.feature(sid).parameters.frame == frame
    assert (d.features, tuple(d._undo)) == before


def test_smart_reference_plane_pick_and_hidden_exclusion(qtbot):
    w = window(qtbot, empty=True)
    d, v = w.document, w.viewport
    identifier = d.add_offset_plane('plane:XY', 7)
    w.refresh(fit=True)
    v.orient('Top')
    v.set_selection_mode('smart')
    center = d.plane_centers[identifier]
    hover(v, pixel(v, center))
    assert v.preselection.current.kind == 'reference'
    qtbot.mouseClick(v, Qt.LeftButton, pos=pixel(v, center))
    assert w.browser_key == ('offset_plane', identifier)
    assert w.new_sketch_action.isEnabled()
    d.set_plane_visibility(identifier, False)
    w.refresh()
    v.preselection.hover(*project(v, center))
    assert v.preselection.current is None


@pytest.mark.parametrize('button', ['escape', 'right'])
def test_cancel_numeric_input_keeps_tool_and_clears_typed_values(qtbot, button):
    w = window(qtbot, empty=True)
    sid = enter(w)
    v, d = w.viewport, w.document
    frame = d.feature(sid).parameters.frame
    w.activate_tool('line')
    click(qtbot, v, frame, (2, 3))
    hover(v, pixel(v, frame.to_world((12, 8))))
    qtbot.keyClick(v, Qt.Key_Tab)
    qtbot.keyClicks(v.dimensions.input, '12.5')
    before = d.features, tuple(d._undo)
    if button == 'escape':
        qtbot.keyClick(v.dimensions.input, Qt.Key_Escape)
    else:
        qtbot.mouseClick(v.dimensions.input, Qt.RightButton)
    assert v.sketch.controller.name == 'line' and v.sketch.controller.tool.stage == 'start'
    assert not v.dimensions.editing and not v.dimensions.isVisible()
    assert not v.sketch.controller.tool.dimensions
    assert (d.features, tuple(d._undo)) == before


def test_smart_nearest_reference_plane_wins_over_previously_selected(qtbot):
    w = window(qtbot, empty=True)
    d, v = w.document, w.viewport
    behind = d.add_offset_plane('plane:XY', 7)
    front = d.add_offset_plane('plane:XY', 9)
    w.refresh(fit=True)
    w.browser.setCurrentItem(w.browser_items[('offset_plane', behind)])
    v.orient('Top')
    v.set_selection_mode('smart')
    v.preselection.hover(*project(v, d.plane_centers[front]))
    assert v.preselection.current.kind == 'reference'
    assert v.preselection.current.key == (front,)


def test_unmodified_right_drag_navigates_without_canceling_gesture(qtbot):
    w = window(qtbot, empty=True)
    sid = enter(w)
    v, d = w.viewport, w.document
    frame = d.feature(sid).parameters.frame
    w.activate_tool('line')
    click(qtbot, v, frame, (2, 3))
    tool = v.sketch.controller.tool
    before = d.features, tuple(d._undo)
    start = QPoint(v.width()//2, v.height()//2)
    end = start+QPoint(20, 25)
    qtbot.mousePress(v, Qt.RightButton, pos=start)
    QApplication.sendEvent(v, QMouseEvent(QEvent.MouseMove, QPointF(end), QPointF(v.mapToGlobal(end)),
                                          Qt.NoButton, Qt.RightButton, Qt.NoModifier))
    qtbot.mouseRelease(v, Qt.RightButton, pos=end)
    assert v.sketch.controller.tool is tool and tool.stage == 'end'
    assert d.feature(sid).parameters.frame == frame
    assert (d.features, tuple(d._undo)) == before


def test_right_click_cancels_uncommitted_extrude_without_history(qtbot):
    w = window(qtbot, empty=True)
    sid = enter(w)
    v, d = w.viewport, w.document
    d.add_entity(sid, Circle(0, 0, 5))
    w.refresh(fit=True)
    frame = d.feature(sid).parameters.frame
    w.finish_sketch()
    v.orient('Top')
    click(qtbot, v, frame, (0, 0))
    assert v.profiles.selection
    w.extrude_action.trigger()
    assert w.operation_panel.active
    before = d.features, tuple(d._undo)
    qtbot.mouseClick(v, Qt.RightButton, pos=pixel(v, frame.to_world((2, 2))))
    assert not w.operation_panel.active
    assert not w.operation_panel.actor.GetVisibility()
    assert (d.features, tuple(d._undo)) == before
