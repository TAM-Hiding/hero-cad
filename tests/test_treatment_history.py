"""Native treatment definitions retain the operator's dimensions and target body."""
from copy import deepcopy
from dataclasses import replace
from math import pi

import pytest
from OCP.BRep import BRep_Tool
from OCP.TopAbs import TopAbs_VERTEX
from OCP.TopoDS import TopoDS

from hero_cad.chamfers import edge_sort_key
from hero_cad.document import Document
from hero_cad.face_history import subshapes
from hero_cad.features import BoxParameters, ChamferParameters, FeatureError
from hero_cad.geometry import volume
from hero_cad.history_inspection import feature_history_text
from hero_cad.persistence import deserialize, serialize
from hero_cad.sketch import decode_face_origin
from test_chamfers import bottom_edge


def cross_section(document, identifier):
    face = document.source_faces[identifier][('bevel', None, None)]
    points = [BRep_Tool.Pnt_s(TopoDS.Vertex_s(v)) for v in subshapes(face, TopAbs_VERTEX)]
    return sorted((round(p.X(), 7), round(p.Z(), 7)) for p in points if abs(p.Y()) < 1e-8)


def test_oriented_native_regeneration_flip_and_edit(tmp_path):
    doc = Document(BoxParameters())
    target, edge = bottom_edge(doc)
    reference = next(face for face in edge.neighbors if decode_face_origin(face[0])[1] == '-Z')
    identifier = doc.add_chamfer(target, edge, 2, mode='two_distances', distance_b=10,
                                 reference_faces=(reference,))
    assert cross_section(doc, identifier) == [(0, 10), (2, 0)]
    feature = doc.feature(identifier)
    doc.replace_feature(replace(feature, parameters=replace(feature.parameters, flipped=True)))
    assert cross_section(doc, identifier) == [(0, 2), (10, 0)]
    path = tmp_path / 'oriented.hcad'
    doc.save(path)
    reopened = Document.load(path)
    assert reopened.features == doc.features
    assert cross_section(reopened, identifier) == [(0, 2), (10, 0)]
    reopened.set_box(BoxParameters(depth=44))
    assert cross_section(reopened, identifier) == [(0, 2), (10, 0)]
    feature = reopened.feature(identifier)
    angle = replace(feature.parameters, mode='distance_angle', distance_b=None, angle=45)
    reopened.replace_feature(replace(feature, parameters=angle))
    assert cross_section(reopened, identifier) == [(0, 2), (2, 0)]
    assert '45°' in feature_history_text(reopened, identifier)
    assert deserialize(serialize(reopened.features)) == reopened.features


def test_fillet_ownership_atomic_failure_and_native_roundtrip(tmp_path):
    doc = Document(BoxParameters())
    target, edge = bottom_edge(doc)
    doc.set_body_name(target, 'Enclosure')
    doc.set_body_visibility(target, False)
    position = doc.set_saved_position(target, 'Assembly')
    identifier = doc.add_fillet(target, edge, 3)
    feature = doc.feature(identifier)
    assert doc.active_body_ids == {identifier}
    assert doc.body_identity(identifier) == target
    assert doc.body_name(identifier) == 'Enclosure' and not doc.body_visible(identifier)
    assert doc.saved_positions(identifier)[0].id == position
    assert volume(doc.shape) == pytest.approx(24000 - 30*9*(1-pi/4))
    shape = doc.shape
    with pytest.raises(FeatureError):
        doc.replace_feature(replace(feature, parameters=replace(feature.parameters, radius=100)))
    assert doc.shape is shape and doc.feature(identifier) == feature
    doc.undo()
    assert doc.active_body_ids == {target}
    doc.redo()
    doc.save(tmp_path / 'fillet.hcad')
    reopened = Document.load(doc.path)
    assert reopened.features == doc.features
    assert reopened.statuses[identifier].valid
    assert reopened.saved_positions(identifier)[0].id == position
    assert 'Constant radius: 3 mm' in feature_history_text(reopened, identifier)
    reopened.replace_feature(replace(feature, parameters=replace(feature.parameters, radius=4)))
    assert volume(reopened.shape) == pytest.approx(24000 - 30*16*(1-pi/4))


def test_strict_native_treatment_fields_and_orientation_order():
    from OCP.TopAbs import TopAbs_EDGE
    doc = Document(BoxParameters())
    owner = doc.features[0].id
    edges = tuple(sorted((doc.edge_reference(e)[1] for e in subshapes(doc.shape, TopAbs_EDGE)),
                         key=edge_sort_key, reverse=True))[:2]
    faces = tuple(e.neighbors[-1] for e in edges)
    params = ChamferParameters(owner, edges, 2, 'two_distances', 10, reference_faces=faces)
    assert dict(zip(params.edges, params.reference_faces)) == dict(zip(edges, faces))
    target, edge = bottom_edge(doc)
    doc.add_chamfer(target, edge, 2, mode='two_distances', distance_b=10, reference_faces=(edge.neighbors[0],))
    payload = serialize(doc.features)
    assert payload['version'] == 21
    for change in ({'angle': 45}, {'reference_faces': []}, {'flipped': 1}, {'distance_b': -1}):
        broken = deepcopy(payload)
        broken['features'][-1]['parameters'].update(change)
        with pytest.raises(ValueError):
            deserialize(broken)
    payload['version'] = 20
    with pytest.raises(ValueError):
        deserialize(payload)
