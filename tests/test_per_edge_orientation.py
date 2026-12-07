from OCP.TopAbs import TopAbs_EDGE

from hero_cad.chamfers import edge_reference
from hero_cad.document import Document
from hero_cad.face_history import subshapes
from hero_cad.features import ChamferParameters
from test_sketch_ui import window


def test_assign_and_edit_reference_faces_on_edges_without_common_face(qtbot, tmp_path):
    w = window(qtbot)
    doc = w.document
    target, = doc.active_body_ids
    lineage = doc.face_lineages[target]
    refs = [edge_reference(edge, lineage) for edge in subshapes(doc.solid_shapes[target], TopAbs_EDGE)]
    first = refs[0]
    second = next(r for r in refs if set(r.neighbors).isdisjoint(first.neighbors)
                  and all(point not in first.endpoints for point in r.endpoints))
    selection = ChamferParameters(target, (first, second), 2)
    panel = w.operation_panel
    panel.open_chamfer(selection)
    controls = panel.treatment
    controls.mode.setCurrentIndex(controls.mode.findData('two_distances'))
    controls.second.setText('3')
    assert controls.reference.currentData() == 'individual'
    assert not panel.apply_button.isEnabled()
    for index in range(2):
        controls.edge_selector.setCurrentIndex(index)
        controls.side_selector.setCurrentIndex(index + 1)
    assert panel.automatic_preview()
    expected = panel.definition().parameters
    assert panel.apply_input()
    path = tmp_path / 'separate-sides.hcad'
    doc.save(path)
    loaded = Document.load(path)
    assert loaded.features[-1].parameters == expected
    feature = doc.features[-1]
    panel.open_chamfer(feature.parameters, feature=feature)
    assert controls.reference.currentData() == 'individual'
    assert panel.definition().parameters == expected
    controls.edge_selector.setCurrentIndex(0)
    controls.side_selector.setCurrentIndex(2)
    assert panel.automatic_preview()
    changed = panel.definition().parameters
    assert changed.reference_faces[0] != expected.reference_faces[0]
    assert changed.reference_faces[1] == expected.reference_faces[1]
    assert panel.apply_input()
    assert doc.features[-1].parameters == changed
