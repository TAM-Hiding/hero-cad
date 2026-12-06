"""Real viewport selection, dialog changes, and exact edge-treatment previews."""
from math import tan, radians

from OCP.BRep import BRep_Tool
from OCP.TopAbs import TopAbs_VERTEX
from OCP.TopoDS import TopoDS
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu

from hero_cad.document import Document
from hero_cad.face_history import subshapes
from test_chamfer_ui import select_edge
from test_chamfers import state
from test_multi_chamfer_ui import assert_highlights, click, slot_window
from test_sketch_ui import window


def yz_vertices(shape):
    points = (BRep_Tool.Pnt_s(TopoDS.Vertex_s(v)) for v in subshapes(shape, TopAbs_VERTEX))
    return {(round(p.Y(), 6), round(p.Z(), 6)) for p in points if abs(p.X()) < 1e-7}


def test_asymmetric_flip_preview_matches_committed_geometry_and_reopen(qtbot, tmp_path):
    w = window(qtbot)
    select_edge(w)
    w.chamfer_action.trigger()
    p, doc = w.operation_panel, w.document
    controls = p.treatment
    original = state(doc)
    controls.mode.setCurrentIndex(controls.mode.findData('two_distances'))
    assert controls.second.isVisible() and controls.reference.isVisible()
    assert not controls.angle.isVisible()
    # Identify the front face by geometry, independently of its traversal order.
    front = next(i for i, (_, f) in enumerate(controls.options, 1)
                 if all(abs(BRep_Tool.Pnt_s(TopoDS.Vertex_s(v)).Y()) < 1e-7
                        for v in subshapes(f, TopAbs_VERTEX)))
    controls.reference.setCurrentIndex(front)
    p.quick_distance.setText('2')
    controls.second.setText('10')
    qtbot.waitUntil(lambda: p.transient is not None and p.transient.state == 'valid')
    assert controls.actor.GetVisibility() and controls.caption.GetVisibility()
    assert 'A' in controls.caption.GetInput()
    assert {(0., 2.), (10., 0.)} <= yz_vertices(p.transient.result.shape)
    qtbot.mouseClick(controls.flip, Qt.LeftButton)
    assert p.automatic_preview()
    assert 'B' in controls.caption.GetInput()
    assert {(0., 10.), (2., 0.)} <= yz_vertices(p.transient.result.shape)
    assert all(a is b for a, b in zip(state(doc), original))
    assert not doc.can_undo
    qtbot.mouseClick(p.apply_button, Qt.LeftButton)
    assert not p.active and not controls.actor.GetVisibility()
    assert {(0., 10.), (2., 0.)} <= yz_vertices(doc.shape)
    doc.save(tmp_path / 'oriented.hcad')
    loaded = Document.load(doc.path)
    assert loaded.features[-1].parameters == doc.features[-1].parameters
    assert {(0., 10.), (2., 0.)} <= yz_vertices(loaded.shape)
    w.undo()
    assert doc.features == original[0]


def test_distance_angle_mode_switch_invalid_preview_and_escape(qtbot):
    w = window(qtbot)
    select_edge(w)
    w.chamfer_action.trigger()
    p, doc = w.operation_panel, w.document
    original = state(doc)
    controls = p.treatment
    controls.mode.setCurrentIndex(controls.mode.findData('distance_angle'))
    assert controls.angle.isVisible() and not controls.second.isVisible()
    controls.reference.setCurrentIndex(1)
    p.quick_distance.setText('2')
    controls.angle.setText('30')
    assert p.automatic_preview()
    vertices = yz_vertices(p.transient.result.shape)
    other = round(2 * tan(radians(30)), 6)
    assert {(0., 2.), (other, 0.)} <= vertices or {(2., 0.), (0., other)} <= vertices
    assert controls.caption.GetVisibility() and 'angle' in controls.caption.GetInput().lower()
    controls.angle.setText('95')
    assert not p.apply_input()
    assert not p.apply_button.isEnabled()
    assert not p.actor.GetVisibility()
    assert p.transient is None or not p.transient.actor.GetVisibility()
    assert all(a is b for a, b in zip(state(doc), original))
    qtbot.waitUntil(lambda: not p.open_timer.isActive())
    w.activateWindow()
    w.viewport.setFocus()
    qtbot.waitUntil(w.viewport.hasFocus)
    qtbot.keyClick(w.viewport, Qt.Key_Escape)
    assert not p.active and not controls.actor.GetVisibility() and not controls.caption.GetVisibility()
    assert not doc.can_undo


