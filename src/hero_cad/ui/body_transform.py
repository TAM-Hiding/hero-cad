"""Single-body rigid placement and saved poses; previews never modify CAD data.

Translations use the body's defined origin, not its changing bounding box. The
rotation slider applies one signed axis increment in the selected world/local
frame. Repeated committed rotations compose in the order in which they are made.
"""
from dataclasses import replace
from math import isfinite

from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QComboBox, QLabel, QWidget, QHBoxLayout, QGridLayout, QPushButton,
                               QListWidget, QListWidgetItem, QLineEdit, QSlider)
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from vtkmodules.vtkCommonMath import vtkMatrix4x4

from hero_cad.ui.mobile_housing import HousingDialog
from hero_cad.ui.temporary_preview import TemporaryPreview, _without
from hero_cad.face_history import subshapes
from OCP.TopAbs import TopAbs_FACE


def _current_body(document, owner):
    bodies = [f.id for f in document.features if f.id in document.active_body_ids
              and document.body_identity(f.id) == owner]
    if len(bodies) != 1:
        raise ValueError('This logical body has no unique current solid.')
    return bodies[0]


def _matrix(pose):
    result = vtkMatrix4x4()
    for row, values in enumerate(pose.matrix4):
        for column, value in enumerate(values):
            result.SetElement(row, column, value)
    return result


def _body_mesh(window, identifier):
    """Reuse committed triangles when visible; mesh a disposable copy only once."""
    viewport, document = window.viewport, window.document
    native = subshapes(document.solid_shapes[identifier], TopAbs_FACE)
    ids = {i for i, face in enumerate(viewport.faces)
           if any(face.IsSame(candidate) for candidate in native)}
    mesh = viewport.mapper.GetInput()
    if ids and mesh is not None:
        return _without(mesh, 'face_id', set(range(len(viewport.faces))) - ids)
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    from hero_cad.ui.display_geometry import tessellate
    return tessellate(BRepBuilderAPI_Copy(document.solid_shapes[identifier], True, False).Shape())


class RigidPreview(TemporaryPreview):
    """A copied display mesh moved with a matrix, without kernel calls on drag."""
    def __init__(self, window, source_id, base_pose, affected_ids):
        self.mesh = _body_mesh(window, source_id)
        self.base_pose, self.affected_ids = base_pose, tuple(affected_ids)
        self.updates = 0
        super().__init__(window, lambda value: None)
        from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
        self.wire.set_shape(BRepBuilderAPI_Copy(window.document.solid_shapes[source_id], True, False).Shape())
        self.wire_mesh = self.wire.mapper.GetInput()
        self.actor.GetProperty().EdgeVisibilityOff()

    def request(self, pose):
        if self._closed:
            return False
        self.payload = pose
        self.generation += 1
        return self.evaluate_now()

    def evaluate_now(self):
        self.timer.stop()
        if self._closed or not self.current():
            if not self._closed:
                self.clear_display()
                self._state('unavailable', 'Document changed; reopen Move / Rotate.')
            return False
        if self.payload is None:
            return False
        self._install_base(self.affected_ids)
        self.mapper.SetInputData(self.mesh)
        self.wire.set_mesh(self.wire_mesh)
        delta = self.payload.compose(self.base_pose.inverse())
        self.actor.SetUserMatrix(_matrix(delta))
        self.apply_appearance()
        shown = set(self.window.current_visible_body_ids())
        self.actor.SetVisibility(bool(set(self.affected_ids).intersection(shown)))
        self.updates += 1
        self.window.clear_body_highlight(render=False)
        self.window.viewport.update_clipping()
        self.window.viewport.GetRenderWindow().Render()
        self._state('valid', 'Rigid display preview; exact solid validation occurs on Apply.')
        return True


