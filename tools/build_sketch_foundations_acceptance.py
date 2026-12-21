"""Build an editable inspection cover and check its analytic and exported geometry."""
import argparse
from dataclasses import replace
import json
from math import isclose, pi
from pathlib import Path
import struct

from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_SOLID

from hero_cad.booleans import bounds
from hero_cad.constraints import Anchor, Constraint
from hero_cad.document import Document
from hero_cad.face_history import subshapes
from hero_cad.geometry import volume
from hero_cad.manufacturing_export import export_document
from hero_cad.path_slot import PathSlot
from hero_cad.profiles import regions
from hero_cad.sketch import Circle, FaceReference, Line, Rectangle, Slot
from hero_cad.tools import three_point_arc


def cover_volume(width=112., diameter=6., groove=3., last_sweep=180.):
    """Area of a constant-width smooth open tube is width × length plus caps."""
    holes = pi*((diameter/2)**2 + 3**2)
    straight = 4*18 + pi*2**2
    spiral = groove*pi*(25+19+13+7*last_sweep/180) + pi*(groove/2)**2
    mixed = 4*(5 + 8*pi/2 + 18)
    return 6*(width*78 - holes - straight) - 2*(spiral + mixed)


PLATE_VOLUME = 4*(112*78 - 2*pi*3**2 - 3*(6*42 + pi*3**2))


def model():
    doc = Document()
    sid = doc.add_sketch('XY')
    outline = Rectangle(0, 0, 110, 78)
    first, second = Circle(11, 9, 2), Circle(100, 11, 3)
    vent = Slot(80, 65, 2, 18)
    doc.add_entities(sid, (outline, first, second, vent))
    a, b = Anchor(first.id), Anchor(second.id)
    dimensions = (
        Constraint('width', (Anchor(outline.id),), 112., placement=(56., -12.)),
        Constraint('normal', (a, Anchor(outline.id, 'edge3')), 10., placement=(-8., 10.)),
        Constraint('normal', (a, Anchor(outline.id, 'edge0')), 10., placement=(10., -6.)),
        Constraint('diameter', (a,), 6., placement=(20., 17.)),
        Constraint('distance_u', (b, a), 92., placement=(56., 3.)),
        Constraint('distance_v', (b, a), 0., placement=(118., 10.)),
    )
    for dimension in dimensions:
        doc.set_constraint(sid, dimension)
    base = doc.add_extrusion(sid, outline.id, (first.id, second.id, vent.id), distance=6)
    doc.set_body_name(base, 'Inspection cover')
    pocket = doc.add_face_sketch(FaceReference(base, 'end'))
    # Start, end, through as in the interactive Three-Point Arc tool.
    arcs = tuple(three_point_arc((start, 43), (end, 43), through)
                 for start, end, through in ((72, 22, (47, 68)), (22, 60, (41, 24)),
                                             (60, 34, (47, 56)), (34, 48, (41, 36))))
    mixed = (Line(88, 23, 93, 23),
             three_point_arc((93, 23), (101, 31), (97.8, 24.6)),
             Line(101, 49, 101, 31))
    doc.add_entities(pocket, arcs + mixed)
    spiral = PathSlot(tuple(e.id for e in arcs), 3.)
    track = PathSlot(tuple(e.id for e in mixed), 4., cap='flat')
    for path in (spiral, track):
        doc.set_path_slot(pocket, path)
    refs = tuple(r.reference for r in regions(doc.feature(pocket).parameters))
    assert len(refs) == 2
    cover = doc.add_multi_extrusion(pocket, refs, distance=-2, operation='cut', target_id=base)

    plane = doc.add_offset_plane('plane:XY', -10)
    mounting = doc.add_plane_sketch(plane)
    plate = Rectangle(0, 0, 112, 78)
    apertures = (Circle(10, 10, 3), Circle(102, 10, 3),
                 *(Slot(35, y, 3, 42) for y in (24, 40, 56)))
    doc.add_entities(mounting, (plate, *apertures))
    bottom = doc.add_extrusion(mounting, plate.id, tuple(e.id for e in apertures), distance=4)
    doc.set_body_name(bottom, 'Mounting plate')
    for sketch_id in (sid, pocket, mounting):
        doc.set_sketch_visibility(sketch_id, False)
    doc.set_plane_visibility(plane, False)
    return doc, dict(cover=cover, mounting_plate=bottom, outline_sketch=sid, recess_sketch=pocket)


