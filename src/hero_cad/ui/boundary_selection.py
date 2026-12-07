"""Inspect and select complete native boundaries before opening an operation."""
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Curve2d, BRepAdaptor_Surface
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.Extrema import Extrema_ExtPC
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Pnt
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHeaderView, QLabel,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from hero_cad.face_history import subshapes
from hero_cad.ui.display_geometry import selected_mesh
from vtkmodules.vtkFiltersCore import vtkAppendPolyData


def owner_of(document, shape, kind):
    owners = [i for i in document.active_body_ids
              if any(shape.IsSame(part) for part in subshapes(document.solid_shapes[i], kind))]
    if len(owners) != 1:
        raise ValueError('The selected geometry must belong to exactly one current solid body.')
    return owners[0]


def edge_parameter(edge, point):
    curve = BRepAdaptor_Curve(edge)
    if point is not None:
        closest = Extrema_ExtPC(gp_Pnt(*point), curve)
        if closest.IsDone() and closest.NbExt():
            index = min(range(1, closest.NbExt() + 1), key=closest.SquareDistance)
            return closest.Point(index).Parameter()
    return (curve.FirstParameter() + curve.LastParameter()) / 2


def facing_camera(face, edge, parameter, direction):
    """Rank native faces by outward normal at the picked point on their edge."""
    uv = BRepAdaptor_Curve2d(edge, face).Value(parameter)
    surface = BRepAdaptor_Surface(face)
    props = BRepLProp_SLProps(surface, uv.X(), uv.Y(), 1, 1e-9)
    if not props.IsNormalDefined():
        return -2.
    normal = props.Normal()
    if face.Orientation() == TopAbs_REVERSED:
        normal.Reverse()
    return -sum(a*b for a, b in zip(normal.Coord(), direction))


def double_click_boundary(window, hit):
    from hero_cad.chamfers import native_adjacent_faces, perimeter_edges
    doc, view = window.document, window.viewport
    edge = TopoDS.Edge_s(hit.shape)
    try:
        target = owner_of(doc, edge, TopAbs_EDGE)
        body = doc.solid_shapes[target]
        previous = getattr(window, '_boundary_cycle', None)
        if previous and previous[0].IsSame(body) and previous[1].IsSame(edge):
            # Preserve the original candidate order if the camera moves between clicks.
            loops, index = previous[2], (previous[3] + 1) % len(previous[2])
        else:
            direction = view.renderer.GetActiveCamera().GetDirectionOfProjection()
            parameter = edge_parameter(edge, hit.point)
            candidates = []
            for raw in native_adjacent_faces(edge, body):
                face = TopoDS.Face_s(raw)
                edges = perimeter_edges(face, seed=edge)
                if not edges:
                    continue
                try:
                    doc.edge_references(edges)
                    eligible = True
                except ValueError:
                    eligible = False
                candidates.append((eligible, facing_camera(face, edge, parameter, direction), edges))
            candidates.sort(key=lambda item: item[:2], reverse=True)
            loops = []
            for _, _, edges in candidates:
                if not any(len(edges) == len(other) and all(any(e.IsSame(o) for o in other) for e in edges)
                           for other in loops):
                    loops.append(edges)
            if not loops:
                raise ValueError('No adjacent face has a mechanical boundary loop containing this edge.')
            index = 0
        window._boundary_cycle = (body, edge, loops, index)
        label = f'Boundary {index + 1} of {len(loops)}'
        if len(loops) > 1:
            label += ' · Double-click the same edge to cycle'
        select_requested(window, loops[index], label)
    except (ValueError, RuntimeError) as error:
        window.statusBar().showMessage(str(error), 8000)


def face_selection(window, face, scope):
    from hero_cad.chamfers import perimeter_edges
    doc = window.document
    try:
        target = owner_of(doc, face, TopAbs_FACE)
        if scope == 'body':
            rows = doc.diagnose_edges(subshapes(doc.solid_shapes[target], TopAbs_EDGE)).rows
            edges = tuple(row.edge for row in rows if row.eligible)
            select_requested(window, edges, f'Body edges · {len(edges)} eligible of {len(rows)}')
        else:
            select_requested(window, perimeter_edges(face, scope), 'Face perimeter')
    except ValueError as error:
        window.statusBar().showMessage(str(error), 8000)


