"""Integrated exact housing workflow; the artifact is not a physical design approval."""
from dataclasses import replace
from math import pi,sqrt
from struct import unpack
import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_IN,TopAbs_OUT
from OCP.gp import gp_Pnt
from hero_cad.document import Document
from hero_cad.geometry import volume
from hero_cad.manufacturing_export import export_document
import importlib.util
from pathlib import Path
_spec = importlib.util.spec_from_file_location('sun_housing_generator',Path(__file__).resolve().parents[1]/'tools'/'build_sun_housing.py')
_generator = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_generator)
DIMENSIONS,bounds,build_sun_housing = _generator.DIMENSIONS,_generator.bounds,_generator.build_sun_housing


def state(shape,point):
    return BRepClass3d_SolidClassifier(shape,gp_Pnt(*point),1e-7).State()


@pytest.fixture(scope='module')
def sun(tmp_path_factory):
    document,metadata = build_sun_housing()
    directory = tmp_path_factory.mktemp('sun-housing')
    path = directory/'sun.hcad'
    document.save(path)
    return document,metadata,path


def test_sun_analytical_volumes_split_conservation_and_exact_envelope(sun):
    d,m,_ = sun
    assert all(status.valid for status in d.statuses.values())
    assert m['sphere_volume_mm3'] == pytest.approx(m['analytic_sphere_volume_mm3'],rel=1e-9)
    assert m['shell_volume_mm3'] == pytest.approx(m['analytic_shell_volume_mm3'],rel=1e-9)
    assert m['split_volume_mm3'] == pytest.approx(m['shell_volume_mm3'],rel=1e-9)
    expected_active = {identifier for identifier in d.active_body_ids if d.feature(identifier).type != 'box'}
    assert expected_active == set(m['body_ids'])
    assert d.active_body_ids == frozenset(m['body_ids'])
    sphere = d.solid_shapes[m['features']['sphere']]
    for identifier in m['body_ids']:
        body = d.solid_shapes[identifier]
        assert BRepCheck_Analyzer(body).IsValid()
        assert volume(body)>0
        excess = BRepAlgoAPI_Cut(body,sphere)
        assert excess.IsDone()
        assert volume(excess.Shape()) == pytest.approx(0,abs=1e-6)
    lower,upper = (d.solid_shapes[identifier] for identifier in m['body_ids'])
    assert bounds(lower)[5] == pytest.approx(0,abs=1e-6)
    assert bounds(upper)[2] == pytest.approx(0,abs=1e-6)
    # The axial bore removes the sphere's pole; its circular rim is now the
    # lowest material, at the exact sphere/cylinder intersection.
    lowest = -sqrt(50.8**2-(DIMENSIONS['shaft_diameter_mm']/2)**2)
    assert bounds(lower)[2] == pytest.approx(lowest,abs=1e-6)
    assert bounds(upper)[5] == pytest.approx(50.8,abs=1e-6)


def test_sun_pillars_are_connected_cavity_survives_and_shaft_is_open(sun):
    d,m,_ = sun
    lower,upper = (d.solid_shapes[identifier] for identifier in m['body_ids'])
    assert state(lower,(0,0,-20)) == TopAbs_OUT
    assert state(upper,(0,0,20)) == TopAbs_OUT
    assert state(lower,(0,0,-49)) == TopAbs_OUT  # Representative shaft bore.
    # Both mounting posts are material, each joined into one valid lower solid.
    for x,y in DIMENSIONS['pillar_centers_xy_mm']:
        assert state(lower,(x,y,-30)) == TopAbs_IN
    # A point between the exact inner/outer sphere radii remains wall material.
    z = -sqrt((50.8-1.2)**2-10**2)
    assert state(lower,(10,0,z)) == TopAbs_IN
    assert d.feature(m['features']['mounting_sketch']).parameters.frame.origin == (0,0,-12)


def test_sun_native_reopen_offset_edit_undo_and_redo(sun):
    original,m,path = sun
    d = Document.load(path)
    assert d.features == original.features
    assert all(status.valid for status in d.statuses.values())
    body_id = m['features']['housing']
    before = volume(d.solid_shapes[body_id])
    plane = d.feature(m['features']['mounting_plane'])
    d.replace_feature(replace(plane,parameters=replace(plane.parameters,offset=-11)))
    assert all(status.valid for status in d.statuses.values())
    assert volume(d.solid_shapes[body_id])-before == pytest.approx(2*pi*3**2,rel=1e-7)
    d.undo()
    assert d.features == original.features
    assert volume(d.solid_shapes[body_id]) == pytest.approx(before,rel=1e-10)
    d.redo()
    assert d.feature(plane.id).parameters.offset == -11
    assert volume(d.solid_shapes[body_id])-before == pytest.approx(2*pi*3**2,rel=1e-7)
    updated = path.parent/'sun-edited.hcad'
    d.save(updated)
    reopened = Document.load(updated)
    assert reopened.features == d.features
    assert volume(reopened.solid_shapes[body_id]) == pytest.approx(volume(d.solid_shapes[body_id]),rel=1e-10)


def test_sun_individual_manufacturing_exports(sun):
    d,m,path = sun
    for i,identifier in enumerate(m['body_ids']):
        stl = export_document(d,path.parent/f'part-{i}.stl','stl',body_ids=(identifier,),quality='Fine')
        data = stl.read_bytes()
        facets, = unpack('<I',data[80:84])
        assert facets>0 and len(data) == 84+50*facets
        step = export_document(d,path.parent/f'part-{i}.step','step',body_ids=(identifier,))
        reader = STEPControl_Reader()
        assert reader.ReadFile(str(step)) == IFSelect_RetDone
        assert reader.TransferRoots() == 1
        exported = reader.OneShape()
        assert BRepCheck_Analyzer(exported).IsValid()
        assert volume(exported) == pytest.approx(volume(d.solid_shapes[identifier]),rel=1e-8)
    combined = export_document(d,path.parent/'housing.step','step',body_ids=tuple(m['body_ids']))
    reader = STEPControl_Reader()
    assert reader.ReadFile(str(combined)) == IFSelect_RetDone
    assert reader.TransferRoots() == 2
    assert volume(reader.OneShape()) == pytest.approx(sum(volume(d.solid_shapes[i]) for i in m['body_ids']),rel=1e-8)
