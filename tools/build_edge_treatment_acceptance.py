"""Build and independently measure an illustrative machined instrument housing.

Run from the repository root with PYTHONPATH=src and the project's Python.
"""
import argparse
from dataclasses import replace
import json
from math import isclose, radians, tan
from pathlib import Path

from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Torus
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID, TopAbs_VERTEX
from OCP.TopoDS import TopoDS

from hero_cad.booleans import bounds
from hero_cad.chamfers import face_perimeter, reference_face_tokens
from hero_cad.document import Document
from hero_cad.face_history import subshapes
from hero_cad.features import BoxParameters
from hero_cad.geometry import volume
from hero_cad.manufacturing_export import export_document
from hero_cad.perf import capture_timings, timing
from hero_cad.sketch import Circle, Slot


def near(first, second):
    return isclose(first, second, rel_tol=0, abs_tol=1e-6)


def level_face(shape, z):
    faces = [TopoDS.Face_s(face) for face in subshapes(shape, TopAbs_FACE)
             if all(near(value, z) for value in bounds(face)[4:])]
    assert len(faces) == 1, (z, len(faces))
    return faces[0]


def perimeter(doc, z, scope):
    target, = doc.active_body_ids
    face = level_face(doc.solid_shapes[target], z)
    lineage = doc.face_lineages[target]
    with timing('acceptance.perimeter', scope=scope):
        edges = face_perimeter(face, lineage, scope)
    return target, face, edges


def has_edge_at(edge, axis, value):
    limits = bounds(edge)
    return all(near(endpoint, value) for endpoint in limits[axis*2:axis*2+2])


def vertices(shape):
    return [BRep_Tool.Pnt_s(TopoDS.Vertex_s(vertex)).Coord()
            for vertex in subshapes(shape, TopAbs_VERTEX)]


def has_vertex(shape, point):
    return any(all(near(actual, expected) for actual, expected in zip(vertex, point))
               for vertex in vertices(shape))


def oriented(doc, z, scope, choose_edges, distance, **options):
    target, face, candidates = perimeter(doc, z, scope)
    selected = tuple(edge for edge in candidates if choose_edges(edge))
    assert selected
    _, refs = doc.edge_references(selected)
    # Match the order supplied by edge_references even when a feature sorts references.
    by_ref = {doc.edge_reference(edge)[1]: reference_face_tokens(edge, face, doc.face_lineages[target])
              for edge in selected}
    sides = tuple(by_ref[ref] for ref in refs)
    return doc.add_chamfer(target, refs, distance, reference_faces=sides, **options)


