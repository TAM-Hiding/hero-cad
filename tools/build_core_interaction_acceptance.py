"""Illustrative machine slide built from exact acquisition and independent copies."""
import argparse
from dataclasses import replace
import json
from math import cos, sin, radians, pi
from pathlib import Path

from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.STEPControl import STEPControl_Reader
from OCP.IFSelect import IFSelect_RetDone
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopoDS import TopoDS

from hero_cad.booleans import bounds
from hero_cad.document import Document
from hero_cad.face_history import subshapes
from hero_cad.geometry import compound, volume
from hero_cad.inference_preferences import DEFAULTS
from hero_cad.manufacturing_export import export_document, export_separate_bodies
from hero_cad.profiles import regions
from hero_cad.sketch import Circle, FaceReference, Line, Rectangle
from hero_cad.sketch_copy import translated_entities
from hero_cad.transforms import current_body
from hero_cad.ui.model_references import model_references
from hero_cad.ui.snapping import snap_point


def model():
    document = Document()
    source = document.add_sketch('XY')
    base_profile = Rectangle(-50, 10.3, 100, 50)
    document.add_entity(source, base_profile)
    base = document.add_extrusion(source, base_profile.id, distance=4)
    document.set_body_name(base, 'Slide Base')
    reference_sketch = document.add_sketch('XY')
    angled = Rectangle(70, 10.3, 30, 10, angle=30)
    document.add_entity(reference_sketch, angled)
    rail = document.add_extrusion(reference_sketch, angled.id, distance=4)
    document.set_body_name(rail, 'Angled Reference Rail')

    sid = document.add_face_sketch(FaceReference(base, 'end'))
    frame = document.feature(sid).parameters.frame
    scene = compound(tuple(document.solid_shapes[i] for i in document.active_body_ids))
    refs = model_references([TopoDS.Edge_s(edge) for edge in subshapes(scene, TopAbs_EDGE)], frame)
    def acquire(point, *, grid=True, anchor=None):
        project = lambda p: (20*p[0], 20*p[1])
        return snap_point(point, project(point), project, 2., grid=grid, origin=False,
                          model=refs, anchor=anchor, angle_options=DEFAULTS)

    grid_points = [acquire((x+.08, 10.32)) for x in (8., 16., 24.)]
    assert all(abs(p.point[0]-x) < 1e-12 and abs(p.point[1]-10.3) < 1e-12
               and p.relations == ('GRID',) for p, x in zip(grid_points, (8.,16.,24.)))
    continuous = acquire((8.08, 10.32), grid=False)
    assert abs(continuous.point[1]-10.3) < 1e-12 and abs(continuous.point[0]-8.08) < 1e-12
    vertical = acquire((8.08,10.32), anchor=(8.,20.3))
    assert vertical.angle.kind == 'VERTICAL' and max(abs(a-b) for a,b in zip(vertical.point,(8.,10.3))) < 1e-12
    origin = angled.points[0]
    normal = (-sin(radians(30)), cos(radians(30)))
    perpendicular = acquire((origin[0]+10*normal[0]+.03,
                             origin[1]+10*normal[1]), grid=False, anchor=origin)
    assert perpendicular.angle.kind == 'PERPENDICULAR'
    vector = tuple(perpendicular.point[i]-origin[i] for i in range(2))
    edge = tuple(angled.points[1][i]-origin[i] for i in range(2))
    error = abs(sum(a*b for a,b in zip(vector,edge)))
    assert error < 1e-10
    guides = (Line(*grid_points[0].point, *vertical.angle.anchor, construction=True),
              Line(*origin, *perpendicular.point, construction=True))
    group = (Circle(-25, 30.3, 4), Circle(-25, 30.3, 2),
             Line(-30,30.3,-20,30.3, construction=True))
    copied = translated_entities(group, 50., 0.)
    document.add_entities(sid, (*group, *copied, *guides))
    rings = tuple(region.reference for region in regions(document.feature(sid).parameters)
                  if region.hole_ids)
    assert len(rings) == 2
    before = document.active_body_ids
    document.add_multi_extrusion(sid, rings, distance=8)
    supports = sorted(document.active_body_ids-before, key=lambda i: bounds(document.solid_shapes[i])[0])
    for identifier, name in zip(supports, ('Left Bearing Support', 'Copied Bearing Support')):
        document.set_body_name(identifier, name)

    plane = document.add_offset_plane('plane:XY', 4)
    slide_sketch = document.add_plane_sketch(plane)
    slide = Rectangle(-10, 42.3, 20, 12)
    document.add_entity(slide_sketch, slide)
    carriage = document.add_extrusion(slide_sketch, slide.id, distance=8)
    document.set_body_name(carriage, 'Sliding Carriage')
    owner = document.body_identity(carriage)
    installed = document.set_saved_position(owner, 'Installed')
    pose = document.body_pose(carriage)
    document.transform_body(owner, pose.translated((0, 10, 0)))
    document.set_saved_position(owner, 'Travel End')
    document.transform_body(owner, pose.translated((0, 0, 25)).rotated('Z', 30))
    document.set_saved_position(owner, 'Service')
    document.recall_saved_position(owner, installed)
    report = dict(
        dimensions_mm=dict(base=[100,50,4], base_corner=[-50,10.3],
                           angled_rail=[30,10,4], rail_corner=[70,10.3], rail_angle_degrees=30,
                           support_radii=[4,2], support_centers=[[-25,30.3],[25,30.3]],
                           support_height=8, carriage=[20,12,8], carriage_plane_z=4),
        acquisition=dict(grid_edge_points=[p.point for p in grid_points],
                         continuous_edge_point=continuous.point,
                         vertical_edge_point=vertical.point,
                         angled_perpendicular_endpoint=perpendicular.point,
                         perpendicular_dot_error_mm2=error),
        copy=dict(local_translation=[50,0], source_ids=[e.id for e in group],
                  pasted_ids=[e.id for e in copied], construction_preserved=True,
                  associative=False),
        identifiers=dict(base=base, base_sketch=source, base_profile=base_profile.id,
                         copied_sketch=sid, carriage_owner=owner, installed=installed))
    return document, report


