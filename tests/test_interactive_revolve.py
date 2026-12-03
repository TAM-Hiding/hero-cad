"""Exact preview results, coalesced real widgets and publication isolation."""
from dataclasses import replace
from math import pi

import numpy as np
import pytest
from OCP.BRepCheck import BRepCheck_Analyzer
from PySide6.QtCore import Qt

from hero_cad.document import Document
from hero_cad.features import BoxParameters, RevolveParameters
from hero_cad.geometry import make_box, volume
from hero_cad.profiles import regions
from hero_cad.perf import capture_timings
from hero_cad.sketch import Arc, Line, Rectangle
from hero_cad.ui.main_window import MainWindow
from hero_cad.ui.mobile_housing import revolve
from hero_cad.ui.temporary_preview import PreviewResult, TemporaryPreview, revolve_result
from test_sketch_visibility import capture


def fixture(kind='cylinder', *, seeded=False):
    d=Document(BoxParameters(20,20,20)) if seeded else Document()
    sid=d.add_sketch('XY')
    axis=Line(0,-13,0,13,construction=True)
    if kind=='cylinder':
        entities=(Rectangle(0,0,5,12),axis)
        expected=300*pi
    elif kind=='cone':
        entities=(Line(0,0,5,0),Line(5,0,0,12),Line(0,12,0,0),axis)
        expected=100*pi
    elif kind=='sphere':
        arc=Arc(0,0,5,-90,180)
        a,b=arc.endpoints
        entities=(arc,Line(*a,*b),axis)
        expected=4*pi*125/3
    else:
        entities=(Arc(0,0,5,-90,180),Line(0,5,0,3),Arc(0,0,3,90,-180),Line(0,-3,0,-5),axis)
        expected=4*pi*(125-27)/3
    d.add_entities(sid,entities)
    reference=regions(d.feature(sid).parameters)[0].reference
    return d,RevolveParameters(sid,reference,axis.id),expected


def state(d):
    return (d.features,d.shape,dict(d.statuses),dict(d.solid_shapes),tuple(d._undo),
            tuple(d._redo),d.path,d._saved_features)


def window(qtbot,d):
    w=MainWindow(document=d)
    qtbot.addWidget(w);w.show();qtbot.waitExposed(w)
    w.refresh(fit=True)
    return w


@pytest.mark.parametrize('kind',['cylinder','cone','sphere','hollow'])
@pytest.mark.parametrize('angle',[360,-135])
def test_exact_preview_matches_analytic_and_committed_revolve_without_history(kind,angle,tmp_path):
    d,p,expected=fixture(kind)
    p=replace(p,angle=angle)
    before=state(d)
    result=revolve_result(d,p)
    assert state(d)==before
    assert BRepCheck_Analyzer(result.shape).IsValid()
    assert volume(result.shape)==pytest.approx(expected*abs(angle)/360,rel=1e-9)
    identifier=d.add_revolve(p.sketch_id,p.profile,p.axis_id,p.angle)
    assert volume(d.solid_shapes[identifier])==pytest.approx(volume(result.shape),rel=1e-10)
    d.save(tmp_path/'revolve.hcad')
    reopened=Document.load(d.path)
    assert reopened.features==d.features
    assert volume(reopened.solid_shapes[identifier])==pytest.approx(volume(result.shape),rel=1e-9)


@pytest.mark.parametrize('operation,sign',[('join',1),('cut',-1)])
def test_exact_boolean_preview_uses_current_target_and_matches_commit(operation,sign):
    d,p,expected=fixture(seeded=True)
    target=d.features[0].id
    p=replace(p,operation=operation,target_id=target)
    before=state(d)
    result=revolve_result(d,p)
    assert state(d)==before
    material=8000+(expected*.75 if operation=='join' else -expected*.25)
    assert volume(result.shape)==pytest.approx(material,rel=1e-8)
    identifier=d.add_revolve(p.sketch_id,p.profile,p.axis_id,p.angle,p.operation,p.target_id)
    assert volume(d.solid_shapes[identifier])==pytest.approx(volume(result.shape),rel=1e-8)


