import pytest

from hero_cad.document import Document
from hero_cad.features import BoxParameters, ChamferParameters, FilletParameters
from test_chamfers import bottom_edge


@pytest.mark.parametrize('kind,mode', [('chamfer', 'two_distances'), ('chamfer', 'distance_angle'), ('fillet', None)])
def test_smaller_probes_preserve_intent_and_document(kind, mode):
    doc = Document(BoxParameters())
    owner, edge = bottom_edge(doc)
    if kind == 'fillet':
        p = FilletParameters(owner, (edge,), 100)
    else:
        options = {'distance_b': 30} if mode == 'two_distances' else {'angle': 30}
        p = ChamferParameters(owner, (edge,), 100, mode, reference_faces=(edge.neighbors[0],),
                              flipped=True, **options)
    features, shape = doc.features, doc.solid_shapes[owner]
    trials = doc.probe_edge_treatment_sizes(kind, p)
    assert len(trials) == 2
    for (trial, outcome), scale in zip(trials, (0.5, 0.1)):
        assert trial.edges == p.edges
        if mode:
            assert trial.reference_faces == p.reference_faces and trial.flipped
            assert trial.distance == p.distance * scale
            assert trial.angle == p.angle
            if p.distance_b is not None:
                assert trial.distance_b == p.distance_b * scale
        else:
            assert trial.radius == p.radius * scale
        assert outcome
    assert trials[-1][1] == 'Valid solid'
    assert doc.features is features and doc.solid_shapes[owner] is shape
