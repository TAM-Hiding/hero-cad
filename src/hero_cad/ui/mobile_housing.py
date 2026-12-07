"""Small numerical forms for exact housing operations; document owns all geometry."""
from dataclasses import replace
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QDialog, QFormLayout, QLabel, QPushButton, QHBoxLayout,
                               QWidget, QComboBox, QCheckBox, QListWidget, QAbstractItemView, QSlider)
from hero_cad.sketch import Line
from hero_cad.ui.dimension_spinbox import DimensionSpinBox
from hero_cad.ui.operation_appearance import OPERATION_STYLE
from hero_cad.ui.operation_layout import OperationFeedback, operation_layout
from hero_cad.document import SOLID_TYPES


HOUSING_TYPES = ('revolve', 'shell', 'split', 'split_part')


class HousingDialog(QDialog):
    def __init__(self, window, title):
        window.clear_operation_preview()
        super().__init__(window)
        self.window = window
        self.setWindowTitle(title)
        self.setObjectName('housingOperation')
        self.setStyleSheet(OPERATION_STYLE)
        self.surface = QWidget()
        self.form = QFormLayout(self.surface)
        self.feedback = OperationFeedback('All dimensions use the sketch plane, independently of the camera.')
        self.feedback.setWordWrap(True)
        self.form.addRow(self.feedback)
        self.fields = {}
        self.finished.connect(lambda _:window.clear_body_highlight())
        self.callback = None
        self.finish_sketch = False
        self.apply_button, self.cancel_button = QPushButton('Apply'), QPushButton('Cancel')
        self.apply_button.setProperty('operationRole', 'primary')
        self.apply_button.clicked.connect(self.apply)
        self.cancel_button.clicked.connect(self.reject)
        self.buttons = QWidget()
        row = QHBoxLayout(self.buttons)
        row.setContentsMargins(0,0,0,0)
        row.addWidget(self.cancel_button)
        row.addWidget(self.apply_button)

    def number(self, key, label, value, minimum=-1000000, maximum=1000000, degrees=False):
        field = DimensionSpinBox()
        field.setObjectName(key)
        field.setDecimals(9)
        field.setRange(minimum, maximum)
        field.setSuffix(' °' if degrees else ' mm')
        field.setValue(value)
        field.setKeyboardTracking(False)
        self.fields[key] = field
        self.form.addRow(label,field)
        return field

    def present(self):
        _, self.scroll = operation_layout(self.surface, self.form, self.buttons, self)
        self.window.housing_dialog = self
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.show()
        self.raise_()
        target = getattr(self,'target',None)
        if target is not None and target.isEnabled():
            self.window.highlight_bodies((target.currentData(),))
        return self

    def apply(self):
        self._applying = True
        try:
            return self._apply()
        finally:
            self._applying = False

    def _apply(self):
        preview = getattr(self, 'live_preview', None)
        if preview is not None:
            if not preview.current() or preview.state != 'valid' or preview.timer.isActive():
                if not preview.evaluate_now():
                    return False
            # Return the retained committed mappings before the ordinary atomic
            # publication path prepares its final exact result.
            preview.clear_display()
        try:
            identifier = self.window.edit_document(self.callback, fit=True)
            if self.finish_sketch and self.window.viewport.sketch.active_id:
                self.window.finish_sketch()
            if isinstance(identifier, tuple):
                identifier = identifier[0]
            if identifier:
                self.window.browser_key = (self.window.document.feature(identifier).type,identifier)
                self.window.entity_context = None
            self.window.refresh(fit=True)
        except Exception as error:
            self.feedback.setText(str(error))
            self.feedback.setProperty('paletteDiagnostic','error')
            return False
        if preview is not None:
            preview.cancel(render=False)
        self.accept()
        return True


def selected_profile(window):
    selections = window.viewport.profiles.selections
    if len(selections) != 1:
        raise ValueError('Select exactly one enclosed sketch region for this operation.')
    return selections[0]


def body_combo(dialog, selected=None):
    combo = QComboBox()
    window = dialog.window
    for feature in window.document.features:
        if feature.id in window.document.active_body_ids:
            combo.addItem(window.body_label(feature.id),feature.id)
    if selected is not None:
        if combo.findData(selected) < 0 and selected in window.document.solid_shapes:
            combo.addItem(window.body_label(selected) + ' · operation input',selected)
        combo.setCurrentIndex(combo.findData(selected))
    else:
        selected_ids = window.selected_body_ids()
        if selected_ids:
            combo.setCurrentIndex(combo.findData(selected_ids[0]))
    dialog.form.addRow('Target body',combo)
    from hero_cad.ui.body_highlight import bind_target_highlight
    bind_target_highlight(window,combo,active=dialog.isVisible)
    return combo


