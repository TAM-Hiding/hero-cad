"""Compare explicit HERO treatment witnesses against direct OCCT calls on identical solids."""
import argparse
import csv
from math import radians
from pathlib import Path
from uuid import UUID

from OCP.BRep import BRep_Tool
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire, BRepBuilderAPI_MakeFace
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.GC import GC_MakeArcOfCircle
from OCP.TopAbs import TopAbs_FACE, TopAbs_EDGE, TopAbs_SOLID, TopAbs_VERTEX
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Pnt, gp_Vec

from hero_cad.booleans import bounds
from hero_cad.chamfers import edge_reference, face_perimeter, make_chamfer, reference_face_tokens, tangent_chain, treatment_lineage
from hero_cad.document import Document
from hero_cad.face_history import subshapes
from hero_cad.features import BoxParameters, ChamferParameters
from hero_cad.geometry import volume
from hero_cad.sketch import Circle, Rectangle, Slot
from hero_cad.surface_references import housing_faces

OUTPUT_ID = str(UUID(int=999))
MODES = {
    'tiny': ('two_distances', .01, .01, False),
    'equal': ('equal', .5, None, False),
    'equal_pair': ('two_distances', .5, .5, False),
    'unequal': ('two_distances', .5, 2., False),
    'flip': ('two_distances', .5, 2., True),
    'wide': ('two_distances', 2., 10., False),
    'angle': ('distance_angle', 1., 30., False),
    'excessive': ('two_distances', 100., 100., False),
}


def prism(points):
    wire = BRepBuilderAPI_MakeWire()
    point = gp_Pnt(*points[0], 0)
    for segment in (*points[1:], points[0]):
        end = gp_Pnt(*segment[-2:], 0)
        if len(segment) == 4:
            arc = GC_MakeArcOfCircle(point, gp_Pnt(*segment[:2], 0), end).Value()
            edge = BRepBuilderAPI_MakeEdge(arc)
        else:
            edge = BRepBuilderAPI_MakeEdge(point, end)
        wire.Add(edge.Edge())
        point = end
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire.Wire()).Face(), gp_Vec(0, 0, 24)).Shape()


def fixtures():
    for name, profile in [('rectangle', Rectangle(0, 0, 90, 60)),
                          ('rotated', Rectangle(0, 0, 90, 60, angle=31)),
                          ('cylinder', Circle(0, 0, 25)),
                          ('obround', Slot(0, 0, 14, 50))]:
        doc = Document()
        sketch = doc.add_sketch('XY')
        doc.add_entity(sketch, profile)
        target = doc.add_extrusion(sketch, profile.id, distance=24)
        yield name, doc.solid_shapes[target], doc.face_lineages[target], target, 24, 'outer'
    for name, points in [
        ('notched_14', [(0,0),(80,0),(80,60),(65,60),(65,38),(58,38),(58,60),
                        (45,60),(39,42),(33,60),(24,60),(24,40),(0,49),(0,23,-3,18)]),
        ('thin_tab_14', [(0,2),(.585786437627,.585786437627,2,0),(70,0),
                         (71.414213562373,.585786437627,72,2),(72,40),
                         (71.414213562373,41.414213562373,70,42),(50,42),(50,50),
                         (49.994,50.006,49.988,50),(49.988,42),(2,42),
                         (.585786437627,41.414213562373,0,40),(0,20),(2,19)]),
        ('short_land', [(0,0),(65,0),(65,40),(44,40),(43.95,39.95),(43.9,40),(0,40)]),
        ('sharp_arcs', [(0,0),(45,0),(54,9,55,22),(49,25,42,26),(30,48),(0,35)])]:
        body = prism(points)
        target = str(UUID(int=10))
        _, lineage = housing_faces(target, body)
        yield name, body, lineage, target, 24, 'outer'
    doc = Document(BoxParameters(80,60,24))
    target = doc.features[0].id
    for profile in [Slot(18,30,8,26), Circle(67,30,4)]:
        sketch = doc.add_sketch('XY')
        doc.add_entity(sketch, profile)
        target = doc.add_extrusion(sketch, profile.id, distance=14, operation='cut', target_id=target)
    yield 'pocket_floor', doc.solid_shapes[target], doc.face_lineages[target], target, 14, 'outer'
    shell = doc.add_shell(target, 1.25)
    yield 'shelled_two_cuts', doc.solid_shapes[shell], doc.face_lineages[shell], shell, 24, 'outer'
    doc = Document.load(Path(__file__).resolve().parents[1]/'artifacts/mechanical-edge-treatment/instrument-housing.hcad')
    target, = doc.active_body_ids
    yield 'previous_bevels_rounds', doc.solid_shapes[target], doc.face_lineages[target], target, 26, 'inner'


