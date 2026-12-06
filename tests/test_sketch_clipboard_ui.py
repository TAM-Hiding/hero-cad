"""Real Qt placement, text protection, stale context and document integrity."""
from dataclasses import replace

import pytest
from PySide6.QtCore import Qt, QPoint, QPointF, QEvent
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLineEdit

from hero_cad.document import Document
from hero_cad.profiles import regions
from hero_cad.sketch import Arc, Circle, Line, Rectangle, Slot
from hero_cad.ui.sketch_clipboard import SketchClipboardController
from test_sketch_ui import window, pixel, hover


def setup(qtbot):
    w = window(qtbot, empty=True)
    w.tool_island.set_collapsed(True)
    identifier = w.document.add_sketch('XY')
    source = (Rectangle(1.3, 2.7, 4, 5), Circle(10, 3, 2),
              Line(0, -5, 12, -5, construction=True),
              Arc(-12, 0, 3, 0, 180, construction=True), Slot(20, 1, 1, 4))
    w.document.add_entities(identifier, source)
    w.refresh(fit=True)
    w.viewport.sketch.enter(identifier)
    w.viewport.sketch.entity_ids = {e.id for e in source}
    w.viewport.sketch.select_entity(source[0].id)
    c = getattr(w, 'sketch_clipboard', None)
    if c is None:
        c = w.sketch_clipboard = SketchClipboardController(w)
    w.activateWindow()
    w.viewport.setFocus()
    qtbot.waitUntil(w.viewport.hasFocus)
    return w, c, identifier, source


def test_actual_mouse_preview_group_and_single_transaction_native(qtbot, tmp_path, monkeypatch):
    w, c, identifier, source = setup(qtbot)
    v = w.viewport
    before, count = w.document.features, len(w.document._undo)
    assert c.copy() and c.paste()
    assert c.active and c.actor.GetVisibility()
    assert w.document.features == before
    guides = v.sketch.guides
    guides.auto = False
    guides.manual_spacing = 1
    # Acquire a source endpoint exactly; insertion anchor lands on that reference.
    destination = source[2].points[1]
    screen = pixel(v, c.frame.to_world(destination))
    original = Document._regenerate
    monkeypatch.setattr(Document, '_regenerate', lambda *a, **kw: pytest.fail('Paste hover must not regenerate'))
    hover(v, screen)
    assert v.sketch.snap_result is not None
    acquired = v.sketch.snap_result.point
    assert acquired == destination
    assert c._translation == (destination[0]-source[0].x, destination[1]-source[0].y)
    assert w.document.features == before and len(w.document._undo) == count
    mesh = c.mapper.GetInput()
    assert mesh.GetNumberOfLines() > len(source)
    monkeypatch.setattr(Document, '_regenerate', original)
    qtbot.mouseClick(v, Qt.LeftButton, pos=screen)
    assert not c.active and not c.actor.GetVisibility()
    pasted = w.document.feature(identifier).parameters.entities[len(source):]
    assert len(pasted) == len(source) and len(w.document._undo) == count+1
    assert pasted[0].x == destination[0] and pasted[0].y == destination[1]
    assert all(a.construction == b.construction for a, b in zip(source, pasted))
    assert len({e.id for e in source+pasted}) == 10
    expected = w.document.features
    w.undo()
    assert w.document.features == before
    w.redo()
    assert w.document.features == expected
    path = tmp_path/'placed.hcad'
    w.document.save(path)
    assert Document.load(path).features == expected


def test_exact_numeric_translation_partial_input_and_cancel(qtbot):
    w, c, identifier, source = setup(qtbot)
    assert c.copy() and c.paste()
    before, undo = w.document.features, tuple(w.document._undo)
    qtbot.keyClick(w.viewport, Qt.Key_Tab)
    qtbot.keyClicks(c.dialog.du, '-')
    assert c.active and not c.dialog.buttons.button(QDialogButtonBox.Apply).isEnabled()
    assert w.document.features == before
    c.dialog.du.selectAll()
    qtbot.keyClicks(c.dialog.du, '-3.123456789123')
    c.dialog.dv.selectAll()
    qtbot.keyClicks(c.dialog.dv, '7.987654321987')
    assert c._translation == (-3.123456789123, 7.987654321987)
    hover(w.viewport, QPoint(30, 30))
    assert c._translation == (-3.123456789123, 7.987654321987)
    qtbot.keyClick(c.dialog.dv, Qt.Key_Escape)
    assert not c.active and not c.actor.GetVisibility() and not c.dialog.isVisible()
    assert w.document.features == before and tuple(w.document._undo) == undo
    w.activateWindow(); w.viewport.setFocus()
    assert c.paste()
    c.dialog.du.setText('-3.123456789123')
    c.dialog.dv.setText('7.987654321987')
    c.numeric_changed()
    assert c.commit()
    pasted = w.document.feature(identifier).parameters.entities[len(source):]
    assert pasted[0].x == source[0].x-3.123456789123
    assert pasted[0].y == source[0].y+7.987654321987
    assert len(w.document._undo) == len(undo)+1