def select_requested(window, edges, label):
    """Retain ineligible mechanical segments as ordinary selections until explicitly removed."""
    if not edges:
        window.statusBar().showMessage(f'{label} · No mechanical boundary edges in this scope.', 8000)
        return
    if window.viewport.selection_mode in ('face', 'profile'):
        window.selection_choice.setCurrentIndex(window.selection_choice.findData('edge'))
    window.viewport.select_edges(edges)
    selected, _ = window.selected_chamfer_edge()
    if selected is None:
        show_diagnostics(window, edges, label)
    else:
        window.statusBar().showMessage(f'{label} · {len(edges)} edges selected. Shift-click to adjust.', 10000)


def show_diagnostics(window, edges=None, label='Selected edges'):
    if edges is None:
        edges = tuple(hit.shape for hit in window.viewport.selections if hit.kind == 'edge')
    if not edges:
        return
    previous = getattr(window, 'edge_diagnostics', None)
    if previous is not None:
        previous.close()
    report = window.document.diagnose_edges(edges, contour=True)
    dialog = EdgeDiagnostics(window, report, label)
    window.edge_diagnostics = dialog
    dialog.show()


class EdgeDiagnostics(QDialog):
    def __init__(self, window, report, label):
        super().__init__(window)
        self.setWindowTitle('Diagnose edge selection')
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.window, self.report = window, report
        layout = QVBoxLayout(self)
        eligible = [row for row in report.rows if row.eligible]
        summary = f'{label} · {len(report.rows)} selected · {len(eligible)} eligible · {len(report.rows)-len(eligible)} ineligible'
        self.summary = QLabel(summary)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        window.statusBar().showMessage(summary, 10000)
        self.table = QTreeWidget()
        self.table.setRootIsDecorated(False)
        self.table.setHeaderLabels(['Edge', 'Body', 'Curve', 'Native faces', 'Acquisition'])
        for index, row in enumerate(report.rows, 1):
            owner = window.body_label(row.owner) if row.owner is not None else 'Unresolved'
            message = row.reason or row.orientation_note or 'Eligible'
            item = QTreeWidgetItem([str(index), owner, row.curve,
                                    'Unknown' if row.adjacent_count is None else str(row.adjacent_count), message])
            item.setToolTip(4, message)
            self.table.addTopLevelItem(item)
        self.table.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        layout.addWidget(self.table)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)
        note = QLabel(report.contour_note or '')
        note.setWordWrap(True)
        layout.addWidget(note)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.buttons.rejected.connect(self.close)
        if eligible and len(eligible) < len(report.rows):
            self.keep = self.buttons.addButton('Select eligible edges only', QDialogButtonBox.ActionRole)
            self.keep.clicked.connect(lambda: window.viewport.select_edges(tuple(row.edge for row in eligible)))
        layout.addWidget(self.buttons)
        self.mapper, self.actor = window.viewport.add_actor((1., .45, .18))
        self.actor.PickableOff()
        self.actor.UseBoundsOff()
        self.actor.GetProperty().LightingOff()
        self.actor.GetProperty().SetLineWidth(6.)
        self.mapper.SetResolveCoincidentTopologyToPolygonOffset()
        self.mapper.SetRelativeCoincidentTopologyLineOffsetParameters(-1, -7)
        self.highlight(tuple(row.edge for row in report.rows if not row.eligible) + tuple(report.additional_edges))
        self.table.currentItemChanged.connect(self.inspect_row)
        window.viewport.selectionChanged.connect(self.close)
        self.resize(690, 340)

    def highlight(self, shapes):
        viewport = self.window.viewport
        mesh = viewport.edge_mapper.GetInput()
        indices = [i for i, edge in enumerate(viewport.edges)
                   if any(edge.IsSame(shape) for shape in shapes)]
        if mesh is not None and indices:
            append = vtkAppendPolyData()
            for index in indices:
                append.AddInputData(selected_mesh(mesh, 'edge_id', index))
            append.Update()
            self.mapper.SetInputData(append.GetOutput())
        self.actor.SetVisibility(mesh is not None and bool(indices))
        viewport.GetRenderWindow().Render()

    def inspect_row(self, item, previous):
        if item is not None:
            row = self.report.rows[self.table.indexOfTopLevelItem(item)]
            message = row.reason or row.orientation_note or 'Persistent edge reference resolved.'
            if row.owner is not None:
                from hero_cad.edge_diagnostics import geometry_description
                lineage = self.window.document.treatment_lineage(row.owner)
                message = geometry_description(row.edge, lineage) + '\n' + message
            self.detail.setText(message)
            self.highlight((row.edge,))

    def closeEvent(self, event):
        if self.window.edge_diagnostics is self:
            self.window.edge_diagnostics = None
        self.window.viewport.renderer.RemoveActor(self.actor)
        self.window.viewport.GetRenderWindow().Render()
        super().closeEvent(event)
