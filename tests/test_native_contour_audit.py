"""Exact OCCT comparison on contours with split supports and balanced material changes."""
from math import radians, tan
from uuid import uuid4

import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Pnt

from hero_cad.booleans import OperationError, bounds, one_solid
from hero_cad.chamfers import (
    adjacent_faces, edge_reference, make_chamfer, required_contours,
)
from hero_cad.face_history import subshapes
from hero_cad.features import ChamferParameters
from hero_cad.geometry import volume
from hero_cad.surface_references import housing_faces


def segmented_bar():
    body = BRepPrimAPI_MakeBox(10, 20, 30).Shape()
    for x in (10, 20):
        other = BRepPrimAPI_MakeBox(gp_Pnt(x, 0, 0), 10, 20, 30).Shape()
        body = BRepAlgoAPI_Fuse(body, other).Shape()
    owner = str(uuid4())
    _, lineage = housing_faces(owner, body)
    edges = [TopoDS.Edge_s(e) for e in subshapes(body, TopAbs_EDGE)
             if bounds(e)[2:] == pytest.approx((0, 0, 30, 30))]
    refs = tuple(edge_reference(e, lineage) for e in edges)
    pairs = [sorted(adjacent_faces(e, lineage), key=lambda side: bounds(side[0])[4]) for e in edges]
    assert len(refs) == 3
    return body, owner, lineage, edges, refs, pairs


@pytest.mark.parametrize(('mode', 'a', 'b', 'flip'), [
    ('equal', .5, .5, False), ('two_distances', .5, .5, False),
    ('two_distances', .01, .01, True), ('two_distances', .5, 2, False),
    ('two_distances', .5, 2, True), ('two_distances', 2, 10, False),
    ('distance_angle', 1, 30, False), ('distance_angle', 1, 30, True),
])
def test_split_support_contour_matches_exact_native_surface_setbacks(mode, a, b, flip):
    body, owner, lineage, edges, refs, pairs = segmented_bar()
    native = BRepFilletAPI_MakeChamfer(body)
    options = {}
    if mode == 'equal':
        native.Add(a, edges[0])
    else:
        options = dict(mode=mode, flipped=flip, reference_faces=tuple(row[1][1] for row in pairs))
        face = pairs[0][0 if flip else 1][0]
        if mode == 'two_distances':
            options['distance_b'] = b
            native.Add(a, b, edges[0], face)
        else:
            options['angle'] = b
            native.AddDA(a, radians(b), edges[0], face)
            b = a*tan(radians(b))
    native.Build()
    direct = one_solid(native.Shape())
    p = ChamferParameters(owner, refs, a, **options)
    contours = required_contours(p, body, lineage)
    assert len(contours) == 1 and len(contours[0]) == 3
    result, _, faces = make_chamfer(p, body, lineage, str(uuid4()))
    assert volume(direct) == pytest.approx(18000-30*a*b/2, abs=1e-8)
    assert volume(result) == pytest.approx(volume(direct), abs=1e-8)
    assert len(faces) == 3
    for face in faces.values():
        box = bounds(face)
        assert (box[3], 30-box[4]) == pytest.approx((b, a) if flip else (a, b), abs=1e-8)


def test_one_swapped_segment_rejects_whole_propagated_contour():
    body, owner, lineage, _, refs, pairs = segmented_bar()
    tokens = tuple(pair[0 if i == 1 else 1][1] for i, pair in enumerate(pairs))
    p = ChamferParameters(owner, refs, .5, 'two_distances', distance_b=2, reference_faces=tokens)
    with pytest.raises(OperationError, match='Inconsistent') as err:
        make_chamfer(p, body, lineage, str(uuid4()))
    assert err.value.stage == 'contour_orientation'


def test_impossible_bar_setbacks_fail_in_hero_and_direct_native():
    body, owner, lineage, edges, refs, pairs = segmented_bar()
    p = ChamferParameters(owner, refs, 50, 'two_distances', distance_b=50,
                          reference_faces=tuple(pair[1][1] for pair in pairs))
    direct = BRepFilletAPI_MakeChamfer(body)
    direct.Add(50, 50, edges[0], pairs[0][1][0])
    assert direct.NbEdges(1) == len(edges)
    direct.Build()
    assert not direct.IsDone()
    with pytest.raises(OperationError) as failure:
        make_chamfer(p, body, lineage, str(uuid4()))
    assert failure.value.stage == 'chamfer_construction'


@pytest.mark.parametrize('flip', [False, True])
@pytest.mark.parametrize('mode', ['two_distances', 'distance_angle'])
def test_obround_slot_a_and_b_on_straight_and_arc_segments(mode, flip):
    from test_multi_chamfers import slot_model
    doc, owner, _, _, edges = slot_model()
    body = doc.solid_shapes[owner]
    lineage = doc.treatment_lineage(owner)
    refs = tuple(edge_reference(edge, lineage) for edge in edges)
    cap = next(f for f, _ in adjacent_faces(edges[0], lineage)
               if bounds(f)[4:] == pytest.approx((0., 0.)))
    cap_refs = tuple(next(tokens for f, tokens in adjacent_faces(e, lineage) if cap.IsSame(f))
                     for e in edges)
    requested_b = 2 if mode == 'two_distances' else tan(radians(30))
    kwargs = dict(distance_b=2) if mode == 'two_distances' else dict(angle=30)
    p = ChamferParameters(owner, refs, 1, mode=mode, reference_faces=cap_refs, flipped=flip, **kwargs)
    _, _, faces = make_chamfer(p, body, lineage, str(uuid4()))
    assert len(faces) == 4
    radial, axial = (requested_b, 1) if flip else (1, requested_b)
    seen = []
    for face in faces.values():
        box = bounds(face)
        assert box[4:] == pytest.approx((0, axial), abs=1e-8)
        seen.append(box)
    assert min(box[0] for box in seen) == pytest.approx(7-radial, abs=1e-8)
    assert max(box[1] for box in seen) == pytest.approx(25+radial, abs=1e-8)
    assert min(box[2] for box in seen) == pytest.approx(7-radial, abs=1e-8)
    assert max(box[3] for box in seen) == pytest.approx(13+radial, abs=1e-8)


def test_equal_valued_two_distance_uses_same_native_geometry_on_thin_tab():
    import runpy
    from pathlib import Path
    from hero_cad.chamfers import face_perimeter, reference_face_tokens, tangent_chain, treatment_lineage
    audit = runpy.run_path(str(Path(__file__).resolve().parents[1]/'tools/audit_edge_matrix.py'))
    _, body, raw, owner, _, _ = next(row for row in audit['fixtures']() if row[0] == 'thin_tab_14')
    lineage = treatment_lineage(body, raw, owner)
    face = next(f for f in subshapes(body, TopAbs_FACE) if bounds(f)[4:] == pytest.approx((24., 24.)))
    rim = face_perimeter(face, lineage)
    chain = tangent_chain(rim[0], body, lineage)
    assert len(rim) == 14 and len(chain) == 6
    refs = tuple(edge_reference(e, lineage) for e in chain)
    tokens = tuple(reference_face_tokens(e, face, lineage) for e in chain)
    equal = ChamferParameters(owner, refs, .5)
    intended, _, _ = make_chamfer(equal, body, lineage, str(uuid4()))
    for flip in (False, True):
        pair = ChamferParameters(owner, refs, .5, 'two_distances', distance_b=.5,
                                 reference_faces=tokens, flipped=flip)
        result, _, _ = make_chamfer(pair, body, lineage, str(uuid4()))
        assert audit['signature'](result) == audit['signature'](intended)