def create_arc(window):
    from hero_cad.sketch import Arc
    sid = window.viewport.sketch.active_id
    if not sid:
        raise ValueError('Enter a sketch before creating an arc.')
    window.viewport.sketch.set_tool('select')
    dialog = HousingDialog(window,'Circular Arc')
    for key,label,value in (('x','Center U',0),('y','Center V',0),('radius','Radius',10),
                            ('start','Start angle',-90),('sweep','Signed sweep',180)):
        dialog.number(key,label,value,1e-6 if key == 'radius' else -1000000,
                      359.999999 if key == 'sweep' else 1000000, key in ('start','sweep'))
    dialog.close_diameter = QCheckBox('Close semicircle with diameter line')
    dialog.close_diameter.setChecked(True)
    dialog.construction = QCheckBox('Construction geometry')
    dialog.construction.setChecked(window.viewport.sketch.construction_mode)
    dialog.form.addRow(dialog.close_diameter)
    dialog.form.addRow(dialog.construction)
    def commit(document):
        values = {key:field.value() for key,field in dialog.fields.items()}
        arc = Arc(**values,construction=dialog.construction.isChecked())
        entities = [arc]
        if dialog.close_diameter.isChecked():
            if abs(abs(arc.sweep)-180) > 1e-8:
                raise ValueError('Close with diameter requires a 180-degree semicircle.')
            a,b = arc.endpoints
            entities.append(Line(*a,*b,construction=arc.construction))
        document.add_entities(sid,tuple(entities))
        return sid
    dialog.callback = commit
    return dialog.present()