def test_cross_sketch_paste_in_place_and_text_fields_do_not_copy_geometry(qtbot):
    w, c, identifier, source = setup(qtbot)
    assert c.copy()
    original_clipboard = c.contents
    w.finish_sketch()
    target = w.document.add_sketch('YZ')
    w.refresh(fit=True)
    w.viewport.sketch.enter(target)
    w.activateWindow(); w.viewport.setFocus()
    assert c.paste_in_place()
    copies = w.document.feature(target).parameters.entities
    assert len(copies) == len(source)
    for a, b in zip(source, copies):
        assert replace(a, id=b.id) == b
    assert w.document.feature(target).parameters.frame.to_world((copies[0].x, copies[0].y))[0] == 0
    # Invoked while typing, these geometry commands leave both clipboard and document alone.
    text = QLineEdit('text', w)
    text.show(); text.setFocus()
    qtbot.waitUntil(text.hasFocus)
    before = w.document.features
    assert not c.copy() and not c.paste() and not c.paste_in_place() and not c.duplicate()
    assert w.document.features == before and c.contents is original_clipboard
    text.selectAll()
    qtbot.keyClick(text, Qt.Key_C, Qt.ControlModifier)
    text.clear()
    qtbot.keyClick(text, Qt.Key_V, Qt.ControlModifier)
    assert text.text() == 'text'


def test_right_click_tool_switch_and_stale_document_clear_preview(qtbot):
    w, c, identifier, source = setup(qtbot)
    assert c.copy() and c.paste()
    before, undo = w.document.features, tuple(w.document._undo)
    qtbot.mouseClick(w.viewport, Qt.RightButton, pos=QPoint(20, 20))
    assert not c.active and not c.actor.GetVisibility()
    assert w.document.features == before and tuple(w.document._undo) == undo
    assert c.paste()
    w.viewport.sketch.set_tool('line')
    assert not c.active and not c.actor.GetVisibility()
    w.viewport.sketch.set_tool('select')
    assert c.paste()
    w.document.add_entity(identifier, Circle(40, 40, 1))
    changed = w.document.features
    assert not c.commit()
    assert not c.active and w.document.features == changed


def test_paste_display_failure_is_atomic_and_can_be_retried(qtbot, monkeypatch):
    w, c, identifier, source = setup(qtbot)
    assert c.copy() and c.paste()
    before, undo = w.document.features, tuple(w.document._undo)
    original = w.prepare_document_display
    monkeypatch.setattr(w, 'prepare_document_display', lambda *a, **kw: (_ for _ in ()).throw(RuntimeError('forced display failure')))
    assert not c.commit()
    assert c.active and w.document.features == before and tuple(w.document._undo) == undo
    assert 'forced display failure' in c.dialog.feedback.text()
    monkeypatch.setattr(w, 'prepare_document_display', original)
    assert c.commit()
    assert len(w.document.feature(identifier).parameters.entities) == 2*len(source)


def test_zoom_keeps_nonblank_preview_but_does_not_rebuild_at_same_quality(qtbot):
    w, c, _, _ = setup(qtbot)
    assert c.copy() and c.paste()
    original = c.mapper.GetInput()
    for _ in range(3):
        c._prepare_display()
    assert c.mapper.GetInput() is original
    camera = w.viewport.renderer.GetActiveCamera()
    camera.SetParallelScale(camera.GetParallelScale()/8)
    w.viewport.GetRenderWindow().Render()
    assert c.actor.GetVisibility() and c.mapper.GetInput().GetNumberOfPoints() > original.GetNumberOfPoints()
    assert c.mapper.GetInput().GetNumberOfLines() > 0


