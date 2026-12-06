"""Real Qt pointer/key input, precise document coordinates and disposable feedback."""
import pytest
from math import hypot
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication
from hero_cad.document import Document
from hero_cad.persistence import serialize
from hero_cad.sketch import Line, Rectangle
from test_sketch_ui import window, enter, click, pixel, hover


def move(v, frame, local, modifiers=Qt.NoModifier):
    position = pixel(v, frame.to_world(local))
    event = QMouseEvent(QEvent.MouseMove, QPointF(position), QPointF(v.mapToGlobal(position)),
                        Qt.NoButton, Qt.NoButton, modifiers)
    QApplication.sendEvent(v, event)
    return position


def prepare(qtbot, plane='XY'):
    w = window(qtbot, empty=True)
    sid = enter(w, plane)
    w.tool_island.set_collapsed(True)
    w.viewport.sketch.guides.snap_grid = False
    w.viewport.sketch.guides.snap_origin = False
    w.tool_choice.setCurrentText('Line')
    return w, sid, w.viewport, w.document.feature(sid).parameters.frame


@pytest.mark.parametrize('plane', ['XY', 'XZ', 'YZ'])
def test_actual_lines_infer_exact_right_angles_without_regeneration(qtbot, monkeypatch, tmp_path, plane):
    w, sid, v, frame = prepare(qtbot, plane)
    click(qtbot, v, frame, (1.3, 2.7))
    anchor = v.sketch.controller.tool.a
    before = serialize(w.document.features), tuple(w.document._undo)
    original = Document._regenerate
    def forbidden(*args, **kwargs):
        raise AssertionError('Inference hover must not regenerate history')
    monkeypatch.setattr(Document, '_regenerate', forbidden)
    end = move(v, frame, (anchor[0]+14., anchor[1]+.15))
    result = v.sketch.snap_result
    assert result.angle.kind == 'HORIZONTAL' and result.point[1] == anchor[1]
    assert 'HORIZONTAL' in v.sketch.precision_hint
    assert v.sketch.snap_actor.GetVisibility() and v.sketch.indicators.guide_actor.GetVisibility()
    assert (serialize(w.document.features), tuple(w.document._undo)) == before
    monkeypatch.setattr(Document, '_regenerate', original)
    qtbot.mouseClick(v, Qt.LeftButton, pos=end)
    first, = w.document.feature(sid).parameters.entities
    assert first.y1 == first.y2
    click(qtbot, v, frame, first.points[1])
    second_anchor = v.sketch.controller.tool.a
    end = move(v, frame, (second_anchor[0]+.15, second_anchor[1]+10.))
    assert v.sketch.snap_result.angle.kind == 'VERTICAL'
    qtbot.mouseClick(v, Qt.LeftButton, pos=end)
    first, second = w.document.feature(sid).parameters.entities
    assert second.x1 == second.x2
    u, d = (first.x2-first.x1, first.y2-first.y1), (second.x2-second.x1, second.y2-second.y1)
    assert sum(a*b for a,b in zip(u, d)) == 0.
    w.document.save(tmp_path/f'right-angle-{plane}.hcad')
    assert Document.load(w.document.path).features == w.document.features
    w.undo(); assert len(w.document.feature(sid).parameters.entities) == 1
    w.redo(); assert w.document.feature(sid).parameters.entities == (first, second)


def test_actual_off_grid_solid_edge_combines_grid_and_angular_intersection(qtbot):
    w = window(qtbot, empty=True)
    source = w.document.add_sketch('XY')
    rectangle = Rectangle(0., 10.3, 40., 20.)
    w.document.add_entity(source, rectangle)
    body = w.document.add_extrusion(source, rectangle.id, distance=8.)
    sid = w.document.add_face_sketch(w.document.face_reference(w.document.face_maps[body][('end', None, None)]))
    w.refresh()
    w.browser.setCurrentItem(w.browser_items[('sketch', sid)])
    w.edit_sketch()
    w.tool_island.set_collapsed(True)
    v, s = w.viewport, w.viewport.sketch
    frame = w.document.feature(sid).parameters.frame
    s.guides.automatic = False
    s.guides.manual_spacing = 1.
    s.guides.snap_grid = True
    s.guides.snap_origin = False
    w.tool_choice.setCurrentText('Line')
    position = move(v, frame, (5.12, 10.35))
    acquired = s.snap_result
    assert acquired.target == 'MODEL EDGE' and acquired.relations == ('GRID',)
    assert acquired.point == pytest.approx((5., 10.3), abs=1e-12)
    assert 'MODEL EDGE + GRID' in s.precision_hint
    qtbot.mouseClick(v, Qt.LeftButton, pos=position)
    anchor = s.controller.tool.a
    position = move(v, frame, (5.15, 30.25))
    result = s.snap_result
    assert result.target == 'MODEL EDGE' and result.angle.kind == 'VERTICAL'
    assert result.point == pytest.approx((anchor[0], 30.3), abs=1e-12)
    qtbot.mouseClick(v, Qt.LeftButton, pos=position)
    line, = w.document.feature(sid).parameters.entities
    assert line.x1 == line.x2 and line.y1 == 10.3 and line.y2 == 30.3
    assert not v.selections and s.active_id == sid


