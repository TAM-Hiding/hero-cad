"""Build the software acceptance Sun housing using only normal document features.

Run: .venv/bin/python tools/build_sun_housing.py [output-directory]
The output illustrates modeling capability; it is not a qualified physical design.
"""
from __future__ import annotations
import argparse
import json
from math import pi
from pathlib import Path

from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.GeomAbs import GeomAbs_Sphere

from hero_cad.document import Document
from hero_cad.features import BoxParameters
from hero_cad.geometry import volume
from hero_cad.manufacturing_export import export_document
from hero_cad.profiles import regions
from hero_cad.sketch import Arc, Circle, Line, Rectangle

DIMENSIONS = {
    'exterior_diameter_mm': 101.6,
    'wall_thickness_mm': 2.4,
    'split_plane_z_mm': 0.,
    'mounting_plane_z_mm': -12.,
    'pillar_centers_xy_mm': [[-15.,0.],[15.,0.]],
    'pillar_radius_mm': 3.,
    'shaft_diameter_mm': 4.7625,
}


def bounds(shape):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape,box,False,False)
    return box.Get()


def build_sun_housing():
    """Return a parametric housing document and named feature/body identities."""
    # Consume the architecture's mandatory seed box inside the revolution, so
    # Export All contains only the two intended housing parts.
    d = Document(BoxParameters(1,1,1))
    radius = DIMENSIONS['exterior_diameter_mm']/2
    profile_sketch = d.add_sketch('XZ')
    arc = Arc(0,0,radius,-90,180)
    start,end = arc.endpoints
    diameter = Line(*end,*start)
    axis = Line(0,-radius,0,radius,construction=True)
    for entity in (arc,diameter,axis):
        d.add_entity(profile_sketch,entity)
    region, = regions(d.feature(profile_sketch).parameters)
    sphere = d.add_revolve(profile_sketch,region.reference,axis.id,angle=360,
                           operation='join',target_id=d.features[0].id)
    shell = d.add_shell(sphere,DIMENSIONS['wall_thickness_mm'])
    shell_volume = volume(d.solid_shapes[shell])

    split_sketch = d.add_sketch('XY')
    d.add_entity(split_sketch,Rectangle(-60,-60,120,120))
    split_region, = regions(d.feature(split_sketch).parameters)
    halves = d.add_split(shell,split_sketch,split_region.reference,60,direction=1,through=False)
    lower = min(halves,key=lambda identifier:bounds(d.solid_shapes[identifier])[2])
    upper, = (identifier for identifier in halves if identifier != lower)
    split_volume = sum(volume(d.solid_shapes[identifier]) for identifier in halves)

    mounting_plane = d.add_offset_plane('plane:XY',DIMENSIONS['mounting_plane_z_mm'])
    mounting_sketch = d.add_plane_sketch(mounting_plane)
    for x,y in DIMENSIONS['pillar_centers_xy_mm']:
        d.add_entity(mounting_sketch,Circle(x,y,DIMENSIONS['pillar_radius_mm']))
    profiles = tuple(r.reference for r in regions(d.feature(mounting_sketch).parameters))
    targets = [(reference,face) for reference,face,_ in d.surface_targets()
               if reference.parent_id == lower and reference.surface == 'sphere' and not reference.outward]
    if len(targets) != 1:
        raise ValueError('Sun housing requires one uniquely identified inward spherical face on its lower half')
    inner_reference,inner_face = targets[0]
    surface = BRepAdaptor_Surface(inner_face)
    if surface.GetType() != GeomAbs_Sphere or abs(surface.Sphere().Radius()-(radius-DIMENSIONS['wall_thickness_mm'])) > 1e-7:
        raise ValueError('Sun housing acquired an unexpected interior termination surface')
    pillars = d.add_multi_extrusion(mounting_sketch,profiles,operation='join',target_id=lower,
                                    extent='to_face',direction=-1,termination=inner_reference)

    shaft_sketch = d.add_plane_sketch(mounting_plane)
    shaft = Circle(0,0,DIMENSIONS['shaft_diameter_mm']/2)
    d.add_entity(shaft_sketch,shaft)
    housing = d.add_extrusion(shaft_sketch,shaft.id,distance=-60,operation='cut',target_id=pillars)
    metadata = {
        'dimensions':DIMENSIONS,
        'features':{'profile_sketch':profile_sketch,'sphere':sphere,'shell':shell,
                    'split_sketch':split_sketch,'lower_half':lower,'upper_half':upper,
                    'mounting_plane':mounting_plane,'mounting_sketch':mounting_sketch,
                    'pillars':pillars,'shaft_sketch':shaft_sketch,'housing':housing},
        'body_ids':[housing,upper],
        'sphere_volume_mm3':volume(d.solid_shapes[sphere]),
        'analytic_sphere_volume_mm3':4*pi*radius**3/3,
        'shell_volume_mm3':shell_volume,
        'analytic_shell_volume_mm3':4*pi*(radius**3-(radius-DIMENSIONS['wall_thickness_mm'])**3)/3,
        'split_volume_mm3':split_volume,
        'body_volumes_mm3':{identifier:volume(d.solid_shapes[identifier]) for identifier in (housing,upper)},
        'body_bounds_mm':{identifier:bounds(d.solid_shapes[identifier]) for identifier in (housing,upper)},
        'purpose':'Software acceptance model only; no physical product approval or manufacturing clearances.',
    }
    return d,metadata


def write_artifacts(directory):
    directory = Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    document,metadata = build_sun_housing()
    document.save(directory/'sun-housing.hcad')
    names = ('sun-housing-lower','sun-housing-upper')
    for name,identifier in zip(names,metadata['body_ids']):
        export_document(document,directory/f'{name}.stl','stl',body_ids=(identifier,),quality='Fine')
        export_document(document,directory/f'{name}.step','step',body_ids=(identifier,))
    export_document(document,directory/'sun-housing.step','step',body_ids=tuple(metadata['body_ids']))
    (directory/'dimensions-and-validation.json').write_text(json.dumps(metadata,indent=2)+'\n')
    return document,metadata


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',nargs='?',default='artifacts/mobile-housing')
    args = parser.parse_args()
    _,metadata = write_artifacts(args.directory)
    print(json.dumps(metadata,indent=2))
