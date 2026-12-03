from math import dist
import pytest
from PySide6.QtCore import Qt
from hero_cad.document import Document
from hero_cad.sketch import Line
from test_sketch_ui import window, enter, pixel


@pytest.mark.parametrize('plane',['XY','XZ','YZ'])
def test_look_sketch_restores_authoritative_plane_and_preserves_zoom(qtbot,plane):
    w=window(qtbot)
    sid=enter(w,plane)
    v=w.viewport
    frame=w.document.feature(sid).parameters.frame
    camera=v.renderer.GetActiveCamera()
    camera.Azimuth(31);camera.Elevation(19)
    camera.SetFocalPoint(3,4,7)
    v.clamp_zoom()
    scale=camera.GetParallelScale()
    state=w.document.features,tuple(w.document._undo),tuple(w.document._redo),w.document.shape
    w.look_sketch_action.trigger()
    assert camera.GetDirectionOfProjection()==pytest.approx(tuple(-n for n in frame.normal))
    assert camera.GetViewUp()==pytest.approx(frame.v)
    assert camera.GetParallelScale()==pytest.approx(scale)
    point=camera.GetFocalPoint()
    assert sum((point[i]-frame.origin[i])*frame.normal[i] for i in range(3))==pytest.approx(0,abs=1e-10)
    assert (w.document.features,tuple(w.document._undo),tuple(w.document._redo),w.document.shape)==state
    assert v.sketch.active_id==sid


@pytest.mark.parametrize('offset',[-75,75])
def test_oblique_drawing_stays_on_offset_plane_and_recovers_without_face_hit(qtbot,offset,tmp_path):
    w=window(qtbot)
    d,v=w.document,w.viewport
    plane=d.add_offset_plane('plane:XY',offset)
    sid=d.add_plane_sketch(plane)
    w.refresh();v.sketch.enter(sid);w.update_actions()
    frame=d.feature(sid).parameters.frame
    v.sketch.guides.snap_grid=False
    v.sketch.guides.snap_origin=False
    v.sketch.guides.snap_center=False
    camera=v.renderer.GetActiveCamera()
    camera.Azimuth(23);camera.Elevation(17)
    v.clamp_zoom();v.GetRenderWindow().Render()
    w.tool_choice.setCurrentText('Line')
    for p in ((4,6),(15,12)):
        qtbot.mouseClick(v,Qt.LeftButton,pos=pixel(v,frame.to_world(p)))
    entity=d.feature(sid).parameters.entities[0]
    assert isinstance(entity,Line)
    assert dist((entity.x1,entity.y1),(4,6))<.15
    assert dist((entity.x2,entity.y2),(15,12))<.15
    assert d.feature(sid).parameters.frame==frame
    for p in entity.points:
        assert frame.to_world(p)[2]==offset
    # Recovery is active-sketch based, even over empty background.
    from PySide6.QtCore import QPoint
    qtbot.mouseDClick(v,Qt.RightButton,Qt.ShiftModifier,pos=QPoint(4,4))
    assert camera.GetDirectionOfProjection()==pytest.approx(tuple(-n for n in frame.normal))
    assert d.feature(sid).parameters.entities==(entity,)
    d.save(tmp_path/'loyal.hcad')
    assert Document.load(d.path).feature(sid).parameters==d.feature(sid).parameters
