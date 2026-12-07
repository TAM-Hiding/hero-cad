"""Modeless analytic operation preview; document changes only on Apply."""
from dataclasses import replace
from math import isfinite
import re
from PySide6.QtCore import Qt, QTimer, QSignalBlocker, QSize
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import QDockWidget, QWidget, QFormLayout, QComboBox, QPushButton, QLabel, QLineEdit, QHBoxLayout, QScrollArea
from hero_cad.features import Feature, ExtrudeParameters, BooleanParameters, FilletParameters
from hero_cad.ui.dimension_spinbox import DimensionSpinBox
from hero_cad.sketch import new_id
from hero_cad.geometry import compound, volume
from hero_cad.ui.display_geometry import tessellate
from hero_cad.ui.preview_edges import PreviewEdges
from hero_cad.ui.operation_appearance import OPERATION_STYLE, place_operation, fit_operation_size


from hero_cad.ui.operation_layout import OperationFeedback, operation_layout


class OperationPanel(QDockWidget):
    def __init__(self, window):
        super().__init__('Operation preview', window)
        self.window = window
        self.setObjectName('operationDialog')
        self.setStyleSheet(OPERATION_STYLE)
        self.active = False
        self.source = None
        self.profile_references = ()
        self.quick_mode = False
        self.chamfer_parameters = None
        self.candidate = None
        self.preview_surface = None
        self._base_display = None
        self._form_hint = None
        self.transient = None
        self._applying = False
        from hero_cad.ui.direct_manipulation import AxisHandles
        self.handles = AxisHandles(window.viewport, self.drag_distance, numeric=self.numeric_entry,
                                   cancel=self.cancel, parent=self)
        self.guide_mapper, self.guide_actor = window.viewport.add_actor((.2, .9, 1.))
        self.guide_actor.PickableOff()
        self.guide_actor.UseBoundsOff()
        self.guide_actor.GetProperty().LightingOff()
        self.guide_actor.GetProperty().SetLineWidth(2.)
        self.guide_actor.VisibilityOff()
        self._guide = None
        self._original_distances = None
        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.setInterval(180)
        self.preview_timer.timeout.connect(self.automatic_preview)
        self.open_timer = QTimer(self)
        self.open_timer.setSingleShot(True)
        self.open_timer.timeout.connect(self.finish_opening)
        form = self.form = QFormLayout()
        form.setContentsMargins(10, 8, 10, 8)
        form.setSpacing(6)
        widget = self.surface = QWidget()
        widget.setObjectName('operationSurface')
        widget.setAttribute(Qt.WA_StyledBackground)
        widget.setLayout(form)
        self.operation, self.target = QComboBox(), QComboBox()
        self.target.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.target.setMinimumContentsLength(16)
        self.extent, self.direction = QComboBox(), QComboBox()
        self.extent.addItem('One Side','distance')
        self.extent.addItem('Symmetric · total thickness','symmetric')
        self.extent.addItem('Two Sides','two_sides')
        self.extent.addItem('Through All (Cut)','through_all')
        self.extent.addItem('To Face','to_face')
        self.termination = QComboBox()
        self.termination.setAccessibleName('Termination face')
        from hero_cad.ui.body_highlight import bind_target_highlight
        bind_target_highlight(window,self.target,active=lambda:self.active)
        bind_target_highlight(window,self.termination,active=lambda:self.active)
        self.direction.addItem('Along sketch normal (+)',1)
        self.direction.addItem('Opposite sketch normal (−)',-1)
        self.distance = DimensionSpinBox()
        self.distance.setDecimals(9)
        self.distance.setRange(-100000,100000)
        self.distance.setSuffix(' mm')
        self.distance.setKeyboardTracking(False)
        self.distance2 = DimensionSpinBox()
        self.distance2.setDecimals(9)
        self.distance2.setRange(0,100000)
        self.distance2.setSuffix(' mm')
        self.distance2.setKeyboardTracking(False)
        self.distance2.setAccessibleName('Opposite-side extrusion distance')
        self.distance2.valueChanged.connect(self.invalidate)
        self.distance2.lineEdit().returnPressed.connect(self.apply_input)
        self.quick_distance = QLineEdit()
        self.quick_distance.setAccessibleName('Extrusion distance in millimeters')
        self.quick_distance.setToolTip('Signed millimeters: + follows the sketch normal; − reverses direction')
        self.quick_distance.textChanged.connect(self.quick_text_changed)
        self.quick_distance.returnPressed.connect(self.apply_input)
        self.advanced = QPushButton('Advanced…')
        self.advanced.setCheckable(True)
        self.advanced.toggled.connect(lambda _: self.layout_controls())
        self.tools_label = QLabel()
        self.tools_label.setWordWrap(True)
        self.feedback = OperationFeedback('Preview before applying. Negative distance reverses direction.')
        self.feedback.setWordWrap(True)
        form.addRow('Distance · mm',self.quick_distance)
        from hero_cad.ui.edge_treatment import TreatmentControls
        self.treatment = TreatmentControls(self)
        form.addRow('Operation',self.operation)
        form.addRow('Target body',self.target)
        form.addRow('Tool bodies',self.tools_label)
        form.addRow('Extent',self.extent)
        form.addRow('Signed distance',self.distance)
        form.addRow('Opposite side (−)',self.distance2)
        form.addRow('Direction',self.direction)
        from hero_cad.ui.termination_picker import TerminationPicker
        self.termination_picker = TerminationPicker(self)
        form.addRow('Termination list', self.termination)
        self.termination.currentIndexChanged.connect(self.termination_picker.field_changed)
        self.preview_button = QPushButton('Preview result')
        self.apply_button = QPushButton('Apply')
        self.apply_button.setProperty('operationRole', 'primary')
        self.cancel_button = QPushButton('Cancel')
        form.addRow(self.advanced)
        form.addRow(self.feedback)
        buttons = QWidget()
        row = QHBoxLayout(buttons)
        row.setContentsMargins(0,0,0,0)
        for button in (self.preview_button,self.cancel_button,self.apply_button):
            row.addWidget(button)
        container, self.scroll = operation_layout(widget, form, buttons)
        container.setObjectName('operationControls')
        self.setWidget(container)
        self.preview_button.clicked.connect(lambda: self.automatic_preview() if self.chamfer_parameters is not None else self.preview())
        self.apply_button.clicked.connect(self.apply_input)
        self.cancel_button.clicked.connect(self.cancel)
        self.operation.currentIndexChanged.connect(self.changed)
        for field in (self.target,self.extent,self.direction,self.termination):
            field.currentIndexChanged.connect(self.invalidate)
        self.distance.valueChanged.connect(self.spin_distance_changed)
        self.mapper,self.actor = window.viewport.add_actor((1.,.65,.15))
        self.actor.GetProperty().SetOpacity(.8)
        self.actor.PickableOff()
        self.actor.VisibilityOff()
        self.wire = PreviewEdges(window.viewport, self.actor)
        window.addDockWidget(Qt.RightDockWidgetArea,self)
        self.escape = QShortcut(QKeySequence(Qt.Key_Escape),self)
        self.escape.setContext(Qt.WidgetWithChildrenShortcut)
        self.escape.activated.connect(lambda: self.termination_picker.cancel_pick() or self.cancel())
        self.layout_controls()
        self.hide()
        window.auto_hide_sketches.toggled.connect(self.invalidate)

    def open(self, *, source=None, bodies=(), feature=None, quick=False, profiles=()):
        self.cancel()
        self._original_distances = None
        self.chamfer_parameters = None
        self.quick_distance.setAccessibleName('Extrusion distance in millimeters')
        self.quick_distance.setToolTip('Signed millimeters: + follows the sketch normal; − reverses direction')
        self.quick_mode = False
        self.profile_references = (feature.parameters.profiles if feature and feature.type == 'extrude' else tuple(profiles))
        self.source, self.bodies, self.edit_id = source, tuple(bodies), feature.id if feature else None
        self.active = False
        self.operation.clear()
        for text,key in ([('New Body','new')] if source else []) + [('Join','join'),('Cut','cut'),('Intersect','intersect')]:
            self.operation.addItem(text,key)
        d = self.window.document
        inputs = d
        if feature and source:
            # Reuse cached valid native inputs at the feature's own point in
            # history. Later consuming operations may have replaced every face.
            inputs = d.candidate()
            inputs.set_features(d.features[:d.features.index(feature)])
            self.termination_picker.history = inputs
        eligible = set(inputs.active_body_ids)
        if source and not feature and not self.window.show_base_box.isChecked():
            eligible = {i for i in eligible if not (d.feature(i).type == 'box' and getattr(d.feature(i),'body_name',None) is None)}
        if feature:
            eligible.update(ref for ref in feature.references if d.feature(ref).type != 'sketch')
            prior = {f.id for f in d.features[:d.features.index(feature)]}
            eligible.intersection_update(prior)
        if bodies:
            eligible.intersection_update(bodies)
        self.target.clear()
        for f in d.features:
            if f.id in eligible:
                self.target.addItem(self.window.body_label(f.id),f.id)
        self.termination.clear()
        if source:
            self.termination_picker.entries = tuple(row for row in inputs.surface_targets() if row[0].parent_id in eligible)
            for reference, face, label in self.termination_picker.entries:
                self.termination.addItem(label, reference)
            self.termination.setCurrentIndex(-1)
            if feature and feature.parameters.termination is not None:
                reference = feature.parameters.termination
                if self.termination_index(reference) < 0:
                    self.termination.addItem(self.window.body_label(reference.parent_id) + ' · saved ' + reference.surface + ' support',reference)
                self.termination.setCurrentIndex(self.termination_index(reference))
            elif self.window.viewport.selection is not None and self.window.viewport.selection.kind == 'face':
                try:
                    reference = self.termination_picker.reference(self.window.viewport.selection)
                    if reference is None:
                        raise ValueError('No available termination reference')
                    index = self.termination_index(reference)
                    if index >= 0:
                        self.termination.setCurrentIndex(index)
                except ValueError:
                    pass
        self.feature_id = feature.id if feature else Feature('extrude',ExtrudeParameters(*source)).id if source else Feature('boolean',BooleanParameters('join',bodies[0],tuple(bodies[1:]))).id
        if feature:
            p = feature.parameters
            self.operation.setCurrentIndex(self.operation.findData(p.operation))
            self.target.setCurrentIndex(self.target.findData(p.target_id))
            if source:
                self.distance.setValue(p.distance)
                self.distance2.setValue(getattr(p, 'distance2', 0.))
                self.extent.setCurrentIndex(self.extent.findData(p.extent))
                self.direction.setCurrentIndex(self.direction.findData(p.direction))
        else:
            self.distance.setValue(0 if source else 10)
            self.distance2.setValue(0)
            self.extent.setCurrentIndex(0)
            self.direction.setCurrentIndex(1)
            if source:
                sketch = d.feature(source[0])
                attachment = sketch.parameters.attachment
                # Only the explicit, resolved attachment owner is evidence of
                # intent. Never substitute a historical owner's successor or
                # infer a target from body order/proximity. Preview still
                # validates the actual Join before anything can be committed.
                if (attachment is not None and d.statuses[sketch.id].valid
                        and attachment.parent_id in eligible):
                    self.operation.setCurrentIndex(self.operation.findData('join'))
                    self.target.setCurrentIndex(self.target.findData(attachment.parent_id))
        self.quick_mode = bool(quick and source and not feature)
        if feature is not None and source:
            # The established editors show nine decimals, while native double
            # parameters can contain more. Preserve untouched stored values.
            self._original_distances = (
                (feature.parameters.distance, self.distance.value()),
                (getattr(feature.parameters, 'distance2', 0.), self.distance2.value()))
        with QSignalBlocker(self.quick_distance):
            self.quick_distance.setText(format(self.distance.value(),'.15g'))
        self.advanced.setChecked(False)
        self.active = True
        self.setWindowTitle('Extrude' if source else 'Combine')
        self.changed()
        self.prepare_handles()
        self.present()

    def termination_index(self, reference):
        # QVariant's generic Python-object comparison can use identity; source
        # references are immutable values rebuilt during evaluation.
        return next((i for i in range(self.termination.count())
                     if self.termination.itemData(i) == reference), -1)

    def numeric_entry(self, text=''):
        second = self.extent.currentData() == 'two_sides' and self.handles.active_index == 1
        if second:
            self.activateWindow()
            self.distance2.setFocus(Qt.OtherFocusReason)
            self.distance2.selectAll()
        else:
            self.focus_distance()
        if text:
            field = self.distance2.lineEdit() if second else self.quick_distance if self.quick_mode else self.distance.lineEdit()
            field.setText(text)

    def prepare_handles(self):
        """Cache only selected boundary display paths; no solid/Boolean build."""
        self._guide = None
        if not self.source:
            self.handles.hide()
            return
        try:
            from hero_cad.profiles import resolve_region
            from hero_cad.ui.display_geometry import edge_mesh
            from OCP.BRepGProp import BRepGProp
            from OCP.GProp import GProp_GProps
            sketch = self.window.document.feature(self.source[0]).parameters
            references = self.profile_references
            if references:
                faces = tuple(resolve_region(sketch, r.outer_id, r.hole_ids,
                                             region_sources=r.region_sources).face for r in references)
            else:
                faces = (resolve_region(sketch, self.source[1], self.source[2]).face,)
            shape = compound(faces)
            properties = GProp_GProps()
            BRepGProp.SurfaceProperties_s(shape, properties)
            self._handle_origin = tuple(properties.CentreOfMass().Coord())
            self._handle_normal = sketch.frame.normal
            self._guide = edge_mesh(shape)
            self.update_handles()
        except ValueError:
            self.handles.hide()

    def update_handles(self):
        if not self.active or not self.source or self._guide is None:
            self.handles.hide()
            self.guide_actor.VisibilityOff()
            return
        extent, value = self.extent.currentData(), self.distance.value()
        normal = self._handle_normal
        opposite = tuple(-v for v in normal)
        if extent == 'distance':
            axes, values, ends = (normal,), (value,), (0., value)
        elif extent == 'symmetric':
            axes, values, ends = (normal, opposite), (value/2, value/2), (-value/2, value/2)
        elif extent == 'two_sides':
            axes, values, ends = (normal, opposite), (value, self.distance2.value()), (-self.distance2.value(), value)
        else:
            self.handles.hide()
            self.guide_actor.VisibilityOff()
            return
        self.handles.set_handles(self._handle_origin, axes, values)
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkPolyData, vtkCellArray
        points, cells = vtkPoints(), vtkCellArray()
        points.SetDataTypeToDouble()
        base = self._guide
        count = base.GetNumberOfPoints()
        for offset in ends:
            for i in range(count):
                point = base.GetPoint(i)
                points.InsertNextPoint(*(a+offset*n for a, n in zip(point, normal)))
        for i in range(base.GetNumberOfCells()):
            cell = base.GetCell(i)
            for layer in (0, 1):
                cells.InsertNextCell(cell.GetNumberOfPoints())
                for j in range(cell.GetNumberOfPoints()):
                    cells.InsertCellPoint(cell.GetPointId(j)+layer*count)
            cells.InsertNextCell(2)
            cells.InsertCellPoint(cell.GetPointId(0))
            cells.InsertCellPoint(cell.GetPointId(0)+count)
        mesh = vtkPolyData();mesh.SetPoints(points);mesh.SetLines(cells)
        self.guide_mapper.SetInputData(mesh)
        self.guide_actor.VisibilityOn()
        self.window.viewport.update()

    def drag_distance(self, index, value, phase):
        if not self.active:
            return
        self.preview_timer.stop()
        if phase == 'press':
            self.clear_transient()
            self.restore_display()
            self.actor.VisibilityOff()
            self.candidate = self.preview_surface = None
        extent = self.extent.currentData()
        value = max(-100000., min(100000., value))
        if extent in ('symmetric', 'two_sides'):
            value = max(0., value)
        if extent == 'two_sides' and index == 1:
            self.distance2.setValue(value)
        else:
            if extent == 'symmetric':
                value = min(100000., 2*value)
            self.distance.setValue(value)
        self.preview_timer.stop()  # no kernel evaluation while the pointer moves
        self.update_handles()
        self.feedback_text('Wire guide · not an evaluated Boolean result. Release to evaluate; Tab enters an exact distance.')
        self.window.viewport.GetRenderWindow().Render()
        if phase == 'release':
            self.preview_timer.start()

    def clear_transient(self):
        transient, self.transient = self.transient, None
        if transient is not None:
            transient.cancel(render=False)
            transient.deleteLater()

    def automatic_preview(self):
        """Evaluate this extrusion only; Apply owns dependent regeneration."""
        if not self.active:
            return False
        if self.chamfer_parameters is None and not self.source:
            return self.preview()
        try:
            feature = self.definition()
            d = self.window.document
            from hero_cad.ui.temporary_preview import TemporaryPreview, PreviewResult
            from hero_cad.extrusion_geometry import evaluate_extrusion
            def evaluate(parameters):
                if self.chamfer_parameters is not None:
                    from hero_cad.ui.edge_treatment import preview_result
                    return preview_result(d, parameters, self.feature_id, self.edit_id,
                                          getattr(self.window, '_isolated_body_ids', None))
                if parameters.target_id is not None and parameters.target_id not in d.active_body_ids:
                    # An existing operation's own historical target is an
                    # intentional input; other consumed bodies remain invalid.
                    old = d.feature(self.edit_id) if self.edit_id else None
                    history = self.termination_picker.history
                    if (old is None or (old.parameters.target_id != parameters.target_id
                                        and not (history and parameters.target_id in history.active_body_ids))):
                        raise ValueError('Select a current target body.')
                source = d.feature(parameters.sketch_id)
                if not d.statuses[source.id].valid:
                    raise ValueError('The source sketch is unresolved.')
                outputs = evaluate_extrusion(source.parameters, parameters, d.solid_shapes,
                                             lineages=d.face_lineages, identifier=self.feature_id)
                affected = set()
                if self.edit_id:
                    dependents = {self.edit_id}
                    for f in d.features:
                        if dependents.intersection(f.references):
                            dependents.add(f.id)
                    affected.update(dependents.intersection(d.active_body_ids))
                if parameters.target_id is not None:
                    owner = d.body_identity(parameters.target_id)
                    affected.update(i for i in d.active_body_ids if d.body_identity(i) == owner)
                    visible = d.body_visible(parameters.target_id)
                elif self.edit_id:
                    owner = d.body_identity(self.edit_id)
                    visible = d.body_visible(self.edit_id)
                else:
                    owner, visible = None, True
                isolated = getattr(self.window, '_isolated_body_ids', None)
                if isolated is not None:
                    visible = owner in isolated
                return PreviewResult(compound(o.shape for o in outputs), tuple(sorted(affected)), visible)
            if self.transient is None or self.transient._closed:
                self.transient = TemporaryPreview(self.window, evaluate, parent=self)
                self.transient.stateChanged.connect(self.transient_state)
            self.transient.request(feature.parameters)
            return self.transient.evaluate_now()
        except Exception as error:
            self.feedback_text(str(error), role='error')
            self.apply_button.setEnabled(False)
            return False

    def transient_state(self, state, message):
        if not self.active:
            return
        if state == 'valid':
            self.guide_actor.VisibilityOff()
            self.feedback_text('Exact operation preview · dependent features regenerate on Apply.')
            self.apply_button.setEnabled(True)
        elif state == 'invalid':
            self.feedback_text(message, role='error')
            self.apply_button.setEnabled(False)

    def open_chamfer(self, parameters, *, feature=None):
        """Use the existing candidate-document preview actor and commit path."""
        self.cancel()
        self.chamfer_parameters = parameters
        self.source, self.bodies = None, (parameters.target_id,)
        self.edit_id = feature.id if feature else None
        self.feature_id = feature.id if feature else new_id()
        self.quick_mode = True
        fillet = isinstance(parameters, FilletParameters)
        self.treatment.populate(parameters)
        with QSignalBlocker(self.quick_distance):
            self.quick_distance.setText(format(parameters.radius if fillet else parameters.distance, '.17g'))
        self.quick_distance.setAccessibleName('Fillet radius in millimeters' if fillet else 'Chamfer distance in millimeters')
        self.quick_distance.setToolTip('Enter the exact treatment dimension in millimeters')
        self.tools_label.setText(self.window.body_label(parameters.target_id) + f'\nSelected edges: {len(parameters.edges)}')
        self.active = True
        self.setWindowTitle('Fillet' if fillet else 'Chamfer')
        self.invalidate()
        self.present()

    def requested_size(self):
        hint = self.sizeHint()
        hint.setWidth(350 if self.quick_mode else min(520, max(350, hint.width())))
        return hint

    def present(self):
        self.window.clear_operation_preview(exclude=self)
        presentation = getattr(self.window, 'presentation', None)
        if presentation is not None:
            presentation.push_context('preview', owner=self)
        self.setFloating(True)
        self.setWindowModality(Qt.NonModal)
        self.show()
        self.raise_()
        place_operation(self, self.window.tool_island, self.requested_size())
        # Finalize once after Qt has laid out and styled the native window.
        # No island move/resize signal is connected to this window.
        self.open_timer.start(0)

    def finish_opening(self):
        if self.active and self.isVisible() and self.isFloating():
            self._form_hint = self.requested_size()
            place_operation(self, self.window.tool_island, self._form_hint)
            self.focus_distance()

    def resize_visible_form(self):
        if self.active and self.isVisible() and self.isFloating():
            hint = self.requested_size()
            if hint != self._form_hint:
                self._form_hint = QSize(hint)
                # Respect a manually resized width; only adapt to changed form
                # content, not every keystroke/validation signal.
                hint.setWidth(self.width())
                fit_operation_size(self, hint, self.screen().availableGeometry())

    def changed(self, *_):
        if not self.active:
            return
        op = self.operation.currentData()
        self.target.setEnabled(op != 'new')
        self.extent.setEnabled(bool(self.source))
        self.distance.setEnabled(bool(self.source) and self.extent.currentData() in ('distance','symmetric','two_sides'))
        self.direction.setEnabled(bool(self.source) and (self.extent.currentData() == 'to_face' or op == 'cut' and self.extent.currentData() == 'through_all'))
        self.termination.setEnabled(bool(self.source) and self.extent.currentData() == 'to_face')
        self.layout_controls()
        self.invalidate()

    def invalidate(self, *_):
        if not self.active:
            return
        if self.chamfer_parameters is not None:
            had_preview = bool(self.actor.GetVisibility())
            self.preview_timer.stop()
            self.candidate = None
            self.preview_surface = None
            self.mapper.SetInputData(None)
            self.actor.VisibilityOff()
            self.apply_button.setEnabled(False)
            if self.transient is not None:
                self.transient.timer.stop()
                self.transient.clear_display()
            self.treatment.reset_diagnostics()
            self.feedback_text('Evaluating selected edges…')
            if had_preview:
                self.restore_display()
            try:
                self.definition()
            except ValueError as error:
                self.feedback_text(str(error), role='error')
            else:
                self.apply_button.setEnabled(True)
                self.preview_timer.start()
            self.layout_controls()
            self.window.viewport.GetRenderWindow().Render()
            return
        self.layout_controls()
        if self.transient is not None:
            self.transient.timer.stop()
            self.transient.result = None
            self.transient.clear_display()
            self.transient._state('unavailable', 'Edit values or drag a handle to update the preview.')
        had_preview = bool(self.actor.GetVisibility())
        self.preview_timer.stop()
        self.candidate = None
        self.preview_surface = None
        self.mapper.SetInputData(None)
        self.tools_label.setText(f'Extruded sketch profiles: {len(self.profile_references) or 1}' if self.source else ', '.join(
            self.window.body_label(i) for i in self.bodies if i != self.target.currentData()))
        self.apply_button.setEnabled(False)
        self.feedback_text('Drag the axis arrow or enter a distance. Wire guide is not a Boolean result.' if self.source else 'Preview before applying.')
        self.distance.setEnabled(bool(self.source) and not (self.extent.currentData() == 'to_face' or self.operation.currentData() == 'cut' and self.extent.currentData() == 'through_all'))
        self.direction.setEnabled(bool(self.source) and (self.extent.currentData() == 'to_face' or self.operation.currentData() == 'cut' and self.extent.currentData() == 'through_all'))
        self.termination.setEnabled(bool(self.source) and self.extent.currentData() == 'to_face')
        self.actor.VisibilityOff()
        if not self.quick_mode or had_preview:
            self.restore_display()
            self.window.viewport.sketch.update(self.window.viewport.sketch.features)
            self.window.viewport.GetRenderWindow().Render()
        self.update_handles()
        self.termination_picker.set_extent()
        if self.termination_picker.enabled:
            if self.termination_picker.acquiring or self.termination.currentData() is None:
                self.feedback_text('Select a termination surface to preview the extrusion.')
                return
            self.apply_button.setEnabled(True)
            self.preview_timer.start()
            return
        if self.source and not self.edit_id and self.extent.currentData() in ('distance','symmetric','two_sides'):
            try:
                neutral = self.input_distance() == 0
            except ValueError as error:
                neutral = self.quick_distance.text().strip() in ('', '0', '0.0', '+0', '-0')
                if not neutral:
                    self.feedback_text(str(error), role='error')
                    return
            if neutral:
                self.feedback_text('Neutral extrusion · drag an axis arrow, or type a nonzero distance. Rotate the view if the axis points toward the camera.')
                return
        if self.quick_mode:
            try:
                self.input_distance()
            except ValueError as error:
                self.feedback_text(str(error), role='error')
            else:
                self.apply_button.setEnabled(True)
                self.preview_timer.start()

    def feedback_text(self, text, role='warning'):
        self.feedback.setProperty('paletteDiagnostic', role)
        self.feedback.setText(text)
        self.feedback.setToolTip(text)
        controller = getattr(self.window, 'palette_controller', None)
        if controller is not None:
            controller.apply_diagnostic()
        if self.quick_mode:
            self.layout_controls()

    def layout_controls(self):
        chamfer = self.chamfer_parameters is not None
        self.treatment.layout(self.chamfer_parameters)
        self.form.setRowVisible(self.operation, not chamfer)
        self.form.labelForField(self.tools_label).setText('Target body' if chamfer else 'Tool bodies')
        if chamfer:
            for field in (self.distance, self.distance2, self.advanced, self.extent, self.direction, self.target, self.termination):
                self.form.setRowVisible(field, False)
            self.form.setRowVisible(self.quick_distance, True)
            self.form.setRowVisible(self.tools_label, True)
            self.quick_distance.setEnabled(True)
            self.preview_button.setVisible(True)
            self.feedback.setMaximumWidth(320)
            self.resize_visible_form()
            return
        quick = self.quick_mode
        advanced = not quick or self.advanced.isChecked()
        self.form.setRowVisible(self.quick_distance,quick)
        self.form.setRowVisible(self.distance,not quick)
        self.form.setRowVisible(self.tools_label,not quick)
        self.form.setRowVisible(self.advanced,quick)
        self.form.setRowVisible(self.extent,bool(self.source))
        self.form.setRowVisible(self.distance2,bool(self.source) and self.extent.currentData() == 'two_sides')
        self.form.labelForField(self.quick_distance).setText('Total thickness · mm' if self.extent.currentData() == 'symmetric' else 'Positive side · mm' if self.extent.currentData() == 'two_sides' else 'Distance · mm')
        self.form.labelForField(self.distance).setText('Total thickness' if self.extent.currentData() == 'symmetric' else 'Positive side (+)' if self.extent.currentData() == 'two_sides' else 'Signed distance')
        self.form.setRowVisible(self.direction,advanced)
        self.form.setRowVisible(self.termination,advanced and self.extent.currentData() == 'to_face')
        self.form.setRowVisible(self.target,advanced and self.operation.currentData() != 'new')
        self.preview_button.setVisible(advanced)
        self.feedback.setMaximumWidth(320 if quick else 16777215)
        if hasattr(self,'source'):
            self.quick_distance.setEnabled(bool(self.source) and not (
                self.extent.currentData() == 'to_face' or self.operation.currentData() == 'cut' and self.extent.currentData() == 'through_all'))
        self.resize_visible_form()

    def focus_distance(self):
        if self.active:
            self.activateWindow()
            field = self.quick_distance if self.quick_mode else self.distance if self.distance.isEnabled() else self.operation
            field.setFocus(Qt.OtherFocusReason)
            if hasattr(field, 'selectAll'):
                field.selectAll()

    def input_distance(self):
        if not self.quick_mode or (self.chamfer_parameters is None and (self.extent.currentData() == 'to_face' or self.operation.currentData() == 'cut' and self.extent.currentData() == 'through_all')):
            value = self.stored_distance(0)
            return value or (1. if self.source and self.extent.currentData() in ('to_face','through_all') else 0.)
        text = self.quick_distance.text().strip()
        if not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?',text):
            raise ValueError('Enter a signed distance in mm.')
        value = float(text)
        if self.chamfer_parameters is not None and (not isfinite(value) or not 1e-6 <= value <= 100000):
            raise ValueError('Chamfer distance must be positive, from 0.000001 to 100000 mm.')
        if self.source and self.extent.currentData() in ('symmetric','two_sides') and value < 0:
            raise ValueError('Symmetric thickness and two-sided distances must be positive magnitudes.')
        if not isfinite(value) or not 1e-6 <= abs(value) <= 100000:
            raise ValueError('Distance must be nonzero, from ±0.000001 to ±100000 mm.')
        return value

    def stored_distance(self, index):
        """Keep the exact original when its displayed spin-box value is unchanged."""
        field = self.distance if index == 0 else self.distance2
        value = field.value()
        if self._original_distances is not None:
            original, shown = self._original_distances[index]
            if value == shown:
                return original
        return value

    def quick_text_changed(self, *_):
        if not self.quick_mode or not self.active:
            return
        try:
            value = self.input_distance()
            with QSignalBlocker(self.distance):
                self.distance.setValue(value)
        except ValueError:
            pass
        self.invalidate()

    def spin_distance_changed(self, value):
        if self.quick_mode:
            with QSignalBlocker(self.quick_distance):
                self.quick_distance.setText(format(value,'.15g'))
        self.invalidate()

    def apply_input(self):
        if self.termination_picker.acquiring:
            return False
        self.preview_timer.stop()
        if not self.quick_mode:
            if self.candidate is None and not self.preview():
                return False
            return self.commit()
        try:
            self.input_distance()
        except ValueError as error:
            self.feedback_text(str(error), role='error')
            self.focus_distance()
            return False
        if self.candidate is None or self.window.document.features != self.baseline:
            if not self.preview():
                self.focus_distance()
                return False
        return self.commit()

    def feature_definition(self, kind, parameters, references):
        if self.edit_id:
            return replace(self.window.document.feature(self.edit_id),parameters=parameters,references=references)
        return Feature(kind,parameters,references,self.feature_id)

    def definition(self):
        if self.chamfer_parameters is not None:
            p = self.treatment.parameters(self.chamfer_parameters, self.input_distance())
            return self.feature_definition('fillet' if isinstance(p, FilletParameters) else 'chamfer',p,(p.target_id,))
        op,target = self.operation.currentData(),self.target.currentData()
        if op != 'new' and target is None:
            raise ValueError('Select an available target body for this operation.')
        if self.source:
            from hero_cad.profiles import resolve_region
            references = self.profile_references
            if not references:
                region = resolve_region(self.window.document.feature(self.source[0]).parameters,
                                        self.source[1], self.source[2])
                references = (region.reference,)
            first = references[0]
            p = ExtrudeParameters(self.source[0], first.outer_id, first.hole_ids, self.input_distance(), op,
                                  None if op == 'new' else target,
                                  self.extent.currentData() if op == 'cut' or self.extent.currentData() in ('to_face','symmetric','two_sides') else 'distance', self.direction.currentData(),
                                  first.line_ids, references[1:], first.region_sources,
                                  termination=self.termination.currentData() if self.extent.currentData() == 'to_face' else None,
                                  distance2=self.stored_distance(1) if self.extent.currentData() == 'two_sides' else 0.)
            refs = p.dependencies
            return self.feature_definition('extrude',p,refs)
        tools = tuple(i for i in self.bodies if i != target)
        p = BooleanParameters(op,target,tools)
        return self.feature_definition('boolean',p,(target,*tools))

    def preview(self):
        self.clear_transient()
        self.guide_actor.VisibilityOff()
        self.window.clear_body_highlight()
        self.preview_timer.stop()
        if not self.active:
            return False
        self.candidate = None
        self.apply_button.setEnabled(False)
        self.actor.VisibilityOff()
        try:
            feature = self.definition()
            d = self.window.document
            features = tuple(feature if f.id == self.edit_id else f for f in d.features)
            if not self.edit_id:
                features += (feature,)
            if feature.type == 'extrude':
                features = d.plan_extrusion(feature, features=features)
            if (feature.type == 'extrude' and not self.edit_id
                    and self.window.auto_hide_sketches.isChecked()):
                features = tuple(replace(f, sketch_visible=False) if f.id == feature.parameters.sketch_id else f for f in features)
            candidate = d.candidate()
            candidate.set_features(features)
            if not candidate.statuses[feature.id].valid:
                raise ValueError(candidate.statuses[feature.id].error)
            # Preview every resulting body; no old opaque target underneath.
            bodies = tuple(i for i in candidate.solid_shapes if i in candidate.active_body_ids
                           and i in self.window.current_visible_body_ids(document=candidate))
            result_shape = compound(candidate.solid_shapes[i] for i in bodies)
            mesh = tessellate(result_shape)
            self.mapper.SetInputData(mesh)
            self.wire.set_shape(result_shape)
            if self._base_display is None:
                v = self.window.viewport
                self._base_display = (d, d.features, self.window.show_base_box.isChecked(), v.solid_state(),
                                      v.selection, v.selections, v.highlight_mapper.GetInput(), v.highlight_actor.GetVisibility())
            self.window.viewport.set_shape(compound(()))
            self.actor.VisibilityOn()
            self.window.viewport.clamp_zoom()
            self.window.viewport.GetRenderWindow().Render()
            self.candidate,self.baseline = candidate,d.features
            self.preview_surface = (bodies, mesh)
            unresolved = sum(not s.valid for s in candidate.statuses.values())
            self.feedback_text(f'Result preview · {len(candidate.active_body_ids)} current body/bodies · {volume(candidate.shape):.9g} mm³'
                                  + (f' · {unresolved} unresolved dependent feature(s); see browser after Apply' if unresolved else ''))
            self.apply_button.setEnabled(True)
            return True
        except Exception as error:
            self.preview_surface = None
            self.mapper.SetInputData(None)
            self.restore_display()
            self.feedback_text(str(error), role='error')
            self.window.statusBar().showMessage(str(error),6000)
            return False

    def commit(self):
        if self.candidate is None or self.window.document.features != self.baseline:
            self.feedback_text('Document changed or no valid preview; preview again')
            self.apply_button.setEnabled(False)
            return False
        feature = self.definition()
        try:
            self._applying = True
            prepared = self.window.prepare_document_display(self.candidate, fit=True, preview_surface=self.preview_surface, finish_sketch=True)
            self.window.publish_document_display(self.candidate, prepared)
        except Exception as error:
            from hero_cad.features import FeatureError
            self.window.document.last_failure = FeatureError('display', str(error), stage=getattr(error, 'stage', None) or 'display_preparation')
            self.candidate = self.preview_surface = None
            self.mapper.SetInputData(None)
            self.apply_button.setEnabled(False)
            self.actor.VisibilityOff()
            self.restore_display()
            self.feedback_text(str(error), role='error')
            return False
        finally:
            self._applying = False
        self.handles.hide()
        self.termination_picker.close()
        self.treatment.clear_guide()
        self.treatment.reset_diagnostics()
        self.guide_actor.VisibilityOff()
        self.preview_timer.stop()
        self.active = False
        presentation = getattr(self.window, 'presentation', None)
        if presentation is not None:
            presentation.pop_context(self)
        self.candidate = None
        self.preview_surface = self._base_display = None
        self.apply_button.setEnabled(False)
        self.actor.VisibilityOff()
        self.mapper.SetInputData(None)
        self.hide()
        w = self.window
        if w.viewport.sketch.active_id:
            w.viewport.sketch.finish()
        w.profile_action.setChecked(False)
        w.entity_context = (feature.type,feature.id) if feature.type in ('extrude', 'chamfer', 'fillet') else None
        w.browser_key = (feature.type,feature.id)
        w.refresh(fit=True)
        w.activateWindow()
        w.viewport.setFocus(Qt.OtherFocusReason)
        return True

    def restore_display(self):
        """Restore retained valid mappings without calling a failing mesher again."""
        saved, self._base_display = self._base_display, None
        if saved is None:
            return
        w, v = self.window, self.window.viewport
        doc, definitions, checked, solid, selection, selections, highlight, highlighted = saved
        if w.document is doc and doc.features is definitions and checked == w.show_base_box.isChecked():
            v.install_shape(solid)
            v.selection, v.selections = selection, selections
            v.highlight_mapper.SetInputData(highlight)
            v.highlight_actor.SetVisibility(highlighted)
            v.apply_display_mode()
            v.selectionChanged.emit(selection)
            v.clamp_zoom()
            v.GetRenderWindow().Render()
        else:
            w.display_solids()

    def cancel(self, *_, restore=True):
        self.clear_transient()
        self.handles.hide()
        self.termination_picker.close()
        self.treatment.clear_guide()
        self.treatment.reset_diagnostics()
        self.guide_actor.VisibilityOff()
        self._guide = None
        self.window.clear_body_highlight()
        self.open_timer.stop()
        self.preview_timer.stop()
        self.actor.VisibilityOff()
        was_active,self.active = self.active,False
        presentation = getattr(self.window, 'presentation', None)
        if presentation is not None:
            presentation.pop_context(self)
        self.candidate = None
        self.preview_surface = None
        self.mapper.SetInputData(None)
        self.apply_button.setEnabled(False)
        self.hide()
        if was_active:
            self.window.profile_action.setChecked(False)
            self.window.viewport.profiles.set_mode(False)
            if restore:
                self.restore_display()
                self.window.viewport.sketch.update(self.window.viewport.sketch.features)
                self.window.viewport.GetRenderWindow().Render()
            else:
                self._base_display = None
            self.window.update_actions()
            self.window.activateWindow()
            self.window.viewport.setFocus(Qt.OtherFocusReason)

    def closeEvent(self,event):
        self.cancel()
        super().closeEvent(event)
