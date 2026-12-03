"""Small, versioned presentation-only layout for the existing command island."""
import json
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTabWidget, QWidget, QListWidget,
    QListWidgetItem, QPushButton, QFormLayout, QSpinBox, QDialogButtonBox,
)


SETTINGS_KEY = 'tool_island/custom_v1'
SCOPES = ('model', 'sketch')
BOUNDS = {'width': (212, 640), 'height': (220, 800),
          'button_height': (30, 64), 'spacing': (0, 16)}
DIMENSIONS = {'width': 292, 'height': 352, 'button_height': 30, 'spacing': 5}


def defaults(registry):
    return {'format': 'hero-tool-island', 'version': 1, **DIMENSIONS,
            'contexts': {scope: {'order': [key for key, command in registry.commands.items()
                                          if scope in command.contexts or scope == 'model' and 'face' in command.contexts],
                                 'hidden': []}
                         for scope in SCOPES}}


def validate_layout(value):
    fields = {'format', 'version', 'contexts', *DIMENSIONS}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError('Invalid HERO Tools layout fields')
    if value['format'] != 'hero-tool-island' or type(value['version']) is not int or value['version'] != 1:
        raise ValueError('Unsupported HERO Tools layout format or version')
    result = {'format': value['format'], 'version': 1}
    for key, (low, high) in BOUNDS.items():
        number = value[key]
        if type(number) is not int or not low <= number <= high:
            raise ValueError('Invalid HERO Tools '+key.replace('_', ' '))
        result[key] = number
    contexts = value['contexts']
    if not isinstance(contexts, dict) or set(contexts) != set(SCOPES):
        raise ValueError('HERO Tools requires separate model and sketch layouts')
    result['contexts'] = {}
    for scope in SCOPES:
        context = contexts[scope]
        if not isinstance(context, dict) or set(context) != {'order', 'hidden'}:
            raise ValueError('Invalid HERO Tools context fields')
        for key in ('order', 'hidden'):
            identifiers = context[key]
            if (not isinstance(identifiers, list) or len(identifiers) > 256
                    or any(not isinstance(i, str) or not re.fullmatch(r'[a-z][a-z0-9_.-]{0,127}', i) for i in identifiers)
                    or len(identifiers) != len(set(identifiers))):
                raise ValueError('Invalid or duplicate HERO Tools command identifiers')
        if set(context['hidden']) - set(context['order']):
            raise ValueError('Hidden HERO Tools commands must belong to their layout')
        result['contexts'][scope] = {'order': list(context['order']), 'hidden': list(context['hidden'])}
    return result


