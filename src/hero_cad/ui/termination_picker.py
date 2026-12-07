"""Temporary viewport routing for an extrusion's existing SurfaceReference field."""
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor

from hero_cad.geometry import compound
from hero_cad.ui.display_geometry import selected_mesh
from hero_cad.ui.face_candidates import face_candidates, face_label


class TerminationPicker(QObject):
    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.viewport = panel.window.viewport
        self.enabled = self.acquiring = self.behind = False
        self.entries = ()
        self.history = self.historical_view = self.original_view = None
        self.press = self.menu = self.cursor = self.hover_key = None
        self.controls = QWidget()
        layout = QVBoxLayout(self.controls)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.select = QPushButton('Select termination face')
        self.select.clicked.connect(lambda: self.begin())
        self.overlap = QPushButton('Faces behind…')
        self.overlap.setToolTip('Click the viewport to choose among surfaces under that point.')
        self.overlap.clicked.connect(lambda: self.begin(behind=True))
        self.clear = QPushButton('Clear')
        self.clear.clicked.connect(self.clear_target)
        for control in (self.select, self.overlap, self.clear):
            row.addWidget(control)
        layout.addLayout(row)
        self.label = QLabel()
        self.label.setWordWrap(True)
        layout.addWidget(self.label)
        panel.form.addRow(self.controls)
        panel.form.setRowVisible(self.controls, False)
        self.hover_mapper, self.hover_actor = self.make_actor(.38)
        self.target_mapper, self.target_actor = self.make_actor(.23)
        self.viewport.installEventFilter(self)

    def make_actor(self, opacity):
        viewport = self.viewport
        mapper, actor = viewport.add_actor(viewport.highlight_actor.GetProperty().GetColor())
        actor.PickableOff()
        actor.UseBoundsOff()
        actor.GetProperty().LightingOff()
        actor.GetProperty().SetOpacity(opacity)
        actor.VisibilityOff()
        viewport.sketch_foreground(actor, True)
        return mapper, actor

    def set_extent(self):
        panel = self.panel
        enabled = bool(panel.active and panel.source and panel.chamfer_parameters is None
                       and panel.extent.currentData() == 'to_face')
        if enabled == self.enabled:
            return
        self.enabled = enabled
        panel.form.setRowVisible(self.controls, enabled)
        if not enabled:
            self.end()
            self.target_actor.VisibilityOff()
        elif panel.termination.currentData() is None:
            self.begin()
        else:
            self.show_target()

    def history_view(self):
        if self.history is None:
            return None
        if self.historical_view is None:
            w, history = self.panel.window, self.history
            visible = set(w.current_visible_body_ids(document=history))
            # A visible modifier may own the old unnamed base box. During an
            # edit that box is its visible historical input, even when the
            # standalone legacy seed is hidden in the normal viewport.
            current_owners = {w.document.body_identity(i) for i in w.current_visible_body_ids()}
            visible.update(i for i in history.active_body_ids if history.body_identity(i) in current_owners)
            self.historical_view = self.viewport.prepare_shape(compound(history.solid_shapes[i]
                for i in history.solid_shapes if i in visible))
        return self.historical_view

    def show_target(self):
        panel = self.panel
        ref = panel.termination.currentData()
        self.target_actor.VisibilityOff()
        if not self.enabled:
            return
        self.select.setText('Change target' if ref else 'Select termination face')
        self.clear.setEnabled(ref is not None)
        self.label.setText(panel.termination.currentText() if ref else 'Choose a termination surface.')
        if ref is None:
            return
        shape = next((face for value, face, _ in self.entries if value == ref), None)
        if shape is None:
            return
        faces, mapper = self.viewport.faces, self.viewport.mapper
        historical = self.history_view()
        if historical is not None:
            faces, mapper = historical.faces, historical.mapper
        elif panel.transient is not None and panel.transient._base is not None:
            original = panel.transient._base[0]
            faces, mapper = original.faces, original.mapper
        elif panel._base_display:
            original = panel._base_display[3]
            faces, mapper = original.faces, original.mapper
        index = next((i for i, face in enumerate(faces) if shape.IsSame(face)), None)
        if index is not None:
            self.target_mapper.SetInputData(selected_mesh(mapper.GetInput(), 'face_id', index))
            panel.window.presentation.selection_style(self.target_actor, 'face')
            self.target_actor.VisibilityOn()
        self.viewport.update()

    def begin(self, *, behind=False):
        if not self.enabled:
            return
        panel = self.panel
        panel.preview_timer.stop()
        panel.clear_transient()
        if panel._base_display:
            panel.actor.VisibilityOff()
            panel.candidate = panel.preview_surface = None
            panel.restore_display()
        historical = self.history_view()
        if historical is not None and self.original_view is None:
            self.original_view = (self.viewport.solid_state(), self.viewport.highlight_actor.GetVisibility())
            self.viewport.install_shape(historical)
            self.viewport.highlight_actor.VisibilityOff()
            self.viewport.GetRenderWindow().Render()
        self.show_target()
        if not self.acquiring:
            self.cursor = self.viewport.cursor() if self.viewport.testAttribute(Qt.WA_SetCursor) else None
        self.acquiring, self.behind = True, behind
        self.viewport.preselection.clear()
        self.viewport.profiles.clear_hover()
        self.viewport.setCursor(Qt.CrossCursor)
        self.viewport.setFocus(Qt.OtherFocusReason)
        self.label.setText('Click to list faces along the cursor ray.' if behind else
                           'Click a surface. Alt-click lists faces behind it. Right-click or Esc ends selection.')
        panel.apply_button.setEnabled(False)
        panel.preview_button.setEnabled(False)

    def end(self):
        if self.menu:
            self.menu.close()
            self.menu = None
        if self.original_view:
            original, highlight = self.original_view
            self.original_view = None
            if self.viewport.mapper is self.historical_view.mapper:
                self.viewport.install_shape(original)
                self.viewport.highlight_actor.SetVisibility(highlight)
        if self.acquiring:
            if self.cursor is None:
                self.viewport.unsetCursor()
            else:
                self.viewport.setCursor(self.cursor)
        self.acquiring = self.behind = False
        self.press = self.cursor = self.hover_key = None
        self.hover_actor.VisibilityOff()
        self.panel.preview_button.setEnabled(True)
        self.viewport.update()

    def cancel_pick(self):
        if not self.acquiring:
            return False
        self.end()
        self.show_target()
        self.panel.invalidate()
        return True

    def clear_target(self):
        self.panel.termination.setCurrentIndex(-1)
        self.begin()

    def close(self):
        self.end()
        self.enabled = False
        self.history = self.historical_view = self.original_view = None
        self.entries = ()
        self.target_actor.VisibilityOff()
        self.target_mapper.SetInputData(None)
        self.hover_mapper.SetInputData(None)
        self.panel.form.setRowVisible(self.controls, False)

    def reference(self, hit):
        if hit is None:
            return None
        matches = [ref for ref, face, _ in self.entries if hit.shape.IsSame(face)]
        return matches[0] if len(matches) == 1 else None

    def unavailable(self, hit):
        from hero_cad.surface_references import descriptor
        if hit is None:
            return 'No face under the cursor.'
        if descriptor(hit.shape) is None:
            return 'Unsupported surface. To Face accepts planar, cylindrical and spherical faces.'
        return 'This face has no unique surface reference on an available termination body.'

    def hover(self, hit):
        index = hit.index if hit else None
        if self.hover_key == index:
            return
        self.hover_key = index
        ref = self.reference(hit)
        self.hover_actor.SetVisibility(ref is not None)
        if ref:
            self.hover_mapper.SetInputData(selected_mesh(self.viewport.mapper.GetInput(), 'face_id', index))
            self.panel.window.presentation.selection_style(self.hover_actor, 'face')
            self.label.setText(self.panel.termination.itemText(self.panel.termination_index(ref)))
        elif hit:
            self.label.setText(self.unavailable(hit))
        self.viewport.GetRenderWindow().Render()

    def confirm(self, hit):
        ref = self.reference(hit)
        if ref is None:
            self.label.setText(self.unavailable(hit))
            return
        self.end()
        index = self.panel.termination_index(ref)
        if index == self.panel.termination.currentIndex():
            self.show_target()
            self.panel.invalidate()
        else:
            self.panel.termination.setCurrentIndex(index)

    def list_hits(self, event):
        hits = face_candidates(self.viewport, *self.viewport.display_position(event))
        if not hits:
            self.label.setText('No visible-body faces intersect this cursor ray.')
            return
        self.menu = menu = QMenu('Termination faces under cursor', self.panel)
        for i, hit in enumerate(hits, 1):
            ref = self.reference(hit)
            text = (self.panel.termination.itemText(self.panel.termination_index(ref)) if ref
                    else face_label(self.panel.window, hit) + ' · unsupported or ambiguous')
            action = menu.addAction(f'{i}. {text}')
            action.setEnabled(ref is not None)
            action.hovered.connect(lambda h=hit: self.hover(h))
            action.triggered.connect(lambda checked=False, h=hit: self.confirm(h))
        def cleanup():
            self.menu = None
            self.hover_key = None
            self.hover_actor.VisibilityOff()
            menu.deleteLater()
            self.viewport.update()
        menu.aboutToHide.connect(cleanup)
        menu.popup(event.globalPosition().toPoint())

    def field_changed(self):
        if not self.enabled:
            return
        self.end()
        self.show_target()

    def eventFilter(self, watched, event):
        if not self.acquiring:
            return False
        kind = event.type()
        if kind == QEvent.KeyPress and event.key() == Qt.Key_Escape:
            return self.cancel_pick()
        if kind == QEvent.Leave:
            self.hover(None)
        if kind == QEvent.MouseMove:
            if not event.buttons():
                self.hover(self.viewport.face_selection_at(*self.viewport.display_position(event)))
                return True
            if self.press is not None:
                QVTKRenderWindowInteractor.mouseMoveEvent(self.viewport, event)
                return True
        if kind not in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease, QEvent.MouseButtonDblClick):
            return False
        if event.button() not in (Qt.LeftButton, Qt.RightButton) or (
                event.button() == Qt.RightButton and event.modifiers() & Qt.ShiftModifier):
            return False
        pos = event.position().toPoint()
        if kind != QEvent.MouseButtonRelease:
            self.press = pos
            QVTKRenderWindowInteractor.mousePressEvent(self.viewport, event)
            return True
        start, self.press = self.press, None
        QVTKRenderWindowInteractor.mouseReleaseEvent(self.viewport, event)
        if start is not None and (pos-start).manhattanLength() < QApplication.startDragDistance():
            if event.button() == Qt.RightButton:
                self.cancel_pick()
            elif self.behind or event.modifiers() & Qt.AltModifier:
                self.list_hits(event)
            else:
                self.confirm(self.viewport.face_selection_at(*self.viewport.display_position(event)))
        return True
