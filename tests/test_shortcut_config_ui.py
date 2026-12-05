import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication, QLineEdit, QComboBox
from hero_cad.document import Document
from hero_cad.presentation_options import PREFIX
from hero_cad.ui.shortcut_config import ShortcutController, SETTINGS_KEY, normalized_key
from hero_cad.ui.dimension_spinbox import DimensionSpinBox
from test_sketch_ui import window, enter, click


def controller(qtbot, *, empty=True):
    w = window(qtbot, empty=empty)
    c = getattr(w, 'shortcuts', None)
    if not isinstance(c, ShortcutController):
        c = ShortcutController(w)
    w.activateWindow()
    w.viewport.setFocus()
    qtbot.waitUntil(w.viewport.hasFocus)
    return w, c


def test_sketch_defaults_share_real_actions_and_document_history(qtbot):
    w, c = controller(qtbot)
    before = w.document.features
    qtbot.keyClick(w.viewport, Qt.Key_L)
    assert w.document.features == before and w.viewport.sketch.active_id is None
    sketch_id = enter(w)
    w.viewport.setFocus()
    qtbot.keyClick(w.viewport, Qt.Key_L)
    assert w.viewport.sketch.controller.name == 'line'
    qtbot.keyClick(w.viewport, Qt.Key_X)
    assert w.viewport.sketch.construction_mode
    frame = w.document.feature(sketch_id).parameters.frame
    click(qtbot, w.viewport, frame, (2, 3))
    click(qtbot, w.viewport, frame, (12, 3))
    entity, = w.document.feature(sketch_id).parameters.entities
    assert entity.construction and entity.x1 == pytest.approx(2, abs=.1)
    undo = QSignalSpy(w.undo_action.triggered)
    qtbot.keyClick(w.viewport, Qt.Key_Z, Qt.ControlModifier)
    assert undo.count() == 1 and not w.document.feature(sketch_id).parameters.entities
    assert not c.conflicts()


def test_bare_and_modified_modeling_keys_pause_during_text_and_numeric_input(qtbot):
    w, c = controller(qtbot)
    enter(w)
    line = QSignalSpy(w.tool_actions['line'].triggered)
    before = w.document.features, tuple(w.document._undo)
    field = QLineEdit(w.viewport)
    field.show()
    field.setFocus()
    qtbot.waitUntil(field.hasFocus)
    qtbot.keyClicks(field, 'elrcxm')
    assert field.text() == 'elrcxm' and line.count() == 0
    c.set_binding('tool.line', 'Ctrl+Alt+L')
    qtbot.keyClick(field, Qt.Key_L, Qt.ControlModifier | Qt.AltModifier)
    assert line.count() == 0
    undo = QSignalSpy(w.undo_action.triggered)
    field.insert(' precise')
    text_before_undo = field.text()
    qtbot.keyClick(field, Qt.Key_Z, Qt.ControlModifier)
    assert undo.count() == 0 and field.text() != text_before_undo
    numeric = DimensionSpinBox(w.viewport)
    numeric.move(5, 40)
    numeric.setDecimals(9)
    numeric.setRange(-100, 100)
    numeric.setValue(12.125)
    numeric.show()
    numeric.setFocus()
    qtbot.waitUntil(numeric.hasFocus)
    qtbot.keyClick(numeric, Qt.Key_L, Qt.ControlModifier | Qt.AltModifier)
    assert line.count() == 0 and numeric.value() == 12.125
    choice = QComboBox(w.viewport)
    choice.addItems(['Line', 'Circle', 'Move'])
    choice.show()
    choice.setFocus()
    qtbot.waitUntil(choice.hasFocus)
    circle = QSignalSpy(w.tool_actions['circle'].triggered)
    qtbot.keyClick(choice, Qt.Key_C)
    assert choice.currentText() == 'Circle' and circle.count() == 0
    assert (w.document.features, tuple(w.document._undo)) == before


def test_contexts_allow_shared_keys_without_ambiguous_dispatch(qtbot):
    w, c = controller(qtbot)
    c.set_binding('view.previous', 'L')
    w.previous_view_action.setEnabled(True)
    previous, line = QSignalSpy(w.previous_view_action.triggered), QSignalSpy(w.tool_actions['line'].triggered)
    qtbot.keyClick(w.viewport, Qt.Key_L)
    assert previous.count() == 1 and line.count() == 0
    enter(w)
    w.previous_view_action.setEnabled(True)  # Context, not enabled state, must govern dispatch.
    w.viewport.setFocus()
    qtbot.keyClick(w.viewport, Qt.Key_L)
    assert previous.count() == 1 and line.count() == 1


def test_conflicts_are_atomic_and_include_established_file_shortcuts(qtbot):
    w, c = controller(qtbot)
    before = c.bindings(), w.preference_store.settings.value(SETTINGS_KEY)
    with pytest.raises(ValueError, match='conflicts'):
        c.set_binding('tool.line', 'E')
    with pytest.raises(ValueError, match='reserved'):
        c.set_binding('model.extrude', 'Ctrl+S')
    assert (c.bindings(), w.preference_store.settings.value(SETTINGS_KEY)) == before
    c.apply_bindings({'tool.line': 'R', 'tool.rectangle': 'L'})
    assert c.bindings()['tool.line'] == ('R',) and c.bindings()['tool.rectangle'] == ('L',)


