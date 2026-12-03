"""Real Qt/VTK appearance state is independent of authoritative CAD state."""
import json
from pathlib import Path
import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QKeySequence
from hero_cad.document import Document
from hero_cad.features import BoxParameters
from hero_cad.palette import PREFIX as PALETTE_PREFIX, BASE_COLORS, COLORS, decode_palette
from hero_cad.presentation_options import PREFIX, validated_options
from hero_cad.ui.main_window import MainWindow
from hero_cad.ui.preferences_dialog import PreferencesDialog, PreferenceColor
from hero_cad.sketch import Circle
from test_sketch_ui import enter
from test_sketch_visibility import capture


def window(qtbot,tmp_path):
    w=MainWindow(document=Document(BoxParameters()),settings=QSettings(str(tmp_path/'settings.ini'),QSettings.IniFormat))
    qtbot.addWidget(w);w.show();qtbot.waitExposed(w)
    return w


def state(document):
    return document.features,document.shape,tuple(document._undo),tuple(document._redo),document.path,document.dirty


def test_default_emphasis_and_bright_body_color_use_opacity_not_only_rgb(qtbot,tmp_path):
    w=window(qtbot,tmp_path);p=w.presentation;d=w.document
    before=state(d)
    w.palette_controller.set_color('viewport.faces','#33AA55')
    w.highlight_bodies(d.active_body_ids)
    assert w.body_highlight.actor.GetProperty().GetColor()==pytest.approx((.2,2/3,1/3))
    w.palette_controller.set_color('viewport.body','#FFFFFF')
    w.highlight_bodies(d.active_body_ids)
    p.apply_actor_styles()
    prop=w.body_highlight.actor.GetProperty()
    assert prop.GetColor()==(1,1,1)
    assert prop.GetOpacity()==pytest.approx(.32*1.2)
    assert prop.GetLineWidth()==pytest.approx(2.4)
    w.preference_store.set(PREFIX+'highlight_intensity',180)
    p.apply_actor_styles()
    assert prop.GetOpacity()==pytest.approx(.32*1.8)
    assert prop.GetLineWidth()==pytest.approx(3.6)
    assert state(d)==before


def test_nested_context_manual_override_restore_and_no_automatic_persistence(qtbot,tmp_path):
    w=window(qtbot,tmp_path);p=w.presentation;store=w.preference_store
    store.set_many({PREFIX+'xray_create_sketch':'Orange',PREFIX+'xray_preview':'Off'})
    assert w.viewport.xray_mode=='Off'
    a,b=object(),object()
    p.push_context('create_sketch',a)
    assert w.viewport.xray_mode=='Orange' and store.get('viewport/v1/xray')=='Off'
    w.viewport.set_xray_mode('Celadon')
    p.push_context('preview',b)
    assert w.viewport.xray_mode=='Off'
    w.viewport.set_xray_mode('Orange')
    assert store.get('viewport/v1/xray')=='Off'
    p.pop_context(b)
    assert w.viewport.xray_mode=='Celadon'
    p.pop_context(a)
    assert w.viewport.xray_mode=='Off'
    w.viewport.set_xray_mode('Celadon')
    assert store.get('viewport/v1/xray')=='Celadon'
    reloaded=QSettings(str(tmp_path/'settings.ini'),QSettings.IniFormat)
    assert reloaded.value('viewport/v1/xray')=='Celadon'


def test_out_of_order_context_closure_and_document_reset(qtbot,tmp_path):
    w=window(qtbot,tmp_path);p=w.presentation
    w.preference_store.set_many({PREFIX+'xray_isolation':'Celadon',PREFIX+'xray_preview':'Inherit'})
    a=p.push_context('isolation');b=p.push_context('preview')
    assert w.viewport.xray_mode=='Celadon'
    p.pop_context(a)
    assert w.viewport.xray_mode=='Off' and len(p.contexts)==1
    p.reset_contexts()
    assert not p.contexts and w.viewport.xray_mode=='Off'
    p.pop_context(b)  # A late child-dialog close is harmless.