def test_actual_rendered_paste_feedback_is_nonblank_and_clears(qtbot):
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
    from vtkmodules.util.numpy_support import vtk_to_numpy
    w, c, _, _ = setup(qtbot)
    assert c.copy() and c.paste()
    c._translation = (0., 8.)
    c._prepare_display()
    def capture():
        w.viewport.GetRenderWindow().Render()
        image = vtkWindowToImageFilter()
        image.SetInput(w.viewport.GetRenderWindow())
        image.Update()
        return vtk_to_numpy(image.GetOutput().GetPointData().GetScalars()).copy()
    shown = capture()
    assert (shown.max(axis=0)-shown.min(axis=0)).max() > 30
    c.cancel()
    cleared = capture()
    assert ((shown.astype('int32')-cleared.astype('int32'))**2).sum() > 10000
    assert not c.actor.GetVisibility() and c.mapper.GetInput().GetNumberOfLines() > 0


def edge_on_view(viewport):
    frame = viewport.sketch.feature.parameters.frame
    camera = viewport.renderer.GetActiveCamera()
    camera.SetFocalPoint(*frame.origin)
    camera.SetPosition(*(frame.origin[i]+100*frame.u[i] for i in range(3)))
    camera.SetViewUp(*frame.v)
    viewport.GetRenderWindow().Render()
    point = QPoint(viewport.width()//2, viewport.height()//2)
    assert viewport.sketch.point_at(*viewport.display_position(
        QMouseEvent(QEvent.MouseMove, QPointF(point), QPointF(viewport.mapToGlobal(point)),
                    Qt.NoButton, Qt.NoButton, Qt.NoModifier))) is None
    return point


def test_edge_on_click_cannot_commit_retained_paste_preview(qtbot):
    w, c, _, _ = setup(qtbot)
    assert c.copy() and c.paste()
    before, undo = w.document.features, tuple(w.document._undo)
    c._translation = (3., 4.)
    c._set_fields()
    c._prepare_display()
    preview = c.mapper.GetInput()
    point = edge_on_view(w.viewport)
    qtbot.mouseClick(w.viewport, Qt.LeftButton, pos=point)
    assert c.active and c.actor.GetVisibility() and c.mapper.GetInput() is preview
    assert c._translation == (3., 4.)
    assert not c.dialog.buttons.button(QDialogButtonBox.Apply).isEnabled()
    assert 'No unique sketch-plane intersection' in c.dialog.feedback.text()
    assert w.document.features == before and tuple(w.document._undo) == undo
    # Enter and Apply cannot fall back to the previous preview either.
    qtbot.keyClick(w.viewport, Qt.Key_Return)
    assert not c.commit()
    assert c.active and w.document.features == before and tuple(w.document._undo) == undo


def test_exact_numeric_paste_can_commit_with_camera_edge_on(qtbot):
    w, c, identifier, source = setup(qtbot)
    assert c.copy() and c.paste()
    before, count = w.document.features, len(w.document._undo)
    point = edge_on_view(w.viewport)
    # First establish failed cursor acquisition, then deliberately choose the
    # numerical path. The translation is defined by local parameters, not rays.
    qtbot.mouseClick(w.viewport, Qt.LeftButton, pos=point)
    assert c.active and w.document.features == before
    qtbot.keyClick(w.viewport, Qt.Key_Tab)
    c.dialog.du.setText('-7.123456789123')
    c.dialog.dv.setText('3.987654321987')
    c.numeric_changed()
    assert c.dialog.buttons.button(QDialogButtonBox.Apply).isEnabled()
    qtbot.mouseClick(w.viewport, Qt.LeftButton, pos=point)
    assert not c.active and len(w.document._undo) == count+1
    pasted = w.document.feature(identifier).parameters.entities[len(source):]
    assert pasted[0].x == source[0].x-7.123456789123
    assert pasted[0].y == source[0].y+3.987654321987


def test_out_of_range_pointer_click_preserves_previous_paste_preview(qtbot):
    w, c, _, _ = setup(qtbot)
    assert c.copy() and c.paste()
    before, undo = w.document.features, tuple(w.document._undo)
    preview = c.mapper.GetInput()
    camera = w.viewport.renderer.GetActiveCamera()
    camera.SetFocalPoint(2e6, 0, 0)
    camera.SetPosition(2e6, 0, 100)
    camera.SetViewUp(0, 1, 0)
    w.viewport.GetRenderWindow().Render()
    point = QPoint(w.viewport.width()//2, w.viewport.height()//2)
    qtbot.mouseClick(w.viewport, Qt.LeftButton, pos=point)
    assert c.active and c.actor.GetVisibility() and c.mapper.GetInput() is preview
    assert c._translation == (0., 0.)
    assert not c.dialog.buttons.button(QDialogButtonBox.Apply).isEnabled()
    assert '1000000' in c.dialog.feedback.text()
    assert w.document.features == before and tuple(w.document._undo) == undo
