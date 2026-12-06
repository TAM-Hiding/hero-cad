"""Real shell history with two analytically identical cylindrical support classes."""
from math import pi

import pytest
from OCP.BRepCheck import BRepCheck_Analyzer

from hero_cad.booleans import bounds
from hero_cad.chamfers import face_perimeter
from hero_cad.document import Document
from hero_cad.features import BoxParameters
from hero_cad.geometry import volume
from hero_cad.sketch import Circle


def test_upper_rims_of_repeated_bores_survive_native_shell_and_reopen(tmp_path):
    document = Document(BoxParameters(60, 32, 18))
    target = document.features[0].id
    owner = document.body_identity(target)
    for x in (15, 45):
        sketch = document.add_sketch('XY')
        bore = Circle(x, 16, 4)
        document.add_entity(sketch, bore)
        target = document.add_extrusion(sketch, bore.id, distance=18, operation='cut', target_id=target)
    shell = document.add_shell(target, 1.5)
    lineage = document.face_lineages[shell]
    top, = (face for face, _ in lineage if bounds(face)[4:] == pytest.approx((18, 18)))
    rims = face_perimeter(top, lineage, 'inner')
    assert len(rims) == 2
    shell_id, references = document.edge_references(rims)
    assert shell_id == shell and all(ref.curve_type == 'circle' for ref in references)
    distance = .35
    expected = volume(document.solid_shapes[shell]) - 2*pi*(4*distance**2 + distance**3/3)
    feature = document.add_chamfer(shell, references, distance)
    path = tmp_path/'two-bore-shell.hcad'
    document.save(path)
    reopened = Document.load(path)
    assert reopened.features == document.features
    assert reopened.body_identity(feature) == owner and reopened.active_body_ids == {feature}
    shape = reopened.solid_shapes[feature]
    assert BRepCheck_Analyzer(shape).IsValid()
    assert volume(shape) == pytest.approx(expected, abs=1e-7, rel=0)