def test_explicit_off_context_overrides_legacy_sketch_transparency(qtbot,tmp_path):
    w=window(qtbot,tmp_path);sid=enter(w)
    p=w.presentation
    w.preference_store.set(PREFIX+'xray_edit_sketch','Off')
    # This explicit context works even while an origin sketch owns opacity.
    owner=p.push_context('edit_sketch')
    w.viewport.apply_solid_style()
    assert w.viewport.actor.GetProperty().GetOpacity()==1
    assert w.document.feature(sid).parameters.plane=='XY'
    w.preference_store.set(PREFIX+'xray_edit_sketch','Orange')
    w.viewport.apply_solid_style()
    assert w.viewport.xray_mode=='Orange'
    assert w.viewport.actor.GetProperty().GetOpacity()==pytest.approx(.35)
    p.pop_context(owner)
    w.finish_sketch()
    assert w.viewport.xray_mode=='Off'


def test_high_vis_restores_latest_normal_preferences_and_does_not_reveal_bodies(qtbot,tmp_path):
    w=window(qtbot,tmp_path);d=w.document;p=w.presentation
    body=d.features[0].id
    d.set_body_visibility((body,),False);w.refresh()
    before=state(d);shown=w.current_visible_body_ids()
    p.set_high_vis(True)
    assert w.high_vis_action.isChecked()
    assert w.viewport.mapper.GetInput().GetNumberOfCells()==0
    assert w.current_visible_body_ids()==shown
    assert w.viewport.sketch.foreground_actor.GetProperty().GetLineWidth()==2.5
    assert w.viewport.preview_opacity==.8
    assert w.viewport.sketch.indicators.options['size']==20
    w.palette_controller.set_color('sketch.active','#224466')
    w.preference_store.set(PREFIX+'active_brightness',125)
    p.set_high_vis(False)
    assert not w.high_vis_action.isChecked()
    expected=tuple(min(1,c/255*1.25) for c in (0x22,0x44,0x66))
    assert w.viewport.sketch.foreground_actor.GetProperty().GetColor()==pytest.approx(expected)
    assert w.viewport.sketch.foreground_actor.GetProperty().GetLineWidth()==1
    assert w.viewport.sketch.indicators.options['size']==14
    assert w.current_visible_body_ids()==shown and state(d)==before


def test_palette_presentation_roundtrip_strict_atomic_import_and_legacy_defaults(qtbot,tmp_path):
    w=window(qtbot,tmp_path);store=w.preference_store
    store.set_many({PREFIX+'highlight_intensity':160,PREFIX+'xray_create_sketch':'Celadon',PREFIX+'high_vis_shortcut':'Ctrl+Alt+V',
                    'viewport/v1/xray_opacity':91,'viewport/v1/sketch_opacity':42})
    w.palette_controller.set_color('highvis.active','#11FF77')
    path=tmp_path/'palette.json';w.palette_controller.export_file(path)
    data=json.loads(path.read_text())
    assert data['presentation']['highlight_intensity']==160
    assert data['presentation']['general_xray_opacity']==91 and data['presentation']['sketch_xray_opacity']==42
    assert data['colors']['highvis.active']=='#11FF77'
    w.palette_controller.reset()
    store.set_many({'viewport/v1/xray_opacity':85,'viewport/v1/sketch_opacity':35})
    assert store.get(PREFIX+'highlight_intensity')==120
    w.palette_controller.import_file(path)
    assert store.get(PREFIX+'highlight_intensity')==160
    assert store.get('viewport/v1/xray_opacity')==91 and store.get('viewport/v1/sketch_opacity')==42
    assert w.high_vis_action.shortcut().toString(QKeySequence.PortableText)=='Ctrl+Alt+V'
    previous=dict(store.values)
    data['presentation']['highlight_intensity']=float('inf')
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):w.palette_controller.import_file(path)
    assert store.values==previous
    legacy={'format':'hero-ui-palette','version':1,'colors':{k:COLORS[k].default or '#FFFFFF' for k in BASE_COLORS}}
    colors,_,_,presentation=decode_palette(json.dumps(legacy),include_presentation=True)
    assert presentation=={} and colors['highvis.active'] is None


