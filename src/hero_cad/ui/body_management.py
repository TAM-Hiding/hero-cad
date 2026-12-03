"""Named current bodies, explicit visibility and temporary isolation controls."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QInputDialog, QLineEdit, QLabel
from hero_cad.features import BoxParameters
from hero_cad.ui.mobile_housing import HousingDialog


def legacy_box(document, identifier):
    feature = document.feature(identifier)
    return feature.type == 'box' and getattr(feature,'body_name',None) is None


def visible_ids(window, document=None, checked=None):
    d = window.document if document is None else document
    owner = getattr(d,'_candidate_owner',d)
    isolated = getattr(window,'_isolated_body_ids',None)
    if isolated is not None and getattr(window,'_isolation_document',None) is owner:
        # Isolation is an inspection override, including persistently hidden
        # selected bodies. Restore returns to their untouched visibility flags.
        shown = {i for i in d.active_body_ids if d.body_identity(i) in isolated}
    else:
        shown = set(d.visible_body_ids)
        checked = window.show_base_box.isChecked() if checked is None else checked
        if not checked:
            shown = {i for i in shown if not legacy_box(d,i)}
    return tuple(f.id for f in d.features if f.id in shown and f.id in d.active_body_ids)


def create_box(window):
    dialog = HousingDialog(window,'Create Box')
    dialog.feedback.setText('Create an intentional solid body. Dimensions are in millimetres, along global X, Y and Z.')
    for key,label,value in (('width','Width · X',40),('depth','Depth · Y',30),('height','Height · Z',20)):
        dialog.number(key,label,value,.001,100000)
    dialog.callback = lambda d:d.add_box(BoxParameters(**{key:field.value() for key,field in dialog.fields.items()}))
    return dialog.present()


def rename(window, name=None):
    ids = window.selected_body_ids()
    if len(ids) != 1:
        window.statusBar().showMessage('Select one current body to rename.',5000)
        return False
    identifier = ids[0]
    if name is None:
        name,ok = QInputDialog.getText(window,'Rename Body','Body name',QLineEdit.Normal,window.document.body_name(identifier))
        if not ok:
            return False
    try:
        window.edit_document(lambda d:d.set_body_name(identifier,name),reuse_unchanged_solids=True)
        window.refresh(reuse_unchanged_solids=True)
        return True
    except ValueError as error:
        window.statusBar().showMessage(str(error),5000)
        return False


def set_visibility(window, identifiers, visible):
    try:
        identifiers = tuple(identifiers)
        window.edit_document(lambda d:d.set_body_visibility(identifiers,visible),reuse_unchanged_solids=True)
        if getattr(window,'_isolated_body_ids',None) is not None and getattr(window,'_isolation_document',None) is window.document:
            owners = {window.document.body_identity(i) for i in identifiers}
            window._isolated_body_ids = window._isolated_body_ids.union(owners) if visible else window._isolated_body_ids.difference(owners)
        window.refresh(reuse_unchanged_solids=True)
        return True
    except ValueError as error:
        window.statusBar().showMessage(str(error),5000)
        return False


def toggle_visibility(window, identifiers=None):
    ids = tuple(identifiers) if identifiers is not None else window.selected_body_ids()
    if not ids:
        return False
    shown = set(window.current_visible_body_ids())
    return set_visibility(window,ids,not all(i in shown for i in ids))


def isolate(window):
    ids = window.selected_body_ids()
    if not ids:
        window.statusBar().showMessage('Select current bodies to isolate.',5000)
        return False
    window.clear_operation_preview()
    window._isolated_body_ids = frozenset(window.document.body_identity(i) for i in ids)
    window._isolation_document = window.document
    presentation = getattr(window, 'presentation', None)
    if presentation is not None:
        presentation.set_context('isolation', True)
    window.clear_body_highlight()
    window.display_solids()
    window.rebuild_browser()
    window.update_status()
    window.update_actions()
    return True


def restore(window):
    window.clear_operation_preview()
    window._isolated_body_ids = None
    window._isolation_document = None
    presentation = getattr(window, 'presentation', None)
    if presentation is not None:
        presentation.set_context('isolation', False)
    window.clear_body_highlight()
    window.display_solids()
    window.rebuild_browser()
    window.update_status()
    window.update_actions()
    return True


def install(window):
    window._isolated_body_ids = None
    window._isolation_document = None
    menu = getattr(window,'model_menu',None)
    if menu is None:
        menu = window.model_menu = window.menuBar().addMenu('Model')
    window.create_box_action = QAction('Create Box…',window)
    window.create_box_action.triggered.connect(lambda: create_box(window))
    menu.insertAction(menu.actions()[0] if menu.actions() else None,window.create_box_action)
    menu.addSeparator()
    for key,text,callback in (('rename_body','Rename Body…',rename),('body_visibility','Show / Hide Body',toggle_visibility),
                              ('isolate_bodies','Isolate Selected Bodies',isolate),('restore_bodies','Restore Body Visibility',restore)):
        action = QAction(text,window)
        action.triggered.connect(lambda checked=False,fn=callback:fn(window))
        setattr(window,key+'_action',action)
        menu.addAction(action)
    update_actions(window)


def update_actions(window):
    ids = window.selected_body_ids()
    window.rename_body_action.setEnabled(len(ids) == 1)
    window.body_visibility_action.setEnabled(bool(ids))
    window.isolate_bodies_action.setEnabled(bool(ids))
    window.restore_bodies_action.setEnabled(getattr(window,'_isolated_body_ids',None) is not None and getattr(window,'_isolation_document',None) is window.document)
    window.create_box_action.setEnabled(not window.viewport.sketch.active_id)