def open_revolve(w,p):
    region=regions(w.document.feature(p.sketch_id).parameters)[0]
    w.viewport.profiles.selection=(p.sketch_id,region)
    w.update_actions()
    w.revolve_action.trigger()
    dialog=w.housing_dialog
    dialog.axis.setCurrentIndex(dialog.axis.findData(p.axis_id))
    return dialog


def test_slider_coalesces_and_numeric_precision_survives_rotated_camera(qtbot,monkeypatch):
    d,p,expected=fixture()
    w=window(qtbot,d)
    dialog=open_revolve(w,p)
    preview=dialog.live_preview
    qtbot.waitUntil(lambda:preview.state=='valid')
    count=preview.evaluations
    before=state(d)
    def forbidden(*a,**k):
        pytest.fail('Live preview regenerated committed document history')
    monkeypatch.setattr(d,'_regenerate',forbidden)
    camera=w.viewport.renderer.GetActiveCamera()
    camera.Azimuth(31);camera.Elevation(17)
    for angle in (45,90,135):dialog.angle_slider.setValue(angle)
    qtbot.waitUntil(lambda:preview.state=='valid')
    assert preview.evaluations==count+1
    assert dialog.fields['angle'].value()==135
    assert volume(preview.result.shape)==pytest.approx(expected*135/360)
    exact=37.125678901
    dialog.fields['angle'].setValue(exact)
    qtbot.waitUntil(lambda:preview.state=='valid')
    assert dialog.angle_slider.value()==37 and dialog.fields['angle'].value()==exact
    assert volume(preview.result.shape)==pytest.approx(expected*exact/360)
    assert state(d)==before
    shown=capture(w.viewport)
    preview.actor.VisibilityOff()
    hidden=capture(w.viewport)
    assert np.count_nonzero(np.max(abs(shown-hidden),axis=2)>5)>100
    dialog.reject()
    assert not preview.timer.isActive() and not preview.actor.GetVisibility()
    assert not w.viewport.renderer.HasViewProp(preview.actor)
    assert state(d)==before


def test_apply_flushes_latest_slider_request_as_one_exact_undoable_operation(qtbot,tmp_path):
    d,p,expected=fixture()
    w=window(qtbot,d)
    dialog=open_revolve(w,p)
    before=len(d._undo)
    dialog.angle_slider.setValue(-180)
    qtbot.mouseClick(dialog.apply_button,Qt.LeftButton)
    assert len(d._undo)==before+1
    result=d.features[-1]
    assert result.type=='revolve' and result.parameters.angle==-180
    assert volume(d.solid_shapes[result.id])==pytest.approx(expected/2)
    assert w.temporary_preview is None
    d.save(tmp_path/'applied.hcad')
    assert Document.load(d.path).features==d.features
    w.undo();assert all(f.id!=result.id for f in d.features)
    w.redo();assert volume(d.solid_shapes[result.id])==pytest.approx(expected/2)


def test_invalid_axis_and_zero_clear_previous_result_without_mutation(qtbot):
    d,p,_=fixture()
    crossing=Line(3,-1,3,13,construction=True)
    d.add_entity(p.sketch_id,crossing)
    w=window(qtbot,d)
    dialog=open_revolve(w,p)
    preview=dialog.live_preview
    qtbot.waitUntil(lambda:preview.state=='valid')
    before=state(d)
    dialog.fields['angle'].setValue(0)
    assert preview.state=='invalid' and not dialog.apply_button.isEnabled()
    assert preview.result is None and not preview.actor.GetVisibility()
    dialog.fields['angle'].setValue(360)
    dialog.axis.setCurrentIndex(dialog.axis.findData(crossing.id))
    qtbot.waitUntil(lambda:preview.state=='invalid')
    assert 'crosses' in dialog.feedback.text()
    assert not dialog.apply() and state(d)==before
    dialog.axis.setCurrentIndex(dialog.axis.findData(p.axis_id))
    qtbot.waitUntil(lambda:preview.state=='valid')
    dialog.reject();assert state(d)==before