def direct(body, face, edges, values, *, staged=False):
    mode, a, b, flipped = values
    builder = BRepFilletAPI_MakeChamfer(body)
    for edge in edges:
        if builder.Contour(edge):
            continue
        side = face
        if flipped:
            side, = (TopoDS.Face_s(other) for other in subshapes(body, TopAbs_FACE)
                     if not other.IsSame(face) and any(e.IsSame(edge) for e in subshapes(other, TopAbs_EDGE)))
        if staged:
            builder.Add(edge)
            contour = builder.Contour(edge)
            if not contour:
                return 'missing_contour', None, False
            if mode == 'two_distances':
                builder.SetDists(a, b, contour, side)
            elif mode == 'distance_angle':
                builder.SetDistAngle(a, radians(b), contour, side)
            else:
                builder.SetDist(a, contour, side)
        elif mode == 'equal':
            builder.Add(a, edge)
        elif mode == 'two_distances':
            builder.Add(a, b, edge, side)
        else:
            builder.AddDA(a, radians(b), edge, side)
    covered = [builder.Edge(i, j) for i in range(1,builder.NbContours()+1)
               for j in range(1,builder.NbEdges(i)+1)]
    exact_set = (all(any(e.IsSame(x) for x in covered) for e in edges) and
                 all(any(e.IsSame(x) for e in edges) for x in covered))
    try:
        builder.Build()
        if not builder.IsDone() or builder.Shape().IsNull():
            return 'builder_failed', None, exact_set
        shape = builder.Shape()
        if not BRepCheck_Analyzer(shape).IsValid() or len(subshapes(shape, TopAbs_SOLID)) != 1:
            return 'invalid_result', None, exact_set
        return 'valid', shape, exact_set
    except Exception as exc:
        return type(exc).__name__, None, exact_set


def signature(shape):
    # Material volume, all exact vertex coordinates, face/edge counts and extents.
    vertices = sorted(tuple(round(v, 6) for v in BRep_Tool.Pnt_s(TopoDS.Vertex_s(p)).Coord())
                      for p in subshapes(shape, TopAbs_VERTEX))
    return (round(volume(shape), 6), vertices, len(subshapes(shape, TopAbs_FACE)),
            len(subshapes(shape, TopAbs_EDGE)), tuple(round(v, 6) for v in bounds(shape)))


def rows():
    for name, body, original, owner, z, scope in fixtures():
        assert BRepCheck_Analyzer(body).IsValid()
        lineage = treatment_lineage(body, original, owner)
        level = [TopoDS.Face_s(f) for f in subshapes(body, TopAbs_FACE)
                 if all(abs(h-z)<1e-6 for h in bounds(f)[4:])]
        face = max(level, key=lambda f: bounds(f)[1]-bounds(f)[0])
        rim = face_perimeter(face, lineage, scope)
        selections = {'perimeter': rim, 'single': rim[:1], 'tangent': tangent_chain(rim[0], body, lineage)}
        if len(rim) > 2:
            selections['independent'] = (rim[0], rim[len(rim)//2])
        if name in ('notched_14', 'thin_tab_14'):
            assert len(rim) == 14
            selections.update({f'edge_{i+1:02}': (edge,) for i, edge in enumerate(rim)})
        for group, selected in selections.items():
            baseline = None
            for label, values in MODES.items():
                if group.startswith('edge_') and label not in ('tiny','unequal'):
                    continue
                raw, native, exact = direct(body, face, selected, values)
                staged_state = ''
                staged_matches = ''
                if group == 'perimeter' and name in ('thin_tab_14', 'sharp_arcs', 'rectangle'):
                    staged_state, staged_shape, _ = direct(body, face, selected, values, staged=True)
                    if staged_shape is not None and native is not None:
                        staged_matches = signature(staged_shape) == signature(native)
                mode, a, b, flip = values
                result = None
                try:
                    refs = tuple(edge_reference(e, lineage) for e in selected)
                    attrs = {} if mode == 'equal' else {
                        'angle' if mode == 'distance_angle' else 'distance_b': b, 'flipped': flip,
                        'reference_faces': tuple(reference_face_tokens(e,face,lineage) for e in selected)}
                    p = ChamferParameters(owner, refs, a, mode, **attrs)
                    result, _, _ = make_chamfer(p,body,lineage,OUTPUT_ID)
                    state = 'valid'
                except ValueError as exc:
                    state = str(exc)
                comparable = result is not None and native is not None and exact
                sig = signature(result) if result is not None else None
                if label == 'equal':
                    baseline = sig
                yield dict(fixture=name, selection=group, count=len(selected), mode=label, hero=state,
                           native=raw, staged_native=staged_state, staged_matches=staged_matches, explicit_set=exact, matching_native=(sig == signature(native)) if comparable else '',
                           matching_equal=(sig == baseline) if label=='equal_pair' and sig and baseline else '')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    data = rows()
    with args.output.open('w', newline='') as stream:
        first = next(data)
        writer = csv.DictWriter(stream, fieldnames=first)
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(data)
