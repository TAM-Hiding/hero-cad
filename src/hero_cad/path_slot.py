"""Exact open path offsets in sketch U/V, with positive distance on the left.

Complex numbers here are planar vectors. Multiplication by i is a left turn.
No curve sampling or changing the source endpoints is involved.
"""
from cmath import phase
from dataclasses import dataclass, field, replace
from functools import lru_cache
from math import degrees, sqrt
from uuid import UUID, uuid5

from hero_cad.line_profiles import CONNECT_TOLERANCE as TOL
from hero_cad.sketch import Arc, Line, new_id, numbers, valid_id

MAX_SEGMENTS = 64


@dataclass(frozen=True)
class PathSlot:
    source_ids: tuple
    width: float
    cap: str = 'round'
    id: str = field(default_factory=new_id)
    corner: str = 'round'

    def __post_init__(self):
        valid_id(self.id)
        numbers(self.width)
        if self.width < 2e-6:
            raise ValueError('Path Slot needs a positive full width of at least 0.000002 mm')
        if self.cap not in ('round', 'flat') or self.corner != 'round':
            raise ValueError('Expected round or flat caps and round outer corners')
        if not isinstance(self.source_ids, tuple) or not 1 <= len(self.source_ids) <= MAX_SEGMENTS:
            raise ValueError(f'Select 1 to {MAX_SEGMENTS} connected lines or arcs')
        for identifier in self.source_ids:
            valid_id(identifier)
        if len(set(self.source_ids)) != len(self.source_ids) or self.id in self.source_ids:
            raise ValueError('Duplicate Path Slot source or identity')

    def to_dict(self):
        return dict(id=self.id, source_ids=list(self.source_ids), width=self.width,
                    corner=self.corner, cap=self.cap)

    @classmethod
    def from_dict(cls, data):
        if (not isinstance(data, dict) or set(data) != {'id', 'source_ids', 'width', 'cap', 'corner'}
                or not isinstance(data['source_ids'], list)):
            raise ValueError('Invalid Path Slot record')
        return cls(tuple(data['source_ids']), data['width'], data['cap'], data['id'], data['corner'])


def _ends(curve):
    if not isinstance(curve, (Line, Arc)):
        raise ValueError('Path Slot accepts only straight lines and circular arcs')
    return tuple(complex(*p) for p in (curve.points if isinstance(curve, Line) else curve.endpoints))


def _reverse(curve):
    if isinstance(curve, Line):
        return replace(curve, x1=curve.x2, y1=curve.y2, x2=curve.x1, y2=curve.y1)
    return replace(curve, start=(curve.start + curve.sweep) % 360, sweep=-curve.sweep)


def chain_ids(entities, seed_id):
    """Expand the endpoint-connected component only. Never cross a branch."""
    edges = {e.id: _ends(e) for e in entities if isinstance(e, (Line, Arc))}
    if seed_id not in edges:
        raise ValueError('Start on a line or arc')
    pending, found = [seed_id], set()
    while pending:
        key = pending.pop()
        if key in found:
            continue
        found.add(key)
        if len(found) > MAX_SEGMENTS:
            raise ValueError(f'Path Slot supports up to {MAX_SEGMENTS} segments')
        for p in edges[key]:
            matches = [k for k, pair in edges.items() if k != key and min(abs(p-q) for q in pair) <= TOL]
            if len(matches) > 1:
                raise ValueError('Branched path. Select one unambiguous route manually')
            pending.extend(matches)
    return tuple(c.id for c in _ordered(tuple(e for e in entities if e.id in found)))


def _ordered(curves):
    ends = {(e.id, i): p for e in curves for i, p in enumerate(_ends(e))}
    connection = {}
    for key, p in ends.items():
        matches = [k for k, q in ends.items() if k != key and abs(p-q) <= TOL]
        if len(matches) > 1:
            raise ValueError('Branched or ambiguous path endpoints')
        if matches:
            connection[key] = matches[0]
    terminals = sorted(ends.keys() - connection.keys())
    if len(terminals) != 2:
        raise ValueError('Path Slot requires a single open chain. Check gaps or closed loops')
    # Starting from a stable UUID/endpoint keeps traversal independent of the
    # viewport, current coordinates, and the order in which curves were picked.
    remaining = {e.id: e for e in curves}
    ordered = []
    key = terminals[0]
    while key is not None:
        identifier, reverse = key
        curve = remaining.pop(identifier)
        ordered.append(_reverse(curve) if reverse else curve)
        key = connection.get((identifier, 1-reverse))
    if remaining:
        raise ValueError('Disconnected path component')
    return ordered


