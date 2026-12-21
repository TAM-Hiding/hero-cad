"""Operator controls and body-scoped orientation for native edge treatments."""
from dataclasses import replace
from math import isfinite

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.TopAbs import TopAbs_EDGE
from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QApplication, QComboBox, QLineEdit, QProgressDialog, QPushButton
from vtkmodules.vtkRenderingCore import vtkBillboardTextActor3D

from hero_cad.chamfers import edge_description, resolve_edges
from hero_cad.face_history import subshapes
from hero_cad.features import ChamferParameters, FilletParameters
from hero_cad.geometry import compound
from hero_cad.sketch import decode_face_origin
from hero_cad.ui.display_geometry import edge_mesh


class TreatmentControls:
    def __init__(self, panel):
        self.panel = panel
        self.mode = QComboBox()
        for label, key in [('Equal distance', 'equal'), ('Two distances', 'two_distances'),
                           ('Distance and angle', 'distance_angle')]:
            self.mode.addItem(label, key)
        self.second, self.angle = QLineEdit(), QLineEdit()
        self.angle.setToolTip('Angle between the bevel and reference face, in degrees.')
        self.reference = QComboBox()
        self.edge_selector = QComboBox()
        self.side_selector = QComboBox()
        self.edge_options = []
        self.edge_sides = []
        self.edge_selector.currentIndexChanged.connect(self.show_edge_sides)
        self.side_selector.currentIndexChanged.connect(self.choose_edge_side)
        self.flip = QPushButton('Flip sides')
        self.flip.setCheckable(True)
        self.options = []
        self.diagnose_button = QPushButton('Diagnose selection')
        self.diagnose_button.setToolTip('Inspect the combined operation, each selected edge and its complete native contour.')
        self.diagnose_button.clicked.connect(self.diagnose)
        self.accept_button = QPushButton('Accept highlighted contour')
        self.accept_button.clicked.connect(self.accept_contour)
        self.expanded = ()
        self.expanded_groups = ()
        self.report_dialog = None
        for label, field in [('Chamfer mode', self.mode), ('Distance B · mm', self.second),
                             ('Angle to reference · °', self.angle), ('Reference face', self.reference),
                             ('Edge to orient', self.edge_selector), ('Adjacent face', self.side_selector),
                             ('Orientation', self.flip)]:
            panel.form.addRow(label, field)
        panel.form.addRow(self.diagnose_button)
        panel.form.addRow(self.accept_button)
        self.issue_mapper, self.issue_actor = panel.window.viewport.add_actor((1., .45, .18))
        self.issue_actor.PickableOff()
        self.issue_actor.UseBoundsOff()
        self.issue_actor.GetProperty().LightingOff()
        self.issue_actor.GetProperty().SetLineWidth(6.)
        self.issue_mapper.SetResolveCoincidentTopologyToPolygonOffset()
        self.issue_mapper.SetRelativeCoincidentTopologyLineOffsetParameters(-1, -7)
        self.issue_actor.VisibilityOff()
        for field in (self.mode, self.reference):
            field.currentIndexChanged.connect(panel.invalidate)
        for field in (self.second, self.angle):
            field.textChanged.connect(panel.invalidate)
            field.returnPressed.connect(panel.apply_input)
        self.flip.toggled.connect(panel.invalidate)
        self.mapper, self.actor = panel.window.viewport.add_actor((1., .85, .24))
        self.actor.PickableOff()
        self.actor.UseBoundsOff()
        self.actor.GetProperty().LightingOff()
        self.actor.GetProperty().SetLineWidth(4.)
        self.mapper.SetResolveCoincidentTopologyToPolygonOffset()
        self.mapper.SetRelativeCoincidentTopologyLineOffsetParameters(-1, -5)
        self.caption = vtkBillboardTextActor3D()
        self.caption.PickableOff()
        self.caption.UseBoundsOff()
        self.caption.GetTextProperty().SetFontSize(16)
        self.caption.GetTextProperty().ShadowOn()
        panel.window.viewport.renderer.AddActor(self.caption)
        self.clear_guide()

    def clear_guide(self):
        self.actor.VisibilityOff()
        self.caption.VisibilityOff()

    def reset_diagnostics(self):
        if self.report_dialog is not None:
            self.report_dialog.close()
        self.expanded = ()
        self.expanded_groups = ()
        self.issue_actor.VisibilityOff()
        self.panel.form.setRowVisible(self.accept_button, False)

    def highlight_issues(self, shapes):
        if shapes:
            self.issue_mapper.SetInputData(edge_mesh(compound(shapes)))
        self.issue_actor.SetVisibility(bool(shapes))
        self.panel.window.viewport.GetRenderWindow().Render()

    def diagnose(self):
        from hero_cad.treatment_diagnostics import diagnose_treatment
        from hero_cad.ui.treatment_report import TreatmentReport
        panel = self.panel
        if getattr(self, '_diagnosing', False):
            return
        panel.preview_timer.stop()
        panel.clear_transient()
        self.reset_diagnostics()
        try:
            p = panel.definition().parameters
            doc = panel.window.document
            feature_id, revision = panel.feature_id, doc.features
            selection = tuple(panel.window.viewport.selections)
            progress = QProgressDialog('Checking native contours. Cancel stops after the current kernel step.',
                                       'Cancel', 0, 0, panel)
            progress.setWindowTitle('Diagnose selection')
            progress.setWindowModality(Qt.ApplicationModal)
            progress.setMinimumDuration(0)

            def checkpoint():
                # Never re-enter OCCT while a builder is running. Pump modal
                # events only between independent trials and reject stale work.
                QApplication.processEvents()
                if (progress.wasCanceled() or not panel.active or panel.feature_id != feature_id
                        or panel.window.document is not doc or doc.features is not revision
                        or tuple(panel.window.viewport.selections) != selection
                        or panel.definition().parameters != p):
                    raise InterruptedError

            self._diagnosing = True
            try:
                progress.show()
                report = diagnose_treatment(p, doc.solid_shapes[p.target_id],
                                            doc.treatment_lineage(p.target_id), feature_id,
                                            checkpoint=checkpoint)
                checkpoint()
            except InterruptedError:
                if panel.active and panel.feature_id == feature_id:
                    panel.feedback_text('Diagnosis canceled. No treatment applied.', role='warning')
                return
            finally:
                self._diagnosing = False
                progress.hide()
                progress.deleteLater()
        except (ValueError, KeyError) as error:
            panel.feedback_text(str(error), role='error')
            return
        if report.additional and report.covered:
            self.expanded = report.covered
            self.expanded_groups = tuple(entry.edges for entry in report.contours)
            self.highlight_issues(report.additional)
        panel.feedback_text(report.combined.outcome + ' · ' + report.combined.detail,
                            role='warning' if report.combined.outcome == 'Succeeded' else 'error')
        self.report_dialog = TreatmentReport(self, p, report)
        self.report_dialog.finished.connect(self.report_closed)
        self.report_dialog.show()

    def report_closed(self, *_):
        self.report_dialog = None
        if self.expanded:
            self.highlight_issues(self.expanded)
        else:
            self.highlight_issues(())

    def accept_contour(self):
        from hero_cad.treatment_diagnostics import approved_contour_parameters
        panel = self.panel
        if not self.expanded_groups:
            return
        try:
            p = panel.definition().parameters
            doc = panel.window.document
            expanded = approved_contour_parameters(p, self.expanded_groups, doc.solid_shapes[p.target_id],
                                                    doc.treatment_lineage(p.target_id))
            feature = doc.feature(panel.edit_id) if panel.edit_id else None
            panel.open_chamfer(expanded, feature=feature)
        except (ValueError, KeyError) as error:
            panel.feedback_text(str(error), role='error')

    def show_edge_sides(self, index):
        with QSignalBlocker(self.side_selector):
            self.side_selector.clear()
            self.side_selector.addItem('Choose an adjacent face…')
            if 0 <= index < len(self.edge_options):
                for name, tokens, _ in self.edge_options[index]:
                    self.side_selector.addItem(name)
                    self.side_selector.setItemData(self.side_selector.count()-1, "\n".join(tokens), Qt.ToolTipRole)
                self.side_selector.setCurrentIndex(self.edge_sides[index] + 1)
        self.panel.invalidate()

    def choose_edge_side(self, index):
        edge_index = self.edge_selector.currentIndex()
        if 0 <= edge_index < len(self.edge_sides):
            self.edge_sides[edge_index] = index - 1
            self.panel.invalidate()

    def populate(self, parameters):
        self.clear_guide()
        self.options = []
        self.edge_options = []
        self.edge_sides = []
        with QSignalBlocker(self.edge_selector):
            self.edge_selector.clear()
        self.reference.clear()
        self.guide_key = None
        if isinstance(parameters, FilletParameters):
            return
        self.mode.setCurrentIndex(self.mode.findData(parameters.mode))
        self.second.setText(format(parameters.distance_b or parameters.distance, '.17g'))
        self.angle.setText(format(parameters.angle or 45., '.17g'))
        self.flip.setChecked(parameters.flipped)
        document = self.panel.window.document
        target = parameters.target_id
        lineage = document.treatment_lineage(target) if target in document.solid_shapes else ()
        self.reference.addItem('Choose an adjacent face…')
        try:
            edges = resolve_edges(parameters.edges, document.solid_shapes[target], lineage)
        except (ValueError, KeyError):
            return
        self.edge_options = [[] for _ in edges]
        for face, ancestry in lineage:
            boundaries = subshapes(face, TopAbs_EDGE)
            tokens = tuple(sorted(ancestry))
            if not tokens:
                continue
            kinds = []
            for token in tokens:
                _, key = decode_face_origin(token)
                kind = key if isinstance(key, str) else str(key[0])
                if kind not in kinds:
                    kinds.append(kind)
            surface = BRepAdaptor_Surface(face).GetType().name.removeprefix('GeomAbs_')
            label = f"{surface} · {' / '.join(kinds)}"
            indices = [i for i, edge in enumerate(edges)
                       if parameters.edges[i].neighbors.count(tokens) == 1
                       and any(edge.IsSame(side) for side in boundaries)]
            for i in indices:
                self.edge_options[i].append((label, tokens, face))
            if len(indices) == len(edges):
                refs = (tokens,) * len(edges)
                self.options.append((refs, face))
                self.reference.addItem(label)
                self.reference.setItemData(self.reference.count()-1, "\n".join(tokens), Qt.ToolTipRole)
                if refs == parameters.reference_faces:
                    self.reference.setCurrentIndex(self.reference.count() - 1)
        if len(self.options) == 1 and not parameters.reference_faces:
            self.reference.setCurrentIndex(1)
        if len(edges) > 1:
            self.reference.addItem('Assign a face to each edge', 'individual')
            for i, choices in enumerate(self.edge_options):
                wanted = parameters.reference_faces[i] if parameters.reference_faces else None
                self.edge_sides.append(next((j for j, (_, tokens, _) in enumerate(choices)
                                             if tokens == wanted), -1))
            with QSignalBlocker(self.edge_selector):
                for i, ref in enumerate(parameters.edges, 1):
                    self.edge_selector.addItem(f'{i} · {edge_description(ref)}')
            self.show_edge_sides(0)
            if not self.options or (parameters.reference_faces and self.reference.currentIndex() == 0):
                self.reference.setCurrentIndex(self.reference.count() - 1)

    def layout(self, parameters):
        is_chamfer = parameters is not None and not isinstance(parameters, FilletParameters)
        mode = self.mode.currentData() if is_chamfer else None
        oriented = mode in ('two_distances', 'distance_angle')
        self.panel.form.setRowVisible(self.diagnose_button, parameters is not None)
        self.panel.form.setRowVisible(self.accept_button, parameters is not None and bool(self.expanded))
        individual = self.reference.currentData() == 'individual'
        for field, shown in [(self.edge_selector, oriented and individual),
                             (self.side_selector, oriented and individual), (self.mode, is_chamfer), (self.second, mode == 'two_distances'),
                             (self.angle, mode == 'distance_angle'), (self.reference, oriented),
                             (self.flip, oriented)]:
            self.panel.form.setRowVisible(field, shown)
        if parameters is not None:
            label = 'Distance A · mm' if oriented else 'Distance · mm' if is_chamfer else 'Radius · mm'
            self.panel.form.labelForField(self.panel.quick_distance).setText(label)
        index = self.reference.currentIndex() - 1
        if not oriented or index < 0:
            self.clear_guide()
            return
        if individual:
            i = self.edge_selector.currentIndex()
            if i < 0 or self.edge_sides[i] < 0:
                self.clear_guide()
                return
            _, refs, face = self.edge_options[i][self.edge_sides[i]]
        else:
            refs, face = self.options[index]
        color = self.panel.window.viewport.highlight_actor.GetProperty().GetColor()
        self.actor.GetProperty().SetColor(*color)
        self.caption.GetTextProperty().SetColor(*color)
        if self.guide_key != refs:
            mesh = edge_mesh(face)
            self.mapper.SetInputData(mesh)
            self.caption.SetPosition(*mesh.GetCenter())
            self.guide_key = refs
        if mode == 'two_distances':
            caption = 'B' if self.flip.isChecked() else 'A'
        else:
            caption = 'Opposite angle reference' if self.flip.isChecked() else 'Angle reference'
        self.caption.SetInput(caption)
        self.actor.VisibilityOn()
        self.caption.VisibilityOn()

    def parameters(self, original, distance):
        if isinstance(original, FilletParameters):
            return replace(original, radius=distance)
        mode = self.mode.currentData()
        options = dict(mode=mode, reference_faces=(), flipped=False, distance_b=None, angle=None)
        if mode != 'equal':
            index = self.reference.currentIndex() - 1
            if index < 0:
                raise ValueError('Choose an adjacent reference face.')
            if self.reference.currentData() == 'individual':
                if any(side < 0 for side in self.edge_sides):
                    raise ValueError('Choose a reference face for each selected edge.')
                references = tuple(choices[side][1] for choices, side in zip(self.edge_options, self.edge_sides))
            else:
                references = self.options[index][0]
            options.update(reference_faces=references, flipped=self.flip.isChecked())
            text = self.second.text() if mode == 'two_distances' else self.angle.text()
            try:
                value = float(text.strip())
                if not isfinite(value):
                    raise ValueError
            except ValueError:
                raise ValueError('Enter a finite numerical setback or angle.') from None
            options['distance_b' if mode == 'two_distances' else 'angle'] = value
        return replace(original, distance=distance, **options)


def preview_result(document, parameters, identifier, editing_id, isolated):
    from hero_cad.chamfers import make_chamfer, make_fillet
    from hero_cad.ui.temporary_preview import PreviewResult
    target = parameters.target_id
    build = make_fillet if isinstance(parameters, FilletParameters) else make_chamfer
    shape, _, _ = build(parameters, document.solid_shapes[target], document.face_lineages[target], identifier)
    owner = document.body_identity(target)
    affected = {i for i in document.active_body_ids if document.body_identity(i) == owner}
    if editing_id:
        dependent = {editing_id}
        for feature in document.features:
            if dependent.intersection(feature.references):
                dependent.add(feature.id)
        affected.update(dependent.intersection(document.active_body_ids))
    visible = owner in isolated if isolated is not None else document.body_visible(target)
    return PreviewResult(shape, tuple(sorted(affected)), visible)
