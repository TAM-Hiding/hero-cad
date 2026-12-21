"""Geometric checks for signed local relationships and immutable copy semantics."""
from dataclasses import replace
import json

import pytest

from hero_cad.constraints import (
    Anchor, Constraint, constraint_from_dict, constraint_status, constraint_to_dict,
    copied_constraints, fixed, measure, point, solve, validate_constraints,
)
from hero_cad.sketch import Arc, Circle, Line, Rectangle, Slot, new_id
from hero_cad.sketch_copy import translated_entities


def test_signed_two_edge_location_and_following_circle_regenerate_in_any_order():
    box = Rectangle(0, 0, 100, 60, 90)
    a, b = Circle(-10, 10, 3), Circle(-40, 10, 3)
    parts = (a, box, b)
    ca, cb = Anchor(a.id), Anchor(b.id)
    relations = (
        Constraint('distance_u', (cb, ca), -17),
        Constraint('distance_v', (cb, ca), 5),
        Constraint('normal', (ca, Anchor(box.id, 'edge0')), 12),
        Constraint('normal', (ca, Anchor(box.id, 'edge3')), -3),
        Constraint('diameter', (ca,), 14),
        Constraint('radius', (cb,), 20, driving=False),
    )
    result = solve(parts, relations)
    assert (result[0].x, result[0].y, result[0].radius) == pytest.approx((-12, -3, 7))
    assert (result[2].x, result[2].y, result[2].radius) == pytest.approx((-29, 2, 3))
    assert measure(result, relations[-1]) == 3
    assert result[1] is box
    assert solve(result, relations) == result
    validate_constraints(result, relations)
    with pytest.raises(ValueError):
        validate_constraints(parts, relations)
    with pytest.raises(ValueError, match='Missing'):
        solve((a, b), relations)


def test_conflicting_component_fix_release_and_reference_measurement():
    circle = Circle(4, 7, 3)
    datum = Circle(0, 0, 3)
    anchor = Anchor(circle.id)
    fix = fixed((circle,), anchor)
    size = Constraint('radius', (anchor,), 5)
    assert constraint_status((circle,), (fix, size)) == 'Fully constrained'
    assert 'Under' in constraint_status((circle,), (size,))
    offset = Constraint('distance_u', (anchor, Anchor(datum.id)), -1)
    with pytest.raises(ValueError, match='Conflicting'):
        solve((circle, datum), (offset, fix))
    assert solve((circle, datum), (offset,))[0].x == -1
    with pytest.raises(ValueError, match='Cyclic'):
        solve((circle, datum), (offset, replace(offset, anchors=offset.anchors[::-1], id=new_id())))
    with pytest.raises(ValueError, match='Over-constrained'):
        solve((circle, datum), (offset, Constraint('distance_u', offset.anchors, -1)))
    with pytest.raises(ValueError):
        solve((circle,), (replace(size, value=-2),))


@pytest.mark.parametrize('kind, expected', [
    ('parallel', (3, 4)), ('perpendicular', (4, -3)), ('horizontal', (5, 0)), ('vertical', (0, 5)),
])
def test_line_directions_length_and_fixed_end(kind, expected):
    datum = Line(2, 3, 5, 7)
    e = Line(0, 0, 9, 1)
    a = Anchor(e.id, 'line')
    relation = Constraint(kind, (a, Anchor(datum.id, 'line')) if kind in ('parallel', 'perpendicular') else (a,))
    cs = (Constraint('length', (a,), 5), fixed((e,), Anchor(e.id, 'end')), relation)
    result, _ = solve((e, datum), cs)
    assert result.points[1] == pytest.approx((9, 1))
    assert (result.x2-result.x1, result.y2-result.y1) == pytest.approx(expected)
    assert constraint_status((e,), cs[:2]).startswith('Under')
    validate_constraints((result, datum), cs)


def test_two_fixed_ends_cannot_change_length_and_coincidence_is_persistent():
    line = Line(2, 3, 2, 9)
    circle = Circle(1, 2, 3)
    c = Constraint('coincident', (Anchor(circle.id), Anchor(line.id, 'end')))
    result = solve((line, circle), (c,))
    assert point(result[1], 'center') == (2, 9)
    fixes = tuple(fixed((line,), Anchor(line.id, part)) for part in ('start', 'end'))
    assert constraint_status((line,), fixes) == 'Fully constrained'
    with pytest.raises(ValueError):
        solve((line,), (*fixes, Constraint('length', (Anchor(line.id, 'line'),), 7)))
    horizontal, = solve((line,), (Constraint('horizontal', (Anchor(line.id, 'line'),)),))
    assert horizontal.points == ((2, 3), (8, 3))


