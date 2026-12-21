"""Application-local sketch clipboard and transient, exact planar placement.

Only immutable parameter entities enter the clipboard. VTK polylines are visual
feedback; the ordinary candidate/add_entities transaction builds analytic geometry
when the group is committed. Pointer placement uses SketchView's shared resolver.
"""
import re

from PySide6.QtCore import QObject, QEvent, Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFormLayout, QLabel,
    QLineEdit, QPushButton, QVBoxLayout,
)

from hero_cad.sketch_copy import copy_anchor, translated_entities, internal_records, paste_records
from hero_cad.ui.curve_display import dashed_paths, display_points, segment_count
from hero_cad.ui.display_geometry import paths_mesh
from hero_cad.ui.operation_appearance import INLINE_STYLE
from hero_cad.ui.shortcut_config import editing_text

_NUMBER = re.compile(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?')


class PastePlacementDialog(QDialog):
    """Small modeless exact-translation control; no geometry lives in widgets."""
    def __init__(self, controller):
        super().__init__(controller.window, Qt.Tool)
        self.controller = controller
        self.setObjectName('sketchPastePlacement')
        self.setWindowTitle('Paste Sketch Geometry')
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(INLINE_STYLE)
        layout = QVBoxLayout(self)
        self.help = QLabel('Move the group, then click to place.\nTab/type for exact local translation; Esc or right-click cancels.')
        self.help.setWordWrap(True)
        layout.addWidget(self.help)
        form = QFormLayout()
        self.du, self.dv = QLineEdit('0'), QLineEdit('0')
        self.du.setObjectName('pasteTranslationU')
        self.dv.setObjectName('pasteTranslationV')
        form.addRow('Translation U · mm', self.du)
        form.addRow('Translation V · mm', self.dv)
        layout.addLayout(form)
        for field in (self.du, self.dv):
            field.textEdited.connect(controller.numeric_changed)
            field.installEventFilter(controller)
        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        self.cursor_button = QPushButton('Use Cursor Placement')
        self.cursor_button.clicked.connect(controller.use_cursor)
        layout.addWidget(self.cursor_button)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Apply | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Apply).clicked.connect(controller.commit)
        self.buttons.rejected.connect(controller.cancel)
        layout.addWidget(self.buttons)
        self.setMinimumWidth(320)
        self.rejected.connect(controller.cancel)


