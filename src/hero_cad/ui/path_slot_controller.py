"""Create and edit centered, full-width slots from selected sketch paths."""
from dataclasses import replace
from math import atan2, degrees, dist, isfinite

from PySide6.QtCore import QEvent, QObject, QPoint, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit,
    QPushButton, QVBoxLayout,
)

from hero_cad.path_slot import PathSlot, boundaries, chain_ids
from hero_cad.sketch import Arc, Line
from hero_cad.ui.curve_display import display_points, segment_count
from hero_cad.ui.display_geometry import paths_mesh
from hero_cad.ui.model_references import ReferenceLine
from hero_cad.ui.operation_appearance import INLINE_STYLE


def path_distance(point, entity):
    """Distance to a finite analytic segment in the sketch's own frame."""
    if isinstance(entity, Line):
        projected = ReferenceLine(*entity.points).nearest(point, lambda p: p)
        return dist(point, projected) if projected else min(dist(point, p) for p in entity.points)
    angle = degrees(atan2(point[1] - entity.y, point[0] - entity.x))
    if ((angle - entity.start) * (1 if entity.sweep > 0 else -1)) % 360 <= abs(entity.sweep):
        return abs(dist(point, (entity.x, entity.y)) - entity.radius)
    return min(dist(point, p) for p in entity.endpoints)


