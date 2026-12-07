from PySide6.QtCore import Qt
from hero_cad.ui.treatment_report import dimensions
from test_multi_chamfer_ui import slot_window, click


def test_report_highlights_edges_and_contours_and_records_size_trials_without_editing(qtbot):
    w = slot_window(qtbot)
    v, p = w.viewport, w.operation_panel
    click(qtbot, v, (16, 7, 20))
    w.chamfer_action.trigger()
    p.quick_distance.setText('.5')
    params = p.definition().parameters
    old = (w.document.features, tuple(w.document._undo), tuple(w.document._redo))
    qtbot.mouseClick(p.treatment.diagnose_button, Qt.LeftButton)
    dialog = p.treatment.report_dialog
    assert dialog and dialog.isVisible()
    edges = dialog.table.topLevelItem(1)
    contours = dialog.table.topLevelItem(2)
    dialog.table.setCurrentItem(edges.child(0))
    assert 'length' in dialog.details.toPlainText() and 'requires 3' in dialog.details.toPlainText()
    assert p.treatment.issue_actor.GetVisibility()
    first_lines = p.treatment.issue_mapper.GetInput().GetNumberOfLines()
    dialog.table.setCurrentItem(contours.child(0))
    assert 'publication succeeded' in dialog.details.toPlainText()
    assert p.treatment.issue_mapper.GetInput().GetNumberOfLines() > first_lines
    qtbot.mouseClick(dialog.probe, Qt.LeftButton)
    assert dimensions(params) in dialog.details.toPlainText()
    assert '0.25 mm' in dialog.details.toPlainText() and '0.05 mm' in dialog.details.toPlainText()
    assert p.definition().parameters == params and len(params.edges) == 1
    assert (w.document.features, tuple(w.document._undo), tuple(w.document._redo)) == old
    p.quick_distance.setText('.75')
    assert p.treatment.report_dialog is None and not p.treatment.expanded
    p.cancel()


def test_accept_wall_referenced_flipped_obround_uses_diagnosed_sides(qtbot):
    from hero_cad.surface_references import descriptor
    w = slot_window(qtbot)
    p, v = w.operation_panel, w.viewport
    # The top arc adjoins a vertical cylindrical wall and a horizontal cap.
    click(qtbot, v, (25, 10, 20))
    w.chamfer_action.trigger()
    controls = p.treatment
    controls.mode.setCurrentIndex(controls.mode.findData('two_distances'))
    wall = next(i for i, (_, face) in enumerate(controls.options, 1) if descriptor(face)[0] == 'cylinder')
    controls.reference.setCurrentIndex(wall)
    p.quick_distance.setText('.5')
    controls.second.setText('2')
    qtbot.mouseClick(controls.flip, Qt.LeftButton)
    requested = p.definition().parameters
    qtbot.mouseClick(controls.diagnose_button, Qt.LeftButton)
    assert controls.report_dialog.report.contours[0].outcome == 'Succeeded'
    qtbot.mouseClick(controls.accept_button, Qt.LeftButton)
    accepted = p.definition().parameters
    assert len(accepted.edges) == 4 and accepted.flipped
    assert (accepted.distance, accepted.distance_b) == (.5, 2)
    assert dict(zip(accepted.edges, accepted.reference_faces))[requested.edges[0]] == requested.reference_faces[0]
    assert p.automatic_preview() and p.apply_input()
    assert w.document.features[-1].parameters == accepted