def test_face_context_perimeter_scopes_highlight_and_fillet(qtbot):
    w = slot_window(qtbot)
    v, doc = w.viewport, w.document
    original = state(doc)
    for index, count in [(0, 8), (1, 4), (2, 4)]:
        v.set_selection_mode('face')
        click(qtbot, v, (4, 4, 20), button=Qt.RightButton)
        menu = w._context_menu
        perimeter = next(child for child in menu.findChildren(QMenu) if child.title() == 'Select Face Perimeter')
        perimeter.actions()[index].trigger()
        menu.hide()
        assert_highlights(v, count)
        refs = [doc.edge_reference(hit.shape)[1] for hit in v.selections]
        assert sum(r.curve_type == 'arc' for r in refs) == (0 if index == 1 else 2)
    assert all(a is b for a, b in zip(state(doc), original))
    assert w.fillet_action.isEnabled()
    w.fillet_action.trigger()
    p = w.operation_panel
    assert p.windowTitle() == 'Fillet' and not p.treatment.mode.isVisible()
    p.quick_distance.setText('.5')
    assert p.automatic_preview()
    assert p.transient.actor.GetVisibility() and p.transient.wire.actor.GetVisibility()
    qtbot.mouseClick(p.apply_button, Qt.LeftButton)
    assert doc.features[-1].type == 'fillet'
    assert doc.features[-1].parameters.radius == .5
    assert len(doc.features[-1].parameters.edges) == 4
    w.undo()
    assert doc.features == original[0]


def test_connected_branch_hover_cancel_then_select_one_neighbor(qtbot):
    w = window(qtbot)
    select_edge(w)
    v = w.viewport
    seed = v.selection.shape
    w.connected_chain_action.trigger()
    menu = w._context_menu
    assert len(menu.actions()) == 4
    first = menu.actions()[0]
    qtbot.mouseMove(menu, pos=menu.actionGeometry(first).center())
    qtbot.waitUntil(lambda: len(v.selections) == 2)
    qtbot.keyClick(menu, Qt.Key_Escape)
    assert len(v.selections) == 1 and v.selection.shape.IsSame(seed)
    w.connected_chain_action.trigger()
    menu = w._context_menu
    action = menu.actions()[-1]
    qtbot.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())
    assert len(v.selections) == 2
    assert sum(item.shape.IsSame(seed) for item in v.selections) == 1
    assert not w.document.can_undo


def test_diagnose_contour_highlights_extra_edges_before_explicit_acceptance(qtbot):
    w = slot_window(qtbot)
    p, doc, v = w.operation_panel, w.document, w.viewport
    before = state(doc)
    undo, redo = list(doc._undo), list(doc._redo)
    click(qtbot, v, (16, 7, 20))
    w.chamfer_action.trigger()
    p.quick_distance.setText('.5')
    assert not p.automatic_preview()
    qtbot.mouseClick(p.treatment.diagnose_button, Qt.LeftButton)
    assert p.treatment.issue_actor.GetVisibility()
    assert p.treatment.issue_mapper.GetInput().GetNumberOfLines() >= 3
    assert '3 additional' in p.feedback.text()
    assert p.treatment.accept_button.isVisible()
    assert len(p.definition().parameters.edges) == 1
    qtbot.mouseClick(p.treatment.accept_button, Qt.LeftButton)
    assert len(p.definition().parameters.edges) == 4
    assert p.automatic_preview()
    assert not p.treatment.issue_actor.GetVisibility()
    assert all(a is b for a, b in zip(state(doc), before))
    assert (doc._undo, doc._redo) == (undo, redo)
    qtbot.mouseClick(p.apply_button, Qt.LeftButton)
    assert len(doc.features[-1].parameters.edges) == 4
    assert len(doc._undo) == len(undo) + 1