def model():
    height, depth = 26., 65.
    doc = Document(BoxParameters(width=100, depth=depth, height=height))
    base = doc.features[0].id
    owner = doc.body_identity(base)
    doc.set_body_name(base, 'Instrument housing')
    doc.set_saved_position(owner, 'Installed')
    pocket_plane = doc.add_offset_plane('plane:XY', 8.)
    sid = doc.add_plane_sketch(pocket_plane)
    slot = Slot(29, 32, 8, 25)
    doc.add_entity(sid, slot)
    pocket = doc.add_extrusion(sid, slot.id, distance=25, operation='cut', target_id=base)
    sid = doc.add_sketch('XY')
    bore = Circle(80, 32, 5)
    doc.add_entity(sid, bore)
    drilled = doc.add_extrusion(sid, bore.id, distance=35, operation='cut', target_id=pocket)

    counts = {scope: len(perimeter(doc, height, scope)[2]) for scope in ('all', 'outer', 'inner')}
    assert counts == {'all': 9, 'outer': 4, 'inner': 5}, counts
    target, _, openings = perimeter(doc, height, 'inner')
    pocket_rim = tuple(edge for edge in openings if bounds(edge)[1] < 70)
    assert len(pocket_rim) == 4
    _, mixed = doc.edge_references(pocket_rim)
    assert sorted(ref.curve_type for ref in mixed) == ['arc', 'arc', 'line', 'line']
    equal = doc.add_chamfer(drilled, mixed, .75)
    front = oriented(doc, height, 'outer', lambda e: has_edge_at(e, 1, 0),
                     2., mode='two_distances', distance_b=10.)
    front_shape = doc.solid_shapes[front]
    assert has_vertex(front_shape, (0, 2, height))
    assert has_vertex(front_shape, (0, 0, height-10))
    back = oriented(doc, height, 'outer', lambda e: has_edge_at(e, 1, depth),
                    2., mode='two_distances', distance_b=10., flipped=True)
    back_shape = doc.solid_shapes[back]
    assert has_vertex(back_shape, (0, depth-10, height))
    assert has_vertex(back_shape, (0, depth, height-2))
    angle = oriented(doc, 0., 'outer', lambda e: has_edge_at(e, 0, 0),
                     3., mode='distance_angle', angle=30.)
    assert has_vertex(doc.solid_shapes[angle], (3, depth, 0))
    assert has_vertex(doc.solid_shapes[angle], (0, depth, 3*tan(radians(30))))

    curved = oriented(doc, 0., 'inner', lambda e: True,
                      1.5, mode='two_distances', distance_b=2.5)
    curved_shape = doc.solid_shapes[curved]
    # A cone at the counterbore joins the widened circle on the underside to
    # the original bore at z=2.5. Both circular rims include a seam vertex.
    points = vertices(curved_shape)
    for radius, level in ((6.5, 0.), (5., 2.5)):
        assert any(near(z, level) and near((x-80)**2 + (y-32)**2, radius**2)
                   for x, y, z in points)
    target, _, underside = perimeter(doc, 0., 'outer')
    convex_edge, = (edge for edge in underside if has_edge_at(edge, 0, 100))
    _, edge_refs = doc.edge_references((convex_edge,))
    convex = doc.add_fillet(target, edge_refs, 1.25)
    assert volume(doc.solid_shapes[convex]) < volume(curved_shape)
    target, _, floor_edges = perimeter(doc, 8., 'outer')
    assert len(floor_edges) == 4
    _, floor_refs = doc.edge_references(floor_edges)
    rounded = doc.add_fillet(target, floor_refs, 2.)
    shape = doc.solid_shapes[rounded]
    # Both straight floor transitions have cylindrical faces. The two rounded
    # slot ends have toroidal transitions with the same minor radius.
    radii = []
    for face in subshapes(shape, TopAbs_FACE):
        surface = BRepAdaptor_Surface(TopoDS.Face_s(face))
        if surface.GetType() == GeomAbs_Cylinder:
            radii.append(surface.Cylinder().Radius())
        if surface.GetType() == GeomAbs_Torus:
            radii.append(surface.Torus().MinorRadius())
    assert sum(near(r, 1.25) for r in radii) == 1
    assert sum(near(r, 2.) for r in radii) == 4
    assert doc.body_identity(rounded) == owner and doc.body_name(rounded) == 'Instrument housing'
    return doc, dict(equal=equal, front=front, back=back, angle=angle, curved=curved, convex=convex, rounded=rounded), counts


def build(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    with capture_timings() as spans:
        doc, ids, counts = model()
        original = doc.features
        with timing('acceptance.undo'):
            doc.undo()
        with timing('acceptance.redo'):
            doc.redo()
        assert doc.features == original
        path = destination/'instrument-housing.hcad'
        doc.save(path)
        restored = Document.load(path)
        assert restored.features == original and len(restored.active_body_ids) == 1
        feature = restored.feature(ids['front'])
        restored.replace_feature(replace(feature, parameters=replace(feature.parameters, distance=2.25)))
        assert all(status.valid for status in restored.statuses.values())
        assert has_vertex(restored.solid_shapes[ids['rounded']], (0, 2.25, 26))
        restored.undo()
        assert restored.features == original
        shape = restored.solid_shapes[ids['rounded']]
        assert BRepCheck_Analyzer(shape).IsValid() and len(subshapes(shape, TopAbs_SOLID)) == 1
        v = volume(shape)
        assert 0 < v < 100*65*26
        step = destination/'instrument-housing.step'
        export_document(restored, step, 'step')
        reader = STEPControl_Reader()
        assert reader.ReadFile(str(step)) == IFSelect_RetDone and reader.TransferRoots()
        exchange = reader.OneShape()
        assert BRepCheck_Analyzer(exchange).IsValid() and len(subshapes(exchange, TopAbs_SOLID)) == 1
        assert near(volume(exchange), v)
        export_document(restored, destination/'instrument-housing.stl', 'stl', quality='Fine')
    report = dict(purpose='Illustrative software acceptance geometry',
                  dimensions_mm=[100, 65, 26], pocket_radius_mm=8., pocket_floor_z_mm=8.,
                  perimeter_counts=counts, body_count=1, volume_mm3=v, step_volume_mm3=volume(exchange),
                  feature_ids=ids, measured_setbacks_mm=[[2, 10], [10, 2], [1.5, 2.5]],
                  measured_angle_degrees=30., floor_fillet_radius_mm=2., outer_fillet_radius_mm=1.25,
                  verification=['native reopen and feature equality', 'upstream feature edit and undo',
                                'exact bevel vertex locations', 'five native fillet radius measurements',
                                'STEP topology and volume readback', 'Fine STL export validation'])
    (destination/'validation.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    print(json.dumps(build(parser.parse_args().destination), indent=2))
