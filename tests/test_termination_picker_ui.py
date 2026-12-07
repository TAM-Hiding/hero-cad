from math import pi

import pytest
from PySide6.QtCore import Qt, QPoint
from OCP.TopAbs import TopAbs_IN
from hero_cad.geometry import volume
from hero_cad.profiles import regions
from hero_cad.sketch import Arc, Circle, Line
from test_sketch_ui import pixel, window
from test_sun_housing import state


def open_to_face(w, z, operation, target, *, center=(12, 9), direction=1):
    doc = w.document
    datum = doc.add_offset_plane('plane:XY', z)
    sketch = doc.add_plane_sketch(datum)
    circle = Circle(*center, 1)
    doc.add_entity(sketch, circle)
    w.refresh(fit=True)
    region = regions(doc.feature(sketch).parameters)[0]
    w.viewport.profiles.select(sketch, (sketch, region))
    w.update_actions()
    w.extrude_action.trigger()
    p = w.operation_panel
    p.operation.setCurrentIndex(p.operation.findData(operation))
    p.target.setCurrentIndex(p.target.findData(target))
    p.extent.setCurrentIndex(p.extent.findData('to_face'))
    p.direction.setCurrentIndex(p.direction.findData(direction))
    assert p.termination_picker.acquiring and p.termination.currentIndex() == -1
    return sketch, p


def choose_behind(qtbot, v, panel, pos, text):
    picker = panel.termination_picker
    qtbot.mouseClick(picker.overlap, Qt.LeftButton)
    qtbot.mouseClick(v, Qt.LeftButton, pos=pos)
    assert picker.menu and picker.acquiring
    action = next(a for a in picker.menu.actions() if text in a.text())
    assert action.isEnabled()
    qtbot.mouseClick(picker.menu, Qt.LeftButton, pos=picker.menu.actionGeometry(action).center())
    assert not picker.acquiring


def test_direct_planar_cut_uses_highlighted_face_and_preserves_profiles(qtbot, monkeypatch):
    w = window(qtbot)
    w.show_base_box.setChecked(True)
    target = w.document.features[0].id
    sketch, p = open_to_face(w, 5, 'cut', target)
    v, picker = w.viewport, p.termination_picker
    v.orient('Top')
    pos = pixel(v, (10, 10, 20))
    before, profiles = w.document.features, tuple(v.profiles.selections)
    import hero_cad.extrusion_geometry as extrusion
    original = extrusion.evaluate_extrusion
    evaluations = []
    def counted(*args, **kwargs):
        evaluations.append(args[1])
        return original(*args, **kwargs)
    monkeypatch.setattr(extrusion, 'evaluate_extrusion', counted)
    qtbot.mouseMove(v, pos + QPoint(3, 0))
    qtbot.mouseMove(v, pos)
    qtbot.waitUntil(lambda: bool(picker.hover_actor.GetVisibility()))
    assert not evaluations and not p.preview_timer.isActive()
    qtbot.mouseClick(v, Qt.LeftButton, pos=pos)
    ref = p.termination.currentData()
    assert ref.normal == (0, 0, 1) and ref.parent_id == target
    qtbot.waitUntil(lambda: p.transient is not None and p.transient.state == 'valid')
    assert picker.target_actor.GetVisibility() and not picker.hover_actor.GetVisibility()
    assert w.document.features is before and tuple(v.profiles.selections) == profiles
    assert p.definition().parameters.sketch_id == sketch and p.apply_input()
    assert w.document.features[-1].parameters.termination == ref
    assert volume(w.document.shape) == pytest.approx(24000 - 15*pi)
    assert not picker.target_actor.GetVisibility()


def test_obscured_curved_inner_sphere_join(qtbot):
    w = window(qtbot, empty=True)
    d = w.document
    sid = d.add_sketch('XY')
    arc = Arc(0, 0, 10, -90, 180)
    line = Line(*arc.endpoints[0], *arc.endpoints[1])
    d.add_entities(sid, (arc, line))
    r = regions(d.feature(sid).parameters)[0]
    sphere = d.add_revolve(sid, r.reference, line.id)
    shell = d.add_shell(sphere, 2)
    before = volume(d.solid_shapes[shell])
    sketch, p = open_to_face(w, -2, 'join', shell, center=(2, 0))
    v = w.viewport
    v.orient('Top')
    choose_behind(qtbot, v, p, pixel(v, (2, 0, 8)), 'inner sphere')
    ref = p.termination.currentData()
    assert ref.surface == 'sphere' and not ref.outward and ref.parent_id == shell
    assert p.automatic_preview(), p.feedback.text()
    assert p.apply_input() and len(d.active_body_ids) == 1
    result = d.solid_shapes[d.features[-1].id]
    assert volume(result) > before and state(result, (2, 0, 4)) == TopAbs_IN
    assert d.feature(sketch).parameters.frame.origin == (0, 0, -2)


