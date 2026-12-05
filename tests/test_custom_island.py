"""Custom island changes presentation, never actions or model history."""
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt, QPoint, QSettings
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QPushButton

from hero_cad.document import Document
from hero_cad.ui.island_configuration import (
    SETTINGS_KEY, defaults, validate_layout, read_layout, commands_for,
)
from hero_cad.ui.main_window import MainWindow
from test_tool_island import ready
from test_sketch_ui import enter


def catalogue():
    contexts = {'sketch.new': ('model', 'face'), 'model.extrude': ('model', 'face'),
                'tool.line': ('sketch',), 'tool.rectangle': ('sketch',),
                'sketch.finish': ('sketch',)}
    registry = SimpleNamespace(commands={key: SimpleNamespace(contexts=value) for key, value in contexts.items()})
    registry.for_context = lambda context: tuple(key for key, command in registry.commands.items() if context in command.contexts)
    return registry


def test_custom_layout_pure_validation_scope_order_and_new_commands():
    registry = catalogue()
    config = defaults(registry)
    config['contexts']['model'] = {'order': ['model.extrude', 'sketch.new'], 'hidden': ['sketch.new']}
    config['contexts']['sketch'] = {'order': ['sketch.finish', 'tool.rectangle', 'tool.line'], 'hidden': ['tool.line']}
    assert validate_layout(config) == config
    assert commands_for(config, registry, 'model') == ('model.extrude',)
    assert commands_for(config, registry, 'face') == ('model.extrude',)
    assert commands_for(config, registry, 'sketch') == ('sketch.finish', 'tool.rectangle')
    registry.commands['tool.center_rectangle'] = SimpleNamespace(contexts=('sketch',))
    assert commands_for(config, registry, 'sketch') == ('sketch.finish', 'tool.rectangle', 'tool.center_rectangle')
    config['contexts']['sketch']['order'].append('future.unknown')
    assert 'future.unknown' not in commands_for(config, registry, 'sketch')


@pytest.mark.parametrize('mutate', [
    lambda x: x.update(version=True), lambda x: x.update(version=2),
    lambda x: x.update(format='other'), lambda x: x.update(unexpected=1),
    lambda x: x.update(width=10000000), lambda x: x.update(height=0),
    lambda x: x.update(button_height=1), lambda x: x.update(spacing=100),
    lambda x: x.update(width=292.0), lambda x: x.update(width=True),
    lambda x: x['contexts'].pop('sketch'),
    lambda x: x['contexts']['model']['order'].append('sketch.new'),
    lambda x: x['contexts']['model'].update(hidden=['missing.command']),
    lambda x: x['contexts']['sketch']['order'].append('../bad'),
])
def test_custom_layout_invalid_configuration_rejected(mutate):
    value = defaults(catalogue())
    mutate(value)
    with pytest.raises(ValueError):
        validate_layout(value)


@pytest.mark.parametrize('raw', ['', '{', 'true', '[]', '{"format":"a","format":"b"}', 'x'*65537])
def test_corrupt_custom_settings_retain_default_accessibility(tmp_path, raw):
    settings = QSettings(str(tmp_path/'bad.ini'), QSettings.IniFormat)
    settings.setValue(SETTINGS_KEY, raw)
    assert read_layout(settings, catalogue()) == defaults(catalogue())


def custom_window(qtbot, settings=None):
    window = MainWindow(settings=settings)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    ready(qtbot, window)
    return window


def test_editor_apply_cancel_and_model_sketch_independence(qtbot, monkeypatch):
    window = custom_window(qtbot)
    island = window.tool_island
    before = window.document.features, tuple(window.document._undo), window.document.shape
    monkeypatch.setattr(Document, '_regenerate', lambda *args, **kwargs: pytest.fail('Layout regenerated geometry'))
    original = deepcopy(island.custom_layout)
    qtbot.mouseClick(island.configure_button, Qt.LeftButton)
    editor = island.configuration_dialog
    listing = editor.lists['model']
    assert editor.isVisible() and listing.count() > 1
    moved = listing.item(1).data(Qt.UserRole)
    listing.setCurrentRow(1)
    up = next(button for button in editor.findChildren(QPushButton) if button.text() == 'Move Up' and button.isVisible())
    qtbot.mouseClick(up, Qt.LeftButton)
    assert listing.item(0).data(Qt.UserRole) == moved
    hidden = listing.item(1).data(Qt.UserRole)
    listing.item(1).setCheckState(Qt.Unchecked)
    editor.dimensions['width'].setValue(350)
    qtbot.mouseClick(editor.buttons.button(QDialogButtonBox.Cancel), Qt.LeftButton)
    assert island.custom_layout == original and island.preset == 'Medium'
    island.configure()
    listing = editor.lists['model']
    listing.setCurrentRow(1)
    qtbot.mouseClick(up, Qt.LeftButton)
    listing.item(1).setCheckState(Qt.Unchecked)
    editor.dimensions['width'].setValue(350)
    qtbot.mouseClick(editor.buttons.button(QDialogButtonBox.Apply), Qt.LeftButton)
    assert island.preset == 'Custom' and island.width() == 350
    assert island.visible_commands[0] == moved and hidden not in island.visible_commands
    assert island.registry.commands[hidden].action.isVisible()
    assert island.buttons[hidden].defaultAction() is island.registry.commands[hidden].action
    assert (window.document.features, tuple(window.document._undo), window.document.shape) == before
    island.set_context('sketch')
    assert island.visible_commands == island.registry.for_context('sketch')
    island.set_preset('Medium')
    island.set_context('model')
    assert island.visible_commands == island.registry.for_context('model')
    island.set_preset('Custom')
    assert island.visible_commands[0] == moved and hidden not in island.visible_commands


