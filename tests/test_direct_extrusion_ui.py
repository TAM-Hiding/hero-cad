"""Actual viewport gestures and exact document commits for direct extrusion."""
from math import pi

import pytest
from PySide6.QtCore import QPoint, QPointF, QEvent, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from hero_cad.document import Document
from hero_cad.geometry import volume
from hero_cad.profiles import regions
from hero_cad.sketch import Circle, Rectangle
from hero_cad.ui.direct_manipulation import axis_drag_delta, project
from test_sketch_ui import window


def setup(qtbot, *, multiple=False):
    w = window(qtbot, empty=True)
    w.tool_island.set_collapsed(True)
    sid = w.document.add_sketch('XY')
    w.document.add_entity(sid, Circle(0, 0, 2))
    if multiple:
        w.document.add_entity(sid, Circle(10, 0, 2))
    w.refresh(fit=True)
    w.viewport.orient('Isometric')
    selected = regions(w.document.feature(sid).parameters)
    p = w.operation_panel
    p.open(source=(sid, selected[0].outer_id, selected[0].hole_ids), quick=True,
           profiles=tuple(r.reference for r in selected))
    qtbot.waitUntil(lambda: p.quick_distance.hasFocus())
    return w, p


def move(v, point):
    QApplication.sendEvent(v, QMouseEvent(QEvent.MouseMove, QPointF(point),
        QPointF(v.mapToGlobal(point)), Qt.NoButton, Qt.LeftButton, Qt.NoModifier))


def test_activation_is_neutral_without_default_boolean_or_document_evaluation(qtbot, monkeypatch):
    w, p = setup(qtbot)
    p.cancel()
    before, undo = w.document.features, tuple(w.document._undo)
    def forbidden(*a, **kw):
        pytest.fail('Activation must not evaluate a default extrusion')
    monkeypatch.setattr(Document, '_regenerate', forbidden)
    p.open(source=(before[0].id, before[0].parameters.entities[0].id, ()), quick=True)
    qtbot.wait(250)
    assert p.distance.value() == 0 and p.quick_distance.selectedText() == '0'
    assert p.candidate is None and p.transient is None and not p.preview_timer.isActive()
    assert p.handles.active and p.guide_actor.GetVisibility()
    assert w.document.features == before and tuple(w.document._undo) == undo
    assert not p.apply_button.isEnabled()
    p.cancel()
    assert not p.handles.active and not p.guide_actor.GetVisibility()


@pytest.mark.parametrize('requested', [8., -5.])
def test_axis_drag_is_signed_and_only_exact_after_release(qtbot, monkeypatch, requested):
    w, p = setup(qtbot)
    v, d = w.viewport, w.document
    before, count = d.features, len(d._undo)
    calls, original = [], Document._regenerate
    def counted(*a, **kw):
        calls.append(1)
        return original(*a, **kw)
    monkeypatch.setattr(Document, '_regenerate', counted)
    x, y, _, bad = p.handles.hit_points[0]
    assert not bad
    start = QPoint(round(x), round(y))
    o, normal = p._handle_origin, p._handle_normal
    a = project(v, o)
    b = project(v, tuple(x+requested*n for x, n in zip(o, normal)))
    end = start+QPoint(round(b[0]-a[0]), round(b[1]-a[1]))
    expected = axis_drag_delta(v, o, normal, (start.x(), start.y()), (end.x(), end.y()))
    qtbot.mousePress(v, Qt.LeftButton, pos=start)
    move(v, end)
    assert p.distance.value() == pytest.approx(expected, abs=1e-8)
    assert p.guide_actor.GetVisibility() and p.candidate is None
    qtbot.wait(230)
    assert p.transient is None and calls == []
    qtbot.mouseRelease(v, Qt.LeftButton, pos=end)
    qtbot.waitUntil(lambda: p.transient is not None and p.transient.state == 'valid', timeout=4000)
    assert calls == [] and d.features == before and len(d._undo) == count
    assert p.candidate is None and p.transient.actor.GetVisibility()
    assert p.apply_input()
    f = d.features[-1]
    assert f.parameters.distance == pytest.approx(expected, abs=1e-8)
    assert volume(d.solid_shapes[f.id]) == pytest.approx(4*pi*abs(expected), rel=1e-8)
    assert len(d._undo) == count+1
    assert not p.handles.active and w.temporary_preview is None