@pytest.mark.parametrize('operation',['join','cut'])
def test_boolean_preview_filters_only_target_display_and_restores_original_maps(qtbot,operation):
    d,p,_=fixture(seeded=True)
    target=d.features[0].id
    independent=d.add_box(BoxParameters(2,3,4))
    w=window(qtbot,d)
    w.show_base_box.setChecked(True)
    v=w.viewport
    original=v.solid_state()
    original_mesh=original.mapper.GetInput()
    before=state(d)
    dialog=open_revolve(w,p)
    dialog.operation.setCurrentIndex(dialog.operation.findData(operation))
    dialog.target.setCurrentIndex(dialog.target.findData(target))
    preview=dialog.live_preview
    qtbot.waitUntil(lambda:preview.state=='valid')
    assert preview.result.affected_ids==(target,)
    assert 0<v.mapper.GetInput().GetNumberOfCells()<original_mesh.GetNumberOfCells()
    assert v.faces is original.faces and v.edges is original.edges
    assert v.mapper.GetInput().GetCellData().GetArray('face_id') is not None
    assert all(d.statuses[f.id].valid for f in d.features)
    assert state(d)==before
    dialog.reject()
    assert v.mapper is original.mapper and v.edge_mapper is original.edge_mapper
    assert v.faces is original.faces and v.edges is original.edges
    assert independent in d.active_body_ids and state(d)==before


def test_preview_edit_does_not_rebuild_downstream_shell_and_cancel_restores(qtbot,monkeypatch):
    d,p,expected=fixture('sphere')
    rid=d.add_revolve(p.sketch_id,p.profile,p.axis_id)
    shell=d.add_shell(rid,1)
    w=window(qtbot,d)
    before=state(d)
    original=w.viewport.solid_state()
    dialog=revolve(w,d.feature(rid))
    preview=dialog.live_preview
    assert preview.state=='valid' and preview.result.affected_ids==(shell,)
    def forbidden(*a,**k):pytest.fail('Slider evaluated downstream shell history')
    monkeypatch.setattr(d,'_regenerate',forbidden)
    dialog.angle_slider.setValue(180)
    qtbot.waitUntil(lambda:preview.state=='valid')
    assert volume(preview.result.shape)==pytest.approx(expected/2)
    assert w.viewport.mapper.GetInput().GetNumberOfCells()==0
    assert state(d)==before
    dialog.reject()
    assert w.viewport.mapper is original.mapper and state(d)==before


def test_hidden_target_is_not_resurrected_by_temporary_preview(qtbot):
    d,p,_=fixture(seeded=True)
    target=d.features[0].id
    d.set_body_visibility((target,),False)
    w=window(qtbot,d)
    dialog=open_revolve(w,p)
    dialog.operation.setCurrentIndex(dialog.operation.findData('join'))
    dialog.target.setCurrentIndex(dialog.target.findData(target))
    preview=dialog.live_preview
    qtbot.waitUntil(lambda:preview.state=='valid')
    assert not preview.result.visible and not preview.actor.GetVisibility()
    assert 'hidden' in preview.message and target not in d.visible_body_ids
    dialog.reject()


