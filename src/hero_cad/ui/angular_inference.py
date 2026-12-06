"""Bounded analytic direction acquisition in the authoritative sketch plane.

This module sees local points and their screen projection, never B-reps, display
polylines or document state. Relationships describe this placement only.
"""
from dataclasses import dataclass
from math import asin, atan2, degrees, hypot, pi, sqrt


@dataclass(frozen=True)
class AngularInference:
    anchor: tuple
    direction: tuple
    kind: str
    reference: object = None
    locked: bool = False


def dot(a, b):
    return a[0]*b[0]+a[1]*b[1]


def cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


def unit(direction):
    length = hypot(*direction)
    return tuple(x/length for x in direction) if length > 1e-12 else None


def same_direction(a, b):
    return abs(cross(a, b)) <= 1e-10


def on_direction(point, inference):
    delta = tuple(point[i]-inference.anchor[i] for i in range(2))
    return abs(cross(delta, inference.direction)) <= 1e-9


def projected_point(cursor, project, inference):
    """Nearest point on the exact local axis using the projected metric."""
    origin = project(inference.anchor)
    endpoint = project(tuple(inference.anchor[i]+inference.direction[i] for i in range(2)))
    if origin is None or endpoint is None:
        return None
    delta = tuple(endpoint[i]-origin[i] for i in range(2))
    length2 = dot(delta, delta)
    if length2 < 1e-12:
        return None
    t = dot(tuple(cursor[i]-origin[i] for i in range(2)), delta)/length2
    return tuple(inference.anchor[i]+t*inference.direction[i] for i in range(2))


def line_intersection(inference, line):
    """Exact intersection of an infinite inferred axis and a trimmed edge."""
    delta = tuple(line.b[i]-line.a[i] for i in range(2))
    relative = tuple(line.a[i]-inference.anchor[i] for i in range(2))
    divisor = cross(inference.direction, delta)
    if abs(divisor) <= 1e-12*max(1., hypot(*delta)):
        return None
    along = cross(relative, inference.direction)/divisor
    if not -1e-12 <= along <= 1+1e-12:
        return None
    along = max(0., min(1., along))
    return tuple(line.a[i]+along*delta[i] for i in range(2))


def arc_intersections(inference, arc):
    """Analytic line/circle roots, filtered by the original trimmed arc."""
    delta = tuple(inference.anchor[i]-arc.center[i] for i in range(2))
    along = dot(delta, inference.direction)
    perpendicular = cross(delta, inference.direction)
    discriminant = arc.radius*arc.radius-perpendicular*perpendicular
    if discriminant < 0:
        return ()
    result = []
    sense = 1 if arc.sweep >= 0 else -1
    for t in (-along-sqrt(discriminant), -along+sqrt(discriminant)):
        point = tuple(inference.anchor[i]+t*inference.direction[i] for i in range(2))
        angle = atan2(point[1]-arc.center[1], point[0]-arc.center[0])
        if abs(arc.sweep) >= 2*pi-1e-10 or (sense*(angle-arc.start)) % (2*pi) <= abs(arc.sweep)+1e-10:
            result.append(point)
    return tuple(result)


def acquire_angle(point, cursor, project, anchor, lines, *, tolerance=5., pixels=8.,
                  common=False, previous=None, locked=None):
    if anchor is None:
        return None
    if locked is not None:
        return AngularInference(anchor, locked.direction, locked.kind, locked.reference, True)
    raw = unit(tuple(point[i]-anchor[i] for i in range(2)))
    if raw is None:
        return None
    candidates = [AngularInference(anchor, (1., 0.), 'HORIZONTAL'),
                  AngularInference(anchor, (0., 1.), 'VERTICAL')]
    if common:
        diagonal = 2**-.5
        candidates.extend((AngularInference(anchor, (diagonal, diagonal), '45°'),
                           AngularInference(anchor, (diagonal, -diagonal), '45°')))
    anchor_screen = project(anchor)
    # A reference is relevant at the gesture anchor or the current acquisition
    # point. Unrelated distant edges do not create a cloud of competing angles.
    for line in lines:
        a, b = project(line.a), project(line.b)
        if a is None or b is None:
            continue
        segment = tuple(b[i]-a[i] for i in range(2))
        length2 = dot(segment, segment)
        if length2 < 1e-12:
            continue
        relevant = False
        for screen in (anchor_screen, cursor):
            if screen is None:
                continue
            t = max(0., min(1., dot(tuple(screen[i]-a[i] for i in range(2)), segment)/length2))
            if hypot(*(a[i]+t*segment[i]-screen[i] for i in range(2))) <= pixels:
                relevant = True
                break
        direction = unit(tuple(line.b[i]-line.a[i] for i in range(2)))
        if relevant and direction is not None:
            # H/V already represents these exact axes with deterministic priority.
            if abs(direction[0]) < 1e-12 or abs(direction[1]) < 1e-12:
                continue
            candidates.extend((AngularInference(anchor, direction, 'PARALLEL', line),
                               AngularInference(anchor, (-direction[1], direction[0]), 'PERPENDICULAR', line)))
    accepted = []
    for order, candidate in enumerate(candidates):
        error = degrees(asin(min(1., abs(cross(raw, candidate.direction)))))
        retained = previous is not None and candidate.kind == previous.kind and candidate.reference == previous.reference
        if error > tolerance*(1.2 if retained else 1.):
            continue
        result = projected_point(cursor, project, candidate)
        screen = project(result) if result is not None else None
        distance = hypot(*(screen[i]-cursor[i] for i in range(2))) if screen else float('inf')
        if distance <= pixels:
            # Stable ordinary H/V wins exact ties. A prior acquisition receives
            # two logical pixels of hysteresis, within the same bounded radius.
            accepted.append((distance-(pixels/4 if retained else 0), order, candidate))
    return min(accepted, default=(0, 0, None), key=lambda item: item[:2])[2]