def test_view_parallel_handle_requests_numeric_input_without_moving_geometry(qtbot):
    w, p = setup(qtbot)
    v = w.viewport
    v.orient('Top')
    assert p.handles.hit_points[0][3]
    x, y, *_ = p.handles.hit_points[0]
    before = w.document.features
    qtbot.mouseClick(v, Qt.LeftButton, pos=QPoint(round(x), round(y)))
    qtbot.waitUntil(lambda: p.quick_distance.hasFocus())
    assert p.handles.drag is None and p.distance.value() == 0
    assert w.document.features == before


@pytest.mark.parametrize('extent,first,second,bounds', [
    ('symmetric',12.,0.,(-6.,6.)), ('two_sides',7.,3.,(-3.,7.))])
def test_bilateral_fields_commit_exact_geometry_and_native_state(qtbot, tmp_path, extent, first, second, bounds):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    w, p = setup(qtbot)
    p.extent.setCurrentIndex(p.extent.findData(extent))
    p.quick_distance.setText(str(first))
    p.distance2.setValue(second)
    assert len(p.handles.axes) == 2
    assert p.preview() and p.apply_input()
    f = w.document.features[-1]
    box = Bnd_Box();BRepBndLib.AddOptimal_s(w.document.solid_shapes[f.id],box,False,False)
    actual = box.Get()
    assert (actual[2],actual[5]) == pytest.approx(bounds,abs=1e-6)
    assert f.parameters.extent == extent and f.parameters.distance2 == second
    w.document.save(tmp_path/'bilateral.hcad')
    reopened = Document.load(w.document.path)
    assert reopened.features == w.document.features
    assert volume(reopened.solid_shapes[f.id]) == pytest.approx(4*pi*(bounds[1]-bounds[0]))


def test_disconnected_selected_profiles_publish_two_named_bodies_in_one_undo(qtbot,tmp_path):
    w, p = setup(qtbot, multiple=True)
    before, count = w.document.features, len(w.document._undo)
    p.quick_distance.setText('4')
    assert p.apply_input()
    ids = tuple(f.id for f in w.document.features if f.id in w.document.active_body_ids)
    assert len(ids) == 2 and len({w.document.body_identity(i) for i in ids}) == 2
    assert len({w.document.body_name(i) for i in ids}) == 2
    assert [volume(w.document.solid_shapes[i]) for i in ids] == pytest.approx([16*pi,16*pi])
    assert len(w.document._undo) == count+1
    w.undo();assert w.document.features == before
    w.redo();assert w.document.active_body_ids == set(ids)
    w.document.save(tmp_path/'multiple.hcad')
    loaded = Document.load(w.document.path)
    assert loaded.features == w.document.features and loaded.active_body_ids == set(ids)


def test_operation_only_preview_cancels_without_history_or_late_render(qtbot,monkeypatch):
    w, p = setup(qtbot)
    before = w.document.features
    p.quick_distance.setText('6')
    def forbidden(*a,**kw):
        pytest.fail('Automatic preview must not replay the feature history')
    monkeypatch.setattr(Document,'_regenerate',forbidden)
    qtbot.waitUntil(lambda:p.transient is not None and p.transient.state == 'valid',timeout=4000)
    preview = p.transient
    p.cancel()
    qtbot.wait(230)
    assert preview._closed and not preview.actor.GetVisibility()
    assert not p.handles.active and not p.guide_actor.GetVisibility()
    assert w.document.features == before and w.temporary_preview is None