def test_stale_result_and_document_change_are_discarded(qtbot):
    d=Document()
    w=window(qtbot,d)
    before=state(d)
    def evaluator(width):
        if width==1:preview.request(2)
        return PreviewResult(make_box(width,3,4))
    preview=TemporaryPreview(w,evaluator,interval=1)
    preview.request(1)
    assert not preview.evaluate_now() and preview.state=='pending'
    assert preview.result is None and not preview.actor.GetVisibility()
    qtbot.waitUntil(lambda:preview.state=='valid')
    assert preview.evaluations==2 and volume(preview.result.shape)==pytest.approx(24)
    assert state(d)==before
    d.add_sketch('XY')
    assert not preview.evaluate_now() and preview.state=='unavailable'
    assert preview.result is None and not preview.actor.GetVisibility()
    preview.cancel()


def test_preview_timings_exclude_history_regeneration_and_repeated_boolean_work(qtbot):
    d,p,_=fixture('sphere')
    w=window(qtbot,d)
    dialog=open_revolve(w,p)
    preview=dialog.live_preview
    samples=[]
    for angle in (90,180,270):
        with capture_timings() as records:
            preview.request(replace(p,angle=angle))
            assert preview.evaluate_now()
        assert not any(row['phase'].startswith(('document.regenerate','kernel.boolean')) for row in records)
        samples.append(next(row['elapsed_ms'] for row in records if row['phase']=='preview.evaluate'))
    print('Exact sphere Revolve preview including copy/mesh/render, ms:',samples)
    dialog.reject()


@pytest.mark.parametrize('action',['tool','undo','new','close'])
def test_context_exit_cancels_pending_preview_without_late_publication(qtbot,action):
    d,p,_=fixture()
    w=window(qtbot,d)
    dialog=open_revolve(w,p)
    preview=dialog.live_preview
    dialog.angle_slider.setValue(135)
    before=state(d)
    if action=='tool':w.activate_tool('line')
    elif action=='undo':w.undo()
    elif action=='new':w.new_document()
    else:w.close()
    assert w.temporary_preview is None
    assert preview._closed and not preview.timer.isActive()
    assert preview.result is None and not preview.actor.GetVisibility()
    assert not w.viewport.renderer.HasViewProp(preview.actor)
    if action in ('tool','close'):assert state(d)==before
    if action=='new':assert not w.document.features
    if action=='undo':
        w.redo()
        assert d.features==before[0]
    assert not any(f.type=='revolve' for f in d.features)


@pytest.mark.parametrize('edit',['name','visibility','geometry'])
def test_successful_external_edits_end_preview_without_restoring_obsolete_display(qtbot,edit):
    d,p,_=fixture(seeded=True)
    target=d.features[0].id
    w=window(qtbot,d)
    w.show_base_box.setChecked(True)
    original=w.viewport.solid_state()
    dialog=open_revolve(w,p)
    dialog.operation.setCurrentIndex(dialog.operation.findData('join'))
    preview=dialog.live_preview
    qtbot.waitUntil(lambda:preview.state=='valid')
    if edit=='name':
        operation=lambda candidate:candidate.set_body_name(target,'Renamed housing')
    elif edit=='visibility':
        operation=lambda candidate:candidate.set_body_visibility((target,),False)
    else:
        operation=lambda candidate:candidate.set_box(BoxParameters(30,20,20))
    w.edit_document(operation,reuse_unchanged_solids=True)
    w.refresh(reuse_unchanged_solids=True)
    assert w.temporary_preview is None and preview._closed
    assert not preview.actor.GetVisibility()
    if edit=='name':
        assert d.body_name(target)=='Renamed housing'
        assert w.viewport.mapper is original.mapper
    elif edit=='visibility':
        assert not d.body_visible(target)
        assert w.viewport.mapper is not original.mapper
        assert w.viewport.mapper.GetInput().GetNumberOfCells()==0
    else:
        assert volume(d.shape)==pytest.approx(12000)
        assert w.viewport.mapper is not original.mapper
        assert w.viewport.mapper.GetInput().GetBounds()[1]==pytest.approx(30)


