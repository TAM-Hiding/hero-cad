"""A bounded, context-aware editor for the existing shared QAction catalogue."""
import json
from PySide6.QtCore import QObject, QEvent, Qt, Signal, QSignalBlocker
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QWidget, QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox, QComboBox,
    QKeySequenceEdit, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QPushButton, QDialogButtonBox,
)
from hero_cad.ui.input_policy import belongs_to


SETTINGS_KEY = 'shortcuts/v1/bindings'
FORMAT = 'hero-keyboard-shortcuts'
DEFAULT_KEYS = {
    'model.extrude': 'E', 'model.move': 'M', 'tool.line': 'L',
    'tool.rectangle': 'R', 'tool.circle': 'C', 'sketch.construction': 'X',
}
RESERVED = {
    'Ctrl+N': 'file.new', 'Ctrl+O': 'file.open', 'Ctrl+S': 'file.save',
    'Ctrl+Shift+S': 'file.save_as', 'Ctrl+Z': 'edit.undo',
    'Ctrl+Shift+Z': 'edit.redo', 'Ctrl+Y': 'edit.redo',
    'Ctrl+C': 'edit.copy', 'Ctrl+V': 'edit.paste', 'Ctrl+X': None, 'Ctrl+A': None,
    'Alt+F4': None, 'Alt+F': None, 'Alt+E': None, 'Alt+V': None, 'Alt+S': None,
}


def key_text(sequence):
    return sequence.toString(QKeySequence.PortableText)


def normalized_key(value, identifier=''):
    if not isinstance(value, str) or len(value) > 64:
        raise ValueError('Use one key or one modifier combination.')
    if not value:
        return ''
    sequence = QKeySequence.fromString(value, QKeySequence.PortableText)
    if sequence.count() != 1 or sequence[0].key() in (0, Qt.Key_unknown):
        raise ValueError('Use one complete key or modifier combination, not a sequence of chords.')
    key, modifiers = sequence[0].key(), sequence[0].keyboardModifiers()
    if key in (Qt.Key_Shift, Qt.Key_Control, Qt.Key_Alt, Qt.Key_Meta, Qt.Key_AltGr):
        raise ValueError('A modifier must be combined with a command key.')
    if key in (Qt.Key_Tab, Qt.Key_Backtab, Qt.Key_Escape, Qt.Key_Delete, Qt.Key_Backspace,
               Qt.Key_Return, Qt.Key_Enter):
        raise ValueError('Tab, Enter, Escape and deletion keys retain their existing input behavior.')
    if not modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
        if Qt.Key_0 <= key <= Qt.Key_9 or key in (Qt.Key_Period, Qt.Key_Plus, Qt.Key_Minus, Qt.Key_Comma):
            raise ValueError('Unmodified numeric keys are reserved for precise dimensional entry.')
    result = key_text(sequence)
    if result in RESERVED and RESERVED[result] != identifier:
        raise ValueError('That combination is reserved for file, editing or window controls.')
    return result


def editing_text(widget):
    while isinstance(widget, QWidget):
        if isinstance(widget, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox, QKeySequenceEdit, QComboBox)):
            return True
        widget = widget.parentWidget()
    return False


def command_contexts(command):
    values = set(command.contexts)
    if not values:
        return {'model', 'sketch'}
    return ({'model'} if values & {'model', 'face'} else set()) | ({'sketch'} if 'sketch' in values else set())


