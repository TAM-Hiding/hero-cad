"""End-to-end perimeter picking and pre-operation acquisition diagnostics."""
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire, BRepBuilderAPI_MakeFace
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.TopAbs import TopAbs_VERTEX
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Dir, gp_Elips, gp_Pnt, gp_Vec
from PySide6.QtCore import Qt

from hero_cad.face_history import propagate, subshapes
from test_multi_chamfer_ui import assert_highlights, click, slot_window
from test_sketch_ui import pixel, window


def click_twice(qtbot, view, point):
    pos = pixel(view, point)
    # Include the ordinary first click and the release following the double-click,
    # which the native Qt dispatch sequence sends separately.
    qtbot.mouseClick(view, Qt.LeftButton, pos=pos)
    qtbot.mouseDClick(view, Qt.LeftButton, pos=pos)
    qtbot.mouseRelease(view, Qt.LeftButton, pos=pos)


def all_coordinates(view, axis, value):
    return all(abs(BRep_Tool.Pnt_s(TopoDS.Vertex_s(vertex)).Coord()[axis] - value) < 1e-7
               for item in view.selections for vertex in subshapes(item.shape, TopAbs_VERTEX))


def test_double_click_favors_viewed_loop_and_cycles_only_adjacent_side(qtbot):
    w = window(qtbot)
    w.show_base_box.setChecked(True)
    view = w.viewport
    view.set_selection_mode('smart')
    view.orient('Front')
    point = (20, 0, 20)
    click_twice(qtbot, view, point)
    assert_highlights(view, 4)
    assert all_coordinates(view, 1, 0)
    assert '1 of 2' in w.statusBar().currentMessage()
    click_twice(qtbot, view, point)
    assert_highlights(view, 4)
    assert all_coordinates(view, 2, 20)
    assert '2 of 2' in w.statusBar().currentMessage()
    click(qtbot, view, point, shift=True)
    assert_highlights(view, 3)
    assert not w.document.can_undo


def test_double_click_acquires_slot_wire_without_outer_rectangle(qtbot):
    w = slot_window(qtbot)
    view = w.viewport
    before = w.document.features
    click_twice(qtbot, view, (16, 7, 20))
    assert_highlights(view, 4)
    refs = [w.document.edge_reference(hit.shape)[1] for hit in view.selections]
    assert sorted(r.curve_type for r in refs) == ['arc', 'arc', 'line', 'line']
    assert all_coordinates(view, 2, 20)
    assert w.document.features is before


def test_complete_mixed_perimeter_retains_unsupported_edge_until_explicit_removal(qtbot):
    w = window(qtbot)
    w.show_base_box.setChecked(True)
    doc, view = w.document, w.viewport
    owner, = doc.active_body_ids
    # A valid B-rep with an elliptical through-hole, independent of the feature
    # catalog's supported sketch tools. Its top face has four lines and one
    # unnameable mechanical ellipse, all with native two-face adjacency.
    ellipse = gp_Elips(gp_Ax2(gp_Pnt(20, 15, -1), gp_Dir(0, 0, 1)), 6, 3)
    wire = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(ellipse).Edge()).Wire()
    prism = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire).Face(), gp_Vec(0, 0, 22)).Shape()
    cut = BRepAlgoAPI_Cut(doc.solid_shapes[owner], prism)
    body = cut.Shape()
    doc.face_lineages[owner] = propagate(cut, body, doc.face_lineages[owner])
    doc.solid_shapes[owner] = body
    view.set_shape(body, fit=True)
    view.orient('Top')
    view.set_selection_mode('face')
    click(qtbot, view, (4, 4, 20))
    assert view.selection.kind == 'face'
    w.select_face_perimeter(view.selection.shape)
    assert_highlights(view, 5)
    assert not w.chamfer_action.isEnabled() and not w.fillet_action.isEnabled()
    dialog = w.edge_diagnostics
    assert dialog.isVisible() and dialog.actor.GetVisibility()
    assert '5 selected · 4 eligible · 1 ineligible' in dialog.summary.text()
    row, = [r for r in dialog.report.rows if not r.eligible]
    native_curve = BRepAdaptor_Curve(TopoDS.Edge_s(row.edge)).GetType().name.removeprefix('GeomAbs_')
    assert row.curve == native_curve and row.adjacent_count == 2 and row.owner == owner
    assert row.reason
    dialog.close()
    assert_highlights(view, 5)
    assert w.diagnose_edges_action.isEnabled()
    w.diagnose_edges_action.trigger()
    assert w.edge_diagnostics.isVisible()
    qtbot.mouseClick(w.edge_diagnostics.keep, Qt.LeftButton)
    assert w.edge_diagnostics is None
    assert_highlights(view, 4)
    assert w.chamfer_action.isEnabled() and w.fillet_action.isEnabled()
    assert not doc.can_undo


