"""Real single-body movement controls, disposable matrices and saved-position UI."""
import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from hero_cad.document import Document
from hero_cad.features import BoxParameters
from hero_cad.geometry import volume
from hero_cad.transforms import RigidPose
from hero_cad.ui.body_transform import BodyTransformDialog, move
from test_sketch_ui import window
from test_body_management_ui import select
from test_sketch_visibility import capture


def setup(qtbot, pose=None):
    w = window(qtbot, empty=True)
    body = w.document.add_box(BoxParameters(12, 8, 6))
    if pose is not None:
        current = w.document.transform_body(body, pose)
    else:
        current = body
    w.refresh(fit=True)
    select(w, current)
    return w, body, current


def state(document):
    return (document.features, tuple(document._undo), tuple(document._redo),
            document.shape, document.path, document._saved_features)


def current(document, owner):
    return next(i for i in document.active_body_ids if document.body_identity(i) == owner)


def test_rigid_preview_is_cached_matrix_only_and_cancel_restores_exact_native_display(qtbot, monkeypatch):
    w, body, identifier = setup(qtbot)
    d, v = w.document, w.viewport
    before = state(d)
    original = v.solid_state()
    dialog = move(w)
    assert isinstance(dialog, BodyTransformDialog)
    preview = dialog.live_preview
    mesh = preview.mesh
    def forbidden(*args, **kwargs):
        pytest.fail('Move preview must not evaluate or mesh CAD geometry')
    monkeypatch.setattr(d, '_regenerate', forbidden)
    monkeypatch.setattr('hero_cad.ui.display_geometry.tessellate', forbidden)
    dialog.fields['tX'].setValue(8.125678901)
    dialog.rotation_axis.setCurrentText('Z')
    dialog.angle_slider.setValue(90)
    assert preview.mesh is mesh and preview.updates >= 3
    assert state(d) == before
    pose = dialog.desired_pose()
    assert pose.translation == pytest.approx((8.125678901, 0, 0))
    assert pose.vector((1, 0, 0)) == pytest.approx((0, 1, 0), abs=1e-12)
    matrix = preview.actor.GetUserMatrix()
    assert matrix.GetElement(0, 3) == pytest.approx(8.125678901)
    shown = capture(v)
    preview.actor.VisibilityOff()
    hidden = capture(v)
    assert np.count_nonzero(np.max(abs(shown-hidden), axis=2)>5) > 100
    dialog.reject()
    assert v.mapper is original.mapper and v.edge_mapper is original.edge_mapper
    assert v.faces is original.faces and v.edges is original.edges
    assert not v.renderer.HasViewProp(preview.actor)
    assert w.temporary_preview is None and state(d) == before


def test_precise_translation_rotation_apply_one_undo_and_native_reopen(qtbot, tmp_path):
    w, body, identifier = setup(qtbot)
    d = w.document
    dialog = move(w)
    before = len(d._undo)
    dialog.fields['tX'].setValue(25.125678901)
    dialog.fields['tY'].setValue(-7.25)
    dialog.rotation_axis.setCurrentText('Z')
    dialog.fields['angle'].setValue(90)
    qtbot.mouseClick(dialog.apply_button, Qt.LeftButton)
    identifier = current(d, body)
    assert len(d._undo) == before+1
    assert d.feature(identifier).type == 'transform'
    assert d.body_name(identifier) == 'Box 1' and d.body_identity(identifier) == body
    assert d.body_pose(identifier).translation == (25.125678901, -7.25, 0)
    assert d.body_pose(identifier).vector((1, 0, 0)) == pytest.approx((0, 1, 0), abs=1e-12)
    assert volume(d.solid_shapes[identifier]) == pytest.approx(12*8*6)
    d.save(tmp_path/'placed.hcad')
    loaded = Document.load(d.path)
    assert loaded.features == d.features and loaded.body_pose(identifier) == d.body_pose(identifier)
    w.undo()
    assert current(d, body) == body
    w.redo()
    assert d.body_pose(identifier).translation == (25.125678901, -7.25, 0)


