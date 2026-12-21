"""Spatial and manufacturing checks for the editable inspection-cover example."""
from collections import Counter
from pathlib import Path
import struct

from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_IN, TopAbs_OUT
from OCP.gp import gp_Pnt

from hero_cad.document import Document
from tools.build_sketch_foundations_acceptance import build


def check_cover(shape):
    def state(x, y, z):
        return BRepClass3d_SolidClassifier(shape, gp_Pnt(x, y, z), 1e-7).State()

    # Both through bores and the ordinary straight vent should be open.
    for x, y in ((10, 10), (102, 10), (89, 65)):
        assert state(x, y, 3) == TopAbs_OUT
    # All four three-point arcs and both straight portions of the other path
    # remove material only in the top two millimetres.
    for x, y in ((47, 68), (41, 24), (47, 56), (41, 36), (90, 23), (101, 40)):
        assert state(x, y, 5) == TopAbs_OUT
        assert state(x, y, 3) == TopAbs_IN
    for y in (68, 24, 56, 36):
        x = 47 if y in (68, 56) else 41
        for direction in (-1, 1):
            assert state(x, y + direction*1.49, 5) == TopAbs_OUT
            assert state(x, y + direction*1.51, 5) == TopAbs_IN
    # Flat cap ends at x=88. The other groove has a 1.5 mm round cap at (72,43).
    assert state(87.99, 23, 5) == TopAbs_IN
    assert state(88.01, 23, 5) == TopAbs_OUT
    assert state(72, 41.51, 5) == TopAbs_OUT
    assert state(72, 41.49, 5) == TopAbs_IN


def test_inspection_cover_native_regeneration_and_manufacturing(tmp_path):
    report = build(tmp_path)
    loaded = Document.load(tmp_path/'inspection-cover.hcad')
    check_cover(loaded.solid_shapes[report['identifiers']['cover']])
    assert {loaded.body_name(i) for i in loaded.active_body_ids} == {'Inspection cover', 'Mounting plate'}
    assert len(report['edited_cover_mm3']) == 5
    for body in report['bodies']:
        data = (tmp_path/body['stl']).read_bytes()
        edges = Counter()
        for triangle in struct.iter_unpack('<12fH', data[84:]):
            vertices = triangle[3:6], triangle[6:9], triangle[9:12]
            edges.update(zip(vertices, (*vertices[1:], vertices[0])))
        assert edges and all(n == 1 and edges[b, a] == 1 for (a, b), n in edges.items())


def test_published_cover_opens_and_save_as_preserves_both_paths(tmp_path):
    artifact = Path(__file__).resolve().parents[1]/'artifacts/sketch-foundations/inspection-cover.hcad'
    loaded = Document.load(artifact)
    alternative = tmp_path/'copy.hcad'
    loaded.save(alternative)
    copy = Document.load(alternative)
    assert loaded.features == copy.features
    assert len(copy.active_body_ids) == 2
    assert all(s.valid for s in copy.statuses.values())
    pocket, = (s for s in copy.sketches if s.parameters.path_slots)
    assert {(len(slot.source_ids), slot.width, slot.cap) for slot in pocket.parameters.path_slots} == {
        (4, 3, 'round'), (3, 4, 'flat')}
    check_cover(next(copy.solid_shapes[i] for i in copy.active_body_ids
                     if copy.body_name(i) == 'Inspection cover'))
