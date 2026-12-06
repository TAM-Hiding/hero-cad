"""Immediate, categorized views of the same preferences used by quick controls."""
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtGui import QPalette, QColor, QKeySequence
from PySide6.QtWidgets import (
    QDialog, QListWidget, QStackedWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QCheckBox, QComboBox, QSpinBox, QWidget, QLabel,
    QDialogButtonBox, QPushButton, QScrollArea, QLineEdit, QColorDialog, QKeySequenceEdit,
)
from hero_cad.preferences import CATEGORIES, PREFERENCES
from hero_cad.palette import COLORS, PREFIX, ENABLED, hex_color
from hero_cad.ui.dimension_spinbox import DimensionSpinBox


class PreferenceColor(QWidget):
    """Optional RGB override, shared with the existing palette catalogue."""
    def __init__(self, preferences, key):
        super().__init__()
        self.preferences,self.key=preferences,key
        self.field=QLineEdit()
        self.field.setMaxLength(7)
        self.field.setPlaceholderText(COLORS[key[len(PREFIX):]].default or 'Inherit')
        self.field.setAccessibleName(PREFERENCES[key].label+' hexadecimal RGB')
        self.field.editingFinished.connect(self.commit_text)
        picker=QPushButton('Color…')
        picker.clicked.connect(self.pick)
        reset=QPushButton('Inherit')
        reset.clicked.connect(lambda:self.commit(None))
        row=QHBoxLayout(self);row.setContentsMargins(0,0,0,0)
        row.addWidget(self.field,1);row.addWidget(picker);row.addWidget(reset)

    def set_value(self,value):
        with QSignalBlocker(self.field):
            self.field.setText(value or '')

    def commit(self,value):
        self.preferences.set_many({self.key:value,ENABLED:True})
        self.set_value(value)

    def commit_text(self):
        try:
            self.commit(hex_color(self.field.text()) if self.field.text() else None)
        except ValueError:
            self.set_value(self.preferences.get(self.key))

    def pick(self):
        current=self.preferences.get(self.key) or COLORS[self.key[len(PREFIX):]].default or '#FFFFFF'
        color=QColorDialog.getColor(QColor(current),self,'Choose '+PREFERENCES[self.key].label)
        if color.isValid():self.commit(color.name().upper())