def revolve(window, feature=None):
    if feature:
        p = feature.parameters
        sid,profile = p.sketch_id,p.profile
    else:
        sid,region = selected_profile(window)
        profile = region.reference
    sketch = window.document.feature(sid)
    axes = [entity for entity in sketch.parameters.entities if isinstance(entity,Line)]
    if not axes:
        raise ValueError('Draw a straight line or construction line in the profile sketch to define the rotation axis.')
    dialog = HousingDialog(window,'Revolve')
    dialog.finish_sketch = True
    dialog.axis = QComboBox()
    for index,axis in enumerate(axes,1):
        dialog.axis.addItem(f'{"Construction line" if axis.construction else "Line"} {index} · {axis.id[:8]}',axis.id)
    if feature:
        dialog.axis.setCurrentIndex(dialog.axis.findData(p.axis_id))
    dialog.form.addRow('Rotation axis',dialog.axis)
    angle = dialog.number('angle','Revolution angle',p.angle if feature else 360,-360,360,True)
    shown_angle = angle.value()
    angle.setKeyboardTracking(True)
    dialog.angle_slider = QSlider(Qt.Horizontal)
    dialog.angle_slider.setRange(-360,360)
    dialog.angle_slider.setPageStep(10)
    dialog.angle_slider.setValue(round(angle.value()))
    dialog.angle_slider.setAccessibleName('Interactive revolution angle')
    dialog.angle_slider.setToolTip('Drag in whole degrees; numerical entry above retains fractional degrees. Zero is invalid.')
    dialog.form.addRow('Drag angle',dialog.angle_slider)
    dialog.operation = QComboBox()
    for name,key in (('New Body','new'),('Join','join'),('Cut','cut')):
        dialog.operation.addItem(name,key)
    dialog.form.addRow('Operation',dialog.operation)
    dialog.target = body_combo(dialog,p.target_id if feature else None)
    if feature:
        dialog.operation.setCurrentIndex(dialog.operation.findData(p.operation))
    dialog.operation.currentIndexChanged.connect(lambda _:dialog.target.setEnabled(dialog.operation.currentData() != 'new'))
    dialog.target.setEnabled(dialog.operation.currentData() != 'new')
    def parameters():
        operation = dialog.operation.currentData()
        value = angle.value()
        if feature and value == shown_angle:
            value = p.angle  # Preserve untouched stored precision beyond the editor's decimals.
        options = dict(angle=value,operation=operation,
                       target_id=None if operation == 'new' else dialog.target.currentData())
        if feature:
            value = replace(p,axis_id=dialog.axis.currentData(),**options)
            earlier = {f.id for f in window.document.features[:window.document.features.index(feature)]}
            if not set(value.dependencies).issubset(earlier):
                raise ValueError('Operation references must precede the edited Revolve in history.')
            return value
        from hero_cad.features import RevolveParameters
        return RevolveParameters(sid,profile,dialog.axis.currentData(),**options)
    def commit(document):
        value = parameters()
        if feature:
            document.replace_feature(replace(feature,parameters=value,references=value.dependencies))
            return feature.id
        return document.add_revolve(sid,profile,value.axis_id,angle=value.angle,
                                   operation=value.operation,target_id=value.target_id)
    dialog.callback = commit
    from hero_cad.ui.temporary_preview import TemporaryPreview, revolve_result
    preview = dialog.live_preview = TemporaryPreview(window,
        lambda value:revolve_result(window.document,value,editing_id=feature.id if feature else None,
                                   visible_ids=window.current_visible_body_ids(),
                                   legacy_box_visible=window.show_base_box.isChecked(),
                                   isolated_owners=window._isolated_body_ids
                                   if getattr(window,'_isolation_document',None) is window.document else None),parent=dialog)
    def feedback(state, message):
        dialog.feedback.setText(message)
        dialog.feedback.setProperty('paletteDiagnostic','error' if state in ('invalid','unavailable') else '')
        # Apply during a pending slider update flushes the latest exact request;
        # it never commits the previous slider position.
        dialog.apply_button.setEnabled(state in ('valid','pending'))
    preview.stateChanged.connect(feedback)
    dialog.finished.connect(lambda _:preview.cancel())
    def changed(*_):
        if preview._closed:
            return
        if not preview.current():
            preview.timer.stop()
            preview.clear_display()
            preview._state('unavailable','Document changed; reopen the operation to preview its current references.')
            return
        try:
            preview.request(parameters())
        except ValueError as error:
            preview.timer.stop()
            preview.payload = None
            preview.clear_display()
            preview._state('invalid',str(error))
    def number_changed(value):
        with QSignalBlocker(dialog.angle_slider):
            dialog.angle_slider.setValue(round(value))
        changed()
    angle.valueChanged.connect(number_changed)
    dialog.angle_slider.valueChanged.connect(angle.setValue)
    for control in (dialog.axis,dialog.operation,dialog.target):
        control.currentIndexChanged.connect(changed)
    note = QLabel('Colored translucent geometry is temporary. Downstream features regenerate on Apply; numerical angles retain fractional precision.')
    note.setWordWrap(True)
    dialog.form.addRow(note)
    dialog.present()
    changed()
    preview.evaluate_now()
    return dialog


def shell(window, feature=None):
    p = feature.parameters if feature else None
    dialog = HousingDialog(window,'Shell · inward')
    dialog.finish_sketch = True
    dialog.target = body_combo(dialog,p.target_id if p else None)
    dialog.number('thickness','Wall thickness',p.thickness if p else 2,1e-6,100000)
    dialog.removals = QListWidget()
    dialog.removals.setSelectionMode(QAbstractItemView.MultiSelection)
    dialog.form.addRow('Remove faces (optional)',dialog.removals)
    def populate():
        dialog.removals.clear()
        for reference,face,label in window.document.surface_targets():
            if reference.parent_id != dialog.target.currentData():
                continue
            from PySide6.QtWidgets import QListWidgetItem
            item = QListWidgetItem(label,dialog.removals)
            item.setData(Qt.UserRole,reference)
            if p and reference in p.removed_faces:
                item.setSelected(True)
    dialog.target.currentIndexChanged.connect(populate)
    populate()
    if p:
        known = {dialog.removals.item(i).data(Qt.UserRole) for i in range(dialog.removals.count())}
        for reference in p.removed_faces:
            if reference not in known:
                from PySide6.QtWidgets import QListWidgetItem
                item = QListWidgetItem('Saved opening · ' + reference.surface,dialog.removals)
                item.setData(Qt.UserRole,reference)
                item.setSelected(True)
    def commit(document):
        target = dialog.target.currentData()
        if target is None:
            raise ValueError('Select a current solid body.')
        options = dict(thickness=dialog.fields['thickness'].value(),
                       removed_faces=tuple(item.data(Qt.UserRole) for item in dialog.removals.selectedItems()))
        if feature:
            value = replace(p,target_id=target,**options)
            document.replace_feature(replace(feature,parameters=value,references=value.dependencies))
            return feature.id
        return document.add_shell(target,**options)
    dialog.callback = commit
    return dialog.present()


