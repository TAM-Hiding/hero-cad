"""Coalesced exact operation feedback, separate from document publication.

The evaluator builds only its operation output. Existing native shapes remain
read-only; display filtering reuses their existing triangles and picking IDs.
Nothing here is a feature, an Undo snapshot, a savepoint or an export input.
"""
from dataclasses import dataclass

from PySide6.QtCore import QObject, QTimer, Signal
from OCP.TopAbs import TopAbs_FACE, TopAbs_EDGE
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
from vtkmodules.vtkFiltersCore import vtkAppendPolyData
from vtkmodules.vtkRenderingCore import vtkPolyDataMapper

from hero_cad.booleans import combine
from hero_cad.face_history import subshapes
from hero_cad.housing_geometry import revolve
from hero_cad.perf import timed
from hero_cad.profiles import resolve_region
from hero_cad.sketch import Line
from hero_cad.ui.display_geometry import tessellate
from hero_cad.ui.preview_edges import PreviewEdges


@dataclass(frozen=True)
class PreviewResult:
    shape: object
    affected_ids: tuple = ()
    visible: bool = True
    context_bodies: tuple = ()


@timed('preview.revolve')
def revolve_result(document, parameters, *, editing_id=None, visible_ids=None,
                   legacy_box_visible=True, isolated_owners=None):
    """Evaluate the same exact local profile/axis/Boolean as committed Revolve.

    Downstream feature history is deliberately not regenerated for a slider.
    Apply still uses the ordinary document transaction and validation path.
    """
    source = document.feature(parameters.sketch_id)
    if source.type != 'sketch' or not document.statuses[source.id].valid:
        raise ValueError('The source sketch is unavailable or unresolved.')
    axis = next((e for e in source.parameters.entities
                 if type(e) is Line and e.id == parameters.axis_id), None)
    if axis is None:
        raise ValueError('Select an available straight sketch line as the revolution axis.')
    reference = parameters.profile
    profile = resolve_region(source.parameters, reference.outer_id, reference.hole_ids,
                             region_sources=reference.region_sources)
    frame = source.parameters.frame
    origin, end = (frame.to_world(p) for p in axis.points)
    shape = revolve(profile.face, origin, tuple(b-a for a, b in zip(origin, end)), parameters.angle)
    if parameters.operation != 'new':
        if parameters.target_id not in document.solid_shapes:
            raise ValueError('Select an available target body.')
        shape = combine(parameters.operation, document.solid_shapes[parameters.target_id], (shape,))
    shown = document.visible_body_ids if visible_ids is None else set(visible_ids)
    affected, old = set(), document.feature(editing_id) if editing_id is not None else None
    if editing_id is not None:
        # Preview the edited feature's output, without leaving its old downstream
        # outputs superimposed. Other independent bodies retain their display.
        dependent = {editing_id}
        for feature in document.features:
            if dependent.intersection(feature.references):
                dependent.add(feature.id)
        affected.update(dependent.intersection(document.active_body_ids))
    # A mode change can consume a different current body independently of the
    # old edited output. Remove both; otherwise the uncut target covers Cut's
    # actual preview cavity.
    target_owner = document.body_identity(parameters.target_id) if parameters.target_id is not None else None
    target_bodies = {i for i in document.active_body_ids
                     if target_owner is not None and document.body_identity(i) == target_owner}
    affected.update(target_bodies)
    if parameters.target_id is not None:
        # Join/Cut inherit the selected target's metadata, even when the old
        # independently created output was visible and the new target is hidden.
        target = document.feature(parameters.target_id)
        legacy_filtered = target.type == 'box' and target.body_name is None and not legacy_box_visible
        # The legacy checkbox hides the seed primitive, not the resulting
        # modifier. Explicit persistent visibility still belongs to the owner.
        visible = document.body_visible(parameters.target_id) and (legacy_filtered or not target_bodies or bool(target_bodies.intersection(shown)))
        if isolated_owners is not None:
            # Explicit isolation already overrides saved visibility in the
            # ordinary viewport; preserve that same temporary inspection rule.
            visible = target_owner in isolated_owners
    elif old is not None and old.parameters.operation == 'new':
        visible = document.body_visible(editing_id) and (not affected or bool(affected.intersection(shown)))
        if isolated_owners is not None:
            visible = document.body_identity(editing_id) in isolated_owners
    else:
        # Modifier→New receives a new independent identity and visible default
        # in Document.set_features; an existing isolation does not include it.
        visible = isolated_owners is None
    context = ()
    old_target = old.parameters.target_id if old is not None else None
    if old_target is not None and old_target != parameters.target_id and old_target not in document.active_body_ids:
        # Releasing an old Boolean input makes it current again. Its evaluated
        # native shape already exists: display it without replaying any history.
        original = document.feature(old_target)
        input_visible = document.body_visible(old_target)
        if original.type == 'box' and original.body_name is None and not legacy_box_visible:
            input_visible = False
        if isolated_owners is not None:
            input_visible = document.body_identity(old_target) in isolated_owners
        if input_visible:
            context = ((old_target, document.solid_shapes[old_target]),)
    return PreviewResult(shape, tuple(sorted(affected)), bool(visible), context)


