"""Directional, bounded sketch dimensions in the authoritative local UV frame.

The first anchor is driven by the remaining datum. Process the resulting DAG
once. For each target solve size, then position. A line has two moving ends
and may additionally have a direction and a length. All equations except
length are linear. Intersect the possible displacement vectors with the exact
length circle, keeping the closest branch. No nonlinear iteration or solving
on pointer motion is needed.
"""
from collections import defaultdict
from dataclasses import asdict, dataclass, field, replace
from graphlib import CycleError, TopologicalSorter
from math import hypot, sqrt

import numpy as np

from .sketch import Arc, Circle, Line, Rectangle, Slot, new_id, numbers, valid_id

_SIZES = {'length', 'width', 'height', 'radius', 'diameter'}
_POINTS = {'distance_u', 'distance_v', 'coincident'}
_ANGLES = {'horizontal', 'vertical', 'parallel', 'perpendicular'}
_TWO = _POINTS | {'normal', 'parallel', 'perpendicular'}
_KINDS = _TWO | _ANGLES | _SIZES | {'fix'}
_TOL = 1e-8  # mm, below the 1e-7 mm kernel tolerance
_PARTS = {'line', 'center', 'start', 'end', 'second'} | {
    f'{prefix}{i}' for prefix in ('corner', 'edge') for i in range(4)
}


@dataclass(frozen=True)
class Anchor:
    entity_id: str
    part: str = 'center'

    def __post_init__(self):
        valid_id(self.entity_id)
        if type(self.part) is not str or self.part not in _PARTS:
            raise ValueError('Unknown sketch anchor')


@dataclass(frozen=True)
class Constraint:
    kind: str
    anchors: tuple
    value: float = 0.
    driving: bool = True
    placement: tuple = (0., 0.)
    id: str = field(default_factory=new_id)
    location: tuple | None = None

    def __post_init__(self):
        valid_id(self.id)
        if type(self.kind) is not str or self.kind not in _KINDS:
            raise ValueError('Unsupported sketch relationship')
        if (type(self.anchors) is not tuple or len(self.anchors) != (2 if self.kind in _TWO else 1)
                or any(type(a) is not Anchor for a in self.anchors)):
            raise ValueError('Incorrect sketch relationship anchors')
        if type(self.driving) is not bool:
            raise ValueError('Expected driving or reference dimension')
        numbers(self.value)
        if self.kind in _ANGLES | {'fix', 'coincident'} and (self.value or not self.driving):
            raise ValueError('Relationships must be driving with no dimension value')
        if (self.kind == 'fix') != (self.location is not None):
            raise ValueError('Only a fixed point stores a local location')
        for pair in (self.placement, self.location) if self.location is not None else (self.placement,):
            if type(pair) is not tuple or len(pair) != 2:
                raise ValueError('Expected an immutable dimension position')
            numbers(*pair)


def constraint_to_dict(c):
    data = asdict(c)
    data['anchors'] = list(data['anchors'])
    data['placement'] = list(c.placement)
    if c.location is not None:
        data['location'] = list(c.location)
    return data


def constraint_from_dict(data):
    if type(data) is not dict or set(data) != set(Constraint.__dataclass_fields__):
        raise ValueError('Unknown or incomplete sketch relationship data')
    if (type(data['anchors']) is not list or len(data['anchors']) not in (1, 2)
            or any(type(a) is not dict or set(a) != {'entity_id', 'part'} for a in data['anchors'])
            or type(data['placement']) is not list
            or data['location'] is not None and type(data['location']) is not list):
        raise ValueError('Malformed sketch relationship data')
    return Constraint(data['kind'], tuple(Anchor(**a) for a in data['anchors']),
                      data['value'], data['driving'], tuple(data['placement']), data['id'],
                      None if data['location'] is None else tuple(data['location']))


