"""Measure native geometry and conservative reference behavior on mechanical fixtures."""
from math import pi, tan, radians
from uuid import uuid4

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.TopAbs import TopAbs_FACE, TopAbs_EDGE
from hero_cad.booleans import bounds
from hero_cad.chamfers import (
    adjacent_faces, connected_candidates, edge_reference, face_perimeter, make_chamfer,
    make_fillet, perimeter_edges, reference_face_tokens, resolve_edge,
)
from hero_cad.document import Document
from hero_cad.features import BoxParameters, ChamferParameters, FilletParameters
from hero_cad.geometry import volume
from hero_cad.surface_references import housing_faces, housing_sources
from hero_cad.face_history import subshapes
from test_chamfers import bottom_edge
from test_multi_chamfers import slot_model


@pytest.mark.parametrize('flip', [False, True])
@pytest.mark.parametrize('mode', ['two_distances', 'distance_angle'])
def test_measure_oriented_bevel_setbacks(mode, flip):
    doc = Document(BoxParameters())
    owner, ref = bottom_edge(doc)
    body, lineage = doc.solid_shapes[owner], doc.face_lineages[owner]
    edge = resolve_edge(ref, body, lineage)
    face = next(face for face, tokens in adjacent_faces(edge, lineage) if '-Z' in tokens[0])
    token = reference_face_tokens(edge, face, lineage)
    kwargs = dict(distance_b=10) if mode == 'two_distances' else dict(angle=30)
    p = ChamferParameters(owner, (ref,), 2, mode, reference_faces=(token,), flipped=flip, **kwargs)
    _, _, faces = make_chamfer(p, body, tuple(reversed(lineage)), str(uuid4()))
    bevel = bounds(faces['bevel', None, None])
    b = 10 if mode == 'two_distances' else 2*tan(radians(30))
    assert (bevel[1], bevel[5]) == pytest.approx((b, 2) if flip else (2, b))


def test_measure_fillet_radius_and_volume():
    doc = Document(BoxParameters())
    owner, ref = bottom_edge(doc)
    body, lineage = doc.solid_shapes[owner], doc.face_lineages[owner]
    radius = 3
    solid, _, faces = make_fillet(FilletParameters(owner, (ref,), radius), body, lineage, str(uuid4()))
    surface = BRepAdaptor_Surface(faces['round', None, None])
    assert surface.GetType() == GeomAbs_Cylinder
    assert surface.Cylinder().Radius() == pytest.approx(radius)
    assert volume(body)-volume(solid) == pytest.approx(30*radius**2*(1-pi/4))


def test_mixed_perimeter_selection_and_fillet():
    doc, owner, _, _, _ = slot_model()
    body, lineage = doc.solid_shapes[owner], doc.face_lineages[owner]
    face = next(f for f, _ in lineage if bounds(f)[4:] == pytest.approx((20, 20)))
    outer = face_perimeter(face, lineage, 'outer')
    inner = face_perimeter(face, lineage, 'inner')
    assert len(outer) == len(inner) == 4
    assert len(face_perimeter(face, lineage)) == 8
    refs = tuple(edge_reference(e, lineage) for e in inner)
    assert sorted(ref.curve_type for ref in refs) == ['arc', 'arc', 'line', 'line']
    p = FilletParameters(owner, refs, .5)
    solid, _, _ = make_fillet(p, body, lineage, str(uuid4()))
    assert 0 < volume(solid) < volume(body)
    choices = connected_candidates(outer[:1], body, lineage)
    assert len(choices) == 4


def test_repeated_cylindrical_housing_walls_have_distinct_exact_trim_witnesses():
    # Equivalent post-shell housing output with two parallel, equal-radius bores.
    owner = str(uuid4())
    body = BRepPrimAPI_MakeBox(60, 30, 15).Shape()
    for x in (15, 45):
        axis = gp_Ax2(gp_Pnt(x, 15, -1), gp_Dir(0, 0, 1))
        body = BRepAlgoAPI_Cut(body, BRepPrimAPI_MakeCylinder(axis, 4, 17).Shape()).Shape()
    legacy = housing_sources(owner, body)
    assert all(BRepAdaptor_Surface(f).GetType() != GeomAbs_Cylinder for f in legacy.values())
    _, lineage = housing_faces(owner, body)
    top = next(f for f, _ in lineage if bounds(f)[4:] == pytest.approx((15, 15)))
    holes = face_perimeter(top, lineage, 'inner')
    assert len(holes) == 2
    refs = tuple(edge_reference(edge, lineage) for edge in holes)
    tokens = tuple(reference_face_tokens(edge, top, lineage) for edge in holes)
    assert refs[0].neighbors != refs[1].neighbors
    p = ChamferParameters(owner, refs, 2, 'two_distances', distance_b=1, reference_faces=tokens)
    result, _, faces = make_chamfer(p, body, tuple(reversed(lineage)), str(uuid4()))
    assert len(subshapes(result, TopAbs_FACE)) == 10
    for face in faces.values():
        box = bounds(face)
        assert box[1]-box[0] == pytest.approx(12)  # 4 mm bore + 2 mm radial setback.
        assert box[4:] == pytest.approx((14, 15))


@pytest.mark.parametrize('kind', ['chamfer', 'fillet'])
def test_native_builder_exposes_required_contour_before_commit(kind):
    from hero_cad.chamfers import required_contour_edges
    doc, owner, _, _, chain = slot_model()
    body, lineage = doc.solid_shapes[owner], doc.face_lineages[owner]
    ref = edge_reference(chain[0], lineage)
    parameter_type = ChamferParameters if kind == 'chamfer' else FilletParameters
    covered = required_contour_edges(parameter_type(owner, (ref,), .5), body, lineage)
    assert len(covered) == len(chain)
    assert all(any(edge.IsSame(item) for item in covered) for edge in chain)


def test_cylindrical_wall_perimeter_excludes_periodic_seam():
    owner = str(uuid4())
    body = BRepPrimAPI_MakeCylinder(8, 20).Shape()
    _, lineage = housing_faces(owner, body)
    wall = next(f for f, _ in lineage if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder)
    rims = face_perimeter(wall, lineage)
    assert len(rims) == 2
    assert all(edge_reference(edge, lineage).curve_type == 'circle' for edge in rims)
    for rim in rims:
        loop = perimeter_edges(wall, seed=rim)
        assert len(loop) == 1 and loop[0].IsSame(rim)
    seam = next(edge for edge in subshapes(wall, TopAbs_EDGE)
                if not any(edge.IsSame(rim) for rim in rims))
    assert perimeter_edges(wall, seed=seam) == ()
