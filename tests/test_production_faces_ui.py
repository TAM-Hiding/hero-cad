from PySide6.QtCore import QPoint
from hero_cad.document import Document
from hero_cad.features import BoxParameters
from hero_cad.ui.main_window import MainWindow
from hero_cad.ui.face_candidates import face_candidates,face_label,open_face_candidates
from test_sketch_ui import pixel


def test_exact_occluded_faces_preview_then_confirm_and_cleanup(qtbot,monkeypatch):
    d=Document(BoxParameters(20,20,20));body=d.features[0].id;d.set_body_name(body,'Housing')
    w=MainWindow(document=d);qtbot.addWidget(w);w.show();qtbot.waitExposed(w)
    v=w.viewport;v.orient('Top')
    point=pixel(v,(10,10,20))
    width,height=v.GetRenderWindow().GetSize()
    x=point.x()*width/v.width();y=(v.height()-1-point.y())*height/v.height()
    rows=face_candidates(v,x,y)
    assert len(rows)==2 and rows[0].point[2]>rows[1].point[2]
    assert all('Housing' in face_label(w,h) and 'planar' in face_label(w,h) for h in rows)
    before=d.features,d.shape,tuple(d._undo)
    monkeypatch.setattr(d,'_regenerate',lambda *a,**k:(_ for _ in ()).throw(AssertionError('Picking regenerated')))
    menu=open_face_candidates(w,v.mapToGlobal(point));assert menu
    submenu=menu.actions()[1].menu()
    submenu.actions()[0].hovered.emit()
    assert w._face_candidate_preview_actor.GetVisibility()
    assert v.selection is None
    submenu.actions()[0].trigger()
    assert v.selection.shape.IsSame(rows[1].shape)
    assert (d.features,d.shape,tuple(d._undo))==before
    menu.close()
    assert not w._face_candidate_preview_actor.GetVisibility()


def test_empty_view_has_no_candidates(qtbot):
    w=MainWindow();qtbot.addWidget(w);w.show();qtbot.waitExposed(w)
    assert face_candidates(w.viewport,20,20)==()


def test_closing_window_with_candidate_popup_cleans_before_native_finalize(qtbot):
    w=MainWindow(document=Document(BoxParameters(20,20,20)))
    qtbot.addWidget(w);w.show();qtbot.waitExposed(w)
    v=w.viewport;v.orient('Top')
    w.highlight_bodies(w.document.active_body_ids)
    menu=open_face_candidates(w,v.mapToGlobal(pixel(v,(10,10,20))))
    menu.actions()[0].menu().actions()[0].hovered.emit()
    assert w._face_candidate_preview_actor.GetVisibility()
    w.close()
    assert not menu.isVisible()
    assert not w._face_candidate_preview_actor.GetVisibility()
    assert not w.body_highlight.actor.GetVisibility()
