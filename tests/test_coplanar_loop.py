import pytest

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeVertex, BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.ElSLib import ElSLib
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS

from hero_cad.geometry import compound
from hero_cad.ui.coplanar_loop import adjacent_face_map, coplanar_loop, loop_planes
from test_chamfer_ui import select_edge
from test_sketch_ui import window


def test_rotated_planar_loops_use_the_actual_support():
    tr = gp_Trsf()
    tr.SetRotation(gp_Ax1(gp_Pnt(5, 2, 1), gp_Dir(1, 2, 3)), .37)
    solid = BRepBuilderAPI_Transform(BRepPrimAPI_MakeBox(40, 30, 20).Shape(), tr, True).Shape()
    adjacency = adjacent_face_map(solid)
    seed = TopoDS.Edge_s(adjacency.FindKey(1))
    candidates = loop_planes(seed, adjacency.FindFromKey(seed))
    assert len(candidates) == 2
    for label, plane in candidates:
        assert label.startswith('Adjacent plane')
        assert len(coplanar_loop(seed, adjacency, plane)) == 4


def test_branch_at_shared_native_vertex_rejects_whole_component():
    solid = BRepPrimAPI_MakeBox(40, 30, 20).Shape()
    adjacency = adjacent_face_map(solid)
    seed = TopoDS.Edge_s(adjacency.FindKey(1))
    _, plane = loop_planes(seed, adjacency.FindFromKey(seed))[0]
    vertex = TopExp.FirstVertex_s(seed)
    extra = BRepBuilderAPI_MakeVertex(ElSLib.Value_s(-11., -13., plane)).Vertex()
    branch = BRepBuilderAPI_MakeEdge(vertex, extra).Edge()
    adjacency = adjacent_face_map(compound((solid, branch)))
    with pytest.raises(ValueError, match='branches'):
        coplanar_loop(seed, adjacency, plane)


def test_explicit_coplanar_menu_selects_one_loop(qtbot):
    from PySide6.QtWidgets import QMenu
    w = window(qtbot)
    select_edge(w)
    v = w.viewport
    before = w.document.features
    w.edge_context_menu(v.selection, v.mapToGlobal(v.rect().center()))
    menu = next(child for child in w._context_menu.findChildren(QMenu)
                if child.title() == 'Select Coplanar Loop')
    menu.aboutToShow.emit()
    action = next(action for action in menu.actions() if 'world XY' in action.text())
    action.trigger()
    assert len(v.selections) == 4
    assert w.document.features is before
    w._context_menu.close()


def test_mixed_slot_boundary_stays_separate_from_outer_loop():
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    from test_multi_chamfers import slot_model

    doc, owner, _, _, chain = slot_model()
    adjacency = adjacent_face_map(doc.solid_shapes[owner])
    seed = next(TopoDS.Edge_s(e) for e in chain
                if BRepAdaptor_Curve(TopoDS.Edge_s(e)).GetType() == GeomAbs_Circle)
    _, plane = next(option for option in loop_planes(seed, adjacency.FindFromKey(seed))
                    if option[0].endswith('XY'))
    edges = coplanar_loop(seed, adjacency, plane)
    assert len(edges) == 4
    assert sum(BRepAdaptor_Curve(e).GetType() == GeomAbs_Line for e in edges) == 2
    assert all(any(edge.IsSame(original) for original in chain) for edge in edges)