def _without(mesh, name, removed):
    """Retain exact existing VTK cells/data; never remesh an unchanged B-rep."""
    cells, output = vtkCellArray(), vtkPolyData()
    source_ids = mesh.GetCellData().GetArray(name)
    output.SetPoints(mesh.GetPoints())
    output.GetPointData().ShallowCopy(mesh.GetPointData())
    output.GetCellData().CopyAllocate(mesh.GetCellData())
    if source_ids is not None:
        for index in range(mesh.GetNumberOfCells()):
            identifier = source_ids.GetValue(index)
            if identifier not in removed:
                destination = cells.InsertNextCell(mesh.GetCell(index).GetPointIds())
                output.GetCellData().CopyData(mesh.GetCellData(), index, destination)
    if name == 'face_id':
        output.SetPolys(cells)
    else:
        output.SetLines(cells)
    return output


class TemporaryPreview(QObject):
    """One pending request, exact synchronous evaluation, isolated display actor."""
    stateChanged = Signal(str, str)

    def __init__(self, window, evaluator, *, parent=None, interval=120):
        super().__init__(parent or window)
        previous = getattr(window, 'temporary_preview', None)
        if previous is not None:
            previous.cancel(render=False)
        window.temporary_preview = self
        self.window, self.evaluator = window, evaluator
        self.document, self.baseline = window.document, window.document.features
        self.state, self.message, self.result = 'unavailable', 'Select the required operation references.', None
        self.payload = None
        self.generation, self.evaluations = 0, 0
        self._closed = self._evaluating = False
        self._base = None
        self._filtered = None
        self._filtered_cache = {}
        self._context_cache = {}
        self.mapper, self.actor = window.viewport.add_actor((.2, .85, 1.))
        self.context_mapper, self.context_actor = window.viewport.add_actor((.65, .79, .86))
        self.context_actor.PickableOff()
        self.context_actor.VisibilityOff()
        self.actor.PickableOff()
        self.actor.VisibilityOff()
        self.wire = PreviewEdges(window.viewport, self.actor)
        self.context_wire = PreviewEdges(window.viewport, self.context_actor)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(interval)
        self.timer.timeout.connect(self.evaluate_now)
        presentation = getattr(window.viewport, 'presentation', None)
        if presentation is not None:
            presentation.register_preview(self)
            presentation.push_context('preview', owner=self)
        self.apply_appearance()

    def apply_appearance(self):
        viewport = self.window.viewport
        color = getattr(viewport, 'preview_color', (.2, .85, 1.))
        self.actor.GetProperty().SetColor(*color)
        self.actor.GetProperty().SetEdgeColor(*(min(1., .25+.75*c) for c in color))
        self.actor.GetProperty().SetOpacity(getattr(viewport, 'preview_opacity', .65))
        self.wire.apply_appearance(color, self.actor.GetProperty().GetOpacity())
        # Released native inputs are ordinary context, not part of the newly
        # computed operation result. Keep their appearance tied to the base.
        self.context_actor.GetProperty().DeepCopy(viewport.actor.GetProperty())
        self.context_wire.apply_appearance(viewport.edge_actor.GetProperty().GetColor(),
                                           self.context_actor.GetProperty().GetOpacity())

    def _install_context(self, bodies):
        if not bodies:
            return
        meshes, wires = vtkAppendPolyData(), vtkAppendPolyData()
        for identifier, shape in bodies:
            key = identifier, id(shape)
            if key not in self._context_cache:
                if len(self._context_cache) >= 8:
                    self._context_cache.pop(next(iter(self._context_cache)))
                copy = BRepBuilderAPI_Copy(shape, True, False).Shape()
                from hero_cad.ui.display_geometry import edge_mesh
                self._context_cache[key] = (tessellate(copy), edge_mesh(copy))
            mesh, wire = self._context_cache[key]
            meshes.AddInputData(mesh)
            wires.AddInputData(wire)
        meshes.Update()
        wires.Update()
        self.context_mapper.SetInputData(meshes.GetOutput())
        self.context_wire.set_mesh(wires.GetOutput())
        self.context_actor.VisibilityOn()

    def _state(self, state, message):
        self.state, self.message = state, message
        self.stateChanged.emit(state, message)

    def current(self):
        return self.window.document is self.document and self.document.features == self.baseline

    def request(self, payload):
        if self._closed:
            return
        self.payload = payload
        self.generation += 1
        self.window.clear_body_highlight(render=False)
        self.clear_display()
        self._state('pending', 'Updating exact preview…')
        self.timer.start()

    def _install_base(self, affected):
        if not affected:
            return
        from hero_cad.ui.viewport import PreparedSolid
        viewport = self.window.viewport
        if self._base is None:
            self._base = (viewport.solid_state(), viewport.selection, viewport.selections,
                          viewport.highlight_mapper.GetInput(), viewport.highlight_actor.GetVisibility())
        original = self._base[0]
        key = tuple(affected)
        if key not in self._filtered_cache:
            if len(self._filtered_cache) >= 8:
                self._filtered_cache.pop(next(iter(self._filtered_cache)))
            faces = [f for i in affected for f in subshapes(self.document.solid_shapes[i], TopAbs_FACE)]
            edges = [e for i in affected for e in subshapes(self.document.solid_shapes[i], TopAbs_EDGE)]
            removed_faces = {i for i, face in enumerate(original.faces)
                             if any(face.IsSame(candidate) for candidate in faces)}
            removed_edges = {i for i, edge in enumerate(original.edges)
                             if any(edge.IsSame(candidate) for candidate in edges)}
            mapper, wire = vtkPolyDataMapper(), vtkPolyDataMapper()
            mapper.SetInputData(_without(original.mapper.GetInput(), 'face_id', removed_faces))
            wire.SetInputData(_without(original.edge_mapper.GetInput(), 'edge_id', removed_edges))
            mapper.ScalarVisibilityOff();wire.ScalarVisibilityOff()
            self._filtered_cache[key] = PreparedSolid(mapper, wire, original.faces, original.edges,
                                                       original.normals, original.span)
        self._filtered = self._filtered_cache[key]
        viewport.install_shape(self._filtered)
        viewport.highlight_actor.VisibilityOff()

    @timed('preview.evaluate')
    def evaluate_now(self):
        self.timer.stop()
        if self._closed or self._evaluating:
            return False
        if not self.current():
            self.clear_display()
            self._state('unavailable', 'Document changed; reopen the operation to preview its current references.')
            return False
        if self.payload is None:
            self._state('unavailable', 'Select the required operation references.')
            return False
        generation, payload = self.generation, self.payload
        self._evaluating = True
        try:
            self.evaluations += 1
            result = self.evaluator(payload)
            # Boolean results may share faces with their input. Meshing a
            # disposable copy keeps even native triangulation metadata isolated.
            copy = BRepBuilderAPI_Copy(result.shape, True, False).Shape()
            mesh = tessellate(copy)
            from hero_cad.ui.display_geometry import edge_mesh
            wire = edge_mesh(copy)
            if generation != self.generation or self._closed or not self.current():
                return False
            self.clear_display()
            self._install_base(result.affected_ids)
            self._install_context(result.context_bodies)
            self.mapper.SetInputData(mesh)
            self.wire.set_mesh(wire)
            self.result = result
            self.actor.SetVisibility(result.visible)
            self.apply_appearance()
            self.window.viewport.clamp_zoom()
            self.window.viewport.GetRenderWindow().Render()
            from hero_cad.geometry import volume
            message = f'Exact operation preview · {volume(result.shape):.9g} mm³'
            if not result.visible:
                message += ' · result is hidden by body visibility or isolation'
            if result.context_bodies:
                message += f' · {len(result.context_bodies)} retained input body/bodies shown'
            self._state('valid', message)
            return True
        except Exception as error:
            if generation == self.generation and not self._closed:
                self.clear_display()
                self._state('invalid', str(error))
            return False
        finally:
            self._evaluating = False

    def clear_display(self):
        self.actor.VisibilityOff()
        self.context_actor.VisibilityOff()
        self.mapper.SetInputData(None)
        self.context_mapper.SetInputData(None)
        self.wire.clear()
        self.context_wire.clear()
        self.result = None
        viewport = self.window.viewport
        if self._base is not None and self._filtered is not None and viewport.mapper is self._filtered.mapper:
            original, selection, selections, highlight, highlighted = self._base
            viewport.install_shape(original)
            if self.current():
                viewport.selection, viewport.selections = selection, selections
                viewport.highlight_mapper.SetInputData(highlight)
                viewport.highlight_actor.SetVisibility(highlighted)
        self._filtered = None
        viewport.update()

    def cancel(self, *, render=True):
        if self._closed:
            return
        self.timer.stop()
        self.generation += 1
        self.clear_display()
        self._closed = True
        self._base = None
        self._filtered_cache.clear()
        self._context_cache.clear()
        presentation = getattr(self.window.viewport, 'presentation', None)
        if presentation is not None:
            presentation.unregister_preview(self)
            presentation.pop_context(self)
        self.window.viewport.renderer.RemoveActor(self.actor)
        self.window.viewport.renderer.RemoveActor(self.context_actor)
        self.wire.remove()
        self.context_wire.remove()
        self._state('closed', 'Preview closed; reopen the operation to continue.')
        if getattr(self.window, 'temporary_preview', None) is self:
            self.window.temporary_preview = None
        self.document = None
        self.baseline = ()
        if render:
            self.window.viewport.update()
