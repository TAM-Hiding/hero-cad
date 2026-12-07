from dataclasses import replace

from hero_cad.document import Document
from hero_cad.features import BoxParameters, ChamferParameters, FilletParameters
from hero_cad.sketch import new_id
from hero_cad.treatment_diagnostics import diagnose_treatment
from test_multi_chamfers import box_top, slot_model


def report(doc, p, **options):
    return diagnose_treatment(p, doc.solid_shapes[p.target_id], doc.treatment_lineage(p.target_id),
                              new_id(), **options)


def test_isolated_tangent_edge_is_not_a_native_failure_and_complete_contour_is_tested():
    doc, owner, _, _, chain = slot_model()
    _, refs = doc.edge_references(chain)
    common, = set.intersection(*(set(r.neighbors) for r in refs))
    params = ChamferParameters(owner, (refs[0],), .5, mode='two_distances', distance_b=1,
                               reference_faces=(common,))
    before = doc.features, doc.shape, tuple(doc._undo)
    result = report(doc, params)
    assert result.combined.outcome == result.edges[0].outcome == 'Additional contour required'
    assert len(result.additional) == 3 and len(result.covered) == 4
    contour, = result.contours
    assert contour.outcome == 'Succeeded' and len(contour.edges) == 4
    detail = result.edges[0].detail
    assert all(word in detail for word in ('length', 'Adjacent faces', 'two-sided manifold',
                                            'Persistent reference resolved', 'effective A face', 'requires 3'))
    assert doc.features is before[0] and doc.shape is before[1] and tuple(doc._undo) == before[2]


def test_completed_fillet_contour_shares_combined_result_but_edges_remain_dependent():
    doc, owner, _, _, chain = slot_model()
    _, refs = doc.edge_references(chain)
    result = report(doc, FilletParameters(owner, refs, .5), trial_limit=0)
    assert result.combined.outcome == result.contours[0].outcome == 'Succeeded'
    assert all(row.outcome == 'Additional contour required' for row in result.edges)
    assert not result.additional and len(result.covered) == 4


def test_each_unchecked_box_edge_and_contour_has_its_own_status():
    doc = Document(BoxParameters())
    target, refs = box_top(doc)
    result = report(doc, ChamferParameters(target, refs, 1000), trial_limit=1)
    assert result.combined.outcome != 'Succeeded'
    assert len(result.contours) == len(result.edges) == 4
    assert sum(row.outcome == 'Not evaluated' for row in result.edges) == 3
    assert sum(row.outcome == 'Not evaluated' for row in result.contours) == 3
    assert all('limit' in row.detail for row in result.edges if row.outcome == 'Not evaluated')


def test_one_unresolved_reference_does_not_mislabel_other_edges():
    doc, target, _, _, chain = slot_model()
    _, refs = doc.edge_references(chain)
    curved = next(r for r in refs if r.curve_type == 'arc')
    # Shift the entire circular witness rigidly; its ancestry alone cannot resolve the arc.
    def shifted(point):
        return tuple(x + 4 if i == 0 else x for i, x in enumerate(point))
    changed = replace(curved, center=shifted(curved.center), midpoint=shifted(curved.midpoint),
                      endpoints=tuple(shifted(p) for p in curved.endpoints))
    other = next(r for r in refs if r.curve_type == 'line')
    result = report(doc, ChamferParameters(target, (changed, other), .5))
    assert result.combined.outcome == 'Reference unresolved'
    assert sorted(r.outcome for r in result.edges) == ['Not evaluated', 'Reference unresolved']


def test_wall_as_reference_propagates_via_opposite_common_cap_with_or_without_flip():
    from hero_cad.treatment_diagnostics import approved_contour_parameters
    doc, owner, _, _, chain = slot_model()
    lineage = doc.treatment_lineage(owner)
    _, refs = doc.edge_references(chain)
    cap, = set.intersection(*(set(r.neighbors) for r in refs))
    seed = refs[0]
    wall, = (token for token in seed.neighbors if token != cap)
    for flip in (False, True):
        p = ChamferParameters(owner, (seed,), .5, mode='two_distances', distance_b=2.,
                              reference_faces=(wall,), flipped=flip)
        diagnosis = report(doc, p)
        contour, = diagnosis.contours
        assert contour.outcome == 'Succeeded', contour.detail
        expanded = approved_contour_parameters(p, (contour.edges,), doc.solid_shapes[owner], lineage)
        assert expanded.flipped == flip and len(expanded.edges) == 4
        assert all(side != cap and side in ref.neighbors for ref, side in zip(expanded.edges, expanded.reference_faces))
        assert report(doc, expanded).combined.outcome == 'Succeeded'
