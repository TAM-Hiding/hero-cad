"""Local construction-point snapping with projected screen-distance acceptance."""
from dataclasses import dataclass, replace
from math import floor, hypot, isfinite
from itertools import chain
from hero_cad.sketch import Circle, Line, Slot
from hero_cad.ui.angular_inference import (acquire_angle, on_direction, line_intersection,
                                          projected_point, arc_intersections)


@dataclass(frozen=True)
class SnapResult:
    point: tuple
    target: str = 'FREE'
    edge_index: int | None = None
    entity_id: str | None = None
    segment: int | None = None
    relations: tuple = ()
    angle: object = None


def center_targets(entities):
    """Exact local centers from parameters, independent of display tessellation."""
    for entity in entities:
        if isinstance(entity, (Circle, Slot)):
            yield (entity.x, entity.y)
        if isinstance(entity, Slot):
            yield entity.second_center


def construction_endpoints(entities):
    for entity in entities:
        if isinstance(entity, Line) and entity.construction:
            yield from entity.points


def edge_grid_points(line, point, spacing):
    """Nearby exact intersections with U/V grid lines, without moving the edge.

    A horizontal edge at V=10.3 acquires U-grid increments at exactly V=10.3.
    Two adjacent lines per family suffice near the nearest edge point; a third
    guards floating-point index boundaries. Work is bounded per straight edge.
    """
    if not isfinite(spacing) or spacing <= 0:
        return ()
    delta = tuple(line.b[i]-line.a[i] for i in range(2))
    result = []
    for axis in range(2):
        if abs(delta[axis]) <= 1e-14:
            continue
        index = floor(point[axis]/spacing)
        for offset in (-1, 0, 1, 2):
            value = (index+offset)*spacing
            t = (value-line.a[axis])/delta[axis]
            if 0 <= t <= 1:
                candidate = tuple(line.a[i]+t*delta[i] for i in range(2))
                # Keep the intersected coordinate exactly on its grid line.
                result.append(tuple(value if i == axis else candidate[i] for i in range(2)))
    return tuple(result)