def test_two_sided_opposite_handle_changes_only_its_distance(qtbot):
    w, p = setup(qtbot)
    p.extent.setCurrentIndex(p.extent.findData('two_sides'))
    p.quick_distance.setText('6')
    p.distance2.setValue(3)
    v = w.viewport
    x, y, index, bad = p.handles.hit_points[1]
    assert not bad and index == 1
    start = QPoint(round(x), round(y))
    axis = p.handles.axes[1]
    a = project(v, p._handle_origin)
    b = project(v, tuple(o+2*n for o,n in zip(p._handle_origin,axis)))
    end = start+QPoint(round(b[0]-a[0]),round(b[1]-a[1]))
    expected = 3+axis_drag_delta(v,p._handle_origin,axis,(start.x(),start.y()),(end.x(),end.y()))
    qtbot.mousePress(v,Qt.LeftButton,pos=start)
    move(v,end)
    qtbot.mouseRelease(v,Qt.LeftButton,pos=end)
    assert p.distance.value() == 6 and p.distance2.value() == pytest.approx(expected,abs=1e-8)
    assert p.apply_input()
    feature = w.document.features[-1]
    assert feature.parameters.distance == 6
    assert feature.parameters.distance2 == pytest.approx(expected,abs=1e-8)
    assert volume(w.document.solid_shapes[feature.id]) == pytest.approx(4*pi*(6+expected),rel=1e-8)


def test_escape_from_viewport_disposes_handles_and_pending_preview(qtbot):
    w,p = setup(qtbot)
    before = w.document.features
    p.quick_distance.setText('4')
    w.viewport.setFocus()
    qtbot.keyClick(w.viewport,Qt.Key_Escape)
    qtbot.wait(230)
    assert not p.active and not p.handles.active and not p.preview_timer.isActive()
    assert p.transient is None and not p.guide_actor.GetVisibility()
    assert w.document.features == before


def test_existing_two_sided_edit_preserves_untouched_native_precision(qtbot,tmp_path):
    from dataclasses import replace
    w,p = setup(qtbot)
    p.quick_distance.setText('7')
    assert p.apply_input()
    f = w.document.features[-1]
    first, second = 7.123456789123456, 3.987654321987654
    parameters = replace(f.parameters,extent='two_sides',distance=first,distance2=second)
    d = w.document
    updated = replace(f,parameters=parameters)
    d.set_features(d.plan_extrusion(updated))
    w.refresh()
    original = d.features
    f = d.feature(f.id)
    p.open(feature=f,source=(f.parameters.sketch_id,f.parameters.outer_id,f.parameters.hole_ids))
    assert not p.quick_mode and p.distance.value() != first and p.distance2.value() != second
    assert p.definition().parameters.distance == first
    assert p.definition().parameters.distance2 == second
    assert p.preview() and p.apply_input()
    assert d.features == original
    d.save(tmp_path/'unchanged-precision.hcad')
    assert Document.load(d.path).feature(f.id).parameters == parameters

    f = d.feature(f.id)
    p.open(feature=f,source=(f.parameters.sketch_id,f.parameters.outer_id,f.parameters.hole_ids))
    p.distance.setValue(8.25)
    assert p.preview() and p.apply_input()
    assert d.feature(f.id).parameters.distance == 8.25
    assert d.feature(f.id).parameters.distance2 == second
    d.save(tmp_path/'changed-first.hcad')
    assert Document.load(d.path).feature(f.id).parameters.distance2 == second

    f = d.feature(f.id)
    p.open(feature=f,source=(f.parameters.sketch_id,f.parameters.outer_id,f.parameters.hole_ids))
    p.distance2.setValue(4.5)
    assert p.preview() and p.apply_input()
    assert d.feature(f.id).parameters.distance == 8.25
    assert d.feature(f.id).parameters.distance2 == 4.5
