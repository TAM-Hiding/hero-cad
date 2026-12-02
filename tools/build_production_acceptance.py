"""Build and verify the illustrative sketch-first production acceptance model."""
from dataclasses import replace
import json
from pathlib import Path
import tempfile

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Plane
from OCP.TopAbs import TopAbs_FACE, TopAbs_IN
from OCP.TopoDS import TopoDS

from hero_cad.attachments import point_state
from hero_cad.booleans import bounds
from hero_cad.document import Document
from hero_cad.face_history import subshapes
from hero_cad.geometry import volume
from hero_cad.manufacturing_export import export_document, export_separate_bodies
from hero_cad.profiles import regions
from hero_cad.sketch import Rectangle
from tools.benchmark_production import build_models


def build(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='hero-production-acceptance-') as directory:
        paths = build_models(directory, dependent=True)
        document = Document.load(paths['dependent'])
    assert not any(f.type == 'box' for f in document.features)
    bodies = sorted(document.active_body_ids, key=document.body_name)
    identities = {document.body_name(i): document.body_identity(i) for i in bodies}
    lower = next(i for i in bodies if document.body_name(i) == 'Lower Housing')
    faces = [TopoDS.Face_s(f) for f in subshapes(document.solid_shapes[lower], TopAbs_FACE)
             if BRepAdaptor_Surface(TopoDS.Face_s(f)).GetType() == GeomAbs_Plane]
    face = faces[0]
    surface = BRepAdaptor_Surface(face)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    point = next(p for a in range(33) for b in range(33)
                 if point_state(face, p := surface.Value(u0+(u1-u0)*(a+.5)/33,
                                                         v0+(v1-v0)*(b+.5)/33).Coord()) == TopAbs_IN)
    sketch = document.add_face_sketch(document.face_reference(face, point=point))
    rectangle = Rectangle(3, 3, 6, 4, 17, construction=True)
    document.add_entity(sketch, rectangle)
    before_volume = volume(document.shape)
    assert not regions(document.feature(sketch).parameters)
    document.update_entity(sketch, replace(rectangle, construction=False))
    assert len(regions(document.feature(sketch).parameters)) == 1
    document.update_entity(sketch, rectangle)
    assert not regions(document.feature(sketch).parameters)
    document.undo()
    assert not document.feature(sketch).parameters.entities[0].construction
    document.redo()
    assert document.feature(sketch).parameters.entities == (rectangle,)
    assert volume(document.shape) == before_volume

    shell = next(f for f in document.features if f.type == 'shell')
    document.replace_feature(replace(shell, parameters=replace(shell.parameters, thickness=2.5)))
    assert all(s.valid for s in document.statuses.values())
    edited_volume = volume(document.shape)
    assert edited_volume > before_volume
    assert {document.body_name(i): document.body_identity(i) for i in document.active_body_ids} == identities
    document.undo()
    assert volume(document.shape) == before_volume
    document.redo()
    assert volume(document.shape) == edited_volume
    document.undo()

    # Persistent visibility changes are metadata, not manufacturing changes.
    document.set_body_visibility((lower,), False)
    assert lower not in document.visible_body_ids
    assert volume(document.shape) == before_volume
    document.set_body_visibility((lower,), True)
    path = document.save(destination/'production-housing.hcad')
    reopened = Document.load(document.path)
    assert reopened.features == document.features
    assert reopened.statuses[sketch].valid
    assert volume(reopened.shape) == before_volume
    assert len(reopened.active_body_ids) == 2
    assert all(BRepCheck_Analyzer(reopened.solid_shapes[i]).IsValid() for i in reopened.active_body_ids)
    combined = export_document(reopened, destination/'production-housing.step', 'step')
    separate = export_separate_bodies(reopened, destination, 'stl', body_ids=reopened.active_body_ids)
    report = {
        'purpose': 'Illustrative software acceptance fixture; not a qualified fabrication design.',
        'features': len(reopened.features),
        'sketches': sum(f.type == 'sketch' for f in reopened.features),
        'seed_box': False,
        'wall_thickness_mm': shell.parameters.thickness,
        'upstream_edit_verified_mm': 2.5,
        'material_volume_mm3': before_volume,
        'edited_material_volume_mm3': edited_volume,
        'face_attached_sketch_id': sketch,
        'construction_rectangle': {'width': 6, 'height': 4, 'angle_degrees': 17},
        'bodies': [{'name': reopened.body_name(i), 'logical_id': reopened.body_identity(i),
                    'evaluated_feature_id': i, 'volume_mm3': volume(reopened.solid_shapes[i]),
                    'bounds_mm': bounds(reopened.solid_shapes[i])}
                   for i in sorted(reopened.active_body_ids, key=reopened.body_name)],
        'exports': [combined.name, *(p.name for p in separate)],
        'verified': ['native reopen', 'current planar face attachment', 'construction conversion',
                     'upstream shell edit and dependent regeneration', 'undo/redo',
                     'stable logical names and identities', 'visibility preserves geometry',
                     'valid solids', 'combined STEP readback', 'individual STL manifold/volume checks'],
        'not_verified': ['operator workstation interaction', 'manufacturing fitness'],
    }
    (destination/'acceptance.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    print(json.dumps(build(parser.parse_args().destination), indent=2))
