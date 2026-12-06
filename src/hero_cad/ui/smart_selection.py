"""Disposable, context-sensitive preselection over existing display/pick maps.

Region containment remains analytic in ProfileView. Surface and entity meshes
are reused for hit-testing/highlighting only; no document evaluation is performed.
"""
from dataclasses import dataclass
from math import hypot

from hero_cad.ui.display_geometry import paths_mesh, selected_mesh


@dataclass(frozen=True)
class Candidate:
    kind: str
    key: tuple
    value: object


class SmartSelection:
    def __init__(self, viewport):
        self.viewport = viewport
        self.current = None
        self._key = None
        self.mapper, self.actor = viewport.add_actor((.35, .8, 1.))
        self.actor.PickableOff()
        self.actor.UseBoundsOff()
        self.actor.VisibilityOff()
        self.actor.GetProperty().LightingOff()
        self.actor.GetProperty().EdgeVisibilityOff()
        self.mapper.SetResolveCoincidentTopologyToPolygonOffset()
        self.mapper.SetRelativeCoincidentTopologyPolygonOffsetParameters(-1, -1)
        self.mapper.SetRelativeCoincidentTopologyLineOffsetParameters(0, -2)
        viewport.renderer.AddObserver('StartEvent', lambda *_: self.apply_style())

    def clear(self):
        shown = bool(self.actor.GetVisibility() or self.viewport.profiles.hovered)
        self.current = self._key = None
        self.actor.VisibilityOff()
        self.viewport.profiles.clear_hover()
        return shown

    def apply_style(self):
        if self.current is None:
            return
        v, kind = self.viewport, self.current.kind
        key = 'viewport.faces' if kind == 'face' else 'viewport.edges' if kind == 'edge' else 'sketch.active'
        self.actor.GetProperty().SetColor(*v.palette_rgb(key, (.35, .8, 1.)))
        self.actor.GetProperty().SetOpacity(.22 if kind == 'face' else .7)
        self.actor.GetProperty().SetLineWidth(2)

    def _profile(self, x, y):
        scope, hit, _ = self.viewport.profiles.find(x, y)
        return Candidate('profile', (hit[0], hit[1].outer_id), (scope, hit)) if hit else None

    def _solid(self, x, y, mode):
        v = self.viewport
        face = v.face_selection_at(x, y) if mode != 'edge' else None
        hits = v.edge_hits_at(x, y) if mode != 'face' else []
        edge = hits[0][1] if hits else None
        if edge is not None and face is not None and len(hits) > 1:
            # A generous hitbox must not consume an entire narrow face. Near
            # its medial strip, two opposite nearby boundaries leave the face
            # selectable. A close (<=2 px) edge remains deliberately acquired.
            scale = v.GetRenderWindow().GetSize()[1] / max(v.height(), 1)
            nearest = hits[0][0]
            if nearest > 2*scale:
                a = self._screen_delta(edge.point, x, y)
                for distance, other in hits[1:]:
                    b = self._screen_delta(other.point, x, y)
                    if (min(nearest, distance) >= .55*max(nearest, distance)
                            and sum(p*q for p, q in zip(a, b)) < -.8*hypot(*a)*hypot(*b)):
                        edge = None
                        break
        result = edge or face
        return Candidate(result.kind, (result.kind, result.index), result) if result else None

    def _screen_delta(self, point, x, y):
        r = self.viewport.renderer
        r.SetWorldPoint(*point, 1)
        r.WorldToDisplay()
        projected = r.GetDisplayPoint()
        return projected[0]-x, projected[1]-y

    def find(self, x, y):
        v = self.viewport
        if v.sketch.controller.tool:
            return None
        mode = v.selection_mode
        if v.profiles.active or mode == 'profile':
            return self._profile(x, y)
        if mode != 'smart':
            return self._solid(x, y, mode) if not v.sketch.active_id else self._entity(x, y)
        entity = self._entity(x, y)
        if entity is not None:
            return entity
        profile = self._profile(x, y)
        if profile is not None:
            return profile
        if v.sketch.active_id:
            return None
        solid = self._solid(x, y, mode)
        if solid is not None:
            return solid
        references = getattr(v, 'reference_candidate', None)
        reference = references(x, y) if references is not None else None
        return Candidate('reference', (reference[0],), reference) if reference else None

    def _entity(self, x, y):
        hit = self.viewport.sketch.hit(x, y)
        return Candidate('entity', tuple(hit), hit) if hit else None

    def hover(self, x, y):
        v = self.viewport
        candidate = self.find(x, y)
        key = (candidate.kind, candidate.key, id(v.mapper), v.sketch._display_key) if candidate else None
        if key == self._key:
            return
        self.clear()
        self.current, self._key = candidate, key
        if candidate is None:
            v.GetRenderWindow().Render()
            return
        kind, value = candidate.kind, candidate.value
        if kind == 'profile':
            scope, hit = value
            v.profiles.show_hover(scope, hit, render=False)
        else:
            if kind in ('face', 'edge'):
                mapper = v.mapper if kind == 'face' else v.edge_mapper
                mesh = selected_mesh(mapper.GetInput(), kind+'_id', value.index)
            elif kind == 'entity':
                sid, eid = value
                feature = next(f for f in v.sketch.features if f.id == sid)
                entity = next(e for e in feature.parameters.entities if e.id == eid)
                from hero_cad.ui.curve_display import dashed_paths, segment_count
                path = v.sketch.world_path(feature, entity, segment_count(entity, v.sketch.pixels_per_mm))
                mesh = paths_mesh(dashed_paths(path, v.sketch.pixels_per_mm)
                                  if getattr(entity, 'construction', False) else [path])
            else:
                mesh = value[1]
            self.mapper.SetInputData(mesh)
            v.sketch_foreground(self.actor, kind == 'entity' and bool(v.sketch.active_id))
            self.apply_style()
            self.actor.VisibilityOn()
        v.GetRenderWindow().Render()

    def pick(self, x, y, *, additive=False):
        v = self.viewport
        candidate = self.find(x, y)
        self.clear()
        if candidate is not None and candidate.kind == 'profile':
            scope, hit = candidate.value
            v.profiles.select(scope, hit, additive=additive)
            return
        if v.profiles.selections:
            v.profiles.clear()
        if candidate is not None and candidate.kind == 'entity':
            v.sketch.pick(x, y, additive=additive)
        elif candidate is not None and candidate.kind == 'reference':
            v.clear_selection(render=False)
            v.referencePicked.emit(candidate.key[0])
            v.GetRenderWindow().Render()
        elif candidate is not None:
            v.select_pick(candidate.value, additive=additive)
        elif v.sketch.active_id:
            v.sketch.pick(x, y, additive=additive)
        elif not additive:
            v.clear_selection()