def test_choose_obscured_bottom_instead_of_front_face_new_body(qtbot):
    w = window(qtbot)
    w.show_base_box.setChecked(True)
    target = w.document.features[0].id
    _, p = open_to_face(w, 30, 'new', target, direction=-1)
    v = w.viewport
    v.orient('Top')
    choose_behind(qtbot, v, p, pixel(v, (12, 9, 20)), '0,-1')
    assert p.termination.currentData().normal == (0, 0, -1)
    assert p.apply_input()
    assert volume(w.document.solid_shapes[w.document.features[-1].id]) == pytest.approx(30*pi)


def test_change_clear_navigation_and_staged_cancel(qtbot):
    w = window(qtbot)
    w.show_base_box.setChecked(True)
    target = w.document.features[0].id
    sid, p = open_to_face(w, 30, 'new', target, direction=-1)
    picker, v = p.termination_picker, w.viewport
    v.orient('Top')
    before, plane = w.document.features, w.document.feature(sid).parameters.frame
    pos = pixel(v, (12, 9, 20))
    qtbot.mouseClick(v, Qt.LeftButton, pos=pos)
    first = p.termination.currentData()
    qtbot.mouseClick(picker.select, Qt.LeftButton)
    qtbot.mouseClick(v, Qt.RightButton, pos=pos)
    assert p.active and not picker.acquiring and p.termination.currentData() == first
    qtbot.mouseClick(picker.clear, Qt.LeftButton)
    assert picker.acquiring and p.termination.currentIndex() == -1
    camera = v.renderer.GetActiveCamera()
    old = camera.GetPosition()
    qtbot.mousePress(v, Qt.LeftButton, pos=pos)
    qtbot.mouseMove(v, pos + QPoint(45, 25))
    qtbot.mouseRelease(v, Qt.LeftButton, pos=pos + QPoint(45, 25))
    assert camera.GetPosition() != old and picker.acquiring
    v.orient('Top')
    choose_behind(qtbot, v, p, pixel(v, (12, 9, 20)), '0,-1')
    assert p.termination.currentData() != first and p.direction.currentData() == -1
    qtbot.mouseClick(picker.select, Qt.LeftButton)
    qtbot.keyClick(v, Qt.Key_Escape)
    assert p.active and not picker.acquiring
    qtbot.mouseClick(p.cancel_button, Qt.LeftButton)
    assert not p.active and not picker.target_actor.GetVisibility()
    assert w.document.features is before and w.document.feature(sid).parameters.frame == plane


def test_edit_consumed_input_excludes_future_and_hidden_faces(qtbot):
    from hero_cad.features import BoxParameters
    w = window(qtbot)
    w.show_base_box.setChecked(True)
    doc, v = w.document, w.viewport
    target = doc.features[0].id
    hidden = doc.add_box(BoxParameters(20, 15, 50))
    doc.set_body_name(hidden, 'Hidden fixture')
    doc.set_body_visibility(hidden, False)
    _, panel = open_to_face(w, 30, 'join', target, direction=-1)
    v.orient('Top')
    qtbot.mouseClick(v, Qt.LeftButton, pos=pixel(v, (12, 9, 20)))
    saved = panel.termination.currentData()
    assert panel.apply_input()
    joined = doc.features[-1].id
    future = doc.add_box(BoxParameters(28, 18, 40))
    doc.set_body_name(future, 'Later fixture')
    w.refresh()
    w.browser.setCurrentItem(w.browser_items[('extrude', joined)])
    w.edit_operation()
    picker = panel.termination_picker
    original = v.solid_state()
    assert panel.termination.currentData() == saved
    assert {ref.parent_id for ref, _, _ in picker.entries} == {target, hidden}
    picker.begin(behind=True)
    assert picker.target_actor.GetVisibility() and v.mapper is not original.mapper
    assert all(not ref.parent_id in (joined, future) for ref, _, _ in picker.entries)
    qtbot.mouseClick(v, Qt.LeftButton, pos=pixel(v, (12, 9, 20)))
    captions = [a.text() for a in picker.menu.actions()]
    assert len(captions) == 2 and all('fixture' not in label for label in captions)
    action = next(a for a in picker.menu.actions() if '0,1' in a.text())
    qtbot.mouseClick(picker.menu, Qt.LeftButton, pos=picker.menu.actionGeometry(action).center())
    assert v.mapper is original.mapper and panel.termination.currentData() == saved
    before = doc.features
    picker.begin()
    qtbot.mouseClick(panel.cancel_button, Qt.LeftButton)
    assert v.mapper is original.mapper and doc.features is before


def test_wrong_direction_retains_face_and_preserves_history(qtbot):
    w = window(qtbot)
    w.show_base_box.setChecked(True)
    target = w.document.features[0].id
    _, panel = open_to_face(w, 30, 'new', target)
    v = w.viewport
    v.orient('Top')
    before = w.document.features
    qtbot.mouseClick(v, Qt.LeftButton, pos=pixel(v, (12, 9, 20)))
    ref = panel.termination.currentData()
    assert ref.normal == (0, 0, 1) and not panel.automatic_preview()
    assert 'points away' in panel.feedback.text()
    assert not panel.apply_input() and panel.direction.currentData() == 1
    assert panel.termination.currentData() == ref and w.document.features is before
    panel.direction.setCurrentIndex(panel.direction.findData(-1))
    assert panel.automatic_preview() and panel.termination.currentData() == ref
    panel.cancel()
