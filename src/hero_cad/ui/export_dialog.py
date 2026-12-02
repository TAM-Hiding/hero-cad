"""Qt destination and explicit current-body manufacturing export controls."""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView,QCheckBox,QComboBox,QDialog,QLabel,
                               QLineEdit,QListWidget,QListWidgetItem,QMessageBox)
from hero_cad.manufacturing_export import EXTENSIONS,STL_QUALITY,body_export_filenames
from hero_cad.ui.document_dialog import DocumentDialog


class ExportDialog(DocumentDialog):
    def __init__(self,parent,directory,basename,format_name,selected_count,total_count,*,
                 bodies=None,selected_ids=(),visible_ids=(),highlight=None):
        super().__init__(parent,directory,saving=True)
        self.format_name = format_name
        self.setObjectName('heroExportDialog')
        self.setWindowTitle(f'Export {format_name.upper()}')
        extensions = EXTENSIONS[format_name]
        patterns = [f'*.{"".join(f"[{c}{c.upper()}]" for c in extension[1:])}' for extension in extensions]
        self.setNameFilter(f'{format_name.upper()} files ({" ".join(patterns)})')
        self.setDefaultSuffix(extensions[0][1:])
        self.selectFile(basename+extensions[0])
        self.named = bodies is not None
        self.bodies = tuple(bodies or ())
        self._selected_ids = set(selected_ids)
        self.visible_ids = frozenset(visible_ids)
        self.highlight_callback = highlight
        self.options_confirmed = False
        self.body_ids = ()
        self.approved_overwrites = ()
        self._syncing = False
        layout,row = self.layout(),self.layout().rowCount()
        self.scope = QComboBox(self)
        self.scope.setObjectName('exportScope')
        self.scope.addItem(f'All current bodies ({total_count})',False)
        self.scope.addItem(f'Selected bodies ({selected_count})',True)
        self.scope.addItem(f'Visible current bodies ({len(self.visible_ids)})','visible')
        self.scope.setCurrentIndex(1 if selected_count else 2 if self.named else 0)
        layout.addWidget(QLabel('Export scope',self),row,0)
        layout.addWidget(self.scope,row,1)
        self.body_list = QListWidget(self)
        self.body_list.setObjectName('exportBodies')
        self.body_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.body_list.setMaximumHeight(110)
        for identifier,name in self.bodies:
            text = name + (' · hidden' if identifier not in self.visible_ids else '')
            item = QListWidgetItem(text,self.body_list)
            item.setData(Qt.UserRole,identifier)
        layout.addWidget(self.body_list,row+1,1)
        self.body_list.setVisible(self.named)
        self.summary = QLabel(self)
        self.summary.setWordWrap(True)
        self.summary.setObjectName('exportSummary')
        layout.addWidget(self.summary,row+2,1)
        self.highlight = QCheckBox('Highlight export candidates',self)
        self.highlight.setChecked(True)
        self.highlight.setVisible(highlight is not None)
        layout.addWidget(self.highlight,row+3,1)
        self.separate = QCheckBox('Separate files by body name (in the selected folder)',self)
        self.separate.setObjectName('exportSeparate')
        self.separate.setVisible(self.named)
        layout.addWidget(self.separate,row+4,1)
        self.output_note = QLabel(self)
        self.output_note.setWordWrap(True)
        layout.addWidget(self.output_note,row+5,1)
        self.quality = None
        if format_name == 'stl':
            self.quality = QComboBox(self)
            self.quality.addItems(list(STL_QUALITY))
            self.quality.setCurrentText('Standard')
            layout.addWidget(QLabel('Mesh quality',self),row+6,0)
            layout.addWidget(self.quality,row+6,1)
        self.scope.currentIndexChanged.connect(self._sync_scope)
        self.body_list.itemSelectionChanged.connect(self._list_selection)
        self.highlight.toggled.connect(self._refresh_feedback)
        self.separate.toggled.connect(self._refresh_feedback)
        self._sync_scope()

    def requested_ids(self):
        value = self.scope.currentData()
        wanted = self._selected_ids if value is True else self.visible_ids if value == 'visible' else {i for i,_ in self.bodies}
        return tuple(i for i,_ in self.bodies if i in wanted)

    def _sync_scope(self,*_):
        self._syncing = True
        wanted = set(self.requested_ids())
        for row in range(self.body_list.count()):
            item = self.body_list.item(row)
            item.setSelected(item.data(Qt.UserRole) in wanted)
        self._syncing = False
        self._refresh_feedback()

    def _list_selection(self):
        if self._syncing:
            return
        self._selected_ids = {item.data(Qt.UserRole) for item in self.body_list.selectedItems()}
        self._syncing = True
        self.scope.setItemText(1,f'Selected bodies ({len(self._selected_ids)})')
        self.scope.setCurrentIndex(1)
        self._syncing = False
        self._refresh_feedback()

    def _refresh_feedback(self,*_):
        ids = self.requested_ids()
        names = [name for identifier,name in self.bodies if identifier in ids]
        self.summary.setText(f'{len(ids)} current body/bodies: '+(', '.join(names) if names else 'none selected'))
        if self.separate.isChecked():
            files = body_export_filenames(names,self.format_name)
            self.output_note.setText('The entered base filename is not written. Files in its folder: '+', '.join(files))
        else:
            self.output_note.setText('One combined file containing exactly these current bodies.')
        if self.highlight_callback:
            self.highlight_callback(ids if self.highlight.isChecked() else ())

    def accept(self):
        if not self.findChild(QLineEdit,'fileNameEdit').text().strip():
            return
        files = self.selectedFiles()
        if len(files) != 1:
            return
        path = Path(files[0])
        if path.is_dir():
            return super().accept()
        if path.suffix.lower() not in EXTENSIONS[self.format_name]:
            extensions = ' or '.join(EXTENSIONS[self.format_name])
            QMessageBox.warning(self,'Cannot export',f'Use a {extensions} file extension.')
            return
        ids = self.requested_ids()
        if self.named and not ids:
            QMessageBox.warning(self,'Cannot export','Select at least one current body.')
            return
        if self.separate.isChecked() and self.named:
            names = [name for identifier,name in self.bodies if identifier in ids]
            destinations = tuple(path.parent/name for name in body_export_filenames(names,self.format_name))
            if any(p.is_symlink() or p.exists() and not p.is_file() for p in destinations):
                QMessageBox.warning(self,'Cannot export','A body filename points to a symbolic link or non-file destination.')
                return
            existing = tuple(p for p in destinations if p.exists())
            if existing and QMessageBox.question(self,'Replace body exports?',
                    'Replace these existing files?\n'+'\n'.join(p.name for p in existing),
                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No) != QMessageBox.Yes:
                return
            self.approved_overwrites = existing
            self.body_ids,self.options_confirmed = ids,True
            QDialog.accept(self)  # Confirmation covered the actual body filenames.
        else:
            super().accept()  # Stock Qt confirms this actual combined filename.
            if self.result() == QDialog.Accepted:
                self.body_ids,self.options_confirmed = ids,True

    def export_options(self):
        try:
            if self.exec():
                return self.selectedFiles()[0],self.scope.currentData(),self.quality.currentText() if self.quality else 'Standard'
            return None
        finally:
            if self.highlight_callback:
                self.highlight_callback(())
            self.deleteLater()