def check_solid(shape, expected):
    assert BRepCheck_Analyzer(shape).IsValid()
    actual = volume(shape)
    assert isclose(actual, expected, rel_tol=1e-9), (actual, expected)
    return actual


def verify_edits(doc, ids):
    """Edit after reopen so regenerated results cannot rely on session caches."""
    sid, pocket = ids['outline_sketch'], ids['recess_sketch']
    sketch = doc.feature(sid).parameters
    _, first, second, _ = sketch.entities
    assert (first.x, first.y, first.radius, second.x, second.y) == (10, 10, 3, 102, 10)
    width, left, _, diameter, *_ = sketch.constraints
    recess = doc.feature(pocket).parameters
    last = recess.entities[3]
    spiral = recess.path_slots[0]
    saved = doc.features
    checks = {}
    for name, change, expected in (
        ('width_116', lambda: doc.set_constraint(sid, replace(width, value=116.)),
         cover_volume(width=116)),
        ('diameter_7', lambda: doc.set_constraint(sid, replace(diameter, value=7.)),
         cover_volume(diameter=7)),
        ('left_offset_12', lambda: doc.set_constraint(sid, replace(left, value=12.)),
         cover_volume()),
        ('spiral_width_4', lambda: doc.set_path_slot(pocket, replace(spiral, width=4.)),
         cover_volume(groove=4)),
        ('terminal_arc_165', lambda: doc.update_entity(pocket, replace(last, sweep=165.)),
         cover_volume(last_sweep=165)),
    ):
        change()
        assert all(status.valid for status in doc.statuses.values())
        if name == 'left_offset_12':
            one, two = doc.feature(sid).parameters.entities[1:3]
            assert (one.x, two.x) == (12., 104.)
        checks[name] = check_solid(doc.solid_shapes[ids['cover']], expected)
        check_solid(doc.solid_shapes[ids['mounting_plate']], PLATE_VOLUME)
        edited = doc.features
        doc.undo()
        assert doc.features == saved
        doc.redo()
        assert doc.features == edited
        check_solid(doc.solid_shapes[ids['cover']], expected)
        doc.undo()
        assert doc.features == saved
    return checks


def build(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    original, ids = model()
    native = destination/'inspection-cover.hcad'
    original.save(native)
    doc = Document.load(native)
    assert doc.features == original.features
    assert len(doc.active_body_ids) == 2 and all(f.type != 'box' for f in doc.features)
    edits = verify_edits(doc, ids)
    step = destination/'inspection-cover.step'
    export_document(doc, step, 'step')
    reader = STEPControl_Reader()
    assert reader.ReadFile(str(step)) == IFSelect_RetDone and reader.TransferRoots()
    solids = sorted(subshapes(reader.OneShape(), TopAbs_SOLID), key=lambda s: bounds(s)[4])
    assert len(solids) == 2
    bodies = []
    for key, expected, restored in (('mounting_plate', PLATE_VOLUME, solids[0]),
                                     ('cover', cover_volume(), solids[1])):
        identifier = ids[key]
        shape = doc.solid_shapes[identifier]
        actual = check_solid(shape, expected)
        readback = check_solid(restored, expected)
        assert all(abs(a-b) < 1e-6 for a, b in zip(bounds(shape), bounds(restored)))
        stl = destination/(key.replace('_', '-')+'.stl')
        export_document(doc, stl, 'stl', body_ids=(identifier,), quality='Fine')
        # Export verifies paired, oppositely oriented edges per body.
        facets, = struct.unpack_from('<I', stl.read_bytes(), 80)
        assert facets and stl.stat().st_size == 84 + 50*facets
        bodies.append(dict(name=doc.body_name(identifier), bounds_mm=bounds(shape),
                           analytic_mm3=expected, native_mm3=actual, step_mm3=readback,
                           stl=stl.name, closed_stl_facets=facets))
    report = dict(identifiers=ids, bodies=bodies, edited_cover_mm3=edits)
    (destination/'validation.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    print(json.dumps(build(parser.parse_args().destination), indent=2))
