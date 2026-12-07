"""Read-only report for native edge and contour construction trials."""
from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHeaderView, QLabel,
                               QPlainTextEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from hero_cad.features import FilletParameters


def dimensions(parameters):
    if isinstance(parameters, FilletParameters):
        return f'Radius {parameters.radius:.9g} mm'
    if parameters.mode == 'two_distances':
        return f'A {parameters.distance:.9g} mm × B {parameters.distance_b:.9g} mm'
    if parameters.mode == 'distance_angle':
        return f'{parameters.distance:.9g} mm at {parameters.angle:.9g}°'
    return f'{parameters.distance:.9g} mm'


class TreatmentReport(QDialog):
    def __init__(self, controls, parameters, report):
        super().__init__(controls.panel)
        self.controls, self.parameters, self.report = controls, parameters, report
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle('Edge treatment diagnosis')
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel('Requested treatment · ' + dimensions(parameters)))
        self.table = QTreeWidget()
        self.table.setHeaderLabels(('Geometry', 'Outcome', 'Stage'))
        self.table.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.setAccessibleName('Native construction findings')
        self.entries = []
        self.add_entry(report.combined)
        for name, entries in [('Selected edges', report.edges), ('Native contours', report.contours)]:
            if entries:
                group = QTreeWidgetItem(self.table, [name])
                for entry in entries:
                    self.add_entry(entry, group)
                group.setExpanded(True)
        layout.addWidget(self.table, 2)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setAccessibleName('Diagnostic details')
        layout.addWidget(self.details, 1)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.buttons.rejected.connect(self.close)
        self.probe = self.buttons.addButton('Test smaller dimensions', QDialogButtonBox.ActionRole)
        self.probe.setVisible(report.combined.outcome != 'Succeeded')
        self.probe.clicked.connect(self.test_sizes)
        layout.addWidget(self.buttons)
        self.table.currentItemChanged.connect(self.inspect)
        self.details.setPlainText(report.combined.detail)
        self.resize(700, 450)

    def add_entry(self, entry, parent=None):
        item = QTreeWidgetItem(parent if parent is not None else self.table,
                               [entry.name, entry.outcome, entry.stage.replace('_', ' ')])
        item.setData(0, Qt.UserRole, len(self.entries))
        self.entries.append(entry)

    def inspect(self, item, previous):
        index = item.data(0, Qt.UserRole) if item else None
        if index is None:
            return
        entry = self.entries[index]
        self.details.setPlainText(entry.detail)
        self.controls.highlight_issues(entry.edges)

    def test_sizes(self):
        p = self.parameters
        kind = 'fillet' if isinstance(p, FilletParameters) else 'chamfer'
        trials = self.controls.panel.window.document.probe_edge_treatment_sizes(kind, p)
        result = [f'{dimensions(trial)} · {outcome}' for trial, outcome in trials]
        if not result:
            result.append('The smaller trial settings fall outside the supported input range.')
        entry = self.report.combined.named('Smaller dimension trials', self.report.combined.edges)
        self.add_entry(replace(entry, outcome=f'{len(trials)} tested', stage='size_trials',
                               detail='Requested: ' + dimensions(p) + '\n' + '\n'.join(result)))
        self.table.setCurrentItem(self.table.topLevelItem(self.table.topLevelItemCount()-1))
        self.probe.setEnabled(False)