def test_absolute_relative_conversion_and_local_axes_preserve_defined_pose(qtbot):
    pose = RigidPose((13.12567890123, 22, 4)).rotated('Z', 90)
    w, body, identifier = setup(qtbot, pose)
    dialog = move(w)
    dialog.space.setCurrentIndex(dialog.space.findData('local'))
    dialog.fields['tX'].setValue(5)
    expected = (13.12567890123, 27, 4)
    assert dialog.desired_pose().translation == pytest.approx(expected, abs=1e-12)
    before = dialog.desired_pose()
    dialog.positioning.setCurrentIndex(dialog.positioning.findData('absolute'))
    assert dialog.desired_pose() == before
    assert dialog.fields['tX'].value() == pytest.approx(expected[0], abs=1e-9)
    dialog.fields['tZ'].setValue(-8)
    assert dialog.desired_pose().translation == pytest.approx((expected[0], 27, -8), abs=1e-12)
    dialog.positioning.setCurrentIndex(dialog.positioning.findData('relative'))
    assert dialog.desired_pose().translation == pytest.approx((expected[0], 27, -8), abs=1e-12)
    dialog.reject()


def test_recovery_controls_and_frame_offscreen_body_do_not_commit(qtbot):
    pose = RigidPose((100000, -200000, 12)).rotated('X', 35)
    w, body, identifier = setup(qtbot, pose)
    d = w.document
    before = state(d)
    dialog = move(w)
    qtbot.mouseClick(dialog.world_origin_button, Qt.LeftButton)
    assert dialog.desired_pose().translation == (0, 0, 0)
    assert dialog.desired_pose().rotation == pose.rotation
    qtbot.mouseClick(dialog.reset_orientation_button, Qt.LeftButton)
    assert dialog.desired_pose().rotation == RigidPose().rotation
    qtbot.mouseClick(dialog.reset_transform_button, Qt.LeftButton)
    assert dialog.desired_pose() == d.body_initial_pose(identifier)
    dialog.fields['tX'].setValue(300000)
    qtbot.mouseClick(dialog.frame_body_button, Qt.LeftButton)
    focal = w.viewport.renderer.GetActiveCamera().GetFocalPoint()
    assert focal[0] > 299990
    assert state(d) == before
    dialog.reject()


def test_saved_position_metadata_widgets_do_not_regenerate_or_preallocate_entries(qtbot, monkeypatch, tmp_path):
    w, body, identifier = setup(qtbot)
    d = w.document
    dialog = move(w)
    assert dialog.positions.count() == 0
    assert dialog.set_origin_button.isEnabled()
    shape = d.shape
    def forbidden(*args, **kwargs):
        pytest.fail('Saving or renaming a pose must not regenerate geometry')
    monkeypatch.setattr(d, '_regenerate', forbidden)
    qtbot.mouseClick(dialog.set_origin_button, Qt.LeftButton)
    assert dialog.positions.count() == 1 and dialog.positions.item(0).text() == 'Origin 1'
    assert d.shape is shape
    position_id = dialog.positions.item(0).data(Qt.UserRole)
    dialog.positions.setCurrentRow(0)
    dialog.position_name.setText('Installed')
    qtbot.mouseClick(dialog.rename_origin_button, Qt.LeftButton)
    assert dialog.positions.count() == 1 and dialog.positions.item(0).text() == 'Installed'
    assert d.saved_positions(body)[0].id == position_id
    dialog.fields['tX'].setValue(3)
    assert not dialog.set_origin_button.isEnabled()
    assert not dialog.update_origin_button.isEnabled()
    dialog.fields['tX'].setValue(0)
    dialog.position_name.clear()
    qtbot.mouseClick(dialog.set_origin_button, Qt.LeftButton)
    assert dialog.positions.count() == 2
    dialog.positions.setCurrentRow(1)
    qtbot.mouseClick(dialog.delete_origin_button, Qt.LeftButton)
    assert dialog.positions.count() == 1 and d.shape is shape
    dialog.reject()
    d.save(tmp_path/'positions.hcad')
    loaded = Document.load(d.path)
    assert loaded.saved_positions(body) == d.saved_positions(body)