def test_modifiers_lock_release_and_numerical_entry_remain_authoritative(qtbot):
    w, sid, v, frame = prepare(qtbot)
    click(qtbot, v, frame, (1., 2.))
    anchor = v.sketch.controller.tool.a
    move(v, frame, (anchor[0]+15., anchor[1]+.1))
    assert v.sketch.snap_result.angle.kind == 'HORIZONTAL'
    move(v, frame, (anchor[0]+15., anchor[1]+4.), Qt.ShiftModifier)
    locked = v.sketch.snap_result
    assert locked.point[1] == anchor[1] and locked.angle.locked
    move(v, frame, (anchor[0]+15., anchor[1]+4.), Qt.AltModifier | Qt.ShiftModifier)
    assert v.sketch.snap_result.angle is None
    assert v.sketch.snap_result.point[1] != anchor[1]
    move(v, frame, (anchor[0]+15., anchor[1]+.1))
    qtbot.keyClick(v, Qt.Key_Tab)
    qtbot.keyClicks(v.dimensions.input, '12.123456789123')
    qtbot.keyClick(v.dimensions.input, Qt.Key_Return)
    line, = w.document.feature(sid).parameters.entities
    assert hypot(line.x2-line.x1, line.y2-line.y1) == pytest.approx(12.123456789123, abs=1e-12)
    assert line.y1 == line.y2
    assert not v.sketch.snap_actor.GetVisibility() and not v.sketch.indicators.guide_actor.GetVisibility()


def test_angled_construction_reference_perpendicular_preserves_source(qtbot):
    w, sid, v, frame = prepare(qtbot)
    source = Line(0., 0., 12., 6., construction=True)
    w.document.add_entity(sid, source)
    w.refresh()
    w.tool_choice.setCurrentText('Line')
    click(qtbot, v, frame, (6., 3.))
    start = v.sketch.controller.tool.a
    end = move(v, frame, (start[0]-4.1, start[1]+8.))
    result = v.sketch.snap_result
    assert result.angle.kind == 'PERPENDICULAR'
    assert result.angle.reference.entity_id == source.id
    qtbot.mouseClick(v, Qt.LeftButton, pos=end)
    kept, perpendicular = w.document.feature(sid).parameters.entities
    assert kept == source
    assert (perpendicular.x2-perpendicular.x1)*12+(perpendicular.y2-perpendicular.y1)*6 == pytest.approx(0., abs=1e-12)


def test_shift_rectangle_initiation_does_not_lock_an_unrequested_direction(qtbot):
    w, sid, v, frame = prepare(qtbot)
    w.tool_choice.setCurrentText('Rectangle')
    click(qtbot, v, frame, (0., 0.), Qt.ShiftModifier)
    assert v.sketch.controller.tool.stage == 'edge'
    move(v, frame, (15., .1), Qt.ShiftModifier)
    assert v.sketch.snap_result.angle.kind == 'HORIZONTAL'
    assert not v.sketch.snap_result.angle.locked
    move(v, frame, (15., 4.), Qt.ShiftModifier)
    assert v.sketch.snap_result.angle is None
    # A release followed by Shift is now an intentional direction lock.
    move(v, frame, (15., .1), Qt.NoModifier)
    move(v, frame, (15., 4.), Qt.ShiftModifier)
    assert v.sketch.snap_result.angle.locked
    assert v.sketch.snap_result.point[1] == v.sketch.controller.tool.a[1]


@pytest.mark.parametrize('offset', [None, 20., 30.])
def test_origin_offset_planes_acquire_only_coplanar_edges_and_keep_frame_under_camera(qtbot, monkeypatch, offset):
    import hero_cad.ui.sketch_view as module
    w = window(qtbot)
    if offset is None:
        sid = enter(w, 'XY')
    else:
        plane = w.document.add_offset_plane('plane:XY', offset)
        sid = w.document.add_plane_sketch(plane)
        w.refresh()
        w.browser.setCurrentItem(w.browser_items[('sketch', sid)])
        w.edit_sketch()
    w.tool_island.set_collapsed(True)
    v, s = w.viewport, w.viewport.sketch
    frame = w.document.feature(sid).parameters.frame
    s.guides.snap_grid = s.guides.snap_origin = False
    calls, original = [], module.model_references
    def count(*args):
        calls.append(1)
        return original(*args)
    monkeypatch.setattr(module, 'model_references', count)
    w.tool_choice.setCurrentText('Line')
    move(v, frame, (13.12, .1))
    references = s._model_references
    if offset == 30.:
        assert not references.lines and not references.points
        assert s.snap_result.target == 'FREE'
    else:
        assert len(references.lines) == 4
        assert s.snap_result.target == 'MODEL EDGE'
        assert s.snap_result.point[1] == 0.
    camera = v.renderer.GetActiveCamera()
    camera.Azimuth(19.)
    camera.Elevation(13.)
    v.GetRenderWindow().Render()
    move(v, frame, (13.12, .1))
    assert s.feature.parameters.frame == frame
    assert s._model_references is references and len(calls) == 1
    if offset != 30.:
        assert s.snap_result.target == 'MODEL EDGE'
        world = frame.to_world(s.snap_result.point)
        assert world[2] == (offset or 0.)
