"""Sketch display and planar input adapter; construction logic lives in tools.py."""
from math import dist, frexp, hypot
from dataclasses import replace
from vtkmodules.vtkRenderingCore import vtkCamera
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkPolyData, vtkCellArray
from hero_cad.tools import ToolController, ToolEvent
from hero_cad.ui.camera_alignment import deterministic_up
from hero_cad.ui.display_geometry import paths_mesh, selected_mesh
from hero_cad.ui.guides import ViewGuides
from hero_cad.ui.snapping import snap_point, SnapResult
from hero_cad.ui.model_references import ModelReferences, model_references, sketch_references
from hero_cad.ui.snap_indicators import SnapIndicators
from hero_cad.ui.curve_display import dashed_paths, display_points, segment_count
from hero_cad.inference_preferences import DEFAULTS as INFERENCE_DEFAULTS, validated_options


class SketchView:
    def __init__(self, viewport):
        self.viewport = viewport
        self.features = ()
        self.active_id = None
        self.controller = ToolController()
        self.construction_mode = False
        self.entity_id = None
        self.entity_ids = set()
        self.saved_camera = None
        self.snap_result = None
        self.inference_options = dict(INFERENCE_DEFAULTS)
        self._locked_angle = None
        self._angle_anchor = None
        self._lock_suppressed = False
        self.indicators = SnapIndicators(viewport)
        self.snap_mapper, self.snap_actor = self.indicators.mapper, self.indicators.actor
        self._model_edges = None
        self._model_frame = None
        self._model_references = None
        self._reference_entities = None
        self._reference_model = None
        self._references = ModelReferences()
        self._sketch_references = ModelReferences()
        self.reference_mapper, self.reference_actor = viewport.add_actor((.35, .65, 1.))
        self.reference_actor.GetProperty().LightingOff()
        self.reference_actor.GetProperty().SetLineWidth(2)
        self.reference_actor.PickableOff()
        self.reference_actor.UseBoundsOff()
        self.reference_actor.VisibilityOff()
        self.origin_mapper, self.origin_actor = viewport.add_actor((0.8, 0.85, 0.9))
        points = vtkPoints()
        points.InsertNextPoint(0, 0, 0)
        cells = vtkCellArray()
        cells.InsertNextCell(1)
        cells.InsertCellPoint(0)
        origin = vtkPolyData()
        origin.SetPoints(points)
        origin.SetVerts(cells)
        self.origin_mapper.SetInputData(origin)
        self.origin_actor.GetProperty().SetPointSize(5)
        self.origin_actor.GetProperty().LightingOff()
        self.origin_actor.PickableOff()
        self.origin_actor.UseBoundsOff()
        self.origin_actor.VisibilityOff()
        self.mapper, self.actor = viewport.add_actor((0.32, 0.72, 0.88))
        self.foreground_mapper, self.foreground_actor = viewport.add_actor((0.4, 0.85, 0.95))
        self.foreground_actor.PickableOff()
        self.foreground_actor.UseBoundsOff()
        self.foreground_actor.GetProperty().LightingOff()
        self.foreground_actor.GetProperty().SetLineWidth(1)
        viewport.sketch_foreground(self.foreground_actor, True)
        self.foreground_actor.VisibilityOff()
        self._foreground_key = None
        self.preview_mapper, self.preview_actor = viewport.add_actor((0.65, 0.95, 0.7))
        self.highlight_mapper, self.highlight_actor = viewport.add_actor((1.0, 0.65, 0.15))
        for mapper, actor in ((self.mapper, self.actor), (self.preview_mapper, self.preview_actor),
                              (self.highlight_mapper, self.highlight_actor)):
            mapper.SetInputData(paths_mesh([]))
            actor.GetProperty().LightingOff()
            actor.GetProperty().SetLineWidth(1)
            actor.PickableOff()
        for actor in (self.preview_actor, self.highlight_actor):
            actor.UseBoundsOff()
        self.highlight_actor.GetProperty().SetLineWidth(2)
        self.actor.VisibilityOff()
        self.highlight_actor.VisibilityOff()
        self.preview_actor.VisibilityOff()
        self.mapping = []
        self.hit_mesh = None
        self._path_cache = {}
        self._display_key = self._highlight_key = self._preview_key = None
        self.guides = ViewGuides(viewport)
        self.axes_mapper, self.axes_actor = self.guides.axes[0]
        viewport.GetRenderWindow().AddObserver('StartEvent', lambda *_: self.prepare_display())

    @property
    def construction_mode(self):
        return self.controller.construction

    @construction_mode.setter
    def construction_mode(self, value):
        self.controller.construction = bool(value)

    @property
    def feature(self):
        return next((f for f in self.features if f.id == self.active_id), None)

    def update(self, features):
        self.clear_snap()
        self.features = tuple(features)
        if self.active_id and self.feature is None:
            self.finish()
        keep = {e.id for f in self.features for e in f.parameters.entities}
        self.entity_ids.intersection_update(keep)
        if self.entity_id not in keep:
            self.entity_id = None
        self._path_cache = {k: v for k, v in self._path_cache.items() if k in keep}
        if self.feature:
            self.viewport.set_solid_visibility(True)
            self.viewport.apply_solid_style()
        self.prepare_display()
        if self.actor.GetVisibility():
            bounds = self.mapper.GetInput().GetBounds()
            self.viewport.model_span = max(self.viewport.model_span, dist(bounds[::2], bounds[1::2]))
        if self.feature:
            self.origin_actor.SetPosition(*self.feature.parameters.frame.origin)
        self.guides.update()
        if hasattr(self.viewport, 'update_support_face'):
            self.viewport.update_support_face()
        self.viewport.clamp_zoom()

    @property
    def pixels_per_mm(self):
        camera = self.viewport.renderer.GetActiveCamera()
        return max(self.viewport.GetRenderWindow().GetSize()[1], 1)/(2*camera.GetParallelScale())

    def world_path(self, feature, entity, count):
        """Existing current-view query; candidate preparation uses its own cache."""
        key = (feature.parameters.frame, entity, count)
        previous = self._path_cache.get(entity.id)
        if previous is None or previous[0] != key:
            path = tuple(feature.parameters.frame.to_world(p) for p in display_points(entity, count))
            self._path_cache[entity.id] = (key, path)
        return self._path_cache[entity.id][1]

    def prepare_features(self, features, *, reset_preview=False, finish=False):
        """Build changed sketch layers off-scene, without modifying live caches."""
        from vtkmodules.vtkRenderingCore import vtkPolyDataMapper
        features = tuple(features)
        feature = None if finish else next((f for f in features if f.id == self.active_id), None)
        active_id = self.active_id if feature else None
        keep = {e.id for f in features for e in f.parameters.entities}
        entity_ids = set() if finish else self.entity_ids.intersection(keep)
        cache = self._path_cache
        attrs, layers = {}, []
        def world_path(f, e, n):
            nonlocal cache
            key = (f.parameters.frame, e, n)
            previous = cache.get(e.id)
            if previous is None or previous[0] != key:
                if cache is self._path_cache:
                    cache = cache.copy()
                cache[e.id] = (key, tuple(f.parameters.frame.to_world(p) for p in display_points(e, n)))
            return cache[e.id][1]
        def layer(name, actor, paths):
            mesh = paths_mesh(paths)
            mapper = vtkPolyDataMapper()
            mapper.ScalarVisibilityOff()
            mapper.SetInputData(mesh)
            layers.append((name, actor, mapper, bool(paths)))
        ppm = self.pixels_per_mm
        profiles = getattr(self.viewport, 'profiles', None)
        scope = None if finish else active_id or (profiles.scope_id if profiles and profiles.active else None)
        visible = tuple(f for f in features if f.sketch_visible or f.id == scope)
        rows = [(f, e, segment_count(e, ppm)) for f in visible for e in f.parameters.entities]
        # Offset curves use the ordinary sketch appearance and quality bands.
        # Keep the editable centerline as the only entity pick target. Generated
        # boundaries participate in the separate analytic region picker.
        sources = len(rows)
        for f in visible:
            for slot in f.parameters.path_slots:
                from hero_cad.path_slot import boundaries
                for edge in boundaries(slot, f.parameters.entities):
                    rows.append((f, edge, segment_count(edge, ppm)))
                    keep.add(edge.id)
        dash_scale = 2. ** (frexp(ppm)[1] - 1)
        dash_ppm = dash_scale if any(getattr(e, 'construction', False) for _, e, _ in rows) else None
        key = (visible, tuple(count for _, _, count in rows), dash_ppm)
        def rendered_paths(rows):
            for f, e, n in rows:
                path = world_path(f, e, n)
                if getattr(e, 'construction', False):
                    yield from dashed_paths(path, dash_ppm)
                else:
                    yield path
        if key != self._display_key:
            layer('mapper', self.actor, list(rendered_paths(rows)))
            attrs['hit_mesh'] = (paths_mesh(world_path(f, e, n) for f, e, n in rows[:sources])
                                 if dash_ppm or len(rows) != sources else None)
            attrs['mapping'] = [(f.id, e.id) for f, e, _ in rows[:sources]]
            attrs['_display_key'] = key
        foreground_key = (key, scope)
        if foreground_key != self._foreground_key:
            layer('foreground_mapper', self.foreground_actor, list(rendered_paths(row for row in rows if row[0].id == scope)))
            attrs['_foreground_key'] = foreground_key
        highlight_key = (key, active_id, frozenset(entity_ids))
        if highlight_key != self._highlight_key:
            layer('highlight_mapper', self.highlight_actor,
                  list(rendered_paths((f, e, n) for f, e, n in rows if e.id in entity_ids and (not active_id or f.id == active_id))))
            attrs['_highlight_key'] = highlight_key
        tool = self.controller.tool
        preview_entity = tool.preview_entity if tool and not reset_preview else None
        preview = self.controller.preview if not reset_preview else ()
        count = segment_count(preview_entity, ppm)
        dashed_preview = self.construction_mode and bool(preview or preview_entity)
        preview_key = (feature.parameters.frame if feature else None, active_id, preview_entity, count,
                       preview if preview_entity is None else (), dash_scale if dashed_preview and (preview or preview_entity) else None)
        if preview_key != self._preview_key:
            path = display_points(preview_entity, count) if preview_entity else preview
            world = [feature.parameters.frame.to_world(p) for p in path] if feature and path else []
            paths = dashed_paths(world, dash_scale) if world and dashed_preview else [world] if world else []
            layer('preview_mapper', self.preview_actor, paths)
            attrs['_preview_key'] = preview_key
        if cache is not self._path_cache or any(k not in keep for k in cache):
            attrs['_path_cache'] = {k: v for k, v in cache.items() if k in keep}
        return attrs, layers

    def install_display(self, prepared):
        attrs, layers = prepared
        for name, actor, mapper, visible in layers:
            actor.SetMapper(mapper)
            actor.SetVisibility(visible)
            setattr(self, name, mapper)
        self.__dict__.update(attrs)

    def display_state(self):
        attrs = {name: getattr(self, name) for name in ('mapping', 'hit_mesh', '_path_cache', '_display_key', '_foreground_key', '_highlight_key', '_preview_key')}
        layers = [(name, actor, getattr(self, name), bool(actor.GetVisibility())) for name,actor in
                  (('mapper', self.actor), ('foreground_mapper', self.foreground_actor),
                   ('highlight_mapper', self.highlight_actor), ('preview_mapper', self.preview_actor))]
        return attrs, layers

    def prepare_display(self):
        """Refresh quality bands before rendering, never recursively render here."""
        self.install_display(self.prepare_features(self.features))
        for actor in (self.highlight_actor, self.preview_actor, self.snap_actor, self.origin_actor, self.reference_actor):
            self.viewport.sketch_foreground(actor, bool(self.active_id))
        if self.feature and self.snap_result is not None:
            self.indicators.show(self.snap_result, self.feature.parameters.frame, self._references)

    def enter(self, identifier, *, context='edit_sketch'):
        self.viewport.profiles.clear()
        if not any(f.id == identifier for f in self.features):
            raise ValueError('Unknown sketch')
        if self.active_id is None:
            self.saved_camera = vtkCamera()
            self.saved_camera.DeepCopy(self.viewport.renderer.GetActiveCamera())
        self.active_id = identifier
        presentation = getattr(self.viewport, 'presentation', None)
        if presentation is not None:
            presentation.pop_context(self)
            presentation.push_context(context, owner=self)
        self.construction_mode = False
        self.set_tool('select')
        self.viewport.clear_selection(render=False)
        self.update(self.features)
        frame = self.feature.parameters.frame
        camera = self.viewport.renderer.GetActiveCamera()
        camera.SetFocalPoint(*frame.origin)
        camera.SetPosition(*(frame.origin[i]+frame.normal[i]*max(self.viewport.model_span*2, 10) for i in range(3)))
        camera.SetViewUp(*(deterministic_up(frame.normal) if self.feature.parameters.attachment else frame.v))
        camera.ParallelProjectionOn()
        camera.SetParallelScale(max(self.viewport.model_span*0.6, 10))
        if self.feature.parameters.entities:
            self.viewport.renderer.ResetCamera()
        self.guides.update()
        self.origin_actor.VisibilityOn()
        self.viewport.clamp_zoom()
        self.viewport.GetRenderWindow().Render()

    def finish(self):
        self.viewport.profiles.clear()
        self.active_id = None
        presentation = getattr(self.viewport, 'presentation', None)
        if presentation is not None:
            presentation.pop_context(self)
        self.construction_mode = False
        self.entity_id = None
        self.entity_ids.clear()
        self.set_tool('select')
        self.origin_actor.VisibilityOff()
        self.highlight_actor.VisibilityOff()
        self.viewport.set_solid_visibility(True)
        self.viewport.apply_solid_style()
        if self.saved_camera:
            self.viewport.renderer.GetActiveCamera().DeepCopy(self.saved_camera)
            self.saved_camera = None
        self.update(self.features)
        self.viewport.clamp_zoom()
        self.viewport.GetRenderWindow().Render()

    def set_tool(self, name):
        self.controller.set_tool(name)
        if hasattr(self.viewport, 'dimensions'):
            self.viewport.dimensions.reset()
        self.clear_snap()
        self.preview_actor.VisibilityOff()
        self.viewport.toolChanged.emit(name)
        self.viewport.toolHintChanged.emit(self.controller.hint)
        self.viewport.GetRenderWindow().Render()

    def point_at(self, x, y):
        if self.feature is None:
            return None
        renderer = self.viewport.renderer
        points = []
        for z in (0, 1):
            renderer.SetDisplayPoint(x, y, z)
            renderer.DisplayToWorld()
            p = renderer.GetWorldPoint()
            points.append(tuple(p[i]/p[3] for i in range(3)))
        frame = self.feature.parameters.frame
        direction = tuple(points[1][i]-points[0][i] for i in range(3))
        divisor = sum(direction[i]*frame.normal[i] for i in range(3))
        if abs(divisor) < 1e-12:
            return None
        t = sum((frame.origin[i]-points[0][i])*frame.normal[i] for i in range(3))/divisor
        return frame.to_local(tuple(points[0][i]+t*direction[i] for i in range(3)))

    def set_inference_options(self, values):
        self.inference_options.update(validated_options(values))
        self.clear_snap()

    def inference_anchor(self):
        tool = self.controller.tool
        if tool is None:
            return None
        # A circular radius has no directional design intent. Rectangles already
        # define perpendicular depth geometrically; do not distort their diagonal
        # or depth placements by independently inferring another angle.
        stages = {'line': ('end',), 'rectangle': ('edge',), 'slot': ('center',),
                  'circle': ('center',), 'center_arc': ('radius',),
                  'three_point_arc': ('end',)}
        return tool.a if tool.stage in stages.get(self.controller.name, ()) else None

    def acquire(self, point, x, y, *, anchor=None, modifiers=None):
        """Shared, cached analytic point acquisition for drawing and paste.

        No anchor means ordinary reference/grid snapping, as required for rigid
        clipboard placement. Callers own transient feedback and commitment.
        """
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication
        frame = self.feature.parameters.frame
        def project(local):
            self.viewport.renderer.SetWorldPoint(*frame.to_world(local), 1)
            self.viewport.renderer.WorldToDisplay()
            p = self.viewport.renderer.GetDisplayPoint()
            return p[:2] if 0 <= p[2] <= 1 else None
        scale = self.viewport.GetRenderWindow().GetSize()[1]/max(self.viewport.height(), 1)
        # Every active plane can acquire already-coplanar solid geometry. The
        # extractor rejects entire off-plane edges: this is acquisition, never
        # projection, and a camera change cannot adopt a different plane.
        edges = self.viewport.edges
        if self._model_edges is not edges or self._model_frame != frame:
            self._model_references = model_references(edges, frame)
            self._model_edges, self._model_frame = edges, frame
        references = self._model_references
        entities = self.feature.parameters.entities
        if self._reference_entities is not entities:
            self._sketch_references = sketch_references(entities)
        if self._reference_entities is not entities or self._reference_model is not references:
            local, solid = self._sketch_references, references or ModelReferences()
            self._references = ModelReferences(local.points+solid.points,local.midpoints+solid.midpoints,
                                                local.lines+solid.lines,local.arcs+solid.arcs)
            self._reference_entities, self._reference_model = entities, references
        if anchor != self._angle_anchor:
            self._locked_angle = None
            self._angle_anchor = anchor
        modifiers = QApplication.keyboardModifiers() if modifiers is None else modifiers
        flags = {'Alt': Qt.AltModifier, 'Shift': Qt.ShiftModifier, 'Control': Qt.ControlModifier}
        options = dict(self.inference_options)
        free = bool(modifiers & flags[options['free_modifier']])
        lock = bool(modifiers & flags[options['lock_modifier']])
        if not lock:
            self._lock_suppressed = False
        lock = lock and not self._lock_suppressed
        if not lock or free:
            self._locked_angle = None
        elif self._locked_angle is None and self.snap_result is not None and self.snap_result.angle is not None:
            if self.snap_result.angle.anchor == anchor:
                self._locked_angle = self.snap_result.angle
        options['enabled'] = options['enabled'] and not free
        options['pixel_tolerance'] *= scale
        result = snap_point(point, (x, y), project, self.guides.spacing,
                            grid=self.guides.snap_grid, origin=self.guides.snap_origin,
                            tolerance=8*scale, model=self._references, previous=self.snap_result,
                            sketch_centers=self.guides.snap_center, anchor=anchor,
                            angle_options=options, locked_angle=self._locked_angle)
        if lock and not free and result.angle is not None:
            result = replace(result, angle=replace(result.angle, locked=True))
            self._locked_angle = result.angle
        return result

    def event(self, phase, x, y, shift=False, *, modifiers=None):
        point = self.point_at(x, y)
        if point is None:
            self.clear_snap()
            self.viewport.toolHintChanged.emit(self.controller.hint)
            self.viewport.GetRenderWindow().Render()
            return
        self.guides.update()
        frame = self.feature.parameters.frame
        # Shift held to initiate the existing edge-first rectangle/slot gesture
        # is not a direction-lock request. Release it once before reusing it as
        # the temporary angular lock during that operation.
        tool = self.controller.tool
        if (phase == 'press' and tool is not None and tool.stage == 'start'
                and shift and self.controller.name in ('rectangle', 'circle')
                and self.inference_options['lock_modifier'] == 'Shift'):
            self._lock_suppressed = True
        self.snap_result = self.acquire(point, x, y, anchor=self.inference_anchor(), modifiers=modifiers)
        tool = self.controller.tool
        if self.controller.name == 'center_arc' and tool.stage == 'sweep':
            # The last point controls angle on a fixed circle. An off-circle
            # reference cannot truthfully be advertised as an acquired endpoint.
            acquired = self.snap_result.point
            radius = hypot(acquired[0]-tool.a[0], acquired[1]-tool.a[1])
            if abs(radius-tool.radius) > 1e-7:
                length = hypot(point[0]-tool.a[0], point[1]-tool.a[1])
                endpoint = tuple(tool.a[i]+tool.radius*(point[i]-tool.a[i])/length for i in range(2)) if length else point
                self.snap_result = SnapResult(endpoint)
        if tool is not None and tool.dimensions:
            constrained = tool.constrained(self.snap_result.point)
            if dist(constrained, self.snap_result.point) > 1e-10:
                # Numerical dimensions are authoritative. Never advertise an
                # edge/angle relationship that the actual constrained endpoint
                # no longer satisfies.
                self.snap_result = SnapResult(constrained)
        point = self.snap_result.point
        self.show_snap(frame)
        entity = self.controller.handle(ToolEvent(phase, point, shift))
        self.complete_event(entity)

    def complete_event(self, entity):
        self.prepare_display()
        self.viewport.update_clipping()
        self.viewport.toolHintChanged.emit(self.controller.hint)
        if entity is not None:
            self.viewport.entityCreated.emit(entity)
        self.viewport.dimensions.update_values()
        self.viewport.GetRenderWindow().Render()

    def numeric_preview(self):
        self.clear_snap()
        tool = self.controller.tool
        if tool and tool.last_point is not None:
            self.controller.handle(ToolEvent('move', tool.last_point))
            self.complete_event(None)

    def numeric_commit(self):
        tool = self.controller.tool
        if tool and tool.last_point is not None:
            entity = self.controller.handle(ToolEvent(tool.numeric_phase(), tool.last_point))
            self.complete_event(entity)

    def clear_snap(self):
        self.snap_result = None
        self._locked_angle = None
        self._angle_anchor = None
        self._lock_suppressed = False
        self.indicators.clear()
        self.reference_actor.VisibilityOff()

    @property
    def precision_hint(self):
        interval = f'Grid: {self.guides.major_spacing:g} / {self.guides.spacing:g} mm'
        if self.snap_result:
            u, v = self.snap_result.point
            result = self.snap_result
            relationships = [result.target, *result.relations]
            if result.angle is not None and result.angle.kind not in relationships:
                relationships.append(result.angle.kind)
            if result.angle is not None:
                from math import atan2, degrees
                angle = degrees(atan2(v-result.angle.anchor[1], u-result.angle.anchor[0]))
                relationships.append(f'{angle:.6g}°'+(' LOCKED' if result.angle.locked else ''))
            return f'U: {u:.9g} mm | V: {v:.9g} mm | SNAP: {" + ".join(relationships)} | {interval}'
        return interval

    def show_snap(self, frame):
        result = self.snap_result
        highlight = (result.edge_index is not None or result.entity_id is not None) and self.indicators.options['highlight']
        # Selection already identifies this source. Do not paint a blue outline
        # over its orange selection; keep the acquired-point symbol independent.
        highlight = highlight and result.entity_id not in self.entity_ids
        self.reference_actor.SetVisibility(highlight)
        if highlight and result.entity_id is not None:
            entity = next(e for e in self.feature.parameters.entities if e.id == result.entity_id)
            path = self.world_path(self.feature,entity,segment_count(entity,self.pixels_per_mm))
            self.reference_mapper.SetInputData(paths_mesh([path]))
        elif highlight:
            self.reference_mapper.SetInputData(selected_mesh(self.viewport.edge_mapper.GetInput(), 'edge_id', result.edge_index))
        self.indicators.show(result,frame,self._references)
        self.apply_snap_color()

    def apply_snap_color(self):
        if self.snap_result is None or self.snap_result.target == 'FREE':
            return
        self.indicators.recolor(self.snap_result)
        self.reference_actor.GetProperty().SetColor(*self.snap_actor.GetProperty().GetColor())

    def hit(self, x, y):
        self.prepare_display()
        hits = self.viewport.line_candidates(self.hit_mesh if self.hit_mesh is not None else self.mapper.GetInput(), x, y)
        hit = next((h for h in hits if (not self.active_id or self.mapping[h[2]][0] == self.active_id)
                    and (self.active_id or not self.viewport.actor.GetVisibility() or self.viewport.visible_edge(h[1]))), None)
        return self.mapping[hit[2]] if hit else None

    def pick(self, x, y, additive=False):
        hit = self.hit(x, y)
        identifier = hit[1] if hit else None
        if additive and identifier:
            self.entity_ids.symmetric_difference_update({identifier})
            self.entity_id = identifier if identifier in self.entity_ids else next(iter(self.entity_ids), None)
        else:
            self.entity_ids = {identifier} if identifier else set()
            self.entity_id = identifier
        self.select_entity(self.entity_id)
        current = next((row for row in self.mapping if row[1] == self.entity_id), None)
        self.viewport.sketchEntityPicked.emit(current)

    def select_entity(self, identifier):
        self.entity_id = identifier
        if identifier is None:
            self.entity_ids.clear()
        elif identifier not in self.entity_ids:
            self.entity_ids = {identifier}
        self.prepare_display()
        self.viewport.GetRenderWindow().Render()