class SketchClipboardController(QObject):
    """One application's parameter clipboard, with one temporary placement."""
    changed = Signal()

    def __init__(self, window):
        super().__init__(window)
        self.window, self.viewport = window, window.viewport
        self.contents = ()
        self.records = (), ()
        self.active = False
        self._applying = False
        self._numeric = False
        self._navigation = False
        self._translation = (0., 0.)
        self._preview_key = None
        self.dialog = PastePlacementDialog(self)
        self.mapper, self.actor = self.viewport.add_actor((.65, .95, .7))
        self.mapper.SetInputData(paths_mesh([]))
        self.actor.GetProperty().LightingOff()
        self.actor.GetProperty().SetLineWidth(2.)
        self.actor.PickableOff()
        self.actor.UseBoundsOff()
        self.actor.VisibilityOff()
        self.viewport.sketch_foreground(self.actor, True)
        self.viewport.installEventFilter(self)
        self._observer = self.viewport.GetRenderWindow().AddObserver('StartEvent', self._prepare_display)
        self.viewport.toolChanged.connect(self._tool_changed)

    @property
    def selection_eligible(self):
        sketch = self.viewport.sketch
        return bool(sketch.active_id and sketch.feature is not None
                    and sketch.entity_ids.intersection(e.id for e in sketch.feature.parameters.entities))

    @property
    def available(self):
        return bool(self.contents and self.viewport.sketch.active_id and self.viewport.sketch.feature is not None)

    def _input_available(self):
        return not editing_text(QApplication.focusWidget())

    def copy(self):
        if not self._input_available() or not self.selection_eligible:
            return False
        sketch = self.viewport.sketch
        try:
            self.records = internal_records(sketch.feature.parameters, sketch.entity_ids)
        except ValueError as error:
            self.window.statusBar().showMessage(str(error), 6000)
            return False
        self.contents = tuple(e for e in sketch.feature.parameters.entities if e.id in sketch.entity_ids)
        copy_anchor(self.contents)
        self.window.statusBar().showMessage(f'Copied {len(self.contents)} sketch entity/entities. Copies are independent.', 5000)
        self.changed.emit()
        return True

    def duplicate(self):
        if not self.copy():
            return False
        return self.paste()

    def _destination(self):
        sketch = self.viewport.sketch
        if sketch.active_id is None or sketch.feature is None:
            raise ValueError('Enter a sketch before pasting geometry.')
        if not self.contents:
            raise ValueError('Copy sketch geometry first.')
        if len(sketch.feature.parameters.entities)+len(self.contents) > 10000:
            raise ValueError('Pasting would exceed the sketch limit of 10000 entities.')
        return sketch.active_id, sketch.feature.parameters.frame

    def paste_in_place(self):
        if not self._input_available():
            return False
        try:
            identifier, _ = self._destination()
            entities = translated_entities(self.contents)
            self.cancel(render=False)
            self._applying = True
            self.window.edit_document(lambda document: paste_records(
                document, identifier, self.contents, entities, self.records, (0., 0.)), reuse_unchanged_solids=True)
            self._select_pasted(identifier, entities)
            return True
        except Exception as error:
            self.window.statusBar().showMessage(str(error), 6000)
            return False
        finally:
            self._applying = False

    def paste(self):
        if not self._input_available():
            return False
        try:
            identifier, frame = self._destination()
        except ValueError as error:
            self.window.statusBar().showMessage(str(error), 6000)
            return False
        self.cancel(render=False)
        self.window.clear_operation_preview()
        # Entering another operation replaces an unfinished construction gesture.
        self.viewport.sketch.set_tool('select')
        self.viewport.dimensions.reset()
        self.viewport.profiles.clear()
        self.sketch_id, self.frame = identifier, frame
        self.document, self.baseline = self.window.document, self.window.document.features
        self.source = self.contents
        self.source_records = self.records
        from hero_cad.path_slot import boundaries
        self.outlines = tuple(e for s in self.records[1] for e in boundaries(s, self.source))
        self.anchor = copy_anchor(self.source)
        self._translation, self._numeric, self._navigation = (0., 0.), False, False
        self._preview_key = None
        self.active = True
        self._set_fields()
        self.dialog.feedback.setText('Preview only · no geometry committed')
        self.dialog.buttons.button(QDialogButtonBox.Apply).setEnabled(True)
        self.dialog.show()
        self.dialog.raise_()
        self.window.activateWindow()
        self.viewport.setFocus(Qt.OtherFocusReason)
        self._prepare_display()
        self.viewport.GetRenderWindow().Render()
        self.changed.emit()
        return True

    def _set_fields(self):
        self.dialog.du.setText(format(self._translation[0], '.15g'))
        self.dialog.dv.setText(format(self._translation[1], '.15g'))

    def _current_destination(self):
        return (self.window.document is self.document and self.window.document.features is self.baseline
                and self.viewport.sketch.active_id == self.sketch_id
                and self.viewport.sketch.feature is not None
                and self.viewport.sketch.feature.parameters.frame == self.frame)

    def _prepare_display(self, *_):
        if not self.active:
            return
        if not self._current_destination():
            self.cancel(render=False)
            return
        entities = translated_entities(self.source + self.outlines, *self._translation, fresh_ids=False)
        ppm = self.viewport.sketch.pixels_per_mm
        counts = tuple(segment_count(entity, ppm) for entity in entities)
        dash_band = round(ppm, 6) if any(e.construction for e in entities) else None
        key = (self.source, self._translation, self.frame, counts, dash_band)
        if key != self._preview_key:
            paths = []
            for entity, count in zip(entities, counts):
                path = tuple(self.frame.to_world(p) for p in display_points(entity, count))
                paths.extend(dashed_paths(path, ppm) if entity.construction else [path])
            self.mapper.SetInputData(paths_mesh(paths))
            self._preview_key = key
        style = self.viewport.sketch.preview_actor.GetProperty()
        self.actor.GetProperty().SetColor(*style.GetColor())
        self.actor.GetProperty().SetLineWidth(max(1., style.GetLineWidth()))
        self.actor.GetProperty().SetOpacity(style.GetOpacity())
        self.actor.VisibilityOn()

    def _move(self, event):
        """Return whether this event identifies a valid placement.

        A retained preview is not evidence of a current ray/plane acquisition.
        Explicit numerical translation, however, does not depend on the camera.
        """
        if self._numeric:
            return self.dialog.buttons.button(QDialogButtonBox.Apply).isEnabled()
        x, y = self.viewport.display_position(event)
        sketch = self.viewport.sketch
        local = sketch.point_at(x, y)
        if local is None:
            sketch.clear_snap()
            self.dialog.feedback.setText('No unique sketch-plane intersection. Change the view or enter an exact translation.')
            self.dialog.buttons.button(QDialogButtonBox.Apply).setEnabled(False)
            return False
        sketch.guides.update()
        acquired = sketch.acquire(local, x, y)
        sketch.snap_result = acquired
        sketch.show_snap(self.frame)
        translation = tuple(acquired.point[i]-self.anchor[i] for i in range(2))
        try:
            translated_entities(self.source + self.outlines, *translation, fresh_ids=False)
        except ValueError as error:
            self.dialog.feedback.setText(str(error))
            self.dialog.buttons.button(QDialogButtonBox.Apply).setEnabled(False)
            return False
        self._translation = translation
        self.dialog.buttons.button(QDialogButtonBox.Apply).setEnabled(True)
        self.dialog.feedback.setText('Anchor: '+acquired.target+' · click to place')
        self._set_fields()
        self._prepare_display()
        self.viewport.GetRenderWindow().Render()
        return True

    def numeric_changed(self, *_):
        if not self.active:
            return
        self._numeric = True
        self.viewport.sketch.clear_snap()
        try:
            text = (self.dialog.du.text().strip(), self.dialog.dv.text().strip())
            if not all(_NUMBER.fullmatch(t) for t in text):
                raise ValueError('Enter finite signed U and V translation values in millimetres.')
            translation = tuple(float(t) for t in text)
            translated_entities(self.source + self.outlines, *translation, fresh_ids=False)
        except ValueError as error:
            self.dialog.feedback.setText(str(error))
            self.dialog.buttons.button(QDialogButtonBox.Apply).setEnabled(False)
            return
        self._translation = translation
        self.dialog.buttons.button(QDialogButtonBox.Apply).setEnabled(True)
        self.dialog.feedback.setText('Exact numerical translation · Apply or Enter to place')
        self._prepare_display()
        self.viewport.GetRenderWindow().Render()

    def use_cursor(self):
        self._numeric = False
        self.viewport.setFocus(Qt.OtherFocusReason)

    def _select_pasted(self, identifier, entities):
        self.window.entity_context = (identifier, entities[0].id)
        self.window.browser_key = ('entity', identifier, entities[0].id)
        self.window.refresh(reuse_unchanged_solids=True)
        sketch = self.viewport.sketch
        sketch.entity_ids = {entity.id for entity in entities}
        sketch.select_entity(entities[0].id)
        self.changed.emit()

    def commit(self):
        if not self.active or not self.dialog.buttons.button(QDialogButtonBox.Apply).isEnabled():
            return False
        if not self._current_destination():
            self.cancel()
            self.window.statusBar().showMessage('Sketch changed; start Paste again.', 6000)
            return False
        try:
            entities = translated_entities(self.source, *self._translation)
            self._applying = True
            self.window.edit_document(lambda document: paste_records(
                document, self.sketch_id, self.source, entities, self.source_records, self._translation),
                reuse_unchanged_solids=True)
            identifier = self.sketch_id
            self.cancel(render=False, force=True)
            self._select_pasted(identifier, entities)
            return True
        except Exception as error:
            self.dialog.feedback.setText(str(error))
            return False
        finally:
            self._applying = False

    def cancel(self, *_, render=True, force=False):
        if self._applying and not force:
            return
        was_active, self.active = self.active, False
        self.actor.VisibilityOff()
        self.dialog.hide()
        self._preview_key = None
        self._navigation = False
        if was_active:
            self.viewport.sketch.clear_snap()
            if render:
                self.viewport.GetRenderWindow().Render()
            self.viewport.setFocus(Qt.OtherFocusReason)
            self.changed.emit()

    def _tool_changed(self, name):
        if self.active and name != 'select':
            self.cancel()

    def focus_numeric(self, text=''):
        self._numeric = True
        self.viewport.sketch.clear_snap()
        self.dialog.activateWindow()
        self.dialog.du.setFocus(Qt.OtherFocusReason)
        self.dialog.du.selectAll()
        if text:
            self.dialog.du.setText(text)
        self.numeric_changed()

    def eventFilter(self, watched, event):
        if not self.active:
            return False
        kind = event.type()
        if watched in (self.dialog.du, self.dialog.dv):
            if kind == QEvent.KeyPress and event.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.numeric_changed()
                self.commit()
                return True
            if kind == QEvent.KeyPress and event.key() == Qt.Key_Escape:
                self.cancel()
                return True
            return False
        if watched is not self.viewport:
            return False
        if kind == QEvent.KeyPress:
            if event.key() == Qt.Key_Escape:
                self.cancel()
                return True
            if event.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.commit()
                return True
            if event.key() in (Qt.Key_Tab, Qt.Key_Backtab):
                self.focus_numeric()
                return True
            if event.text() and event.text()[0] in '0123456789+-.':
                self.focus_numeric(event.text())
                return True
        if kind == QEvent.MouseButtonPress:
            if event.button() == Qt.MiddleButton or event.button() == Qt.RightButton and event.modifiers() & Qt.ShiftModifier:
                self._navigation = True
                return False
            if event.button() == Qt.RightButton:
                self.cancel()
                return True
            if event.button() == Qt.LeftButton:
                if self._move(event):
                    self.commit()
                return True
        if kind == QEvent.MouseMove:
            if self._navigation:
                return False
            self._move(event)
            return True
        if kind == QEvent.MouseButtonRelease:
            if self._navigation:
                self._navigation = False
                return False
            if event.button() in (Qt.LeftButton, Qt.RightButton):
                return True
        if kind == QEvent.Leave:
            self.viewport.sketch.clear_snap()
        return False