def test_saved_recall_moves_existing_body_and_preserves_orientation_only_mode(qtbot):
    w, body, identifier = setup(qtbot)
    d = w.document
    d.set_saved_position(body, name='Installed')
    tilted = RigidPose((20, 7, 3)).rotated('Y', 37)
    identifier = d.transform_body(body, tilted)
    d.set_saved_position(body, name='Service')
    w.refresh(fit=True)
    select(w, identifier)
    dialog = move(w)
    before = len(d._undo)
    dialog.positions.setCurrentRow(0)
    dialog.recall_mode.setCurrentIndex(dialog.recall_mode.findData('position'))
    qtbot.mouseClick(dialog.return_origin_button, Qt.LeftButton)
    identifier = current(d, body)
    recalled = d.body_pose(identifier)
    assert recalled.translation == (0, 0, 0) and recalled.rotation == tilted.rotation
    assert len(d._undo) == before+1 and len(d.active_body_ids) == 1
    dialog.positions.setCurrentRow(1)
    dialog.recall_mode.setCurrentIndex(dialog.recall_mode.findData('both'))
    qtbot.mouseClick(dialog.return_origin_button, Qt.LeftButton)
    assert d.body_pose(current(d, body)) == tilted
    assert dialog.positions.count() == 2 and len(d.active_body_ids) == 1
    dialog.reject()


def test_edit_existing_transform_preserves_exact_orientation_and_feature_identity(qtbot):
    precise = RigidPose((2.123456789123, 3, 4)).rotated('Y', 37.123456789123)
    w, body, identifier = setup(qtbot, precise)
    d = w.document
    feature = d.feature(identifier)
    dialog = move(w, feature=feature)
    assert dialog.desired_pose() == precise
    dialog.fields['tZ'].setValue(12)
    assert dialog.desired_pose().rotation == precise.rotation
    qtbot.mouseClick(dialog.apply_button, Qt.LeftButton)
    assert current(d, body) == identifier
    assert d.feature(identifier).parameters.pose.translation == (precise.translation[0], 3, 12)
    assert d.feature(identifier).parameters.pose.rotation == precise.rotation


def test_external_history_change_closes_transform_and_removes_preview(qtbot):
    w, body, identifier = setup(qtbot)
    dialog = move(w)
    preview = dialog.live_preview
    dialog.fields['tZ'].setValue(5)
    w.undo()
    assert not w.viewport.renderer.HasViewProp(preview.actor)
    assert w.temporary_preview is None
    assert w.body_transform_dialog is None


