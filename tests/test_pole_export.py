from hero_cad.features import BoxParameters
"""Removing zero-area sphere-pole facets must not weaken export validation."""
import struct
import pytest
from hero_cad.manufacturing_export import _STL_FACET,_remove_collapsed_pole_facets,_validate_stl


@pytest.mark.parametrize('normal,vertices',[
    ((0,0,-1),((0,0,0),(1,0,0),(0,1,0))),  # finite area, reversed normal
    ((float('nan'),0,0),((0,0,0),(0,0,0),(0,1,0))),  # malformed collapsed facet
])
def test_pole_filter_retains_and_strictly_rejects_invalid_facets(tmp_path,normal,vertices):
    path = tmp_path/'invalid.stl'
    facet = _STL_FACET.pack(*normal,*(x for point in vertices for x in point),0)
    original = bytes(80)+struct.pack('<I',1)+facet
    path.write_bytes(original)
    assert _remove_collapsed_pole_facets(path,[1]) == [1]
    assert path.read_bytes() == original
    with pytest.raises(ValueError,match='precision|inverted'):
        _validate_stl(path,[1])


def test_partial_float32_feature_collapse_is_rejected_atomically(tmp_path):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox,BRepPrimAPI_MakeCylinder
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.gp import gp_Pnt,gp_Ax2,gp_Dir
    from hero_cad.document import Document
    from hero_cad.booleans import one_solid
    from hero_cad.manufacturing_export import export_document
    box = BRepPrimAPI_MakeBox(gp_Pnt(0,0,999950),20,20,20).Shape()
    boss = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(10,10,999970),gp_Dir(0,0,1)),2,.01).Shape()
    shape = one_solid(BRepAlgoAPI_Fuse(box,boss).Shape())
    d = Document(BoxParameters())
    d.solid_shapes[d.features[0].id] = shape
    destination = tmp_path/'thin-feature.stl'
    destination.write_bytes(b'previous export')
    with pytest.raises(ValueError,match='precision'):
        export_document(d,destination,'stl')
    assert destination.read_bytes() == b'previous export'