class ShortcutController(QObject):
    changed = Signal()

    def __init__(self, window, settings=None):
        super().__init__(window)
        self.window = window
        self.registry = window.commands
        self.settings = window.preference_store.settings if settings is None else settings
        self.dialog = None
        self._changing = False
        self._add_established_commands()
        self.defaults = {}
        for identifier, command in self.registry.commands.items():
            sequences = tuple(command.action.shortcuts())
            if identifier in DEFAULT_KEYS and not sequences:
                sequences = (QKeySequence(DEFAULT_KEYS[identifier]),)
                command.action.setShortcuts(sequences)
            if identifier in DEFAULT_KEYS:
                command.action.setAutoRepeat(False)
            if identifier == 'view.high_vis':
                from hero_cad.presentation_options import OPTIONS
                self.defaults[identifier] = (QKeySequence(OPTIONS['high_vis_shortcut'][2]),)
            else:
                self.defaults[identifier] = sequences
            command.action.changed.connect(self._action_changed)
        self._load()
        QApplication.instance().installEventFilter(self)

    def _add_established_commands(self):
        # These are the original menu actions, not duplicated file callbacks.
        window = self.window
        for identifier, name in (('file.new', 'new_action'), ('file.open', 'open_action')):
            if identifier not in self.registry.commands and hasattr(window, name):
                self.registry.register(identifier, getattr(window, name))
        if 'file.save_as' not in self.registry.commands:
            for action in window.findChildren(QAction):
                if key_text(action.shortcut()) == 'Ctrl+Shift+S':
                    self.registry.register('file.save_as', action)
                    break
        if 'sketch.construction' not in self.registry.commands:
            action = QAction('Toggle Construction', window)
            action.setIconText('Construction')
            action.triggered.connect(window.construction_key)
            self.registry.register('sketch.construction', action, contexts=('sketch',),
                                   description='Convert selected geometry or toggle construction drawing.')
        # update_commands may still enable/disable this legacy object. Its empty
        # key avoids a second independent X receiver while preserving that API.
        if hasattr(window, 'construction_shortcut'):
            window.construction_shortcut.setKey(QKeySequence())

    def bindings(self, overrides=None):
        result = {identifier: tuple(key_text(s) for s in command.action.shortcuts() if not s.isEmpty())
                  for identifier, command in self.registry.commands.items()}
        if overrides:
            for identifier, value in overrides.items():
                result[identifier] = (value,) if value else ()
        return result

    def conflicts(self, bindings=None):
        bindings = self.bindings() if bindings is None else bindings
        conflicts = []
        ids = tuple(bindings)
        for index, identifier in enumerate(ids):
            contexts = command_contexts(self.registry.commands[identifier])
            for other in ids[index+1:]:
                shared = set(bindings[identifier]) & set(bindings[other])
                if shared and contexts & command_contexts(self.registry.commands[other]):
                    conflicts.append((identifier, other, sorted(shared)[0]))
        return tuple(conflicts)

    def apply_bindings(self, overrides):
        if not isinstance(overrides, dict) or not set(overrides) <= set(self.registry.commands):
            raise ValueError('Unknown command in shortcut configuration.')
        validated = {identifier: normalized_key(value, identifier) for identifier, value in overrides.items()}
        if 'view.high_vis' in validated:
            from hero_cad.presentation_options import shortcut
            validated['view.high_vis'] = shortcut(validated['view.high_vis'])
        conflict = self.conflicts(self.bindings(validated))
        if conflict:
            first, second, key = conflict[0]
            raise ValueError(f'{key} conflicts between {self.label(first)} and {self.label(second)} in a shared context.')
        self._changing = True
        try:
            for identifier, value in validated.items():
                if identifier == 'view.high_vis':
                    from hero_cad.presentation_options import PREFIX
                    self.window.preference_store.set(PREFIX+'high_vis_shortcut', value)
                else:
                    self.registry.commands[identifier].action.setShortcut(QKeySequence(value))
            self._save()
        finally:
            self._changing = False
        self.changed.emit()

    def set_binding(self, identifier, value):
        self.apply_bindings({identifier: value})

    def reset(self, identifier=None):
        identifiers = tuple(self.defaults) if identifier is None else (identifier,)
        if not set(identifiers) <= set(self.defaults):
            raise ValueError('Unknown command in shortcut configuration.')
        desired = self.bindings()
        desired.update({name: tuple(key_text(value) for value in self.defaults[name]) for name in identifiers})
        conflict = self.conflicts(desired)
        if conflict:
            first, second, key = conflict[0]
            raise ValueError(f'{key} conflicts between {self.label(first)} and {self.label(second)} in a shared context.')
        self._changing = True
        try:
            for name in identifiers:
                if name == 'view.high_vis':
                    from hero_cad.presentation_options import PREFIX
                    self.window.preference_store.set(PREFIX+'high_vis_shortcut', desired[name][0] if desired[name] else '')
                else:
                    self.registry.commands[name].action.setShortcuts(self.defaults[name])
            self._save()
        finally:
            self._changing = False
        self.changed.emit()

    def _load(self):
        raw = self.settings.value(SETTINGS_KEY, '')
        if not isinstance(raw, str) or not raw or len(raw) > 32768:
            return
        try:
            data = json.loads(raw)
            if (type(data) is not dict or set(data) != {'format', 'version', 'bindings'}
                    or data['format'] != FORMAT or type(data['version']) is not int or data['version'] != 1
                    or type(data['bindings']) is not dict or len(data['bindings']) > 256):
                return
            # Removed commands need not invalidate unrelated surviving commands.
            known = {key: value for key, value in data['bindings'].items()
                     if key in self.registry.commands and key != 'view.high_vis'}
            self.apply_bindings(known)
        except (ValueError, TypeError):
            # Invalid/conflicting stored choices leave the complete default set.
            return

    def _save(self):
        overrides = {}
        for identifier, command in self.registry.commands.items():
            if identifier == 'view.high_vis':
                continue  # Its existing presentation preference is authoritative.
            values = tuple(command.action.shortcuts())
            if values != self.defaults[identifier]:
                overrides[identifier] = key_text(values[0]) if values else ''
        self.settings.setValue(SETTINGS_KEY, json.dumps({'format': FORMAT, 'version': 1, 'bindings': overrides}, sort_keys=True))
        self.settings.sync()

    def _action_changed(self):
        if not self._changing:
            self.changed.emit()

    def label(self, identifier):
        return self.registry.commands[identifier].action.text().replace('&', '').rstrip('…')

    def eventFilter(self, watched, event):
        if event.type() not in (QEvent.ShortcutOverride, QEvent.KeyPress) or not belongs_to(watched, self.window):
            return False
        sequence = key_text(QKeySequence(event.keyCombination()))
        matches = [identifier for identifier, values in self.bindings().items() if sequence in values]
        if not matches:
            return False
        # Claim overrides even in text fields: otherwise the QAction's native
        # WindowShortcut could fire before its editor receives this key press.
        if event.type() == QEvent.ShortcutOverride:
            event.accept()
            return True
        if watched.window() is not self.window:
            return False
        context = 'sketch' if self.window.viewport.sketch.active_id else 'model'
        eligible = [identifier for identifier in matches
                    if context in command_contexts(self.registry.commands[identifier])
                    and self.registry.commands[identifier].action.isEnabled()]
        if editing_text(watched) or editing_text(QApplication.focusWidget()):
            # File shortcuts retain their established pending-input publication
            # behavior; Ctrl+Z/Ctrl+C and bare modeling keys belong to the editor.
            modified = bool(event.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))
            eligible = [identifier for identifier in eligible if modified and identifier.startswith('file.')]
            if not eligible:
                return False
        if len(eligible) == 1:
            action = self.registry.commands[eligible[0]].action
            if not event.isAutoRepeat() or action.autoRepeat():
                self.registry.execute(eligible[0])
        elif len(eligible) > 1:
            self.window.statusBar().showMessage('Conflicting shortcuts: open Settings → Keyboard Shortcuts.', 5000)
        event.accept()
        return True

    def show_dialog(self):
        if self.dialog is None:
            self.dialog = ShortcutDialog(self)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()