def copied_constraints(constraints, id_map, du, dv):
    """Translate annotations and fixed locations along with independent geometry."""
    def shift(p):
        return p[0] + du, p[1] + dv

    result = []
    for c in constraints:
        included = [a.entity_id in id_map for a in c.anchors]
        if not any(included):
            continue
        if not all(included):
            raise ValueError('Copy all referenced sketch entities together or release the relationship first.')
        anchors = tuple(Anchor(id_map[a.entity_id], a.part) for a in c.anchors)
        result.append(replace(c, id=new_id(), anchors=anchors, placement=shift(c.placement),
                              location=None if c.location is None else shift(c.location)))
    return tuple(result)


def point(entity, part):
    if isinstance(entity, (Line, Arc)) and part in ('start', 'end'):
        return (entity.points if isinstance(entity, Line) else entity.endpoints)[part == 'end']
    if isinstance(entity, Rectangle):
        if part == 'center':
            a, _, b, *_ = entity.points
            return ((a[0]+b[0])/2, (a[1]+b[1])/2)
        if part in ('corner0', 'corner1', 'corner2', 'corner3'):
            return entity.points[int(part[-1])]
    if isinstance(entity, Slot) and part == 'second':
        return entity.second_center
    if isinstance(entity, (Circle, Slot, Arc)) and part == 'center':
        return entity.x, entity.y
    raise ValueError('Choose a supported point on this sketch entity')


def _line(e, part):
    if isinstance(e, Line) and part == 'line':
        return e.points
    if isinstance(e, Rectangle) and part in ('edge0', 'edge1', 'edge2', 'edge3'):
        i = int(part[-1])
        return e.points[i:i+2]
    raise ValueError('Choose a straight sketch line or rectangle edge as datum')


def _unit(a, b):
    d = np.subtract(b, a, dtype=float)
    return d / hypot(*d)


def _left(d):
    return np.array((-d[1], d[0]))


def _size(e, kind):
    if kind == 'length' and isinstance(e, Line):
        return hypot(e.x2-e.x1, e.y2-e.y1)
    if isinstance(e, Rectangle) and kind in ('width', 'height'):
        return getattr(e, kind)
    if isinstance(e, Slot) and kind in ('width', 'length'):
        return 2*e.radius if kind == 'width' else e.distance
    if isinstance(e, (Circle, Arc)) and kind in ('radius', 'diameter'):
        return e.radius * (2 if kind == 'diameter' else 1)
    raise ValueError('Dimension does not apply to this entity')


def _entity(index, anchor):
    if anchor.entity_id not in index:
        raise ValueError('Missing dimension anchor. Release its relationship before deleting geometry.')
    return index[anchor.entity_id]


def fixed(entities, anchor, placement=(0., 0.)):
    e = _entity({e.id: e for e in entities}, anchor)
    return Constraint('fix', (anchor,), placement=placement, location=point(e, anchor.part))


def _measure(index, c):
    a = c.anchors[0]
    e = _entity(index, a)
    if c.kind in _SIZES:
        if (a.part != ('line' if isinstance(e, Line) else 'center')
                and not (isinstance(e, Rectangle) and a.part.startswith('edge'))):
            raise ValueError('Invalid size anchor')
        return _size(e, c.kind)
    if c.kind in _TWO:
        b = c.anchors[1]
        datum = _entity(index, b)
        if a == b:
            raise ValueError('Select distinct anchors')
        if c.kind in _POINTS:
            delta = np.subtract(point(e, a.part), point(datum, b.part))
            return float(delta[int(c.kind == 'distance_v')]) if c.kind != 'coincident' else 0.
        p, q = _line(datum, b.part)
        if c.kind == 'normal':
            return float(_left(_unit(p, q)) @ np.subtract(point(e, a.part), p))
    if c.kind in _ANGLES:
        if not isinstance(e, Line) or a.part != 'line':
            raise ValueError('A direction must drive a straight sketch line')
    elif c.kind == 'fix':
        point(e, a.part)
    return 0.


def measure(entities, c):
    """Signed first minus second in U/V, positive normal left of directed datum."""
    return _measure({e.id: e for e in entities}, c)


def _conflict():
    raise ValueError('Conflicting or degenerate sketch dimensions. Check the selected anchors and values.')