def test_signed_endpoint_components_and_length_branch():
    line = Line(4, 6, 8, 0)
    distance = Constraint('distance_u', (Anchor(line.id, 'end'), Anchor(line.id, 'start')), -3)
    length = Constraint('length', (Anchor(line.id, 'line'),), 5)
    result, = solve((line,), (distance, length))
    assert result.points == ((4, 6), (1, 2))
    with pytest.raises(ValueError):
        solve((line,), (distance, replace(length, value=2)))


def test_compounds_and_arc_preserve_signed_sweep():
    arc, slot, rect = Arc(1, 2, 6, 15, -260), Slot(2, 4, 1, 10, 75), Rectangle(1, 3, 4, 9, 30)
    constraints = (
        Constraint('radius', (Anchor(arc.id),), 7),
        Constraint('width', (Anchor(slot.id),), 8),
        Constraint('length', (Anchor(slot.id),), 12),
        Constraint('height', (Anchor(rect.id, 'edge1'),), 5),
    )
    assert solve((arc, slot, rect), constraints) == (
        replace(arc, radius=7), replace(slot, radius=4, distance=12), replace(rect, height=5))


def test_independent_batch_copy_native_round_trip_and_unknown_data_rejection():
    a, b = Circle(1, 2, 3), Line(5, 10, 8, 15)
    c = Constraint('distance_v', (Anchor(a.id), Anchor(b.id, 'start')), -8, placement=(5, 5))
    cs = c, fixed((b,), Anchor(b.id, 'start'))
    copies = translated_entities((a, b), -3, 4)
    mapping = {a.id: copies[0].id, b.id: copies[1].id}
    remapped = copied_constraints(cs, mapping, -3, 4)
    validate_constraints(copies, remapped)
    assert remapped[0].placement == (2, 9)
    assert remapped[1].location == (2, 14)
    assert all(new.id != old.id for new, old in zip(remapped, cs))
    with pytest.raises(ValueError, match='Copy all'):
        copied_constraints(cs, {a.id: copies[0].id}, 0, 0)
    for item in remapped:
        payload = json.loads(json.dumps(constraint_to_dict(item)))
        assert constraint_from_dict(payload) == item
        for bad in [dict(extra=5), dict(kind='future'), dict(value=float('nan')), dict(driving=1)]:
            with pytest.raises(ValueError):
                constraint_from_dict(payload | bad)


def test_redundant_or_nearly_parallel_datums_cannot_locate_circle():
    circle = Circle(5, 3, 2)
    first = Line(0, 0, 10, 0)
    second = Line(0, 1, 10, 1)
    dims = tuple(Constraint('normal', (Anchor(circle.id), Anchor(e.id, 'line')), offset)
                 for e, offset in ((first, 3), (second, 2)))
    with pytest.raises(ValueError, match='Over-constrained'):
        solve((first, second, circle), dims)
    with pytest.raises(ValueError, match='too close to parallel'):
        solve((first, replace(second, y2=1.00000001), circle), dims)


def test_driving_edit_failure_keeps_feature_sequence_and_redo_branch(tmp_path):
    from hero_cad.document import Document

    doc = Document()
    sketch = doc.add_sketch('XY')
    line, circle = Line(0, 0, 5, 0), Circle(5, 2, 1)
    doc.add_entities(sketch, (line, circle))
    datum = Constraint('normal', (Anchor(circle.id), Anchor(line.id, 'line')), 4)
    doc.set_constraint(sketch, datum)
    doc.set_constraint(sketch, replace(datum, value=7))
    after = doc.features
    doc.undo()
    before = doc.features
    with pytest.raises(ValueError, match='Conflicting'):
        doc.set_constraint(sketch, fixed((circle,), Anchor(circle.id)))
    assert doc.features == before
    doc.redo()
    assert doc.features == after
    path = tmp_path/'dimension.hcad'
    doc.save(path)
    loaded = Document.load(path)
    assert loaded.features == after
    assert not loaded.active_body_ids
    loaded.remove_constraint(sketch, datum.id)
    loaded.update_entity(sketch, circle)
    assert loaded.feature(sketch).parameters.entities[1] == circle