@pytest.mark.parametrize('operation',['join','cut'])
def test_edited_new_body_consumes_selected_target_in_preview_and_uses_target_visibility(operation):
    d,p,_=fixture(seeded=True)
    target=d.features[0].id
    rid=d.add_revolve(p.sketch_id,p.profile,p.axis_id)
    changed=replace(p,operation=operation,target_id=target)
    before=state(d)
    result=revolve_result(d,changed,editing_id=rid)
    assert set(result.affected_ids)=={target,rid}
    assert result.visible and not result.context_bodies
    assert state(d)==before
    # The old independent body's visibility cannot resurrect the new owner.
    d.set_body_visibility((target,),False)
    result=revolve_result(d,changed,editing_id=rid,visible_ids={rid})
    assert not result.visible and not result.context_bodies
    # Deliberately isolating that hidden target is the existing explicit
    # temporary visibility override, not accidental inheritance from old output.
    isolated=revolve_result(d,changed,editing_id=rid,visible_ids={target},isolated_owners={target})
    assert isolated.visible


@pytest.mark.parametrize('operation',['join','cut'])
def test_modifier_to_new_releases_exact_input_without_polluting_result_volume(operation):
    d,p,expected=fixture(seeded=True)
    target=d.features[0].id
    rid=d.add_revolve(p.sketch_id,p.profile,p.axis_id,operation=operation,target_id=target)
    before=state(d)
    result=revolve_result(d,p,editing_id=rid)
    assert result.affected_ids==(rid,)
    assert result.context_bodies==((target,d.solid_shapes[target]),)
    assert volume(result.shape)==pytest.approx(expected)
    assert volume(result.context_bodies[0][1])==pytest.approx(8000)
    assert state(d)==before
    # Legacy Show base box and persistent visibility govern the released input.
    assert not revolve_result(d,p,editing_id=rid,legacy_box_visible=False).context_bodies
    d.set_body_visibility((rid,),False)
    hidden=revolve_result(d,p,editing_id=rid)
    assert not hidden.context_bodies and hidden.visible  # New identity has visible default.


def test_edited_new_to_cut_replaces_both_old_body_and_new_target_then_commits(qtbot):
    d,p,expected=fixture(seeded=True)
    target=d.features[0].id
    d.set_body_name(target,'Target housing')
    rid=d.add_revolve(p.sketch_id,p.profile,p.axis_id)
    w=window(qtbot,d)
    original=w.viewport.solid_state()
    before=state(d)
    dialog=revolve(w,d.feature(rid))
    dialog.operation.setCurrentIndex(dialog.operation.findData('cut'))
    dialog.target.setCurrentIndex(dialog.target.findData(target))
    preview=dialog.live_preview
    qtbot.waitUntil(lambda:preview.state=='valid')
    assert set(preview.result.affected_ids)=={target,rid}
    assert w.viewport.mapper.GetInput().GetNumberOfCells()==0
    assert preview.actor.GetVisibility() and not preview.context_actor.GetVisibility()
    assert volume(preview.result.shape)==pytest.approx(8000-expected/4)
    assert state(d)==before
    qtbot.mouseClick(dialog.apply_button,Qt.LeftButton)
    assert d.active_body_ids=={rid} and d.body_name(rid)=='Target housing'
    assert volume(d.solid_shapes[rid])==pytest.approx(8000-expected/4)
    w.undo();assert d.features==before[0]
    w.redo();assert d.active_body_ids=={rid}
    assert original.mapper.GetInput().GetNumberOfCells()>0


def test_edited_new_to_hidden_cut_does_not_display_old_independent_body(qtbot):
    d,p,_=fixture(seeded=True)
    target=d.features[0].id
    rid=d.add_revolve(p.sketch_id,p.profile,p.axis_id)
    d.set_body_visibility((target,),False)
    w=window(qtbot,d)
    dialog=revolve(w,d.feature(rid))
    dialog.operation.setCurrentIndex(dialog.operation.findData('cut'))
    dialog.target.setCurrentIndex(dialog.target.findData(target))
    preview=dialog.live_preview
    qtbot.waitUntil(lambda:preview.state=='valid')
    assert not preview.result.visible and not preview.actor.GetVisibility()
    assert w.viewport.mapper.GetInput().GetNumberOfCells()==0
    dialog.reject()


