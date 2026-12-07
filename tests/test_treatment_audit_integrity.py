"""Exercise failure isolation and historical editing on a cut obround pocket."""
from dataclasses import replace

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Torus
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopoDS import TopoDS
from PySide6.QtCore import Qt

from hero_cad.booleans import bounds
from hero_cad.chamfers import face_perimeter
from hero_cad.document import Document
from hero_cad.face_history import subshapes
from hero_cad.features import FeatureError
from hero_cad.geometry import volume
from hero_cad.manufacturing_export import export_document
from test_chamfer_ui import select_edge
from test_chamfers import state
from test_manufacturing_export import read_step, read_stl
from test_multi_chamfers import slot_model
from test_sketch_ui import window


def pocket(model, target):
    lineage = model.face_lineages[target]
    floor, = (face for face, _ in lineage if bounds(face)[4:] == pytest.approx((10, 10)))
    owner, refs = model.edge_references(face_perimeter(floor, lineage))
    assert owner == target
    assert sorted(r.curve_type for r in refs) == ['arc', 'arc', 'line', 'line']
    return refs


def step_measurements(doc, path):
    export_document(doc, path, 'step')
    shape, = read_step(path)
    assert BRepCheck_Analyzer(shape).IsValid()
    return (volume(shape), bounds(shape), len(subshapes(shape, TopAbs_FACE)))


@pytest.mark.parametrize('mode', ['equal', 'two_distances', 'distance_angle', 'fillet'])
def test_excessive_combined_treatment_preserves_committed_state_and_exports(tmp_path, mode):
    doc, target, _, _, _ = slot_model(10)
    refs = pocket(doc, target)
    doc.set_body_name(target, 'Service pocket')
    doc.set_body_visibility(target, False)
    position = doc.set_saved_position(target, 'Inspection')
    doc.set_body_name(target, 'Staged rename')
    doc.undo()
    assert doc.can_undo and doc.can_redo
    path = tmp_path/'reference.hcad'
    doc.save(path)
    native = path.read_bytes()
    step_before = step_measurements(doc, tmp_path/'before.step')
    export_document(doc, tmp_path/'before.stl', 'stl')
    before = state(doc)
    history = tuple(doc._undo), tuple(doc._redo)
    owner = doc.body_identity(target)
    if mode in ('two_distances', 'distance_angle'):
        # Every rim edge shares the blind end face of this Boolean feature.
        common, = set.intersection(*(set(ref.neighbors) for ref in refs))
        extra = {'distance_b': 100} if mode == 'two_distances' else {'angle': 47}
        extra.update(mode=mode, reference_faces=(common,)*len(refs))
    else:
        extra = {}
    with pytest.raises(FeatureError) as failure:
        if mode == 'fillet':
            doc.add_fillet(target, refs, 100)
        else:
            doc.add_chamfer(target, refs, 100, **extra)
    assert failure.value.status.diagnostic_stage
    assert all(old is current for old, current in zip(before, state(doc)))
    assert (tuple(doc._undo), tuple(doc._redo)) == history
    assert doc.active_body_ids == {target} and doc.body_identity(target) == owner
    assert not doc.body_visible(target) and doc.body_name(target) == 'Service pocket'
    assert doc.saved_positions(target)[0].id == position and not doc.dirty
    doc.save(path)
    assert path.read_bytes() == native
    assert Document.load(path).features == doc.features
    assert step_measurements(doc, tmp_path/'after.step') == step_before
    export_document(doc, tmp_path/'after.stl', 'stl')
    assert (tmp_path/'before.stl').read_bytes() == (tmp_path/'after.stl').read_bytes()
    _, stl_volume, count = read_stl(tmp_path/'after.stl')
    assert count == 1 and stl_volume == pytest.approx(volume(doc.shape), rel=1e-3)