def _linear(rows, rhs, seed, *, reject_redundancy=True):
    """Closest feasible vector and an orthonormal basis of its free directions."""
    if not rows:
        return seed, np.eye(len(seed))
    matrix = np.array(rows)
    u, s, vt = np.linalg.svd(matrix, full_matrices=True)
    rank = int(sum(s > 1e-11))
    if rank and s[rank-1] < 1e-8:
        raise ValueError('Dimension references are too close to parallel')
    x = seed + vt[:rank].T @ ((u[:, :rank].T @ (rhs - matrix @ seed)) / s[:rank])
    if np.max(np.abs(matrix @ x - rhs)) > _TOL:
        _conflict()
    if reject_redundancy and rank < len(rows):
        raise ValueError('Over-constrained geometry. Release a redundant driving relationship.')
    return x, vt[rank:].T


def _line_solution(e, rows, rhs, length, angular):
    # Unknowns are first endpoint and displacement, both in sketch UV.
    d = np.subtract(e.points[1], e.points[0])
    seed = np.array([e.x1, e.y1, *d], dtype=float)
    x, basis = _linear(rows, rhs, seed)
    free = basis.shape[1]
    # Varying displacement is either unrestricted, on a line, or fixed.
    axes, scales, _ = np.linalg.svd(basis[2:], full_matrices=True)
    rank = int(sum(scales > 1e-10))
    v = x[2:]
    if rank == 2:
        v = d
        if length is not None:
            v = v * (length / hypot(*v))
    elif rank == 1:
        axis = axes[:, 0]
        # SVD signs are implementation-dependent. Resolve an exact 90° tie
        # consistently in the positive dominant local coordinate direction.
        if axis[np.argmax(np.abs(axis))] < 0:
            axis = -axis
        origin = v - axis * (axis @ v)
        along = axis @ d
        if angular and length is None:
            # Rotate freely about the start instead of collapsing an orthogonal line.
            along = hypot(*d) if along >= 0 else -hypot(*d)
        if length is not None:
            if hypot(*origin) > length + _TOL:
                _conflict()
            scale = sqrt(max(0., length**2 - origin @ origin))
            along = scale if along >= 0 else -scale
        v = origin + along * axis
    if length is not None:
        if abs(hypot(*v) - length) > _TOL:
            _conflict()
        if not rank:
            raise ValueError('Over-constrained line. Its endpoints already determine the length.')
        free -= 1
    if hypot(*v) < 1e-6:
        _conflict()
    # Preserve the start when possible. A fixed end takes precedence.
    start, _ = _linear([row[:2] for row in rows],
                       [b - row[2:] @ v for row, b in zip(rows, rhs)], seed[:2],
                       reject_redundancy=False)
    return replace(e, x1=float(start[0]), y1=float(start[1]),
                   x2=float(start[0]+v[0]), y2=float(start[1]+v[1])), free


def _target(index, e, group):
    line = isinstance(e, Line)
    sizes = {}
    for c in group:
        if c.kind in _SIZES:
            field_name = {'diameter': 'radius', 'width': 'radius' if isinstance(e, Slot) else 'width',
                          'length': 'distance'}.get(c.kind, c.kind)
            value = c.value / 2 if c.kind in ('diameter', 'width') and field_name == 'radius' else c.value
            if value < 1e-6 or field_name in sizes:
                raise ValueError('Conflicting or over-constrained size, or nonpositive dimension')
            sizes[field_name] = value
    if not line:
        e = replace(e, **sizes)
    rows, rhs = [], []

    def equation(n, target, anchor):
        if line:
            rows.append(np.r_[n, n if anchor.part == 'end' else (0., 0.)])
        else:
            offset = np.subtract(point(e, anchor.part), (e.x, e.y))
            rows.append(n)
            target -= n @ offset
        rhs.append(target)

    for c in group:
        if c.kind in _SIZES:
            continue
        a = c.anchors[0]
        if len(c.anchors) == 2:
            b = c.anchors[1]
            datum = index[b.entity_id]
        if c.kind in _ANGLES:
            if c.kind in ('horizontal', 'vertical'):
                n = (0., 1.) if c.kind == 'horizontal' else (1., 0.)
            else:
                axis = _unit(*_line(datum, b.part))
                n = _left(axis) if c.kind == 'parallel' else axis
            rows.append(np.r_[0., 0., n])
            rhs.append(0.)
        elif c.kind == 'normal':
            p, q = _line(datum, b.part)
            n = _left(_unit(p, q))
            equation(n, n @ p + c.value, a)
        else:
            p = c.location if c.kind == 'fix' else point(datum, b.part)
            for i, n in enumerate(np.eye(2)):
                if c.kind in ('distance_u', 'distance_v'):
                    if i != int(c.kind == 'distance_v'):
                        continue
                    if line and e.id == datum.id:
                        sign = 1 if a.part == 'end' else -1
                        rows.append(np.r_[0., 0., sign*n])
                        rhs.append(c.value)
                        continue
                equation(n, p[i] + c.value, a)

    if line:
        return _line_solution(e, rows, rhs, sizes.get('distance'), any(c.kind in _ANGLES for c in group))
    xy, basis = _linear(rows, rhs, np.array((e.x, e.y), dtype=float))
    extra = {Circle: 1, Arc: 3, Rectangle: 3, Slot: 3}[type(e)] - len(sizes)
    return replace(e, x=float(xy[0]), y=float(xy[1])), basis.shape[1] + extra