def read_layout(settings, registry):
    def unique_object(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError('Duplicate HERO Tools layout fields')
            value[key] = item
        return value
    try:
        raw = settings.value(SETTINGS_KEY, '')
        if not isinstance(raw, str) or len(raw) > 65536:
            raise ValueError('Invalid HERO Tools layout')
        return validate_layout(json.loads(raw, object_pairs_hook=unique_object))
    except (ValueError, TypeError, OverflowError):
        return defaults(registry)


def commands_for(layout, registry, context):
    available = registry.for_context(context)
    scope = 'sketch' if context == 'sketch' else 'model'
    config = layout['contexts'][scope]
    ordered = [key for key in config['order'] if key in available]
    # New commands introduced by a later version stay accessible by default.
    ordered.extend(key for key in available if key not in ordered)
    hidden = set(config['hidden'])
    return tuple(key for key in ordered if key not in hidden)


class IslandConfigurationDialog(QDialog):
    def __init__(self, island):
        super().__init__(island.window())
        self.island = island
        self.setWindowTitle('Customize HERO Tools')
        self.setObjectName('islandConfiguration')
        self.resize(520, 580)
        self.setMinimumSize(380, 400)
        outer = QVBoxLayout(self)
        note = QLabel('Choose visible tools and their order independently for Model and Sketch.\n'
                      'Hidden tools remain available in their normal menus and toolbars.\n'
                      'Apply activates the Custom layout; other size presets retain their defaults.')
        note.setWordWrap(True)
        outer.addWidget(note)
        self.tabs = QTabWidget()
        self.lists = {}
        for scope in SCOPES:
            page = QWidget()
            layout = QVBoxLayout(page)
            commands = QListWidget()
            commands.setObjectName(scope+'IslandCommands')
            commands.setAccessibleName(scope.title()+' tool visibility and order')
            self.lists[scope] = commands
            layout.addWidget(commands)
            row = QHBoxLayout()
            for label, delta in (('Move Up', -1), ('Move Down', 1)):
                button = QPushButton(label)
                button.setAutoDefault(False)
                button.clicked.connect(lambda checked=False, listing=commands, step=delta: self.move(listing, step))
                row.addWidget(button)
            layout.addLayout(row)
            self.tabs.addTab(page, scope.title())
        outer.addWidget(self.tabs, 1)
        form = QFormLayout()
        self.dimensions = {}
        for key, label in (('width', 'Custom width (px)'), ('height', 'Custom height (px)'),
                           ('button_height', 'Button minimum height (px)'), ('spacing', 'Button spacing (px)')):
            spin = QSpinBox()
            spin.setRange(*BOUNDS[key])
            spin.setObjectName(key)
            spin.setAccessibleName(label)
            self.dimensions[key] = spin
            form.addRow(label, spin)
        outer.addLayout(form)
        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        outer.addWidget(self.feedback)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Apply | QDialogButtonBox.Cancel | QDialogButtonBox.RestoreDefaults)
        self.buttons.button(QDialogButtonBox.Apply).clicked.connect(self.apply)
        self.buttons.button(QDialogButtonBox.RestoreDefaults).clicked.connect(lambda: self.populate(defaults(island.registry)))
        self.buttons.rejected.connect(self.reject)
        for button in self.buttons.buttons():
            button.setAutoDefault(False)
            button.setDefault(False)
        outer.addWidget(self.buttons)
        self.populate(island.custom_layout)

    def populate(self, value):
        # The editor lists the current registry only. Unknown saved identifiers
        # are ignored safely rather than becoming executable actions.
        default = defaults(self.island.registry)
        for scope, listing in self.lists.items():
            listing.clear()
            config = value['contexts'][scope]
            available = default['contexts'][scope]['order']
            order = [key for key in config['order'] if key in available]
            order.extend(key for key in available if key not in order)
            for identifier in order:
                command = self.island.registry.commands[identifier]
                item = QListWidgetItem(command.action.text().replace('&', ''), listing)
                item.setData(Qt.UserRole, identifier)
                item.setToolTip(command.description)
                item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Unchecked if identifier in config['hidden'] else Qt.Checked)
            if listing.count():
                listing.setCurrentRow(0)
        for key, spin in self.dimensions.items():
            spin.setValue(value[key])
        self.feedback.clear()

    @staticmethod
    def move(listing, delta):
        old = listing.currentRow()
        new = old+delta
        if old < 0 or not 0 <= new < listing.count():
            return
        item = listing.takeItem(old)
        listing.insertItem(new, item)
        listing.setCurrentRow(new)

    def value(self):
        value = {'format': 'hero-tool-island', 'version': 1,
                 **{key: control.value() for key, control in self.dimensions.items()}, 'contexts': {}}
        for scope, listing in self.lists.items():
            items = [listing.item(i) for i in range(listing.count())]
            value['contexts'][scope] = {
                'order': [item.data(Qt.UserRole) for item in items],
                'hidden': [item.data(Qt.UserRole) for item in items if item.checkState() != Qt.Checked]}
        return validate_layout(value)

    def apply(self):
        try:
            self.island.set_custom_layout(self.value())
        except ValueError as error:
            self.feedback.setText(str(error))
            return False
        self.accept()
        return True
