"""Sketch directly on currently evaluated housing and Boolean planar faces."""
from pathlib import Path
import json
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Plane
from OCP.BRepTools import BRepTools
from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS
from hero_cad.document import Document
from hero_cad.features import BoxParameters
from hero_cad.sketch import Circle,Line,Rectangle
from hero_cad.profiles import regions
from hero_cad.face_history import subshapes
from hero_cad.attachments import point_state
from OCP.TopAbs import TopAbs_IN


def housing_case(kind):
    if kind.startswith('sun_'):
        directory=Path(__file__).resolve().parents[1]/'artifacts/mobile-housing'
        document=Document.load(directory/'sun-housing.hcad')
        metadata=json.loads((directory/'dimensions-and-validation.json').read_text())
        return document,metadata['body_ids'][0 if kind=='sun_lower' else 1]
    d=Document(BoxParameters(1,1,1))
    sid=d.add_sketch('XY')
    shape,axis=Rectangle(0,0,10,20),Line(0,-1,0,21,construction=True)
    d.add_entities(sid,(shape,axis))
    body=d.add_revolve(sid,regions(d.feature(sid).parameters)[0].reference,axis.id,
                       operation='join',target_id=d.features[0].id)
    if kind=='revolve':return d,body
    if kind in ('shell','split','split_part'):
        body=d.add_shell(body,1)
        if kind=='shell':return d,body
        sid=d.add_sketch('XY')
        d.add_entity(sid,Rectangle(-15,-1,30,22))
        first,second=d.add_split(body,sid,regions(d.feature(sid).parameters)[0].reference,30)
        return d,first if kind=='split' else second
    plane=d.add_offset_plane('plane:XY',5)
    sid=d.add_plane_sketch(plane)
    circle=Circle(3,10,1)
    d.add_entity(sid,circle)
    body=d.add_extrusion(sid,circle.id,distance=10 if kind=='join' else -10,
                         operation=kind,target_id=body)
    return d,body


def planar_faces(document,body):
    return [TopoDS.Face_s(f) for f in subshapes(document.solid_shapes[body],TopAbs_FACE)
            if BRepAdaptor_Surface(TopoDS.Face_s(f)).GetType()==GeomAbs_Plane]


@pytest.mark.parametrize('kind',['revolve','shell','split','split_part','join','cut','sun_lower','sun_upper'])
def test_all_current_planar_faces_accept_sketches_and_native_reopen(tmp_path,kind):
    original,body=housing_case(kind)
    count=len(planar_faces(original,body))
    assert count>=(1 if kind.startswith('sun_') else 2)
    for index in range(count):
        d=Document(features=original.features)
        face=planar_faces(d,body)[index]
        # Simulate an actual interior click, including thin annular split rims.
        # The API's deliberately sparse no-click witness grid is not selection.
        u0,u1,v0,v1=BRepTools.UVBounds_s(face)
        surface=BRepAdaptor_Surface(face)
        anchor=next(p for a in range(33) for b in range(33)
                    if point_state(face,p:=surface.Value(u0+(u1-u0)*(a+.5)/33,v0+(v1-v0)*(b+.5)/33).Coord())==TopAbs_IN)
        reference=d.face_reference(face,point=anchor)
        sid=d.add_face_sketch(reference)
        frame=d.feature(sid).parameters.frame
        # A geometric placement in the acquired local frame remains precise.
        circle=Circle(.123456789123,.234567891234,.5,construction=True)
        d.add_entity(sid,circle)
        assert d.statuses[sid].valid
        path=tmp_path/f'{kind}-{index}.hcad'
        d.save(path)
        loaded=Document.load(path)
        assert loaded.features==d.features
        assert loaded.statuses[sid].valid
        assert loaded.feature(sid).parameters.frame==frame
        assert loaded.active_body_ids==d.active_body_ids
        assert loaded.feature(sid).parameters.entities==(circle,)


def test_historical_shape_alias_routes_only_to_its_actual_current_owner(tmp_path):
    from hero_cad.attachments import AttachmentError
    d=Document(BoxParameters(40,30,20))
    original=d.features[0].id
    plane=d.add_offset_plane('plane:XY',20)
    source=d.add_plane_sketch(plane)
    hole=Circle(10,10,3)
    d.add_entity(source,hole)
    current=d.add_extrusion(source,hole.id,distance=-10,operation='cut',target_id=original)
    reused_side=d.face_maps[original]['-X']
    replaced_top=d.face_maps[original]['+Z']
    # The Boolean may preserve a side's exact TopoDS identity. Its owner must
    # nevertheless be the active resulting body, never the consumed seed box.
    reference=d.face_reference(reused_side,point=(0,15,10))
    assert reference.parent_id==current
    sketch=d.add_face_sketch(reference)
    d.save(tmp_path/'current-owner.hcad')
    reopened=Document.load(tmp_path/'current-owner.hcad')
    assert reopened.statuses[sketch].valid
    # A replaced face is not reacquired just because its plane still coincides.
    with pytest.raises(AttachmentError,match='missing from the current'):
        d.face_reference(replaced_top,point=(5,5,20))