class BodyTransformDialog(HousingDialog):
    """Precise single-body transforms with one deliberately selected axis."""
    def __init__(self, window, identifier, *, feature=None):
        super().__init__(window, 'Move / Rotate Body')
        self.setObjectName('bodyTransformDialog')
        self.feature = feature
        self.owner = window.document.body_identity(identifier)
        self.source_id = feature.parameters.target_id if feature else identifier
        self.base_pose = window.document.body_pose(self.source_id)
        self.initial_pose = window.document.body_initial_pose(identifier)
        self._syncing = False
        self.anchor_pose = feature.parameters.pose if feature else self.base_pose
        self._applying = False
        self.feedback.setText('Move the defined body origin. World/local axes remain independent of the camera.')
        self.body_label = QLabel(window.body_label(identifier))
        self.form.addRow('Body', self.body_label)
        self.origin_readout = QLabel()
        self.origin_readout.setObjectName('bodyOriginReadout')
        self.form.addRow('Defined origin · world', self.origin_readout)
        self._position_mode_key = 'relative'
        self.positioning = QComboBox()
        self.positioning.addItem('Relative displacement', 'relative')
        self.positioning.addItem('Absolute world position', 'absolute')
        self.form.addRow('Position', self.positioning)
        self.space = QComboBox()
        self.space.addItem('World axes', 'world')
        self.space.addItem('Body-local axes', 'local')
        self.space.setToolTip('Local translation and rotation use the committed body frame. Absolute position is always world XYZ.')
        self.form.addRow('Axes', self.space)
        for index, axis in enumerate('XYZ'):
            self.number('t'+axis, axis, 0)
        self.rotation_axis = QComboBox()
        for axis in 'XYZ':
            self.rotation_axis.addItem(axis, axis)
        self.form.addRow('Rotate about', self.rotation_axis)
        self.number('angle', 'Signed rotation increment', 0, -360, 360, True)
        self.angle_slider = QSlider(Qt.Horizontal)
        self.angle_slider.setRange(-360, 360)
        self.angle_slider.setPageStep(15)
        self.angle_slider.setAccessibleName('Interactive body rotation angle')
        self.angle_slider.setToolTip('Slider uses whole degrees; the numerical field retains fractional degrees.')
        self.form.addRow('Drag angle', self.angle_slider)
        self.pivot = QComboBox()
        self.pivot.addItem('Defined body origin', 'body')
        self.pivot.addItem('World origin', 'world')
        self.pivot.addItem('Geometric center', 'center')
        self.form.addRow('Rotation pivot', self.pivot)
        self.convention = QLabel('Positive angles follow the right-hand rule. Apply successive rotations in the intended order; each is retained exactly in history.')
        self.convention.setWordWrap(True)
        self.form.addRow(self.convention)
        self.recovery = QWidget()
        row = QHBoxLayout(self.recovery)
        row.setContentsMargins(0, 0, 0, 0)
        for key, text, callback in (
                ('world_origin', 'Return to World Origin', self.world_origin),
                ('reset_orientation', 'Reset Orientation', self.reset_orientation),
                ('reset_transform', 'Reset Transform', self.reset_transform),
                ('frame_body', 'Frame Body', self.frame_body)):
            button = QPushButton(text)
            button.setObjectName(key)
            button.clicked.connect(callback)
            setattr(self, key+'_button', button)
            row.addWidget(button)
        self.form.addRow(self.recovery)
        self.positions = QListWidget()
        self.positions.setObjectName('savedPositions')
        self.positions.setMaximumHeight(105)
        self.form.addRow('Saved Positions', self.positions)
        self.position_name = QLineEdit()
        self.position_name.setPlaceholderText('Optional name for a new position')
        self.position_name.setObjectName('savedPositionName')
        self.form.addRow('Position name', self.position_name)
        self.position_buttons = QWidget()
        row = QGridLayout(self.position_buttons)
        row.setContentsMargins(0, 0, 0, 0)
        for key, text, callback in (
                ('set_origin', 'Set Origin / Add', self.set_origin),
                ('update_origin', 'Update Origin', self.update_origin),
                ('rename_origin', 'Rename Origin', self.rename_origin),
                ('delete_origin', 'Delete Origin', self.delete_origin)):
            button = QPushButton(text)
            button.setObjectName(key)
            button.clicked.connect(callback)
            setattr(self, key+'_button', button)
            index = row.count()
            row.addWidget(button, index // 2, index % 2)
        self.form.addRow(self.position_buttons)
        self.recall_mode = QComboBox()
        for text, value in (('Position and orientation', 'both'),
                            ('Position only', 'position'), ('Orientation only', 'orientation')):
            self.recall_mode.addItem(text, value)
        recall = QWidget()
        row = QHBoxLayout(recall)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.recall_mode)
        self.return_origin_button = QPushButton('Return to Origin')
        self.return_origin_button.clicked.connect(self.return_origin)
        row.addWidget(self.return_origin_button)
        self.form.addRow(recall)
        self.saved_hint = QLabel('Saved-position buttons act immediately and support Undo. Set/Update capture the committed pose; apply pending movement first. Recall moves the existing body. Cancel discards only the pending preview.')
        self.saved_hint.setWordWrap(True)
        self.form.addRow(self.saved_hint)
        self.center = (0., 0., 0.)
        self.live_preview = None
        self.handles = None
        self.positions.currentItemChanged.connect(self._position_selected)
        self.positioning.currentIndexChanged.connect(self._position_mode)
        self.space.currentIndexChanged.connect(self._changed)
        self.rotation_axis.currentIndexChanged.connect(self._changed)
        self.pivot.currentIndexChanged.connect(self._changed)
        for field in self.fields.values():
            field.valueChanged.connect(self._changed)
        self.fields['angle'].valueChanged.connect(self._angle_changed)
        self.angle_slider.valueChanged.connect(self._slider_changed)
        self.finished.connect(self._finished)
        if feature:
            self.positioning.setCurrentIndex(self.positioning.findData('absolute'))
        self._reset_fields()
        self._load_positions()
        window.body_transform_dialog = self
        self.present()
        self._make_preview()
        self._changed()

    def _translation_pose(self, mode=None):
        values = tuple(self.fields['t'+axis].value() for axis in 'XYZ')
        values = tuple(self._exact_input[i] if values[i] == self._shown_position[i] else values[i]
                       for i in range(3))
        mode = self.positioning.currentData() if mode is None else mode
        if mode == 'absolute':
            return self.anchor_pose.with_position(values)
        return self.anchor_pose.translated(values, space=self.space.currentData())

    def desired_pose(self):
        pose = self._translation_pose()
        angle = self.fields['angle'].value()
        if angle:
            if self.pivot.currentData() == 'world':
                pivot = (0., 0., 0.)
            elif self.pivot.currentData() == 'center':
                # The cached centroid belongs to the source solid at base_pose.
                # Edits and recovery controls can change its orientation as well
                # as position before this additional rotation is applied.
                pivot = pose.compose(self.base_pose.inverse()).point(self.center)
            else:
                pivot = pose.translation
            pose = pose.rotated(self.rotation_axis.currentData(), angle, pivot=pivot, space=self.space.currentData())
        return pose

    def _make_preview(self):
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(self.window.document.solid_shapes[self.source_id], props)
        center = props.CentreOfMass()
        self.center = (center.X(), center.Y(), center.Z())
        current = _current_body(self.window.document, self.owner)
        self.live_preview = RigidPreview(self.window, self.source_id, self.base_pose, (current,))
        self.live_preview.stateChanged.connect(lambda state, message: self.feedback.setText(message))
        self._install_handles()

    def _install_handles(self):
        from hero_cad.ui.direct_manipulation import AxisHandles
        self.handles = AxisHandles(self.window.viewport, self._handle_drag,
                                   numeric=self._numeric_entry, cancel=self.reject, parent=self)
        self._drag_start = None
        self._active_axis = 0

    def _handle_drag(self, index, value, phase):
        self._active_axis = index
        field = self.fields['t'+'XYZ'[index]]
        if phase == 'press':
            self._drag_start = field.value()
            return
        if self._drag_start is not None:
            field.setValue(self._drag_start+value)
        if phase == 'release':
            self._drag_start = None

    def _numeric_entry(self, text=''):
        self._active_axis = getattr(self.handles, 'active_index', self._active_axis)
        field = self.fields['t'+'XYZ'[self._active_axis]]
        self.raise_()
        self.activateWindow()
        field.setFocus(Qt.ShortcutFocusReason)
        field.selectAll()
        if text:
            field.lineEdit().setText(text)

    def _update_handles(self, pose):
        if self.handles is None:
            return
        from hero_cad.transforms import RigidPose
        axes = tuple(tuple(1. if i==j else 0. for i in range(3)) for j in range(3))
        if self.positioning.currentData() == 'relative' and self.space.currentData() == 'local':
            axes = tuple(self.anchor_pose.vector(a) for a in axes)
        if self.pivot.currentData() == 'world' and self.fields['angle'].value():
            rotation = RigidPose(rotation=pose.rotation).compose(
                RigidPose(rotation=self.anchor_pose.rotation).inverse())
            axes = tuple(rotation.vector(a) for a in axes)
        self.handles.set_handles(pose.translation, axes, (0., 0., 0.))

    def _reset_fields(self):
        self._syncing = True
        try:
            values = self.anchor_pose.translation if self.positioning.currentData() == 'absolute' else (0., 0., 0.)
            for axis, value in zip('XYZ', values):
                self.fields['t'+axis].setValue(value)
            self._shown_position = tuple(self.fields['t'+axis].value() for axis in 'XYZ')
            self._exact_input = tuple(values)
            self._position_mode_key = self.positioning.currentData()
            self.fields['angle'].setValue(0)
            self.angle_slider.setValue(0)
        finally:
            self._syncing = False

    def _position_mode(self):
        if self._syncing:
            return
        if not hasattr(self, '_shown_position'):
            self._reset_fields()
            return
        translated = self._translation_pose(self._position_mode_key)
        if self.positioning.currentData() == 'absolute':
            values = translated.translation
        else:
            values = tuple(a-b for a,b in zip(translated.translation,self.anchor_pose.translation))
            if self.space.currentData() == 'local':
                values = self.anchor_pose.inverse().vector(values)
        self._syncing = True
        try:
            for axis,value in zip('XYZ',values):
                self.fields['t'+axis].setValue(value)
            self._shown_position = tuple(self.fields['t'+axis].value() for axis in 'XYZ')
            self._exact_input = tuple(values)
            self._position_mode_key = self.positioning.currentData()
        finally:
            self._syncing = False
        self._changed()

    def _angle_changed(self, value):
        if self._syncing:
            return
        with QSignalBlocker(self.angle_slider):
            self.angle_slider.setValue(round(value))

    def _slider_changed(self, value):
        if self._syncing:
            return
        self.fields['angle'].setValue(value)

    def _changed(self, *unused, preserve_forced=False):
        if self._syncing or self.live_preview is None:
            return
        try:
            pose = self.desired_pose()
            from hero_cad.transforms import TransformParameters
            TransformParameters(self.source_id, pose)  # Validate bounds without evaluating geometry.
            self._last_pose = pose
            self.origin_readout.setText(' / '.join(f'{a}={v:.12g} mm' for a,v in zip('XYZ',pose.translation)))
            self.live_preview.request(pose)
            self._update_handles(pose)
            pending = pose != self.window.document.body_pose(_current_body(self.window.document, self.owner))
            self.apply_button.setEnabled(pending)
            self.set_origin_button.setEnabled(not pending and self.feature is None)
            self.update_origin_button.setEnabled(not pending and self.positions.currentItem() is not None and self.feature is None)
        except (ValueError, TypeError) as error:
            self.live_preview.clear_display()
            self.live_preview._state('invalid', str(error))
            if self.handles is not None:
                self.handles.hide()
            self.feedback.setText(str(error))
            self.apply_button.setEnabled(False)

    def _set_pose(self, pose):
        self.anchor_pose = pose
        self._reset_fields()
        self._changed()

    def world_origin(self):
        self._set_pose(self.desired_pose().with_position((0., 0., 0.)))

    def reset_orientation(self):
        from hero_cad.transforms import RigidPose
        self._set_pose(RigidPose(self.desired_pose().translation, self.initial_pose.rotation))

    def reset_transform(self):
        self._set_pose(self.initial_pose)

    def frame_body(self):
        if self.live_preview and self.live_preview.actor.GetVisibility():
            bounds = self.live_preview.actor.GetBounds()
        else:
            bounds = self.live_preview.actor.GetBounds() if self.live_preview else None
        if bounds and all(isfinite(v) for v in bounds) and bounds[0] <= bounds[1]:
            renderer = self.window.viewport.renderer
            renderer.ResetCamera(bounds)
            renderer.ResetCameraClippingRange(bounds)
            self.window.viewport.GetRenderWindow().Render()

    def _position_selected(self, current, previous=None):
        self.position_name.setText(current.text() if current else '')
        enabled = current is not None and self.feature is None
        self.update_origin_button.setEnabled(enabled)
        self.rename_origin_button.setEnabled(enabled)
        self.delete_origin_button.setEnabled(enabled)
        self.return_origin_button.setEnabled(enabled)
        if self.live_preview:
            self._changed(preserve_forced=True)

    def _load_positions(self, selected=None):
        with QSignalBlocker(self.positions):
            self.positions.clear()
            for position in self.window.document.saved_positions(self.owner):
                item = QListWidgetItem(position.name)
                item.setData(Qt.UserRole, position.id)
                self.positions.addItem(item)
                if position.id == selected:
                    self.positions.setCurrentItem(item)
        self._position_selected(self.positions.currentItem())

    def _selected_position(self):
        item = self.positions.currentItem()
        if item is None:
            raise ValueError('Select a saved position.')
        return item.data(Qt.UserRole)

    def _document_edit(self, callback, *, geometry=False):
        self._applying = True
        self._dispose_preview()
        try:
            result = self.window.edit_document(callback, fit=False, reuse_unchanged_solids=not geometry)
            self.window.refresh(reuse_unchanged_solids=not geometry)
            current = _current_body(self.window.document, self.owner)
            self.source_id = current
            self.base_pose = self.window.document.body_pose(current)
            self.initial_pose = self.window.document.body_initial_pose(current)
            if geometry:
                self.anchor_pose = self.base_pose
                self._reset_fields()
            self._load_positions(result if not geometry else None)
            self._make_preview()
            self._changed()
            return result
        except Exception as error:
            if self.live_preview is None:
                self._make_preview()
                self._changed()
            self.feedback.setText(str(error))
            return False
        finally:
            self._applying = False

    def set_origin(self):
        name = self.position_name.text().strip() or None
        selected = self.positions.currentItem()
        if selected is not None and name == selected.text():
            # The name field also edits the selected saved entry. Its autofilled
            # label must not turn Add into another explicit copy of that name.
            name = None
        return self._document_edit(lambda d: d.set_saved_position(self.owner, name=name))

    def update_origin(self):
        try:
            position = self._selected_position()
        except ValueError as error:
            self.feedback.setText(str(error)); return False
        return self._document_edit(lambda d: d.set_saved_position(self.owner, position_id=position))

    def rename_origin(self):
        try:
            position = self._selected_position()
        except ValueError as error:
            self.feedback.setText(str(error)); return False
        return self._document_edit(lambda d: d.rename_saved_position(self.owner, position, self.position_name.text()))

    def delete_origin(self):
        try:
            position = self._selected_position()
        except ValueError as error:
            self.feedback.setText(str(error)); return False
        return self._document_edit(lambda d: d.delete_saved_position(self.owner, position))

    def return_origin(self):
        try:
            position = self._selected_position()
        except ValueError as error:
            self.feedback.setText(str(error)); return False
        mode = self.recall_mode.currentData()
        return self._document_edit(lambda d: d.recall_saved_position(self.owner, position, mode=mode), geometry=True)

    def _apply(self):
        from hero_cad.transforms import TransformParameters
        try:
            pose = self.desired_pose()
            if not self.live_preview.current():
                raise ValueError('Document changed; reopen Move / Rotate.')
            self._dispose_preview()
            if self.feature:
                value = replace(self.feature, parameters=TransformParameters(self.source_id, pose))
                callback = lambda d: (d.replace_feature(value), value.id)[1]
            else:
                callback = lambda d: d.transform_body(self.owner, pose)
            result = self.window.edit_document(callback, fit=False)
            self.window.browser_key = ('body', result)
            self.window.entity_context = None
            self.window.refresh(fit=False)
        except Exception as error:
            if self.live_preview is None:
                self._make_preview()
                self._changed(preserve_forced=True)
            self.feedback.setText(str(error))
            return False
        self.accept()
        return True

    def _dispose_preview(self):
        if self.handles is not None:
            self.handles.dispose()
            self.handles = None
        preview, self.live_preview = self.live_preview, None
        if preview is not None:
            preview.cancel(render=False)

    def _finished(self, result):
        self._dispose_preview()
        if getattr(self.window, 'body_transform_dialog', None) is self:
            self.window.body_transform_dialog = None


def move(window, identifier=None, *, feature=None):
    try:
        if window.viewport.sketch.active_id:
            raise ValueError('Finish sketch editing before moving a body.')
        if identifier is None:
            if feature:
                identifier = feature.id
            else:
                selected = window.selected_body_ids()
                if len(selected) != 1:
                    raise ValueError('Select exactly one current body to Move / Rotate.')
                identifier = selected[0]
        return BodyTransformDialog(window, identifier, feature=feature)
    except (ValueError, KeyError) as error:
        window.statusBar().showMessage(str(error), 6000)
        return None


def install(window):
    action = QAction('Move / Rotate Body…', window)
    action.setIconText('Move / Rotate')
    action.setObjectName('moveBodyAction')
    action.triggered.connect(lambda checked=False: move(window))
    window.move_body_action = action
    window.model_menu.addAction(action)
    return action


def update_actions(window):
    action = getattr(window, 'move_body_action', None)
    if action is None:
        return
    enabled = not window.viewport.sketch.active_id and len(window.selected_body_ids()) == 1
    action.setEnabled(enabled)
    action.setToolTip('Move or rotate one named current body with exact world/local controls.' if enabled
                      else 'Finish sketch editing and select one current body.')
