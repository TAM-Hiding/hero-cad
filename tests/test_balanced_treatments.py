"""Convex removal and concave addition can cancel in a valid modified solid."""
from uuid import uuid4

import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer, BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Pnt
from hero_cad.booleans import bounds, one_solid
from hero_cad.chamfers import edge_reference, make_chamfer, make_fillet
from hero_cad.face_history import subshapes
from hero_cad.features import ChamferParameters, FilletParameters
from hero_cad.geometry import volume
from hero_cad.surface_references import housing_faces


@pytest.mark.parametrize('kind', ['chamfer', 'fillet'])
def test_native_balanced_concave_and_convex_transitions(kind):
    box = BRepPrimAPI_MakeBox(40, 40, 20).Shape()
    cut = BRepPrimAPI_MakeBox(gp_Pnt(20, 20, -1), 22, 22, 22).Shape()
    body = BRepAlgoAPI_Cut(box, cut).Shape()
    owner = str(uuid4())
    _, lineage = housing_faces(owner, body)
    edges = [TopoDS.Edge_s(e) for e in subshapes(body, TopAbs_EDGE)
             if bounds(e) in ((0.,0.,0.,0.,0.,20.), (20.,20.,20.,20.,0.,20.))]
    assert len(edges) == 2
    refs = tuple(edge_reference(e, lineage) for e in edges)
    if kind == 'chamfer':
        p, run, builder = ChamferParameters(owner, refs, 1), make_chamfer, BRepFilletAPI_MakeChamfer(body)
    else:
        p, run, builder = FilletParameters(owner, refs, 1), make_fillet, BRepFilletAPI_MakeFillet(body)
    for edge in edges:
        builder.Add(1, edge)
    builder.Build()
    direct = one_solid(builder.Shape())
    result, _, faces = run(p, body, lineage, str(uuid4()))
    assert len(faces) == 2
    assert volume(result) == pytest.approx(volume(direct), abs=1e-8)
    assert volume(result) == pytest.approx(volume(body), abs=1e-8)
    assert len(subshapes(result, TopAbs_EDGE)) == len(subshapes(direct, TopAbs_EDGE)) == 24
    assert len(subshapes(body, TopAbs_EDGE)) == 18