class PreferencesDialog(QDialog):
    def __init__(self, preferences, parent=None):
        super().__init__(parent)
        self.preferences = preferences
        self.setWindowTitle('HERO-CAD Settings')
        self.resize(720, 530)
        self.setMinimumSize(580, 420)
        palette = self.palette()
        for role, color in ((QPalette.Window, '#242e34'), (QPalette.WindowText, '#dae5e3'),
                            (QPalette.Base, '#192128'), (QPalette.AlternateBase, '#33434b'),
                            (QPalette.Text, '#dae5e3'), (QPalette.Button, '#33434b'),
                            (QPalette.ButtonText, '#dae5e3'), (QPalette.Highlight, '#865227'),
                            (QPalette.HighlightedText, '#ffe2b4')):
            palette.setColor(role, QColor(color))
        self.setPalette(palette)
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.categories = QListWidget()
        self.categories.addItems(CATEGORIES)
        self.categories.setAccessibleName('Settings category')
        self.categories.setMaximumWidth(210)
        self.pages = QStackedWidget()
        self.controls = {}
        for category in CATEGORIES:
            page = QWidget()
            form = QFormLayout(page)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            for key, spec in PREFERENCES.items():
                if spec.category != category or not spec.exposed:
                    continue
                if spec.color:
                    control=PreferenceColor(preferences,key)
                    form.addRow(spec.label,control)
                elif key.endswith('/high_vis_shortcut'):
                    control=QKeySequenceEdit()
                    control.setMaximumSequenceLength(1)
                    def shortcut_changed(sequence,name=key,control=control):
                        try:preferences.set(name,sequence.toString(QKeySequence.PortableText))
                        except ValueError:
                            with QSignalBlocker(control):control.setKeySequence(QKeySequence(preferences.get(name)))
                    control.keySequenceChanged.connect(shortcut_changed)
                    form.addRow(spec.label,control)
                elif spec.kind is bool:
                    control = QCheckBox(spec.label)
                    control.toggled.connect(lambda value, name=key: preferences.set(name, value))
                    form.addRow(control)
                elif spec.kind is str:
                    control = QComboBox()
                    control.addItems(spec.choices)
                    control.currentTextChanged.connect(lambda value, name=key: preferences.set(name, value))
                    form.addRow(spec.label, control)
                else:
                    control = DimensionSpinBox() if spec.kind is float else QSpinBox()
                    if spec.kind is float:
                        control.setDecimals(6)
                    control.setRange(spec.minimum, spec.maximum)
                    control.setKeyboardTracking(False)
                    control.valueChanged.connect(lambda value, name=key: preferences.set(name, value))
                    form.addRow(spec.label, control)
                control.setAccessibleName(spec.label)
                self.controls[key] = control
                self.update_control(key, preferences.get(key))
            if category == 'Sketching':
                note = QLabel('Individual sketch visibility belongs to the document.\nUse the browser Visible column; editing reveals hidden sketches temporarily.\n\nOpacity controls the dimension popup, not solid transparency.')
                note.setWordWrap(True)
                form.addRow(note)
            if category == 'Viewport':
                note = QLabel('Navigation: Shift-right drag pans; Shift-right double-click returns to the active sketch, or aligns to a face outside sketch mode.\nSelection hitboxes use screen pixels and do not alter geometric precision.')
                note.setWordWrap(True)
                form.addRow(note)
            if category == 'X-ray Appearance':
                note=QLabel('Choose the ordinary model preset and its visible opacity. Higher opacity makes bodies more solid; lower opacity makes them more transparent.\nOff keeps bodies opaque. Automatic X-ray Behavior can temporarily choose another preset.')
                note.setWordWrap(True);form.addRow(note)
            if category == 'Automatic X-ray Behavior':
                note=QLabel('Automatic settings establish initial appearance. Manual changes last for the current context.\nLeaving restores its outer context; ordinary manual X-Ray is remembered.\nFace selection here means the overlapping-face candidate chooser.\nInherit retains outer state, including existing Sketch X-Ray behavior.')
                note.setWordWrap(True);form.addRow(note)
            if category == 'Sketch Visibility':
                note=QLabel('While sketching, surrounding body opacity controls how clearly you see through the model.\nAn explicit automatic Off preset keeps bodies opaque. Active entities, construction references and the support face keep their separate display colors.\nThese settings change presentation only; they do not hide bodies in the document.')
                note.setWordWrap(True);form.addRow(note)
            if category == 'High Visibility Mode':
                note=QLabel('High Vis is a temporary presentation override. It never reveals hidden bodies or changes geometry.\nUse the View menu or its modified keyboard shortcut. Colors also appear in the palette editor.')
                note.setWordWrap(True);form.addRow(note)
                reset=QPushButton('Reset High Vis Defaults')
                if parent is not None and hasattr(parent,'presentation'):
                    reset.clicked.connect(parent.presentation.reset_high_vis_defaults)
                else:
                    reset.clicked.connect(lambda:preferences.restore_category('High Visibility Mode'))
                form.addRow(reset)
            if category == 'Interface' and parent is not None and hasattr(parent,'tool_island'):
                button=QPushButton('Customize HERO Tools…')
                button.clicked.connect(lambda:parent.tool_island.configure())
                form.addRow(button)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            self.pages.addWidget(scroll)
        self.categories.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.categories.setCurrentRow(0)
        row.addWidget(self.categories)
        row.addWidget(self.pages, 1)
        layout.addLayout(row)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.close)
        self.restore_button = QPushButton('Restore Category Defaults')
        self.restore_button.clicked.connect(self.restore_category)
        buttons.addButton(self.restore_button, QDialogButtonBox.ResetRole)
        layout.addWidget(buttons)
        # Enter in a numeric editor must not invoke an implicit category reset
        # (or close the live editor). Explicit clicks/Space still activate buttons.
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
            button.setDefault(False)
        preferences.changed.connect(self.update_control)
        self.update_enabled()

    def update_control(self, key, value):
        control = self.controls.get(key)
        if control is None:
            return
        with QSignalBlocker(control):
            if isinstance(control, PreferenceColor):
                control.set_value(value)
            elif isinstance(control,QKeySequenceEdit):
                control.setKeySequence(QKeySequence(value))
            elif isinstance(control, QCheckBox):
                control.setChecked(value)
            elif isinstance(control, QComboBox):
                control.setCurrentText(value)
            else:
                control.setValue(value)
        self.update_enabled()

    def update_enabled(self):
        opacity = self.controls.get('viewport/v1/sketch_opacity')
        if opacity:
            opacity.setEnabled(self.preferences.get('viewport/v1/sketch_xray'))
        control = self.controls.get('grid/v1/manual_spacing')
        if control:
            control.setEnabled(not self.preferences.get('grid/v1/automatic'))

    def restore_category(self):
        self.preferences.restore_category(CATEGORIES[self.categories.currentRow()])