def test_custom_configuration_persists_restart_and_excludes_native_documents(qtbot, tmp_path):
    settings_path = str(tmp_path/'layout.ini')
    window = custom_window(qtbot, QSettings(settings_path, QSettings.IniFormat))
    island = window.tool_island
    value = deepcopy(island.custom_layout)
    commands = value['contexts']['sketch']['order']
    commands.reverse()
    value['contexts']['sketch']['hidden'] = ['tool.circle']
    value.update(width=400, height=430, button_height=44, spacing=8)
    island.set_custom_layout(value)
    island.place(QPoint(30, 40))
    island.save_layout()
    stored = json.loads(window.preferences.value(SETTINGS_KEY))
    assert stored == value
    other = custom_window(qtbot, QSettings(settings_path, QSettings.IniFormat))
    restored = other.tool_island
    assert restored.preset == 'Custom' and restored.custom_layout == value
    assert restored.size().width() == 400 and restored.size().height() == 430
    assert restored.pos() == QPoint(30, 40)
    sid = enter(other)
    assert 'tool.circle' not in restored.visible_commands
    expected = commands_for(value, other.commands, 'sketch')
    assert restored.visible_commands == expected
    assert all(restored.buttons[key].minimumHeight() == 44 for key in expected)
    other.document.save(tmp_path/'layout-free.hcad')
    text = other.document.path.read_text()
    assert 'hero-tool-island' not in text and 'custom_v1' not in text
    assert Document.load(other.document.path).features == other.document.features
    assert other.document.statuses[sid].valid


def test_custom_reset_resize_and_new_registry_command(qtbot):
    window = custom_window(qtbot)
    island = window.tool_island
    custom = deepcopy(island.custom_layout)
    custom['contexts']['model']['hidden'] = list(custom['contexts']['model']['order'])
    custom.update(width=640, height=800)
    island.set_custom_layout(custom)
    assert not island.visible_commands
    action = QAction('Future tool', window)
    window.commands.register('model.future', action, contexts=('model',))
    island.set_context('model')
    assert island.visible_commands == ('model.future',) and island.buttons['model.future'].defaultAction() is action
    island.set_collapsed(True)
    assert island.width() == 142 and not island.configure_button.isVisible()
    island.set_collapsed(False)
    viewport_size = window.viewport.size()
    window.viewport.setFixedSize(230, 210)
    QApplication.processEvents()
    assert island.geometry().right() < window.viewport.width() and island.geometry().bottom() < window.viewport.height()
    assert island.configure_button.geometry().right() < island.header.width()
    window.viewport.setFixedSize(viewport_size)
    QApplication.processEvents()
    editor = island.configure()
    qtbot.mouseClick(editor.buttons.button(QDialogButtonBox.RestoreDefaults), Qt.LeftButton)
    qtbot.mouseClick(editor.buttons.button(QDialogButtonBox.Apply), Qt.LeftButton)
    assert island.custom_layout == defaults(window.commands)
    assert island.visible_commands == window.commands.for_context('model')


def test_loaded_layout_discovers_late_commands_without_rewriting_user_choices(qtbot, tmp_path):
    original = custom_window(qtbot)
    value = deepcopy(original.tool_island.custom_layout)
    late = {'model.move', 'sketch.construction'}
    for scope, hidden in (('model', 'sketch.new'), ('sketch', 'tool.circle')):
        config = value['contexts'][scope]
        config['order'] = [key for key in reversed(config['order']) if key not in late]
        config['hidden'] = [hidden]
    settings = QSettings(str(tmp_path/'earlier-layout.ini'), QSettings.IniFormat)
    stored = json.dumps(value)
    settings.setValue(SETTINGS_KEY, stored)
    settings.setValue('tool_island/v1/size', 'Custom')
    restored = custom_window(qtbot, settings)
    island = restored.tool_island
    for scope, identifier in (('model', 'model.move'), ('sketch', 'sketch.construction')):
        expected = value['contexts'][scope]
        actual = island.custom_layout['contexts'][scope]
        assert actual['order'][:len(expected['order'])] == expected['order']
        assert actual['hidden'] == expected['hidden'] and identifier in actual['order']
        island.set_context(scope)
        assert identifier in island.visible_commands
        assert expected['hidden'][0] not in island.visible_commands
    assert settings.value(SETTINGS_KEY) == stored
    assert island.buttons['model.move'].text() == 'Move / Rotate'
    assert restored.move_body_action.text() == 'Move / Rotate Body…'
    assert island.buttons['sketch.construction'].text() == 'Construction'
    assert restored.commands.commands['sketch.construction'].action.text() == 'Toggle Construction'


@pytest.mark.parametrize('opacity', [50, 100])
def test_custom_layout_preserves_native_popup_exposure_cleanup(qtbot, monkeypatch, opacity):
    import test_dimension_overlay_ui as overlay
    from test_sketch_ui import window as seeded_window
    window = seeded_window(qtbot)
    island = ready(qtbot, window)
    layout = deepcopy(island.custom_layout)
    layout.update(width=430, height=450, button_height=40, spacing=10)
    island.set_custom_layout(layout)
    # Exercise the existing real native-pixel regression with custom dimensions
    # rather than replacing it with a mocked paint/update assertion.
    monkeypatch.setattr(overlay, 'window', lambda *_: window)
    overlay.test_numeric_overlay_restores_island_native_pixels(qtbot, 'Custom', 'Slot', opacity)
