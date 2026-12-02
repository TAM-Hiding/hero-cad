"""Explicit current-body manufacturing export, independent of document saves."""
from pathlib import Path
from PySide6.QtWidgets import QMessageBox
from hero_cad.manufacturing_export import export_document,export_separate_bodies,ordered_body_ids
from hero_cad.ui.export_dialog import ExportDialog


def export_manufacturing(window, format_name):
    from hero_cad.ui.main_window import LAST_EXPORT_DIRECTORY
    document = window.document
    title = f'Cannot export {format_name.upper()}'
    if not document.active_body_ids:
        QMessageBox.warning(window,title,'Create or resolve a solid body before exporting.')
        return False
    if window.has_pending_edits():
        QMessageBox.warning(window,title,'Apply or revert the pending property edits before exporting.')
        return False
    selected = tuple(window.selected_body_ids(unambiguous=True))
    visible = tuple(window.current_visible_body_ids())
    last = window.preferences.value(LAST_EXPORT_DIRECTORY,'',type=str)
    native = document.path
    directory = Path(last) if last and Path(last).is_dir() else native.parent if native else window.document_directory()
    basename = native.stem if native else 'Untitled'
    bodies = [(identifier,document.body_name(identifier)) for identifier in ordered_body_ids(document,document.active_body_ids)]
    dialog = ExportDialog(window,directory,basename,format_name,len(selected),len(bodies),
                          bodies=bodies,selected_ids=selected,visible_ids=visible,
                          highlight=window.highlight_bodies)
    try:
        options = dialog.export_options()
        if options is None:
            return False
        destination,use_selected,quality = options
        # Legacy callers/mocks may return only the original tuple. Actual dialog
        # selections carry explicit IDs, including Visible and list selection.
        requested = dialog.body_ids if dialog.options_confirmed else selected if use_selected else tuple(i for i,_ in bodies)
        try:
            if dialog.separate.isChecked() and dialog.options_confirmed:
                paths = export_separate_bodies(document,Path(destination).parent,format_name,
                                                body_ids=requested,quality=quality,overwrite=dialog.approved_overwrites)
                parent = paths[0].parent
                message = f'Exported {len(paths)} {format_name.upper()} body files to {parent}'
            else:
                path = export_document(document,destination,format_name,body_ids=requested,quality=quality)
                parent = path.parent
                message = f'Exported {len(requested)} body/bodies as {format_name.upper()} to {path}'
        except Exception as error:
            QMessageBox.warning(window,title,str(error))
            return False
        window.preferences.setValue(LAST_EXPORT_DIRECTORY,str(parent))
        window.preferences.sync()
        window.statusBar().showMessage(message,6000)
        return True
    finally:
        window.clear_body_highlight()
