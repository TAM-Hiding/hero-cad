import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QMessageBox
from hero_cad.document import Document, BoxParameters
from hero_cad.palette import rgb
from hero_cad.ui.main_window import MainWindow


def window(qtbot,tmp_path):
    w=MainWindow(document=Document(BoxParameters()),settings=QSettings(str(tmp_path/'settings.ini'),QSettings.IniFormat))
    qtbot.addWidget(w);w.show();qtbot.waitExposed(w)
    return w


@pytest.mark.parametrize('operation',['new','open'])
def test_failed_context_restoration_rolls_back_document_and_context(qtbot,tmp_path,monkeypatch,operation):
    w=window(qtbot,tmp_path)
    old=w.document
    w.preference_store.set('presentation/v1/xray_create_sketch','Orange')
    owner=w.presentation.push_context('create_sketch')
    before=old.features,old.shape,tuple(old._undo),tuple(old._redo),old.path
    monkeypatch.setattr(w,'confirm_replace',lambda:True)
    errors=[]
    monkeypatch.setattr(QMessageBox,'warning',lambda *a:errors.append(a[-1]))
    monkeypatch.setattr(w.viewport,'set_xray_mode',lambda *a:(_ for _ in ()).throw(RuntimeError('injected context presentation failure')))
    if operation=='new':w.new_document()
    else:
        path=tmp_path/'replacement.hcad'
        Document(BoxParameters(50,40,30)).save(path)
        monkeypatch.setattr(w,'select_document_open_path',lambda *a:str(path))
        w.open_document()
    assert errors and w.document is old
    assert (old.features,old.shape,tuple(old._undo),tuple(old._redo),old.path)==before
    assert w.viewport.xray_mode=='Orange'
    assert w.presentation.contexts[0].owner is owner


def test_sketch_selected_color_stays_independent_of_face_color(qtbot,tmp_path):
    w=window(qtbot,tmp_path)
    w.palette_controller.set_color('sketch.selected','#112233')
    w.palette_controller.set_color('viewport.faces','#FF0000')
    w.viewport.apply_solid_style()
    assert w.viewport.sketch.highlight_actor.GetProperty().GetColor()==rgb('#112233')
    w.palette_controller.set_color('sketch.orange.selected','#223344')
    w.viewport.set_xray_mode('Orange')
    assert w.viewport.sketch.highlight_actor.GetProperty().GetColor()==rgb('#223344')
    w.high_vis_action.setChecked(True);w.high_vis_action.setChecked(False)
    assert w.viewport.sketch.highlight_actor.GetProperty().GetColor()==rgb('#223344')


def test_same_document_refresh_preserves_sketch_context_and_temporary_manual_mode(qtbot,tmp_path):
    from test_sketch_ui import enter
    w=window(qtbot,tmp_path)
    enter(w)
    w.viewport.set_xray_mode('Orange')
    w.refresh()
    assert w.presentation.contexts and w.presentation.contexts[-1].owner is w.viewport.sketch
    assert w.viewport.xray_mode=='Orange'
    assert w.preference_store.get('viewport/v1/xray')=='Off'
    w.finish_sketch()
    assert not w.presentation.contexts and w.viewport.xray_mode=='Off'


def test_opening_another_operation_closes_old_revolve_feedback(qtbot,tmp_path):
    from test_interactive_revolve import fixture,open_revolve
    w=window(qtbot,tmp_path)
    w.document,p,_=fixture()
    w.refresh(fit=True)
    dialog=open_revolve(w,p)
    preview=dialog.live_preview
    assert preview.state=='valid'
    w.create_box_action.trigger()
    assert w.housing_dialog is not dialog
    assert preview._closed and w.temporary_preview is None
    assert not preview.actor.GetVisibility()


def test_untouched_revolve_angle_keeps_precision_beyond_displayed_decimals(qtbot,tmp_path):
    from test_interactive_revolve import fixture
    from hero_cad.ui.mobile_housing import revolve
    w=window(qtbot,tmp_path)
    document,parameters,_=fixture()
    stored=123.12345678912345
    identifier=document.add_revolve(parameters.sketch_id,parameters.profile,parameters.axis_id,angle=stored)
    w.document=document;w.refresh(fit=True)
    before=document.features,tuple(document._undo)
    dialog=revolve(w,document.feature(identifier))
    assert dialog.live_preview.payload.angle==stored
    assert dialog.apply()
    assert (document.features,tuple(document._undo))==before
    assert document.feature(identifier).parameters.angle==stored


@pytest.mark.parametrize('hidden',[False,True])
def test_edit_new_to_join_preview_visibility_matches_modifier_not_legacy_box_filter(qtbot,tmp_path,hidden):
    from dataclasses import replace
    from test_interactive_revolve import fixture
    from hero_cad.ui.temporary_preview import revolve_result
    w=window(qtbot,tmp_path)
    document,parameters,_=fixture(seeded=True)
    box=document.features[0].id
    feature=document.add_revolve(parameters.sketch_id,parameters.profile,parameters.axis_id)
    if hidden:document.set_body_visibility((box,),False)
    w.document=document;w.refresh(fit=True)
    value=replace(document.feature(feature).parameters,operation='join',target_id=box)
    result=revolve_result(document,value,editing_id=feature,visible_ids=w.current_visible_body_ids(),
                          legacy_box_visible=w.show_base_box.isChecked())
    candidate=document.candidate()
    candidate.replace_feature(replace(document.feature(feature),parameters=value,references=value.dependencies))
    assert result.visible==(feature in w.current_visible_body_ids(document=candidate))
    assert result.visible is not hidden


@pytest.mark.parametrize('endpoint,expected_target',[(5,'ENDPOINT'),(10,'FREE')])
def test_center_arc_only_advertises_endpoint_snaps_on_its_fixed_circle(qtbot,tmp_path,endpoint,expected_target):
    from PySide6.QtCore import Qt
    from hero_cad.sketch import Line
    from test_sketch_ui import enter,click,hover,pixel
    w=window(qtbot,tmp_path)
    sid=enter(w)
    v=w.viewport
    frame=w.document.feature(sid).parameters.frame
    w.document.add_entity(sid,Line(0,endpoint,10,endpoint))
    w.refresh()
    v.sketch.guides.snap_grid=False
    v.sketch.guides.snap_center=False
    w.activate_tool('center_arc')
    click(qtbot,v,frame,(0,0))
    hover(v,pixel(v,frame.to_world((5,0))))
    v.sketch.controller.tool.set_dimension('Radius',5)
    click(qtbot,v,frame,(5,0))
    hover(v,pixel(v,frame.to_world((0,endpoint))))
    assert v.sketch.snap_result.target==expected_target
    assert v.sketch.snap_result.point[1]==pytest.approx(5,abs=.1)