def snap_point(point, cursor, project, spacing, *, grid=True, origin=True, centers=(), endpoints=(),
               tolerance=8, model=None, previous=None, sketch_centers=True,
               anchor=None, angle_options=None, locked_angle=None):
    """project(local_uv) returns screen XY or None for a clipped target.

    No feature/topology references or document edits are created here. The local
    (0,0) is intentional: future offset/attached frames supply their own origin.
    """
    def distance(local):
        projected = project(local)
        return hypot(projected[0]-cursor[0], projected[1]-cursor[1]) if projected else float('inf')

    options = angle_options or {}
    angle = (acquire_angle(point, cursor, project, anchor, model.lines if model is not None else (),
                           tolerance=options.get('tolerance_degrees', 5.),
                           pixels=options.get('pixel_tolerance', tolerance),
                           common=options.get('common_angles', False),
                           previous=previous.angle if previous is not None else None,
                           locked=locked_angle)
             if options.get('enabled', False) else None)

    def annotate(result):
        return replace(result, angle=angle) if angle is not None and on_direction(result.point, angle) else result

    def choose(candidates, *, require_angle=False):
        accepted = [c for c in candidates if distance(c.point) <= tolerance
                    and (not require_angle or on_direction(c.point, angle))]
        def score(candidate):
            same = (previous is not None and candidate.target == previous.target and
                    (candidate.edge_index, candidate.entity_id, candidate.segment) ==
                    (previous.edge_index, previous.entity_id, previous.segment) and
                    candidate.point == previous.point)
            return (distance(candidate.point) - (tolerance/4 if same else 0) -
                    (tolerance/4 if candidate.target in ('ORIGIN', 'CENTER', 'MODEL CENTER') else 0))
        return min(accepted, key=score, default=None)

    def source_result(line, p, *, relations=()):
        return SnapResult(p, 'SKETCH EDGE' if line.entity_id else 'MODEL EDGE', line.edge_index,
                          line.entity_id, line.segment, relations)

    if model is not None:
        # Choose the nearest precise point. Equal candidates keep traversal order.
        # A two-logical-pixel preference retains an acquired point until another
        # is materially closer, without extending the acquisition radius.
        precise = [SnapResult((0., 0.), 'ORIGIN')] if origin else []
        precise.extend(SnapResult(p, 'CENTER') for p in centers)
        precise.extend(SnapResult(p, 'ENDPOINT') for p in endpoints)
        precise.extend(SnapResult(p.point,p.kind,p.edge_index,p.entity_id,p.segment) for p in model.points
                       if sketch_centers or p.entity_id is None or p.kind != 'CENTER')
        result = choose(precise, require_angle=angle is not None and angle.locked)
        if result is None:
            result = choose((SnapResult(p.point,p.kind,p.edge_index,p.entity_id,p.segment) for p in model.midpoints),
                            require_angle=angle is not None and angle.locked)
        if result is not None:
            # Precise coordinates outrank automatic angular suggestions. An
            # explicit direction lock instead refuses incompatible point snaps.
            return annotate(result)
        if result is None:
            edge_points = tuple((line, line.nearest(cursor, project)) for line in model.lines)
            # Preserve an acquired direction by solving one exact intersection.
            # It is never followed by a second independent grid/point rounding.
            if angle is not None:
                compatible = []
                for line, nearest in edge_points:
                    intersection = line_intersection(angle, line)
                    if intersection is not None:
                        compatible.append(source_result(line, intersection))
                    elif nearest is not None and on_direction(line.a, angle) and on_direction(line.b, angle):
                        candidates = edge_grid_points(line, nearest, spacing) if grid else ()
                        combined = choose(source_result(line, p, relations=('GRID',)) for p in candidates)
                        compatible.append(combined or source_result(line, nearest))
                compatible.extend(SnapResult(p, 'SKETCH CURVE' if arc.entity_id else 'MODEL CURVE',
                                             arc.edge_index, arc.entity_id, arc.segment)
                                  for arc in model.arcs for p in arc_intersections(angle, arc))
                result = choose(compatible, require_angle=True)
                if result is not None:
                    return annotate(result)
            else:
                # Only edges already within the acquisition radius participate.
                # First acquire the nearest boundary. A grid intersection on a
                # farther edge must not steal a nearer circular/straight edge.
                eligible = tuple((line, p) for line, p in edge_points if p is not None and distance(p) <= tolerance)
                straight = (source_result(line, p) for line, p in eligible)
                curve_points = ((arc,arc.nearest(cursor,project)) for arc in model.arcs)
                curved = (SnapResult(p,'SKETCH CURVE' if arc.entity_id else 'MODEL CURVE',arc.edge_index,arc.entity_id,arc.segment)
                          for arc,p in curve_points if p is not None)
                result = choose(chain(straight,curved))
                if grid and result is not None:
                    source = next(((line, nearest) for line, nearest in eligible
                                   if source_result(line, nearest) == result), None)
                    if source is not None:
                        line, nearest = source
                        combined = choose(source_result(line, p, relations=('GRID',))
                                          for p in edge_grid_points(line, nearest, spacing))
                        result = combined or result
        if result is not None:
            return annotate(result)
        # Precise targets were already tested. Fall through to the same grid.
        origin, centers, endpoints = False, (), ()

    if origin and distance((0., 0.)) <= tolerance and (angle is None or not angle.locked or on_direction((0., 0.), angle)):
        return annotate(SnapResult((0., 0.), 'ORIGIN'))
    candidate = min(centers, key=distance, default=None)
    if candidate is not None and distance(candidate) <= tolerance and (angle is None or not angle.locked or on_direction(candidate, angle)):
        return annotate(SnapResult(candidate, 'CENTER'))
    candidate = min(endpoints, key=distance, default=None)
    if candidate is not None and distance(candidate) <= tolerance and (angle is None or not angle.locked or on_direction(candidate, angle)):
        return annotate(SnapResult(candidate, 'ENDPOINT'))
    if angle is not None:
        acquired = projected_point(cursor, project, angle)
        if acquired is not None:
            if grid and isfinite(spacing) and spacing > 0:
                # A direction acts as an exact temporary reference line. Grid
                # candidates must remain on it, including off-grid anchors.
                from hero_cad.ui.model_references import ReferenceLine
                length = max(spacing*4, hypot(*(acquired[i]-anchor[i] for i in range(2)))+spacing*2)
                line = ReferenceLine(tuple(anchor[i]-length*angle.direction[i] for i in range(2)),
                                     tuple(anchor[i]+length*angle.direction[i] for i in range(2)))
                result = choose(SnapResult(p, 'GRID', angle=angle) for p in edge_grid_points(line, acquired, spacing))
                if result is not None:
                    return annotate(result)
            return SnapResult(acquired, angle.kind, angle=angle)
    if grid and isfinite(spacing) and spacing > 0:
        indices = tuple(floor(c/spacing + 0.5) for c in point)
        # Nearby lattice candidates account for oblique projection/shear.
        candidates = [( (indices[0]+i)*spacing, (indices[1]+j)*spacing)
                      for i in (-1, 0, 1) for j in (-1, 0, 1)]
        candidate = min(candidates, key=distance)
        if distance(candidate) <= tolerance:
            return SnapResult(candidate, 'GRID')
    return SnapResult(point)
