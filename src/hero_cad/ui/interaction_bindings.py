"""Bind interaction tools to the established actions and application settings."""
from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QAction, QKeySequence

from hero_cad.inference_preferences import OPTIONS, PREFIX
from hero_cad.ui.sketch_clipboard import SketchClipboardController


def install(window, edit_menu, view_menu):
    viewport, store = window.viewport, window.preference_store
    window.angle_snap_action = QAction('Angle Snap', window)
    window.angle_snap_action.setCheckable(True)
    window.angle_snap_action.setToolTip(
        'Acquire local horizontal/vertical and reference parallel/perpendicular directions. '
        'Alt releases the angle; Shift locks it after placement begins. '
        'These modifiers and tolerances are configurable in Preferences.')
    window.sketch_toolbar.insertAction(window.auto_grid_action, window.angle_snap_action)
    window.commands.register('sketch.snap_angle', window.angle_snap_action, contexts=('sketch',))
    window.angle_snap_action.toggled.connect(lambda value: store.set(PREFIX+'enabled', value))

    def inference_changed(keys=()):
        if keys and not any(key.startswith(PREFIX) for key in keys):
            return
        options = {key: store.get(PREFIX+key) for key in OPTIONS}
        with QSignalBlocker(window.angle_snap_action):
            window.angle_snap_action.setChecked(options['enabled'])
        viewport.sketch.set_inference_options(options)

    store.batch_changed.connect(inference_changed)
    inference_changed()
    window.reset_high_vis_action = view_menu.addAction('Reset High Vis Defaults')
    window.reset_high_vis_action.triggered.connect(window.presentation.reset_high_vis_defaults)

    clipboard = window.sketch_clipboard = SketchClipboardController(window)
    edit_menu.addSeparator()
    for identifier, attribute, title, shortcut, callback in (
            ('edit.copy', 'copy_sketch_action', 'Copy Sketch Geometry', QKeySequence.Copy, clipboard.copy),
            ('edit.paste', 'paste_sketch_action', 'Paste Sketch Geometry…', QKeySequence.Paste, clipboard.paste),
            ('edit.paste_in_place', 'paste_in_place_action', 'Paste in Place', None, clipboard.paste_in_place),
            ('edit.duplicate', 'duplicate_sketch_action', 'Duplicate Sketch Geometry…', None, clipboard.duplicate)):
        action = QAction(title, window)
        action.setIconText(title.replace(' Sketch Geometry', ''))
        if shortcut is not None:
            action.setShortcut(shortcut)
        action.setAutoRepeat(False)
        action.triggered.connect(callback)
        edit_menu.addAction(action)
        setattr(window, attribute, action)
        window.commands.register(identifier, action, contexts=('sketch',))
    clipboard.changed.connect(window.update_actions)

    def reference_picked(identifier):
        key = ('offset_plane', identifier)
        item = window.browser_items.get(key)
        if item is not None:
            window.browser.setCurrentItem(item)

    viewport.referencePicked.connect(reference_picked)
    viewport.reference_candidate = window.construction_planes.pick
    def operation_active():
        from shiboken6 import isValid
        dialog = getattr(window, 'housing_dialog', None)
        return bool(window.operation_panel.active or clipboard.active
                    or getattr(window, 'temporary_preview', None) is not None
                    or (dialog is not None and isValid(dialog) and dialog.isVisible()
                        and not getattr(dialog, '_applying', False)))
    viewport.operation_active = operation_active
    window.selection_choice.setCurrentIndex(window.selection_choice.findData('smart'))
    update_actions(window)


def update_actions(window):
    active = window.viewport.sketch.active_id is not None
    window.commands.enable('sketch.snap_angle', active, 'Enter a sketch first.')
    clipboard = window.sketch_clipboard
    for identifier in ('edit.copy', 'edit.duplicate'):
        window.commands.enable(identifier, clipboard.selection_eligible,
                               'Select sketch entities in the active sketch.')
    for identifier in ('edit.paste', 'edit.paste_in_place'):
        window.commands.enable(identifier, clipboard.available,
                               'Copy geometry, then enter a destination sketch.')