def _evaluate(entities, constraints):
    if type(constraints) is not tuple or len(constraints) > 4096:
        raise ValueError('Expected at most 4096 immutable sketch dimensions')
    index = {e.id: e for e in entities}
    groups = defaultdict(list)
    dependencies = TopologicalSorter()
    seen = set(index)
    signatures = set()
    for c in constraints:
        if type(c) is not Constraint or c.id in seen:
            raise ValueError('Invalid or duplicate sketch dimension identity')
        seen.add(c.id)
        _measure(index, c)
        if not c.driving:
            continue
        signature = c.kind, c.anchors
        if signature in signatures:
            raise ValueError('Over-constrained duplicate relationship')
        signatures.add(signature)
        target = c.anchors[0].entity_id
        dependencies.add(target)
        if len(c.anchors) == 2:
            source = c.anchors[1].entity_id
            if source != target:
                dependencies.add(target, source)
            elif not (isinstance(index[target], Line) and c.kind in ('distance_u', 'distance_v')):
                raise ValueError('Unsupported relationship within a compound entity')
        groups[target].append(c)
        if len(groups[target]) > 16:
            raise ValueError('At most 16 driving relationships per entity are supported')
    free = sum({Line: 4, Circle: 3, Arc: 5, Slot: 5, Rectangle: 5}[type(e)]
               for e in entities if e.id not in groups)
    try:
        for key in dependencies.static_order():
            if key in groups:
                old = index[key]
                candidate, count = _target(index, old, groups[key])
                # Avoid cumulative drift on revalidation of an already solved point.
                if any(abs(getattr(old, name) - getattr(candidate, name)) > 1e-12
                       for name in old.__dataclass_fields__ if name not in ('construction', 'id')):
                    index[key] = candidate
                free += count
    except CycleError as exc:
        raise ValueError('Cyclic driving relationships are unsupported. Choose a separate datum.') from exc
    except np.linalg.LinAlgError as exc:
        raise ValueError('Unstable dimension combination') from exc
    return tuple(index[e.id] for e in entities), free


def solve(entities, constraints):
    """Return an immutable candidate or reject the entire operation."""
    return _evaluate(entities, constraints)[0]


def validate_constraints(entities, constraints):
    """Validate without rewriting stored geometry, e.g. on native load."""
    candidate = solve(entities, constraints)
    for old, new in zip(entities, candidate):
        if old == new:
            continue
        if any(abs(getattr(old, name)-getattr(new, name)) > _TOL
               for name in old.__dataclass_fields__ if name not in ('construction', 'id')):
            raise ValueError('Sketch geometry conflicts with a driving dimension')


def constraint_status(entities, constraints):
    """Count directional freedoms. Compound orientation and arc angles stay free."""
    _, free = _evaluate(entities, constraints)
    return f'Under-constrained · {free} free parameters' if free else 'Fully constrained'