def build(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    document, report = model()
    expected = {'Slide Base':100*50*4, 'Angled Reference Rail':30*10*4,
                'Left Bearing Support':pi*(4**2-2**2)*8,
                'Copied Bearing Support':pi*(4**2-2**2)*8, 'Sliding Carriage':20*12*8}
    assert len(document.active_body_ids) == 5
    bodies = []
    for identifier in document.active_body_ids:
        shape = document.solid_shapes[identifier]
        assert BRepCheck_Analyzer(shape).IsValid()
        actual = volume(shape)
        assert abs(actual-expected[document.body_name(identifier)]) < 1e-7
        bodies.append(dict(id=identifier, name=document.body_name(identifier),
                           volume_mm3=actual, bounds_mm=bounds(shape)))
    metadata = report['identifiers']
    saved = document.features
    base = document.feature(metadata['base'])
    document.replace_feature(replace(base, parameters=replace(base.parameters,distance=4.5)))
    assert all(status.valid for status in document.statuses.values())
    document.undo()
    assert document.features == saved
    document.redo()
    assert all(status.valid for status in document.statuses.values())
    document.undo()
    assert document.features == saved
    native = destination/'cooperative-machine-slide.hcad'
    document.save(native)
    loaded = Document.load(native)
    assert loaded.features == saved and len(loaded.active_body_ids) == 5
    assert all(BRepCheck_Analyzer(s).IsValid() for s in loaded.solid_shapes.values())
    step = destination/'cooperative-machine-slide.step'
    export_document(loaded, step, 'step')
    reader = STEPControl_Reader()
    assert reader.ReadFile(str(step)) == IFSelect_RetDone
    assert reader.TransferRoots() and BRepCheck_Analyzer(reader.OneShape()).IsValid()
    assert abs(volume(reader.OneShape())-sum(expected.values())) < 1e-5
    exports = export_separate_bodies(loaded, destination, 'stl', body_ids=loaded.active_body_ids, quality='Fine')
    report.update(purpose='Illustrative software acceptance model, not a qualified machine design.',
                  body_count=5, bodies=sorted(bodies,key=lambda row:row['name']),
                  checks=dict(analytic_acquisition=True, exact_geometry=True,
                              independent_copies=True, construction_excluded=True,
                              kernel_valid=True, analytical_volumes=True, native_reopen=True,
                              upstream_edit_regeneration=True, undo_redo=True,
                              step_readback=True, validated_individual_stl=True),
                  exports=[p.name for p in exports])
    (destination/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    return loaded, report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path)
    args = parser.parse_args()
    _, result = build(args.destination)
    print(json.dumps(dict(body_count=result['body_count'],checks=result['checks'])))
