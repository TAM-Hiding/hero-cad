"""Native contour identification after two Boolean cuts and a three-way bevel."""
from dataclasses import replace

import pytest
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.TopAbs import TopAbs_EDGE
from hero_cad.booleans import OperationError
from hero_cad.chamfers import (
    edge_reference, native_adjacent_faces, perimeter_edges, reference_face_tokens,
)
from hero_cad.document import Document
from hero_cad.face_history import subshapes
from hero_cad.geometry import volume
from hero_cad.sketch import Circle
from test_multi_chamfers import slot_model


def corner_fixture():
    doc, target, _, _, _ = slot_model()
    sketch = doc.add_sketch('XY')
    hole = Circle(30, 10, 3)
    doc.add_entity(sketch, hole)
    target = doc.add_extrusion(sketch, hole.id, distance=20, operation='cut', target_id=target)
    report = doc.diagnose_edges(subshapes(doc.solid_shapes[target], TopAbs_EDGE))
    corner = tuple(row.reference for row in report.rows if row.eligible
                   and (40., 30., 20.) in row.reference.endpoints)
    assert len(corner) == 3
    owner = doc.add_chamfer(target, corner, 2)
    patch = next(face for face, historical in doc.face_lineages[owner] if not historical)
    return doc, owner, patch


@pytest.mark.parametrize('mode', ['equal', 'two_distances', 'distance_angle', 'fillet'])
def test_unnamed_chamfer_corner_regenerates_treatments_in_all_modes(tmp_path, mode):
    doc, owner, patch = corner_fixture()
    body = doc.solid_shapes[owner]
    edge, *other = perimeter_edges(patch)
    assert len(other) == 2 and len(native_adjacent_faces(edge, body)) == 2
    # The native builder identifies neither of the incoming edges as the unique
    # construction source for this triangle. Plain per-feature history fails.
    with pytest.raises(OperationError, match='lack a unique persistent'):
        edge_reference(edge, doc.face_lineages[owner])
    report = doc.diagnose_edges((edge, *other), contour=True)
    assert all(row.eligible and row.adjacent_count == 2 for row in report.rows)
    _, ref = doc.edge_reference(edge)
    if mode == 'fillet':
        result = doc.add_fillet(owner, ref, .1)
    elif mode == 'equal':
        result = doc.add_chamfer(owner, ref, .1)
    else:
        token = reference_face_tokens(edge, patch, doc.treatment_lineage(owner))
        options = dict(distance_b=.15) if mode == 'two_distances' else dict(angle=25)
        result = doc.add_chamfer(owner, ref, .1, mode=mode, reference_faces=(token,), flipped=True, **options)
    assert BRepCheck_Analyzer(doc.solid_shapes[result]).IsValid()
    doc.save(tmp_path/'corner.hcad')
    loaded = Document.load(doc.path)
    assert loaded.feature(result) == doc.feature(result)
    assert volume(loaded.solid_shapes[result]) == pytest.approx(volume(doc.solid_shapes[result]))
    feature = loaded.feature(result)
    updated = dict(radius=.12) if mode == 'fillet' else dict(distance=.12)
    loaded.replace_feature(replace(feature, parameters=replace(feature.parameters, **updated)))
    assert loaded.statuses[result].valid


def test_missing_identity_reports_native_adjacency_without_partial_acquisition(monkeypatch):
    doc, owner, patch = corner_fixture()
    from hero_cad import surface_references
    monkeypatch.setattr(surface_references, 'trimmed_support_witness', lambda face: None)
    body = doc.solid_shapes[owner]
    patch_edge = perimeter_edges(patch)[0]
    side = next(f for f in native_adjacent_faces(patch_edge, body) if not f.IsSame(patch))
    boundary = perimeter_edges(side, seed=patch_edge)
    report = doc.diagnose_edges(boundary, contour=True)
    assert len(report.rows) == len(boundary)
    assert any(row.eligible for row in report.rows)
    rejected = [row for row in report.rows if not row.eligible]
    assert rejected and all(row.adjacent_count == 2 and 'persistent' in row.reason for row in rejected)
    assert not report.additional_edges and doc.active_body_ids == {owner}
    with pytest.raises(OperationError, match='two adjacent faces'):
        doc.edge_references(boundary)


def test_diagnose_native_propagation_and_stale_selection():
    doc, owner, _, _, chain = slot_model()
    report = doc.diagnose_edges(chain[:1], kind='fillet', contour=True)
    assert report.rows[0].eligible and len(report.additional_edges) == 3
    doc.undo()
    stale = doc.diagnose_edges(chain[:1]).rows[0]
    assert stale.owner is None and stale.adjacent_count is None and 'Stale' in stale.reason
