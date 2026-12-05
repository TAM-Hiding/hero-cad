"""Exact multi-body placement fixture, native round trip and validated exports."""
import argparse
import json
from math import pi
from pathlib import Path

from OCP.BRepCheck import BRepCheck_Analyzer
from hero_cad.booleans import bounds
from hero_cad.document import Document
from hero_cad.geometry import volume
from hero_cad.manufacturing_export import export_document, export_separate_bodies
from hero_cad.persistence import serialize
from hero_cad.profiles import regions
from hero_cad.sketch import Circle, Rectangle
from hero_cad.transforms import current_body


def model():
    document = Document()
    base_sketch = document.add_sketch('XY')
    plate = Rectangle(-35, -25, 70, 50)
    document.add_entity(base_sketch, plate)
    base = document.add_extrusion(base_sketch, plate.id, distance=4, extent='symmetric')
    document.set_body_name(base, 'Base Plate')
    plane = document.add_offset_plane('plane:XY', 10)
    support_sketch = document.add_plane_sketch(plane)
    document.add_entities(support_sketch, tuple(Circle(x, 0, radius)
        for x in (-20, 20) for radius in (7, 3)))
    rings = tuple(region.reference for region in regions(document.feature(support_sketch).parameters)
                  if region.hole_ids)
    assert len(rings) == 2
    document.add_multi_extrusion(support_sketch, rings, distance=10, extent='two_sides', distance2=4)
    supports = sorted(document.active_body_ids-{base}, key=lambda i: bounds(document.solid_shapes[i])[0])
    for identifier, name in zip(supports, ('Left Bearing Support', 'Right Bearing Support')):
        document.set_body_name(identifier, name)
    slide_plane = document.add_offset_plane('plane:XY', 4)
    slide_sketch = document.add_plane_sketch(slide_plane)
    slide = Rectangle(-8, -4, 16, 8)
    document.add_entity(slide_sketch, slide)
    carriage = document.add_extrusion(slide_sketch, slide.id, distance=10)
    document.set_body_name(carriage, 'Sliding Carriage')
    owner = document.body_identity(carriage)
    initial = document.body_pose(owner)
    installed = document.set_saved_position(owner, 'Installed')
    poses = [('Disengaged', initial.translated((0., 12., 0.))),
             ('Maximum travel', initial.translated((0., 24., 0.))),
             ('Service position', initial.translated((0., 0., 30.)).rotated('Z', 30))]
    for name, pose in poses:
        document.transform_body(owner, pose)
        document.set_saved_position(owner, name)
    document.recall_saved_position(owner, installed)
    return document, dict(base=base, supports=supports, carriage_owner=owner,
                          installed=installed, support_sketch=support_sketch,
                          initial_pose=initial)


def validate(document, metadata):
    assert len(document.active_body_ids) == 4
    assert all(status.valid for status in document.statuses.values())
    initial = metadata['initial_pose']
    owner = metadata['carriage_owner']
    def pose():
        return document.body_pose(current_body(document, owner))
    original_bounds = bounds(document.solid_shapes[current_body(document, owner)])
    snapshots = document.features, tuple(document._undo), tuple(document._redo)
    expected = {'Base Plate': 70*50*4, 'Left Bearing Support': pi*(7**2-3**2)*14,
                'Right Bearing Support': pi*(7**2-3**2)*14, 'Sliding Carriage':16*8*10}
    rows = []
    for identifier in document.active_body_ids:
        shape = document.solid_shapes[identifier]
        assert BRepCheck_Analyzer(shape).IsValid()
        actual = volume(shape)
        assert abs(actual-expected[document.body_name(identifier)]) < 1e-7
        rows.append(dict(id=identifier, owner=document.body_identity(identifier),
                         name=document.body_name(identifier), volume_mm3=actual,
                         bounds_mm=bounds(shape)))
    positions = document.saved_positions(owner)
    assert [position.name for position in positions] == ['Installed','Disengaged','Maximum travel','Service position']
    for _ in range(6):
        for position in positions:
            previous = pose()
            before = document.features
            identifier = document.recall_saved_position(owner, position.id)
            assert pose() == position.pose
            if before != document.features:
                document.undo(); assert pose() == previous
                document.redo(); assert pose() == position.pose
            assert all(status.valid for status in document.statuses.values())
    document.recall_saved_position(owner, metadata['installed'])
    assert pose() == initial
    final_bounds = bounds(document.solid_shapes[current_body(document, owner)])
    drift = max(abs(a-b) for a,b in zip(original_bounds, final_bounds))
    assert drift < 1e-9
    metadata['measured_drift_mm'] = drift
    # Restore the acceptance history after exercising repeated recall/recovery.
    restored = Document(features=snapshots[0])
    assert serialize(restored.features) == serialize(snapshots[0])
    return restored, rows


def build(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    document, metadata = model()
    document, rows = validate(document, metadata)
    native = destination/'mechanical-positions.hcad'
    document.save(native)
    loaded = Document.load(native)
    assert loaded.features == document.features
    assert len(loaded.active_body_ids) == 4
    assert all(BRepCheck_Analyzer(loaded.solid_shapes[i]).IsValid() for i in loaded.active_body_ids)
    export_document(loaded, destination/'mechanical-positions.step', 'step')
    exports = export_separate_bodies(loaded, destination, 'stl', body_ids=loaded.active_body_ids, quality='Fine')
    report = dict(purpose='Illustrative software acceptance model, not a validated mechanical assembly.',
                  dimensions_mm=dict(base=[70,50,4], support_radii=[7,3], support_x=[-20,20],
                                     support_plane_z=10, support_positive_depth=10, support_negative_depth=4,
                                     carriage=[16,8,10], carriage_plane_z=4),
                  conventions=dict(symmetric='Stored distance is total thickness; equal half amounts.',
                                   two_sides='distance is +normal amount; distance2 is -normal amount.',
                                   saved_poses='Absolute world translation and unit quaternion w,x,y,z; no assembly constraints.'),
                  body_count=4, bodies=sorted(rows,key=lambda r:r['name']),
                  saved_positions=[dict(id=p.id,name=p.name,translation=p.pose.translation,quaternion=p.pose.rotation)
                                   for p in loaded.saved_positions(metadata['carriage_owner'])],
                  checks=dict(native_reopen=True,kernel_valid=True,analytic_volumes=True,
                              repeated_recalls=24,undo_redo=True,drift_mm=metadata['measured_drift_mm'],validated_step=True,validated_individual_stl=True),
                  exports=[str(path.name) for path in exports])
    (destination/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    return document, report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path)
    document, report = build(parser.parse_args().destination)
    print(json.dumps(dict(body_count=report['body_count'],checks=report['checks'])))