def split(window, feature=None):
    p = feature.parameters if feature else None
    if p:
        sid,profile = p.sketch_id,p.profile
    else:
        sid,region = selected_profile(window)
        profile = region.reference
    dialog = HousingDialog(window,'Split by Sketch')
    dialog.finish_sketch = True
    dialog.target = body_combo(dialog,p.target_id if p else None)
    dialog.number('distance','Finite one-sided extent',p.distance if p else 10,1e-6,100000)
    dialog.direction = QComboBox()
    dialog.direction.addItem('Along sketch normal (+)',1)
    dialog.direction.addItem('Opposite sketch normal (−)',-1)
    dialog.direction.setCurrentIndex(dialog.direction.findData(p.direction if p else 1))
    dialog.form.addRow('Cutting direction',dialog.direction)
    dialog.through = QCheckBox('Through body in both directions')
    dialog.through.setChecked(p.through if p else False)
    dialog.through.setToolTip('Finite extent is the safe default for a near-side panel. Through can also split the opposite wall.')
    dialog.form.addRow(dialog.through)
    dialog.through.toggled.connect(lambda on:dialog.fields['distance'].setEnabled(not on))
    dialog.fields['distance'].setEnabled(not dialog.through.isChecked())
    dialog.feedback.setText('Finite extent cuts only from the sketch plane in the chosen direction. Both portions remain; no clearance is removed.')
    def commit(document):
        target = dialog.target.currentData()
        if target is None:
            raise ValueError('Select a current solid body.')
        options = dict(distance=dialog.fields['distance'].value(),direction=dialog.direction.currentData(),through=dialog.through.isChecked())
        if feature:
            value = replace(p,target_id=target,**options)
            document.replace_feature(replace(feature,parameters=value,references=value.dependencies))
            return feature.id
        return document.add_split(target,sid,profile,**options)
    dialog.callback = commit
    return dialog.present()


def install(window):
    menu = window.model_menu = window.menuBar().addMenu('Model')
    for key,label,callback in (('arc','Circular Arc…',create_arc),('revolve','Revolve…',revolve),
                                ('shell','Shell…',shell),('split','Split by Sketch…',split)):
        action = QAction(label,window)
        action.triggered.connect(lambda checked=False,fn=callback:open_form(window,fn))
        setattr(window,key+'_action',action)
        menu.addAction(action)
    window.sketch_toolbar.addAction(window.arc_action)
    window.housing_dialog = None
    update_actions(window)


def open_form(window, callback, feature=None):
    if window.has_pending_edits() and not window.apply_dimensions():
        return None
    if window.housing_dialog is not None:
        try:
            window.housing_dialog.close()
        except RuntimeError:
            pass
    window.operation_panel.cancel()
    window.viewport.dimensions.reset()
    try:
        return callback(window,feature) if feature else callback(window)
    except ValueError as error:
        window.statusBar().showMessage(str(error),10000)
        return None


def update_actions(window):
    active = bool(window.viewport.sketch.active_id)
    profile = len(window.viewport.profiles.selections) == 1
    window.arc_action.setEnabled(active)
    window.revolve_action.setEnabled(profile)
    window.shell_action.setEnabled(not active and bool(window.document.active_body_ids))
    window.split_action.setEnabled(profile and bool(window.document.active_body_ids))


def description(window, feature):
    p = feature.parameters
    if feature.type == 'revolve':
        return f'Revolve · {p.angle:g}° · {p.operation}\nSketch: {window.body_label(p.sketch_id)}\nEdit Operation changes the angle, axis or operation.'
    if feature.type == 'shell':
        return f'Shell · inward wall {p.thickness:g} mm\nTarget: {window.body_label(p.target_id)}\nOpening faces: {len(p.removed_faces)}'
    if feature.type == 'split':
        extent = 'Through body in both directions' if p.through else f'Finite one-sided extent: {p.distance:g} mm · direction {p.direction:+d}'
        return 'Split by Sketch\n' + extent + '\nBoth portions are retained without clearance.'
    return 'Second retained split portion.\nEdit Operation changes the shared splitting definition.'