class PathSlotController(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.viewport = window.viewport
        self.active = self._applying = False
        self.consume_release = None
        self.action = QAction('Path Slot…', window)
        self.action.setToolTip('Select lines/arcs or double-click a chain, then set the full width. '
                               'Select an existing centerline to edit its slot.')
        window.sketch_toolbar.addAction(self.action)
        window.model_menu.addAction(self.action)
        window.commands.register('sketch.path_slot', self.action, contexts=('sketch',))
        self.action.triggered.connect(self.start)
        self.viewport.installEventFilter(self)
        self.viewport.toolChanged.connect(self.tool_changed)
        self.tool_changed()
        self.mapper, self.actor = self.viewport.add_actor((.65, .95, .7))
        self.mapper.SetInputData(paths_mesh([]))
        self.actor.GetProperty().LightingOff()
        self.actor.GetProperty().SetLineWidth(2.)
        self.actor.VisibilityOff()
        self.actor.UseBoundsOff()
        self.actor.PickableOff()
        self.viewport.sketch_foreground(self.actor, True)

        self.dialog = QDialog(window, Qt.Tool)
        self.dialog.setWindowTitle('Path Slot')
        self.dialog.setStyleSheet(INLINE_STYLE)
        layout = QVBoxLayout(self.dialog)
        self.instructions = QLabel()
        self.instructions.setWordWrap(True)
        layout.addWidget(self.instructions)
        form = QFormLayout()
        self.width = QLineEdit()
        self.width.installEventFilter(self)
        self.width.textEdited.connect(self.numeric_changed)
        form.addRow('Full width · mm', self.width)
        self.cap = QComboBox()
        self.cap.addItem('Rounded', 'round')
        self.cap.addItem('Flat', 'flat')
        self.cap.currentIndexChanged.connect(self.preview)
        form.addRow('End caps', self.cap)
        layout.addLayout(form)
        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        cursor = QPushButton('Use Cursor Width')
        cursor.clicked.connect(self.use_cursor)
        layout.addWidget(cursor)
        self.remove = QPushButton('Remove Slot · Keep Construction Path')
        self.remove.clicked.connect(lambda: self.commit(remove=True))
        layout.addWidget(self.remove)
        buttons = QDialogButtonBox(QDialogButtonBox.Apply | QDialogButtonBox.Cancel)
        self.apply = buttons.button(QDialogButtonBox.Apply)
        self.apply.clicked.connect(self.commit)
        buttons.rejected.connect(self.cancel)
        self.dialog.rejected.connect(self.cancel)
        layout.addWidget(buttons)
        self.dialog.setFixedWidth(350)

    def tool_changed(self, *_):
        self.action.setEnabled(bool(self.viewport.sketch.active_id))
        self.cancel()

    def select_chain(self, event):
        sketch = self.viewport.sketch
        hit = sketch.hit(*self.viewport.display_position(event))
        if not hit:
            return False
        entities = sketch.feature.parameters.entities
        if not any(e.id == hit[1] and isinstance(e, (Arc, Line)) for e in entities):
            return False
        try:
            sketch.entity_ids = set(chain_ids(entities, hit[1]))
            sketch.select_entity(hit[1])
            self.viewport.sketchEntityPicked.emit(hit)
            self.window.statusBar().showMessage(
                f'{len(sketch.entity_ids)} connected segments selected · choose Path Slot to set width', 5000)
        except ValueError as error:
            self.window.statusBar().showMessage(str(error), 6000)
        self.consume_release = Qt.LeftButton
        return True

    def start(self):
        sketch = self.viewport.sketch
        if not sketch.feature:
            return
        if self.window.has_pending_edits() and not self.window.apply_dimensions():
            return
        selected = sketch.entity_ids
        params = sketch.feature.parameters
        self.sources = tuple(e for e in params.entities if e.id in selected)
        if not self.sources or not all(isinstance(e, (Arc, Line)) for e in self.sources):
            self.window.statusBar().showMessage(
                'Select lines or arcs in a sketch first. Double-click one to acquire a connected chain.', 7000)
            return
        existing = [s for s in params.path_slots if selected.intersection(s.source_ids)]
        if len(existing) > 1 or (existing and not selected.issubset(existing[0].source_ids)):
            self.window.statusBar().showMessage('Select a single existing slot or an unused path.', 7000)
            return
        try:
            self.slot = existing[0] if existing else PathSlot(tuple(e.id for e in self.sources), 2.)
        except ValueError as error:
            self.window.statusBar().showMessage(str(error), 6000)
            return
        self.window.activate_tool('select')
        if existing:
            self.sources = tuple(e for e in params.entities if e.id in self.slot.source_ids)
        self.instructions.setText(
            f'{len(self.sources)} segments · centered with rounded corners. ' +
            ('Editing the existing slot. ' if existing else
             'Apply converts these segments to construction, replacing their profile contribution. ') +
            'Move or drag to set full width, click or release to commit. Tab for exact entry.')
        self.remove.setVisible(bool(existing))
        self.width.setText(str(self.slot.width))
        self.cap.setCurrentIndex(self.cap.findData(self.slot.cap))
        self.baseline = self.window.document.features
        self.sketch_id = sketch.active_id
        self.numeric = bool(existing)
        self.active = True
        self.dragging = False
        self.dialog.adjustSize()
        self.dialog.move(self.viewport.mapToGlobal(QPoint(12, 36)))
        self.dialog.show()
        self.window.activateWindow()
        self.viewport.setFocus()
        self.preview()

    def use_cursor(self):
        self.numeric = False
        self.window.activateWindow()
        self.viewport.setFocus()

    def numeric_changed(self):
        self.numeric = True
        self.preview()

    def preview(self, *_):
        if not self.active:
            return
        sketch = self.viewport.sketch
        if sketch.active_id != self.sketch_id or self.window.document.features is not self.baseline:
            self.cancel()
            return
        try:
            value = float(self.width.text())
            if not isfinite(value) or value <= 0:
                raise ValueError('Enter a positive finite full width.')
            candidate = replace(self.slot, width=value, cap=self.cap.currentData())
            params = sketch.feature.parameters
            outline = boundaries(candidate, self.sources)
            mesh = paths_mesh(tuple(params.frame.to_world(p) for p in display_points(
                edge, segment_count(edge, sketch.pixels_per_mm))) for edge in outline)
            self.mapper.SetInputData(mesh)
            self.actor.GetProperty().SetColor(*sketch.preview_actor.GetProperty().GetColor())
            self.actor.VisibilityOn()
            self.apply.setEnabled(True)
            self.feedback.setText('Exact width · Enter to apply' if self.numeric else 'Cursor width · Tab for exact entry')
            self.slot = candidate
        except (ValueError, OverflowError) as error:
            self.feedback.setText(str(error))
            self.actor.VisibilityOff()
            self.apply.setEnabled(False)
        self.viewport.GetRenderWindow().Render()

    def move(self, event):
        if self.numeric:
            return
        point = self.viewport.sketch.point_at(*self.viewport.display_position(event))
        if point is None:
            self.width.clear()
        else:
            self.width.setText(str(2 * min(path_distance(point, e) for e in self.sources)))
        self.preview()

    def commit(self, *_args, remove=False):
        if not self.active or not (remove or self.apply.isEnabled()):
            return
        if (self.viewport.sketch.active_id != self.sketch_id
                or self.window.document.features is not self.baseline):
            self.cancel()
            self.window.statusBar().showMessage('Sketch changed. Start Path Slot again.', 6000)
            return
        try:
            self._applying = True
            self.window.edit_document(
                lambda d: d.remove_path_slot(self.sketch_id, self.slot.id) if remove
                else d.set_path_slot(self.sketch_id, self.slot))
        except Exception as error:
            self.feedback.setText(str(error))
            return
        finally:
            self._applying = False
        self.cancel()
        self.window.refresh(reuse_unchanged_solids=True)

    def cancel(self, *_):
        if not self.active or self._applying:
            return
        self.active = False
        self.dialog.hide()
        self.actor.VisibilityOff()
        self.viewport.GetRenderWindow().Render()

    def eventFilter(self, watched, event):
        kind = event.type()
        if watched is self.viewport:
            if kind == QEvent.MouseButtonPress:
                self.consume_release = None
            if kind == QEvent.MouseButtonRelease and event.button() == self.consume_release:
                self.consume_release = None
                return True
            sketch = self.viewport.sketch
            if (kind == QEvent.MouseButtonDblClick and event.button() == Qt.LeftButton
                    and not event.modifiers() and not self.active and sketch.feature
                    and sketch.controller.name == 'select' and not self.viewport.profiles.active
                    and not self.viewport.operation_is_active()
                    and not getattr(getattr(self.window, 'dimensions', None), 'active', False)):
                return self.select_chain(event)
        if not self.active:
            return False
        if kind == QEvent.KeyPress:
            if event.key() == Qt.Key_Escape:
                self.cancel()
                return True
            if event.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.commit()
                return True
            if watched is self.viewport:
                typed = event.text()
                if event.key() == Qt.Key_Tab or (typed and typed in '0123456789+.'):
                    self.numeric = True
                    self.dialog.activateWindow()
                    self.width.setFocus()
                    self.width.selectAll()
                    if event.key() != Qt.Key_Tab:
                        self.width.setText(typed)
                        self.preview()
                    return True
        if watched is not self.viewport:
            return False
        if kind == QEvent.MouseButtonPress:
            if event.button() == Qt.RightButton and not event.modifiers():
                self.consume_release = Qt.RightButton
                self.cancel()
                return True
            if event.button() == Qt.LeftButton:
                self.dragging = True
                self.move(event)
                return True
        if kind == QEvent.MouseMove and (self.dragging or not event.buttons()):
            self.move(event)
            return True
        if kind == QEvent.MouseButtonRelease and self.dragging and event.button() == Qt.LeftButton:
            self.dragging = False
            self.move(event)
            self.commit()
            return True
        return False
