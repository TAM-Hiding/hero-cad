"""Exercise actual viewport picks, modeless fields and stored local annotations."""
import pytest
from PySide6.QtCore import Qt, QPoint
from hero_cad.sketch import Circle, Rectangle, Line
from hero_cad.document import Document
from test_sketch_ui import window, click, hover, pixel


def setup(qtbot):
    w = window(qtbot, empty=True)
    w.tool_island.set_collapsed(True)
    sketch = w.document.add_sketch('XZ')
    w.document.add_entities(sketch, (Rectangle(-10, -8, 20, 16), Circle(-3, -2, 2),
                                     Line(1, 2, 7, 3)))
    w.refresh(fit=True)
    w.viewport.sketch.enter(sketch)
    return w, w.dimensions, w.viewport.sketch.feature.parameters.frame


def enter(qtbot, c, value):
    c.value.selectAll()
    qtbot.keyClicks(c.value, str(value))
    qtbot.keyClick(c.value, Qt.Key_Return)


def test_two_edge_offsets_edit_undo_annotations(qtbot, tmp_path):
    w, c, frame = setup(qtbot)
    v = w.viewport
    for datum, label, number in [((0, -8), (0, -4), 7.5), ((-10, 0), (-7, 2), 8.125)]:
        c.action.trigger()
        assert c.active
        center = c.params.entities[1]
        hover(v, pixel(v, frame.to_world((center.x, center.y))))
        assert c.hover[1].entity_id == center.id
        click(qtbot, v, frame, (center.x, center.y))
        click(qtbot, v, frame, datum)
        assert c.kind.currentData() == 'normal'
        click(qtbot, v, frame, label)
        enter(qtbot, c, number)
        assert not c.active, c.message.text()
    circle = c.params.entities[1]
    assert (circle.x, circle.y) == pytest.approx((-1.875, -.5))
    assert len(c.boxes) == 2 and c.actor.GetVisibility()
    first = c.params.constraints[0]
    x, y, *_ = c.boxes[0]
    qtbot.mouseDClick(v, Qt.LeftButton, pos=QPoint(round(x)+3, v.height()-round(y)-4))
    assert c.active and c.editing == first
    enter(qtbot, c, 9.125)
    assert c.params.entities[1].y == pytest.approx(1.125)
    assert c.params.constraints[0].id == first.id
    w.undo()
    assert c.params.entities[1] == circle
    w.redo()
    path = tmp_path / 'dimensions.hcad'
    w.document.save(path)
    assert Document.load(path).features == w.document.features
    w.finish_sketch()
    assert not c.actor.GetVisibility() and not c.boxes


def test_sizing_measurement_release_and_staged_cancel(qtbot):
    w, c, frame = setup(qtbot)
    v = w.viewport
    before = w.document.features
    c.action.trigger()
    click(qtbot, v, frame, (-1, -2))
    assert c.kind.currentData() == 'diameter'
    qtbot.mouseClick(v, Qt.RightButton, pos=QPoint(10, 10))
    assert c.active and not c.picks
    qtbot.keyClick(v, Qt.Key_Escape)
    assert not c.active and before == w.document.features
    c.action.trigger()
    click(qtbot, v, frame, (0, -8))
    assert c.kind.currentData() == 'width'
    click(qtbot, v, frame, (3, -5))
    enter(qtbot, c, 22)
    assert c.params.entities[0].width == 22
    c.action.trigger()
    click(qtbot, v, frame, (4, 2.5))
    assert c.kind.currentData() == 'length'
    c.reference.setChecked(True)
    click(qtbot, v, frame, (3, 5))
    qtbot.mouseClick(c.apply, Qt.LeftButton)
    assert not c.params.constraints[-1].driving
    assert c.labels[1].GetInput().startswith('REF ')
    c.action.trigger()
    c._choose_existing(2)
    qtbot.mouseClick(c.remove, Qt.LeftButton)
    assert len(c.params.constraints) == 1
    w.undo()
    assert len(c.params.constraints) == 2


def test_relationship_and_conflict_leave_valid_document(qtbot):
    w, c, frame = setup(qtbot)
    v = w.viewport
    c.action.trigger()
    click(qtbot, v, frame, (4, 2.5))
    c.kind.setCurrentIndex(c.kind.findData('horizontal'))
    click(qtbot, v, frame, (3, 6))
    qtbot.mouseClick(c.apply, Qt.LeftButton)
    line = c.params.entities[-1]
    assert line.y2 == pytest.approx(line.y1)
    before = w.document.features
    c.action.trigger()
    click(qtbot, v, frame, (4, line.y1))
    c.kind.setCurrentIndex(c.kind.findData('vertical'))
    click(qtbot, v, frame, (5, 6))
    qtbot.mouseClick(c.apply, Qt.LeftButton)
    assert w.document.features == before and c.active
    assert 'Conflict' in c.state.text()
    w.activate_tool('line')
    assert not c.active and not c.dialog.isVisible()


def test_fix_and_diameter_high_vis_reference_hover_does_not_solve(qtbot, monkeypatch):
    w, c, frame = setup(qtbot)
    v = w.viewport
    c.action.trigger()
    click(qtbot, v, frame, (-3, -2))
    c.kind.setCurrentIndex(c.kind.findData('fix'))
    click(qtbot, v, frame, (-7, -4))
    qtbot.mouseClick(c.apply, Qt.LeftButton)
    assert c.params.constraints[-1].location == (-3, -2)
    c.action.trigger()
    click(qtbot, v, frame, (-1, -2))
    click(qtbot, v, frame, (3, -3))
    enter(qtbot, c, 4.123456789123)
    assert c.params.entities[1].radius == pytest.approx(2.0617283945615, abs=1e-13)
    v.presentation.set_high_vis(True)
    c.action.trigger()
    import hero_cad.constraints as module
    monkeypatch.setattr(module, '_evaluate', lambda *_: pytest.fail('hover must not solve'))
    for location in ((-3, -2), (-10, 0), (3, 0)):
        hover(v, pixel(v, frame.to_world(location)))
    assert c.labels[1].GetVisibility()
    assert 'Diameter' in c.labels[1].GetInput()
    c.cancel()
    assert c.actor.GetVisibility()