def _tangent(e, index):
    a, b = _ends(e)
    if isinstance(e, Line):
        return (b-a)/abs(b-a)
    radial = (a, b)[index] - complex(e.x, e.y)
    return (1j if e.sweep > 0 else -1j)*radial/abs(radial)


def _parallel(e, distance):
    if isinstance(e, Line):
        step = 1j * distance * _tangent(e, 0)
        return replace(e, x1=e.x1+step.real, y1=e.y1+step.imag,
                       x2=e.x2+step.real, y2=e.y2+step.imag)
    radius = e.radius - (distance if e.sweep > 0 else -distance)
    if radius < 1e-6:
        raise ValueError('Path Slot half-width reaches the center of a source arc')
    return replace(e, radius=radius)


def _cross(u, v):
    return (u.conjugate()*v).imag


def _parameter(e, point):
    """Fraction on the finite source, or None if outside it."""
    a, b = _ends(e)
    if abs(point-a) <= TOL:
        return 0.
    if abs(point-b) <= TOL:
        return 1.
    if isinstance(e, Line):
        fraction = ((point-a)/(b-a)).real
    else:
        center = complex(e.x, e.y)
        delta = degrees(phase((point-center)/(a-center)))
        fraction = (delta % (360 if e.sweep > 0 else -360)) / e.sweep
    return fraction if 0 < fraction < 1 else None


def _intersections(first, second):
    """Candidate points on the two supporting lines/circles, before trimming."""
    if isinstance(first, Line):
        a = _ends(first)[0]
        u = _tangent(first, 0)
        if isinstance(second, Line):
            v = _tangent(second, 0)
            det = _cross(u, v)
            if abs(det) <= 1e-12:
                return ()
            return (a + u*_cross(_ends(second)[0]-a, v)/det,)
        center = complex(second.x, second.y)
        foot = a + u*((center-a)/u).real
        axis, radius = u, second.radius
    elif isinstance(second, Line):
        return _intersections(second, first)
    else:
        center = complex(first.x, first.y)
        d = complex(second.x, second.y)-center
        if abs(d) < TOL:
            return ()
        radius = first.radius
        foot = center + d * (1 + (radius-second.radius)*(radius+second.radius)/abs(d)**2)/2
        axis = 1j*d/abs(d)
    discriminant = radius**2 - abs(foot-center)**2
    if discriminant < 0:
        return ()
    span = sqrt(discriminant)*axis
    return (foot,) if abs(span) <= TOL else (foot-span, foot+span)


def _trim(e, low, high):
    if high <= low:
        raise ValueError('Width consumes a source segment at the inside corner')
    if isinstance(e, Arc):
        return replace(e, start=e.start+e.sweep*low, sweep=e.sweep*(high-low))
    a, b = _ends(e)
    start, end = a+(b-a)*low, a+(b-a)*high
    return replace(e, x1=start.real, y1=start.imag, x2=end.real, y2=end.imag)


def offset_path(ordered, distance):
    """Build one exact parallel. Trim inner corners, round outer corners."""
    pieces = [_parallel(e, distance) for e in ordered]
    result = []
    for i, (prev, following) in enumerate(zip(ordered, ordered[1:])):
        a, b = pieces[i:i+2]
        turn = degrees(phase(_tangent(following, 0)/_tangent(prev, 1)))
        if abs(abs(turn)-180) < 1e-7:
            raise ValueError('Path reverses at a cusp')
        if abs(_ends(a)[1]-_ends(b)[0]) <= TOL and abs(turn) < 1e-6:
            result.append(a)
        elif turn*distance < 0:
            center = _ends(prev)[1]
            start = degrees(phase(_ends(a)[1]-center))
            result.extend((a, Arc(center.real, center.imag, abs(distance), start, turn)))
        else:
            candidates = [(_parameter(a, p), _parameter(b, p)) for p in _intersections(a, b)]
            valid = [(u, v) for u, v in candidates if u is not None and v is not None]
            if len(valid) != 1:
                raise ValueError(f'Cannot trim inside corner {i+1} unambiguously at this width')
            u, v = valid[0]
            result.append(_trim(a, 0, u))
            pieces[i+1] = _trim(b, v, 1)
    return result + pieces[-1:]