def test_join_to_new_displays_released_input_once_and_apply_retains_two_bodies(qtbot,monkeypatch):
    import hero_cad.ui.temporary_preview as module
    d,p,expected=fixture(seeded=True)
    target=d.features[0].id
    d.set_body_name(target,'Retained input')
    rid=d.add_revolve(p.sketch_id,p.profile,p.axis_id,operation='join',target_id=target)
    w=window(qtbot,d)
    before=state(d)
    dialog=revolve(w,d.feature(rid))
    dialog.operation.setCurrentIndex(dialog.operation.findData('new'))
    preview=dialog.live_preview
    qtbot.waitUntil(lambda:preview.state=='valid')
    assert preview.result.context_bodies==((target,d.solid_shapes[target]),)
    assert preview.context_actor.GetVisibility() and preview.actor.GetVisibility()
    assert preview.context_mapper.GetInput().GetNumberOfCells()>0
    assert w.viewport.mapper.GetInput().GetNumberOfCells()==0
    assert volume(preview.result.shape)==pytest.approx(expected)
    assert state(d)==before
    meshes=[]
    mesher=module.tessellate
    def tracked(shape):
        meshes.append(shape)
        return mesher(shape)
    monkeypatch.setattr(module,'tessellate',tracked)
    cached=tuple(preview._context_cache.values())
    dialog.angle_slider.setValue(180)
    qtbot.waitUntil(lambda:preview.state=='valid')
    assert len(meshes)==1 and tuple(preview._context_cache.values())==cached
    assert volume(preview.result.shape)==pytest.approx(expected/2)
    qtbot.mouseClick(dialog.apply_button,Qt.LeftButton)
    assert d.active_body_ids=={target,rid}
    assert volume(d.shape)==pytest.approx(8000+expected/2)
    assert not preview.context_actor.GetVisibility()
    assert not w.viewport.renderer.HasViewProp(preview.context_actor)


def test_released_legacy_input_respects_legacy_filter_and_isolation(qtbot):
    d,p,_=fixture(seeded=True)
    target=d.features[0].id
    rid=d.add_revolve(p.sketch_id,p.profile,p.axis_id,operation='join',target_id=target)
    w=window(qtbot,d)
    assert not w.show_base_box.isChecked()
    dialog=revolve(w,d.feature(rid))
    dialog.operation.setCurrentIndex(dialog.operation.findData('new'))
    preview=dialog.live_preview
    qtbot.waitUntil(lambda:preview.state=='valid')
    assert not preview.context_actor.GetVisibility() and not preview.result.context_bodies
    assert preview.actor.GetVisibility()
    isolated=revolve_result(d,p,editing_id=rid,isolated_owners={target},legacy_box_visible=False)
    assert not isolated.visible and isolated.context_bodies
    dialog.reject()


def test_retargeting_existing_join_releases_old_input_and_respects_new_target_owner():
    d,p,_=fixture(seeded=True)
    first=d.features[0].id
    d.set_body_name(first,'First input')
    second=d.add_box(BoxParameters(20,20,20))
    d.set_body_name(second,'Second input')
    rid=d.add_revolve(p.sketch_id,p.profile,p.axis_id,operation='join',target_id=first)
    d.set_body_visibility((second,),False)
    before=state(d)
    parameters=replace(d.feature(rid).parameters,target_id=second)
    result=revolve_result(d,parameters,editing_id=rid,visible_ids={rid})
    assert set(result.affected_ids)=={second,rid}
    assert not result.visible
    assert result.context_bodies==((first,d.solid_shapes[first]),)
    assert state(d)==before
