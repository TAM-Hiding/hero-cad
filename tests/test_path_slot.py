"""Analytical centered offset, region lineage, and atomic regeneration."""
from dataclasses import replace
from math import dist, pi

import pytest
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepAdaptor import BRepAdaptor_Surface
from hero_cad.document import Document
from hero_cad.geometry import surface_area, volume
from hero_cad.path_slot import PathSlot, boundaries, chain_ids
from hero_cad.profiles import regions
from hero_cad.sketch import Arc, Circle, Line, Rectangle, SketchParameters
from hero_cad.tools import three_point_arc


def sketch(*entities, plane='XY', cap='round', width=2):
    sources = tuple(replace(c, construction=True) for c in entities)
    slot = PathSlot(tuple(c.id for c in entities), width, cap)
    return SketchParameters(plane, sources, path_slots=(slot,))


@pytest.mark.parametrize('plane', ['XY', 'XZ', 'YZ'])
@pytest.mark.parametrize('cap', ['round', 'flat'])
@pytest.mark.parametrize('curve,length', [(Line(4, 0, 10, 8), 10), (Arc(0, 0, 10, -30, -270), 15*pi)])
def test_one_curve_caps_normal_and_area(plane, cap, curve, length):
    params = sketch(curve, cap=cap, plane=plane)
    slot, = params.path_slots
    region, = regions(params)
    assert region.outer_id == slot.id
    assert surface_area(region.face) == pytest.approx(2*length + (pi if cap == 'round' else 0))
    normal = BRepAdaptor_Surface(region.face).Plane().Axis().Direction()
    assert normal.Coord() == pytest.approx(params.frame.normal)
    assert BRepCheck_Analyzer(region.face).IsValid()


def test_three_point_reversed_s_curve_tangency_and_width():
    a = three_point_arc((0, 0), (10, 0), (5, 5))
    b = three_point_arc((20, 0), (10, 0), (15, -5))
    c = Line(20, 10, 20, 0)
    params = sketch(b, c, a)
    slot, = params.path_slots
    assert set(chain_ids((b, c, a), b.id)) == {a.id, b.id, c.id}
    outline = boundaries(slot, params.entities)
    assert outline == boundaries(slot, tuple(reversed(params.entities)))
    assert sorted(e.radius for e in outline if isinstance(e, Arc)) == pytest.approx([1,1,4,4,6,6])
    assert len(outline) == 8
    for first, second in zip(outline, (*outline[1:], outline[0])):
        u = first.endpoints if isinstance(first, Arc) else first.points
        v = second.endpoints if isinstance(second, Arc) else second.points
        assert dist(u[-1], v[0]) < 1e-10
    region, = regions(params)
    assert surface_area(region.face) == pytest.approx(21*pi + 20)


def test_outer_corner_rounded_and_inner_corner_trimmed():
    params = sketch(Line(0, 0, 10, 0), Line(10, 10, 10, 0))
    outline = boundaries(params.path_slots[0], params.entities)
    assert any(isinstance(e, Arc) and e.sweep == pytest.approx(90) and e.radius == 1 for e in outline)
    assert sum((9, 1) in e.points for e in outline if isinstance(e, Line)) == 2
    assert surface_area(regions(params)[0].face) == pytest.approx(40 - 1 + 1.25*pi)


@pytest.mark.parametrize('curves', [
    (Arc(0, 0, 1),),
    (Arc(0, 0, 10, 0, 358),),
    (Line(0, 0, 4, 0), Line(4.000001, 0, 10, 0)),
    (Line(0, 0, 4, 0), Line(4, 0, 4, 10), Line(4, 0, 10, 0)),
    (Line(0, 0, 4, 0), Line(4, 0, 0, 5), Line(0, 5, 0, 0)),
    (Line(0, 0, 10, 10), Line(10, 10, 0, 10), Line(0, 10, 10, 0)),
    (Line(0, 0, 10, 0), Line(10, 0, 1, 0)),
    (Line(0, 0, 10, 0), Line(10, 0, 10, .8), Line(10, .8, 0, .8)),
    (Circle(0, 0, 10),),
])
def test_unusable_path_rejected(curves):
    with pytest.raises(ValueError):
        sketch(*curves)


def test_independent_branch_picking_and_invalid_records():
    lines = (Line(0, 0, 10, 0), Line(10, 0, 15, 7), Line(10, 0, 20, 0))
    with pytest.raises(ValueError, match='Branched'):
        chain_ids(lines, lines[0].id)
    slot = PathSlot((lines[0].id,), 3)
    assert PathSlot.from_dict(slot.to_dict()) == slot
    for bad in ({'cap':'unsupported'}, {'extra':0}, {'source_ids':[]}, {'width':float('nan')}):
        with pytest.raises(ValueError):
            PathSlot.from_dict(slot.to_dict() | bad)


def test_nested_and_intersected_slot_profile_identity():
    params = sketch(Line(0, 0, 10, 0))
    slot, = params.path_slots
    plate = Rectangle(-5, -5, 20, 10)
    nested = replace(params, entities=params.entities + (plate,))
    areas = sorted(surface_area(r.face) for r in regions(nested))
    assert areas == pytest.approx([20+pi, 180-pi])
    divider = Line(5, -3, 5, 3)
    divided = replace(params, entities=params.entities + (divider,))
    halves = regions(divided)
    assert len(halves) == 2
    for cell in halves:
        assert set(cell.region_sources) == {slot.id, divider.id}
        assert surface_area(cell.face) == pytest.approx(10+pi/2)


def test_edit_width_and_arc_regenerates_and_invalid_edit_is_atomic(tmp_path):
    doc = Document()
    sid = doc.add_sketch('XZ')
    source = Arc(0, 0, 10, 0, -180)
    doc.add_entity(sid, source)
    slot = PathSlot((source.id,), 2)
    doc.set_path_slot(sid, slot)
    eid = doc.add_extrusion(sid, slot.id, distance=3)
    assert volume(doc.solid_shapes[eid]) == pytest.approx(63*pi)
    doc.set_path_slot(sid, replace(slot, width=4))
    assert volume(doc.solid_shapes[eid]) == pytest.approx(132*pi)
    f = doc.feature(sid)
    updated = replace(source, construction=True, radius=12)
    doc.replace_feature(replace(f, parameters=replace(f.parameters, entities=(updated,))))
    expected = 156*pi
    assert volume(doc.solid_shapes[eid]) == pytest.approx(expected)
    before = doc.features
    with pytest.raises(ValueError):
        doc.set_path_slot(sid, replace(slot, width=25))
    with pytest.raises(ValueError):
        doc.delete(entities=((sid, source.id),))
    assert before == doc.features
    doc.undo()
    assert volume(doc.solid_shapes[eid]) == pytest.approx(132*pi)
    doc.redo()
    path = tmp_path/'arc.hcad'
    doc.save(path)
    reopened = Document.load(path)
    assert reopened.features == before
    assert volume(reopened.solid_shapes[eid]) == pytest.approx(expected)