def test_concave_line_arc_fillet_edit_regenerates_later_convex_fillet(tmp_path):
    doc, target, _, _, _ = slot_model(10)
    refs = pocket(doc, target)
    original_volume = volume(doc.shape)
    concave = doc.add_fillet(target, refs, .5)
    assert volume(doc.shape) > original_volume
    upper, = (edge for edge in subshapes(doc.solid_shapes[concave], TopAbs_EDGE)
              if bounds(edge) == pytest.approx((0, 40, 30, 30, 20, 20), abs=2e-7))
    _, upper_ref = doc.edge_reference(upper)
    convex = doc.add_fillet(concave, upper_ref, .25)
    before = volume(doc.solid_shapes[convex])
    assert before < volume(doc.solid_shapes[concave])
    path = tmp_path/'two-fillets.hcad'
    doc.save(path)
    doc = Document.load(path)
    lower = doc.feature(concave)
    doc.replace_feature(replace(lower, parameters=replace(lower.parameters, radius=.75)))
    assert doc.active_body_ids == {convex} and doc.statuses[convex].valid
    assert BRepCheck_Analyzer(doc.shape).IsValid() and volume(doc.shape) > before
    cylinders, tori = [], []
    for face in subshapes(doc.shape, TopAbs_FACE):
        surface = BRepAdaptor_Surface(TopoDS.Face_s(face))
        if surface.GetType() == GeomAbs_Cylinder:
            cylinders.append(round(surface.Cylinder().Radius(), 8))
        elif surface.GetType() == GeomAbs_Torus:
            tori.append(round(surface.Torus().MinorRadius(), 8))
    assert cylinders.count(.75) == 2 and cylinders.count(.25) == 1
    assert tori.count(.75) == 2
    doc.save(path)
    regenerated = Document.load(path)
    assert regenerated.features == doc.features
    assert volume(regenerated.shape) == pytest.approx(volume(doc.shape))


def test_fillet_invalid_preview_recovers_and_cancels_without_losing_selection(qtbot):
    w = window(qtbot)
    select_edge(w)
    selection = w.viewport.selection.shape
    doc = w.document
    before = state(doc)
    w.fillet_action.trigger()
    panel = w.operation_panel
    panel.quick_distance.setText('200')
    assert not panel.automatic_preview() and not panel.apply_input()
    assert panel.active and not panel.apply_button.isEnabled()
    assert len(w.viewport.selections) == 1 and w.viewport.selection.shape.IsSame(selection)
    panel.quick_distance.setText('.75')
    assert panel.automatic_preview() and panel.transient.actor.GetVisibility()
    qtbot.mouseClick(panel.cancel_button, Qt.LeftButton)
    assert not panel.active and panel.transient is None
    assert len(w.viewport.selections) == 1 and w.viewport.selection.shape.IsSame(selection)
    assert all(old is current for old, current in zip(before, state(doc)))
    assert not doc.dirty and not doc.can_undo and not doc.can_redo


@pytest.mark.parametrize('kind', ['two_distances', 'distance_angle', 'fillet'])
def test_changed_pocket_trim_preserves_witness_until_original_geometry_returns(tmp_path, kind):
    doc, target, sketch, slot, _ = slot_model(10)
    refs = pocket(doc, target)
    if kind == 'fillet':
        identifier = doc.add_fillet(target, refs, .5)
    else:
        common, = set.intersection(*(set(ref.neighbors) for ref in refs))
        extra = {'distance_b': 1.5} if kind == 'two_distances' else {'angle': 30}
        identifier = doc.add_chamfer(target, refs, .5, mode=kind, reference_faces=(common,)*len(refs),
                                     flipped=True, **extra)
    feature = doc.feature(identifier)
    initial = volume(doc.shape)
    doc.update_entity(sketch, replace(slot, x=slot.x+2))
    assert not doc.statuses[identifier].valid
    assert doc.feature(identifier) == feature and identifier not in doc.solid_shapes
    path = tmp_path/'relocated.hcad'
    doc.save(path)
    loaded = Document.load(path)
    assert not loaded.statuses[identifier].valid and loaded.feature(identifier) == feature
    loaded.update_entity(sketch, slot)
    assert loaded.active_body_ids == {identifier} and loaded.statuses[identifier].valid
    assert loaded.feature(identifier) == feature and volume(loaded.shape) == pytest.approx(initial)