def test_axial_handle_drag_updates_same_precise_parameters_without_orbit(qtbot):
    from PySide6.QtCore import QPoint, QPointF, QEvent
    from PySide6.QtGui import QMouseEvent
    from hero_cad.ui.direct_manipulation import project
    w, body, identifier = setup(qtbot)
    dialog = move(w)
    v, handles = w.viewport, dialog.handles
    before = state(w.document)
    camera = v.renderer.GetActiveCamera()
    eye = camera.GetPosition()
    handles._draw()
    x, y, index, bad = handles.hit_points[0]
    assert index == 0 and not bad
    start = QPoint(round(x), round(y))
    a = project(v, dialog.desired_pose().translation)
    b = project(v, (6, 0, 0))
    end = start + QPoint(round(b[0]-a[0]), round(b[1]-a[1]))
    qtbot.mousePress(v, Qt.LeftButton, pos=start)
    event = QMouseEvent(QEvent.MouseMove, QPointF(end), QPointF(v.mapToGlobal(end)),
                        Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
    QApplication.sendEvent(v, event)
    qtbot.mouseRelease(v, Qt.LeftButton, pos=end)
    assert dialog.fields['tX'].value() == pytest.approx(6, abs=.1)
    assert dialog.fields['tY'].value() == dialog.fields['tZ'].value() == 0
    assert dialog.desired_pose().translation[0] == dialog.fields['tX'].value()
    assert camera.GetPosition() == pytest.approx(eye)
    assert state(w.document) == before
    preview = dialog.live_preview
    expected = dialog.fields['tX'].value()
    qtbot.mouseClick(dialog.apply_button, Qt.LeftButton)
    assert not v.renderer.HasViewProp(preview.actor)
    assert w.document.body_pose(current(w.document, body)).translation[0] == expected


@pytest.mark.parametrize('axis_index', [0,1,2])
def test_view_parallel_axis_requests_numerical_entry_without_uncontrolled_movement(qtbot, axis_index):
    from PySide6.QtCore import QPoint
    w, body, identifier = setup(qtbot)
    dialog = move(w)
    v = w.viewport
    camera = v.renderer.GetActiveCamera()
    camera.SetPosition(*tuple(100 if i==axis_index else 0 for i in range(3)))
    camera.SetFocalPoint(0, 0, 0)
    camera.SetViewUp(*((0, 1, 0) if axis_index==2 else (0, 0, 1)))
    v.GetRenderWindow().Render()
    dialog.handles._draw()
    x, y, index, bad = dialog.handles.hit_points[axis_index]
    assert bad
    before = dialog.desired_pose()
    qtbot.mouseClick(v, Qt.LeftButton, pos=QPoint(round(x), round(y)))
    assert dialog.desired_pose() == before
    field = dialog.fields['t'+'XYZ'[axis_index]]
    qtbot.waitUntil(lambda: QApplication.focusWidget() is field
                   or field.isAncestorOf(QApplication.focusWidget()))
    dialog.reject()


def test_hidden_body_move_preview_does_not_resurrect_geometry_and_keeps_identity(qtbot):
    w, body, identifier = setup(qtbot)
    w.set_body_visibility((identifier,), False)
    select(w, identifier)
    dialog = move(w)
    preview = dialog.live_preview
    assert not preview.actor.GetVisibility()
    dialog.fields['tY'].setValue(15)
    assert not preview.actor.GetVisibility()
    qtbot.mouseClick(dialog.apply_button, Qt.LeftButton)
    identifier = current(w.document, body)
    assert w.document.body_identity(identifier) == body
    assert not w.document.body_visible(identifier)
    assert not w.current_visible_body_ids()
    assert w.document.body_pose(identifier).translation == (0, 15, 0)


def test_invalid_saved_name_retains_document_and_pending_transform_feedback(qtbot):
    w, body, identifier = setup(qtbot)
    w.document.set_saved_position(body, name='Installed')
    w.refresh()
    select(w, identifier)
    dialog = move(w)
    dialog.positions.setCurrentRow(0)
    dialog.fields['tX'].setValue(7.125)
    dialog.fields['angle'].setValue(12.5)
    pending = dialog.desired_pose()
    before = state(w.document)
    dialog.position_name.setText('')
    qtbot.mouseClick(dialog.rename_origin_button, Qt.LeftButton)
    assert state(w.document) == before
    assert dialog.desired_pose() == pending
    assert dialog.fields['tX'].value() == 7.125
    assert dialog.fields['angle'].value() == 12.5
    assert 'name' in dialog.feedback.text().lower()
    assert dialog.live_preview.actor.GetVisibility()
    dialog.position_name.setText('Normal service')
    qtbot.mouseClick(dialog.rename_origin_button, Qt.LeftButton)
    assert w.document.saved_positions(body)[0].name == 'Normal service'
    assert dialog.desired_pose() == pending
    assert dialog.fields['angle'].value() == 12.5
    dialog.reject()


def test_out_of_range_world_pose_clears_rigid_preview_without_mutation(qtbot):
    pose = RigidPose((999999, 0, 0)).rotated('Z', 45)
    w, body, identifier = setup(qtbot, pose)
    dialog = move(w)
    before = state(w.document)
    dialog.space.setCurrentIndex(dialog.space.findData('local'))
    dialog.fields['tX'].setValue(1000000)
    assert dialog.live_preview.state == 'invalid'
    assert not dialog.apply_button.isEnabled()
    assert not dialog.live_preview.actor.GetVisibility()
    assert '1000000' in dialog.feedback.text()
    assert state(w.document) == before
    dialog.fields['tX'].setValue(-1)
    assert dialog.live_preview.state == 'valid'
    assert dialog.apply_button.isEnabled()
    dialog.reject()


def centroid(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    properties = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, properties)
    point = properties.CentreOfMass()
    return (point.X(), point.Y(), point.Z())


@pytest.mark.parametrize('scenario,expected_center,expected_axis', [
    ('edit-existing', (6, 26, 3), (-1, 0, 0)),
    ('reset-orientation', (16, 24, 3), (0, 1, 0)),
])
def test_geometric_centroid_rotation_transports_full_source_frame_before_increment(
        qtbot, tmp_path, scenario, expected_center, expected_axis):
    pose = RigidPose((10, 20, 0)).rotated('Z', 90)
    w, body, identifier = setup(qtbot, pose)
    d = w.document
    before = state(d)
    feature = d.feature(identifier) if scenario == 'edit-existing' else None
    dialog = move(w, feature=feature)
    if scenario == 'reset-orientation':
        qtbot.mouseClick(dialog.reset_orientation_button, Qt.LeftButton)
    dialog.pivot.setCurrentIndex(dialog.pivot.findData('center'))
    dialog.rotation_axis.setCurrentText('Z')
    dialog.fields['angle'].setValue(90)
    preview = dialog.live_preview
    source_center = centroid(d.solid_shapes[dialog.source_id])
    shown_center = preview.actor.GetUserMatrix().MultiplyPoint((*source_center, 1))[:3]
    assert shown_center == pytest.approx(expected_center, abs=1e-9)
    assert dialog.desired_pose().vector((1, 0, 0)) == pytest.approx(expected_axis, abs=1e-12)
    assert state(d) == before
    qtbot.mouseClick(dialog.apply_button, Qt.LeftButton)
    current_id = current(d, body)
    assert centroid(d.solid_shapes[current_id]) == pytest.approx(expected_center, abs=1e-9)
    assert volume(d.solid_shapes[current_id]) == pytest.approx(12*8*6)
    committed = d.body_pose(current_id)
    path = tmp_path / (scenario+'.hcad')
    d.save(path)
    loaded = Document.load(path)
    assert loaded.body_pose(current_id) == committed
    assert centroid(loaded.solid_shapes[current_id]) == pytest.approx(expected_center, abs=1e-9)
    w.undo()
    assert d.body_pose(current(d, body)) == pose
    w.redo()
    assert d.body_pose(current(d, body)) == committed
    assert centroid(d.solid_shapes[current(d, body)]) == pytest.approx(expected_center, abs=1e-9)


def test_viewport_escape_cancels_move_preview_and_preserves_document(qtbot):
    w, body, identifier = setup(qtbot)
    before = state(w.document)
    dialog = move(w)
    dialog.fields['tX'].setValue(15)
    preview = dialog.live_preview
    w.viewport.setFocus()
    qtbot.keyClick(w.viewport, Qt.Key_Escape)
    assert state(w.document) == before
    assert w.body_transform_dialog is None
    assert w.temporary_preview is None
    assert not w.viewport.renderer.HasViewProp(preview.actor)


def test_repeated_add_uses_sequential_defaults_and_honors_a_new_explicit_name(qtbot):
    w, body, identifier = setup(qtbot)
    dialog = move(w)
    for index in range(1, 4):
        qtbot.mouseClick(dialog.set_origin_button, Qt.LeftButton)
        assert dialog.positions.count() == index
        assert dialog.positions.currentItem().text() == f'Origin {index}'
    positions = w.document.saved_positions(body)
    assert [position.name for position in positions] == ['Origin 1', 'Origin 2', 'Origin 3']
    assert len({position.id for position in positions}) == 3
    dialog.position_name.setText('Installed')
    qtbot.mouseClick(dialog.set_origin_button, Qt.LeftButton)
    assert dialog.positions.count() == 4
    assert dialog.positions.currentItem().text() == 'Installed'
    qtbot.mouseClick(dialog.set_origin_button, Qt.LeftButton)
    assert dialog.positions.currentItem().text() == 'Origin 4'
    assert len(w.document.active_body_ids) == 1
    dialog.reject()