def _cap(center, start, end, slot):
    if slot.cap == 'flat':
        return Line(start.real, start.imag, end.real, end.imag)
    return Arc(center.real, center.imag, slot.width/2, degrees(phase(start-center)), 180)


def boundaries(slot, entities):
    lookup = {e.id: e for e in entities}
    try:
        sources = tuple(lookup[key] for key in slot.source_ids)
    except KeyError as error:
        raise ValueError(f'Missing Path Slot centerline {error}') from error
    return _outline(slot, sources)


@lru_cache(maxsize=128)
def _outline(slot, sources):
    path = _ordered(sources)
    right = offset_path(path, -slot.width/2)
    left = [_reverse(e) for e in reversed(offset_path(path, slot.width/2))]
    end = _cap(_ends(path[-1])[1], _ends(right[-1])[1], _ends(left[0])[0], slot)
    start = _cap(_ends(path[0])[0], _ends(left[-1])[1], _ends(right[0])[0], slot)
    curves = tuple(replace(c, construction=False, id=str(uuid5(UUID(slot.id), f'boundary:{i}')))
                   for i, c in enumerate([*right, end, *left, start]))
    # Require a single valid planar face, including all cap and corner edges.
    _checked_wire(curves)
    return curves


@lru_cache(maxsize=64)
def _checked_wire(curves):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from hero_cad.geometry import make_sketch
    from hero_cad.sketch import SketchParameters
    from OCP.Standard import Standard_Failure
    try:
        builder = BRepBuilderAPI_MakeWire()
        shape = make_sketch(SketchParameters('XY', curves))
        edges = TopExp_Explorer(shape, TopAbs_EDGE)
        while edges.More():
            builder.Add(TopoDS.Edge_s(edges.Current()))
            if not builder.IsDone():
                raise ValueError('Path Slot has disconnected offset segments')
            edges.Next()
        wire = builder.Wire()
        face = BRepBuilderAPI_MakeFace(wire, True)
        if not wire.Closed() or not face.IsDone() or not BRepCheck_Analyzer(face.Face()).IsValid():
            raise ValueError('Path Slot intersects itself or has invalid boundaries at this width')
        return wire
    except (RuntimeError, Standard_Failure) as error:
        raise ValueError('Cannot construct a valid Path Slot at this width') from error


@dataclass(frozen=True)
class SlotOutline:
    """Temporary analytic input to the ordinary sketch arrangement."""
    id: str
    curves: tuple

    def wire(self, frame):
        from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
        from OCP.gp import gp_Trsf
        from hero_cad.sketch import PLANES
        wire = _checked_wire(self.curves)
        if frame == PLANES['XY']:
            return wire
        from OCP.TopoDS import TopoDS
        trsf = gp_Trsf()
        trsf.SetValues(*(c for i in range(3)
                         for c in (frame.u[i], frame.v[i], frame.normal[i], frame.origin[i])))
        return TopoDS.Wire_s(BRepBuilderAPI_Transform(wire, trsf, True).Shape())


def outlines(sketch):
    return tuple(SlotOutline(slot.id, boundaries(slot, sketch.entities)) for slot in sketch.path_slots)


def validate_slots(slots, entities):
    if not isinstance(slots, tuple) or any(type(s) is not PathSlot for s in slots):
        raise ValueError('Expected immutable Path Slot definitions')
    if not slots:
        return
    used = set()
    ids = {e.id for e in entities}
    construction = {e.id for e in entities if e.construction}
    for slot in slots:
        if slot.id in ids:
            raise ValueError('Duplicate Path Slot identity')
        ids.add(slot.id)
        if used.intersection(slot.source_ids):
            raise ValueError('A centerline already belongs to another Path Slot')
        boundaries(slot, entities)
        if not construction.issuperset(slot.source_ids):
            raise ValueError('Path Slot sources must remain construction geometry')
        used.update(slot.source_ids)