def test_preflight_reports_native_contour_expansion_without_opening_treatment(qtbot):
    w = slot_window(qtbot)
    view = w.viewport
    click(qtbot, view, (16, 7, 20), button=Qt.RightButton)
    menu = w._context_menu
    assert w.diagnose_edges_action in menu.actions()
    qtbot.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(w.diagnose_edges_action).center())
    dialog = w.edge_diagnostics
    assert dialog.isVisible() and len(dialog.report.additional_edges) == 3
    assert dialog.actor.GetVisibility()
    assert len(view.selections) == 1 and not w.operation_panel.active
    dialog.close()
    assert len(view.selections) == 1

def test_compound_angle_body_uses_local_face_normal(qtbot):
    from math import cos, sin, sqrt
    from hero_cad.features import BoxParameters
    from hero_cad.transforms import RigidPose
    w = window(qtbot, empty=True)
    owner = w.document.add_box(BoxParameters(40, 30, 20))
    axis_component = sin(.55) / sqrt(3)
    pose = RigidPose((3., 7., -5.), (cos(.55), axis_component, axis_component, axis_component))
    w.document.transform_body(owner, pose)
    w.refresh(fit=True)
    v = w.viewport
    camera = v.renderer.GetActiveCamera()
    camera.SetPosition(*pose.point((20., -90., 10.)))
    camera.SetFocalPoint(*pose.point((20., 15., 10.)))
    camera.SetViewUp(*pose.vector((0., 0., 1.)))
    v.fit()
    v.set_selection_mode('edge')
    click_twice(qtbot, v, pose.point((20., 0., 20.)))
    assert_highlights(v, 4)
    inverse = pose.inverse()
    for item in v.selections:
        for vertex in subshapes(item.shape, TopAbs_VERTEX):
            world = BRep_Tool.Pnt_s(TopoDS.Vertex_s(vertex)).Coord()
            assert abs(inverse.point(world)[1]) < 1e-7


def test_hover_click_and_loop_selection_leave_treatment_builders_idle(qtbot, monkeypatch):
    import hero_cad.chamfers as kernel
    w = slot_window(qtbot)
    v = w.viewport
    calls = []

    def recording_constructor(constructor):
        def construct(*args, **kwargs):
            calls.append(constructor.__name__)
            return constructor(*args, **kwargs)
        return construct

    for name in ('BRepFilletAPI_MakeChamfer', 'BRepFilletAPI_MakeFillet'):
        monkeypatch.setattr(kernel, name, recording_constructor(getattr(kernel, name)))
    point = (16, 7, 20)
    qtbot.mouseMove(v, pos=pixel(v, point))
    click(qtbot, v, point)
    assert w.chamfer_action.isEnabled() and w.fillet_action.isEnabled()
    click_twice(qtbot, v, point)
    assert_highlights(v, 4)
    assert calls == []
    # Positive control: the explicitly requested native-contour diagnosis
    # exercises the same instrumentation, independently of viewport rendering.
    w.diagnose_edges_action.trigger()
    assert calls and w.edge_diagnostics.isVisible()
    w.edge_diagnostics.close()
