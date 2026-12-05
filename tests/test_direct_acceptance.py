"""Manufacturing and saved-pose evidence for the integrated mechanical fixture."""
from math import pi
import pytest
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_SOLID
from hero_cad.face_history import subshapes
from hero_cad.geometry import volume
from tools.build_direct_acceptance import build


def test_mechanical_acceptance_native_poses_and_independent_exports(tmp_path):
    document, report = build(tmp_path)
    assert report['body_count'] == 4
    assert report['checks']['repeated_recalls'] == 24
    assert report['checks']['drift_mm'] < 1e-9
    assert len(report['exports']) == 4
    assert all((tmp_path/name).stat().st_size > 84 for name in report['exports'])
    reader = STEPControl_Reader()
    assert reader.ReadFile(str(tmp_path/'mechanical-positions.step')) == IFSelect_RetDone
    reader.TransferRoots()
    solids = subshapes(reader.OneShape(), TopAbs_SOLID)
    assert len(solids) == 4
    assert all(BRepCheck_Analyzer(solid).IsValid() for solid in solids)
    assert volume(reader.OneShape()) == pytest.approx(14000+2*pi*40*14+1280, abs=1e-7)
    assert len(document.active_body_ids) == 4