@pytest.mark.parametrize('invalid',[{'unknown':1},{'highlight_intensity':0},{'preview_opacity':101},
                                     {'xray_preview':'Forced'},{'high_vis_shortcut':'X'},{'high_vis_shortcut':'Ctrl+X, Ctrl+Y'},
                                     {'high_vis_shortcut':'Ctrl+S'}])
def test_invalid_presentation_snapshot_rejected(invalid):
    with pytest.raises(ValueError):validated_options(invalid)


def test_preferences_expose_rgb_context_high_vis_and_live_controls_without_regeneration(qtbot,tmp_path,monkeypatch):
    w=window(qtbot,tmp_path);before=state(w.document)
    monkeypatch.setattr(w.document,'_regenerate',lambda *a,**k:pytest.fail('Appearance regenerated solids'))
    dialog=PreferencesDialog(w.preference_store,w);qtbot.addWidget(dialog);dialog.show()
    color=dialog.controls[PALETTE_PREFIX+'xray.orange']
    assert isinstance(color,PreferenceColor)
    color.field.setText('#33AA55');color.commit_text()
    dialog.controls[PREFIX+'highlight_intensity'].setValue(140)
    dialog.controls[PREFIX+'xray_face_selection'].setCurrentText('Celadon')
    dialog.controls[PREFIX+'high_vis_plane_opacity'].setValue(70)
    w.presentation.set_high_vis(True);w.presentation.set_high_vis(False)
    assert w.viewport.palette_rgb('xray.orange',(0,0,0))==pytest.approx((.2,2/3,1/3))
    assert state(w.document)==before


def test_high_vis_actual_sketch_render_changes_then_restores(qtbot,tmp_path):
    import numpy as np
    w=window(qtbot,tmp_path);sid=enter(w)
    w.document.add_entity(sid,Circle(5,5,8,construction=True));w.refresh()
    before=state(w.document)
    ordinary=capture(w.viewport)
    w.presentation.set_high_vis(True)
    high=capture(w.viewport)
    assert np.count_nonzero((high[:,:,1]>190)&(high[:,:,1]>high[:,:,0]+30)&(high[:,:,1]>high[:,:,2]+20))>40
    assert np.count_nonzero(np.max(abs(high-ordinary),axis=2)>10)>100
    w.presentation.set_high_vis(False)
    restored=capture(w.viewport)
    assert np.max(abs(restored-ordinary))<=2
    assert state(w.document)==before


def test_face_boundary_emphasis_reuses_display_data_without_kernel_work(qtbot,tmp_path):
    w=window(qtbot,tmp_path);v=w.viewport;p=w.presentation
    v.select_face(v.faces[0]);p.apply_actor_styles()
    assert p._outline_actor.GetVisibility()
    source=p._outline_mapper.GetInput()
    assert source.GetNumberOfLines()>0
    p.apply_actor_styles()
    assert p._outline_mapper.GetInput() is source
    w.preference_store.set(PREFIX+'highlight_intensity',100)
    p.apply_actor_styles()
    assert not p._outline_actor.GetVisibility()


def test_open_face_candidate_restyles_and_restores_with_high_vis(qtbot,tmp_path):
    from hero_cad.ui.face_candidates import open_face_candidates
    from test_sketch_ui import pixel
    w=window(qtbot,tmp_path);v=w.viewport;p=w.presentation
    v.orient('Top')
    menu=open_face_candidates(w,v.mapToGlobal(pixel(v,(20,15,20))))
    assert menu is not None
    menu.actions()[0].menu().actions()[0].hovered.emit()
    actor=w._face_candidate_preview_actor
    assert actor.GetVisibility()
    before=actor.GetProperty().GetColor()
    p.set_high_vis(True)
    assert actor.GetProperty().GetColor()==p.color('highvis.selection')
    p.set_high_vis(False)
    assert actor.GetProperty().GetColor()==before
    menu.close()