class ShortcutDialog(QDialog):
    def __init__(self, controller):
        super().__init__(controller.window)
        self.controller = controller
        self.setWindowTitle('Keyboard Shortcuts')
        self.resize(690, 540)
        layout = QVBoxLayout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Search commands, contexts or bindings')
        self.search.setAccessibleName('Search keyboard shortcuts')
        layout.addWidget(self.search)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(['Command', 'Context', 'Shortcut'])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        self.editor = QKeySequenceEdit()
        self.editor.setMaximumSequenceLength(1)
        self.editor.setAccessibleName('Command shortcut')
        row = QHBoxLayout()
        row.addWidget(self.editor)
        self.assign = QPushButton('Assign')
        self.clear = QPushButton('Clear')
        self.reset_selected = QPushButton('Reset command')
        for button in (self.assign, self.clear, self.reset_selected):
            row.addWidget(button)
        layout.addLayout(row)
        self.message = QLabel('Modeling shortcuts pause during text and numerical editing. Tab and Escape keep their input behavior.')
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        buttons = QDialogButtonBox(QDialogButtonBox.Close | QDialogButtonBox.RestoreDefaults)
        buttons.rejected.connect(self.hide)
        buttons.button(QDialogButtonBox.RestoreDefaults).clicked.connect(self.reset_all)
        layout.addWidget(buttons)
        self.search.textChanged.connect(self.populate)
        self.table.itemSelectionChanged.connect(self.selected)
        self.assign.clicked.connect(lambda: self.apply(key_text(self.editor.keySequence())))
        self.clear.clicked.connect(lambda: self.apply(''))
        self.reset_selected.clicked.connect(self.reset_one)
        self.controller.changed.connect(self.populate)
        self.populate()

    def current(self):
        item = self.table.item(self.table.currentRow(), 0)
        return item.data(Qt.UserRole) if item is not None else None

    def populate(self, *_):
        selected = self.current()
        query = self.search.text().casefold()
        conflicts = {identifier for first, second, _ in self.controller.conflicts() for identifier in (first, second)}
        rows = []
        bindings = self.controller.bindings()
        for identifier, command in self.controller.registry.commands.items():
            contexts = 'Global' if not command.contexts else ' / '.join(sorted(command_contexts(command))).title()
            binding = ' / '.join(bindings[identifier])
            label = self.controller.label(identifier)
            if query and query not in (' '.join((identifier, label, contexts, binding, command.description))).casefold():
                continue
            rows.append((identifier, label, contexts, binding+(' ⚠ Conflict' if identifier in conflicts else '')))
        for identifier, label, binding in (('reserved.numeric', 'Numerical entry (existing)', 'Tab'),
                                            ('reserved.cancel', 'Cancel (existing)', 'Esc')):
            if not query or query in (label+' '+binding).casefold():
                rows.append((identifier, label, 'Input', binding))
        with QSignalBlocker(self.table):
            self.table.setRowCount(len(rows))
            for index, (identifier, label, contexts, binding) in enumerate(sorted(rows, key=lambda row: row[1])):
                for column, value in enumerate((label, contexts, binding)):
                    item = QTableWidgetItem(value)
                    if column == 0:
                        item.setData(Qt.UserRole, identifier)
                    self.table.setItem(index, column, item)
                if identifier == selected:
                    self.table.selectRow(index)
        self.table.resizeColumnsToContents()
        self.selected()

    def selected(self):
        identifier = self.current()
        editable = identifier in self.controller.registry.commands
        for control in (self.editor, self.assign, self.clear, self.reset_selected):
            control.setEnabled(editable)
        if editable:
            values = self.controller.bindings()[identifier]
            self.editor.setKeySequence(QKeySequence(values[0] if values else ''))

    def apply(self, value):
        try:
            self.controller.set_binding(self.current(), value)
            self.message.setText('Shortcut updated. Changes apply immediately and persist between launches.')
        except ValueError as error:
            self.message.setText(str(error))

    def reset_one(self):
        try:
            self.controller.reset(self.current())
            self.message.setText('Command restored to its default binding.')
        except ValueError as error:
            self.message.setText(str(error))

    def reset_all(self):
        self.controller.reset()
        self.message.setText('All keyboard shortcuts restored to defaults.')
