"""Bilateral extents and independent extrusion outputs retain analytic supports."""
from dataclasses import replace
import pytest
from hero_cad.document import Document
from hero_cad.profiles import regions
from hero_cad.sketch import Circle, Rectangle


@pytest.mark.parametrize('plane',['XY','XZ','YZ'])
@pytest.mark.parametrize('mode',['symmetric','two_sides'])
@pytest.mark.parametrize('cap',['start','end'])
def test_bilateral_cap_attachment_tracks_actual_start_and_end(plane,mode,cap,tmp_path):
    d = Document()
    sketch = d.add_sketch(plane)
    d.add_entity(sketch,Circle(0,0,3))
    profile = regions(d.feature(sketch).parameters)[0].reference
    options = dict(extent=mode,**({'distance2':3} if mode == 'two_sides' else {}))
    extrusion = d.add_multi_extrusion(sketch,(profile,),8,**options)
    face = next(face for key,face in d.face_maps[extrusion].items() if key[0] == cap)
    reference = d.face_reference(face)
    attached = d.add_face_sketch(reference)
    frame = d.feature(sketch).parameters.frame
    parameters = d.feature(extrusion).parameters
    offset = parameters.distance_span[cap == 'end']
    expected = tuple(a+offset*b for a,b in zip(frame.origin,frame.normal))
    assert d.feature(attached).parameters.frame.origin == pytest.approx(expected,abs=1e-10)
    entity = Circle(.4,.6,.25)
    d.add_entity(attached,entity)
    old_frame = d.feature(attached).parameters.frame
    new = replace(parameters,distance=12) if mode == 'symmetric' else replace(parameters,distance2=5)
    d.replace_feature(replace(d.feature(extrusion),parameters=new))
    offset = new.distance_span[cap == 'end']
    expected = tuple(a+offset*b for a,b in zip(frame.origin,frame.normal))
    assert d.feature(attached).parameters.frame.origin == pytest.approx(expected,abs=1e-10)
    assert d.feature(attached).parameters.entities == (entity,)
    assert d.statuses[attached].valid
    d.undo()
    assert d.feature(attached).parameters.frame == old_frame
    d.redo()
    path = tmp_path/f'{mode}-{plane}-{cap}.hcad'
    d.save(path)
    loaded = Document.load(path)
    assert loaded.features == d.features
    assert all(status.valid for status in loaded.statuses.values())


@pytest.mark.parametrize('plane',['XY','XZ','YZ'])
def test_bilateral_side_frame_follows_lower_boundary(plane):
    d = Document()
    sketch = d.add_sketch(plane)
    rectangle = Rectangle(0,0,4,3)
    d.add_entity(sketch,rectangle)
    profile = regions(d.feature(sketch).parameters)[0].reference
    extrusion = d.add_multi_extrusion(sketch,(profile,),8,extent='two_sides',distance2=3)
    face = next(face for key,face in d.face_maps[extrusion].items() if key == ('side',rectangle.id,'edge0'))
    attached = d.add_face_sketch(d.face_reference(face))
    before = d.feature(attached).parameters.frame
    feature = d.feature(extrusion)
    d.replace_feature(replace(feature,parameters=replace(feature.parameters,distance2=5)))
    normal = d.feature(sketch).parameters.frame.normal
    assert d.feature(attached).parameters.frame.origin == pytest.approx(tuple(x-2*n for x,n in zip(before.origin,normal)),abs=1e-10)
    assert d.statuses[attached].valid


@pytest.mark.parametrize('plane',['XY','XZ','YZ'])
@pytest.mark.parametrize('cap',['start','end'])
def test_independent_output_cap_uses_its_own_current_root_and_regenerates(plane,cap,tmp_path):
    d = Document()
    sketch = d.add_sketch(plane)
    d.add_entities(sketch,(Circle(-5,0,2),Circle(5,0,1)))
    profiles = tuple(region.reference for region in regions(d.feature(sketch).parameters))
    extrusion = d.add_multi_extrusion(sketch,profiles,8,extent='two_sides',distance2=3)
    part = next(f.id for f in d.features if f.type == 'extrude_part')
    source_key,face = next((key,face) for key,face in d.source_faces[part].items() if key[0] == cap)
    reference = d.face_reference(face)
    assert reference.parent_id == part and reference.support is not None
    attached = d.add_face_sketch(reference)
    d.add_entity(attached,Circle(.2,.2,.1))
    original_frame = d.feature(attached).parameters.frame
    feature = d.feature(extrusion)
    d.replace_feature(replace(feature,parameters=replace(feature.parameters,distance=11,distance2=5)))
    assert all(status.valid for status in d.statuses.values())
    normal = d.feature(sketch).parameters.frame.normal
    change = -2 if cap == 'start' else 3
    expected = tuple(x+change*n for x,n in zip(original_frame.origin,normal))
    assert d.feature(attached).parameters.frame.origin == pytest.approx(expected,abs=1e-10)
    assert part in d.active_body_ids
    path = tmp_path/f'output-{plane}-{cap}.hcad'
    d.save(path)
    loaded = Document.load(path)
    assert loaded.features == d.features
    assert loaded.statuses[attached].valid