@pytest.mark.parametrize('value', ['Tab', 'Esc', 'Return', 'Delete', 'Backspace', '1', '-', '.',
                                   'Ctrl+X, Ctrl+Y', 'Ctrl+C', 'Ctrl+N', 'Shift', 'Ctrl'])
def test_reserved_or_incomplete_shortcuts_preserve_existing_input(value):
    with pytest.raises(ValueError):
        normalized_key(value, 'model.extrude')


def test_settings_survive_restart_reset_and_high_vis_uses_existing_preference(qtbot):
    w, c = controller(qtbot)
    c.apply_bindings({'tool.line': 'Ctrl+Alt+L', 'tool.circle': '', 'view.high_vis': 'Ctrl+Alt+H'})
    assert w.preference_store.get(PREFIX+'high_vis_shortcut') == 'Ctrl+Alt+H'
    stored = json.loads(w.preference_store.settings.value(SETTINGS_KEY))
    assert 'view.high_vis' not in stored['bindings']
    w.close()
    w2, c2 = controller(qtbot)
    assert c2.bindings()['tool.line'] == ('Ctrl+Alt+L',) and not c2.bindings()['tool.circle']
    assert c2.bindings()['view.high_vis'] == ('Ctrl+Alt+H',)
    c2.reset()
    assert c2.bindings()['tool.line'] == ('L',) and c2.bindings()['tool.circle'] == ('C',)
    assert w2.preference_store.get(PREFIX+'high_vis_shortcut') == 'Ctrl+Shift+H'
    assert json.loads(w2.preference_store.settings.value(SETTINGS_KEY))['bindings'] == {}


def test_external_high_vis_changes_conflict_safely_and_keep_palette_compatibility(qtbot):
    w, c = controller(qtbot)
    c.set_binding('view.fit', 'Ctrl+Alt+V')
    w.preference_store.set(PREFIX+'high_vis_shortcut', 'Ctrl+Alt+V')
    assert c.conflicts()
    fit = QSignalSpy(w.fit_action.triggered)
    qtbot.keyClick(w.viewport, Qt.Key_V, Qt.ControlModifier | Qt.AltModifier)
    assert fit.count() == 0 and not w.presentation.high_vis
    assert 'Conflicting shortcuts' in w.statusBar().currentMessage()
    w.preference_store.set(PREFIX+'high_vis_shortcut', 'Ctrl+Alt+H')
    qtbot.keyClick(w.viewport, Qt.Key_H, Qt.ControlModifier | Qt.AltModifier)
    assert w.presentation.high_vis


def test_searchable_shortcut_dialog_assigns_resets_and_reports_conflicts(qtbot):
    w, c = controller(qtbot)
    c.show_dialog()
    dialog = c.dialog
    qtbot.addWidget(dialog)
    dialog.search.setText('tool.line')
    assert dialog.table.rowCount() == 1
    dialog.table.selectRow(0)
    dialog.editor.setKeySequence(QKeySequence('Ctrl+Alt+L'))
    qtbot.mouseClick(dialog.assign, Qt.LeftButton)
    assert c.bindings()['tool.line'] == ('Ctrl+Alt+L',)
    dialog.editor.setKeySequence(QKeySequence('E'))
    qtbot.mouseClick(dialog.assign, Qt.LeftButton)
    assert 'conflicts' in dialog.message.text()
    assert c.bindings()['tool.line'] == ('Ctrl+Alt+L',)
    qtbot.mouseClick(dialog.reset_selected, Qt.LeftButton)
    assert c.bindings()['tool.line'] == ('L',)
    dialog.search.setText('Numerical entry')
    assert dialog.table.rowCount() == 1
    dialog.table.selectRow(0)
    assert not dialog.editor.isEnabled()


def test_save_shortcut_keeps_pending_numeric_publication_while_modeling_keys_are_blocked(qtbot, tmp_path):
    w, c = controller(qtbot, empty=False)
    path = tmp_path/'keyboard-save.hcad'
    w.document.save(path)
    w.browser.setCurrentItem(w.browser_items[('box', w.document.features[0].id)])
    w.fields['width'].setValue(42)
    w.fields['width'].setFocus()
    qtbot.waitUntil(w.fields['width'].hasFocus)
    save = QSignalSpy(w.save_action.triggered)
    qtbot.keyClick(w.fields['width'], Qt.Key_S, Qt.ControlModifier)
    assert save.count() == 1
    assert w.document.parameters.width == 42 and Document.load(path).parameters.width == 42
    c.apply_bindings({'model.extrude': '', 'file.save': 'E'})
    editor = QLineEdit(w.viewport)
    editor.show()
    editor.setFocus()
    qtbot.waitUntil(editor.hasFocus)
    qtbot.keyClick(editor, Qt.Key_E)
    assert editor.text() == 'e' and save.count() == 1
