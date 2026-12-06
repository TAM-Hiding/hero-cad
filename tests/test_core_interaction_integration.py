"""Consolidated command, clipboard, preview and native-model acceptance."""
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings, Qt, QEvent, QPointF
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QLineEdit
from OCP.BRepCheck import BRepCheck_Analyzer

from hero_cad.document import Document
from hero_cad.geometry import volume
from hero_cad.inference_preferences import PREFIX
from hero_cad.sketch import Circle, Line, Rectangle
from hero_cad.ui.main_window import MainWindow
from test_sketch_ui import window, enter, pixel, hover, click


def test_real_clipboard_shortcuts_and_text_editors_keep_distinct_behavior(qtbot):
    w = window(qtbot, empty=True)
    sid = enter(w)
    shapes = (Rectangle(2,3,4,5), Line(0,0,10,0,construction=True))
    w.document.add_entities(sid, shapes)
    w.refresh(fit=True)
    s, v = w.viewport.sketch, w.viewport
    s.entity_ids = {e.id for e in shapes}
    s.select_entity(shapes[0].id)
    w.update_actions()
    w.activateWindow(); v.setFocus()
    qtbot.waitUntil(v.hasFocus)
    baseline, history = w.document.features, tuple(w.document._undo)
    qtbot.keyClick(v, Qt.Key_C, Qt.ControlModifier)
    assert w.sketch_clipboard.contents == shapes and w.paste_sketch_action.isEnabled()
    qtbot.keyClick(v, Qt.Key_V, Qt.ControlModifier)
    c = w.sketch_clipboard
    assert c.active and w.document.features == baseline
    c.dialog.du.setText('13.123456789123')
    c.dialog.dv.setText('7.987654321987')
    c.numeric_changed()
    qtbot.keyClick(c.dialog.dv, Qt.Key_Return)
    copied = w.document.feature(sid).parameters.entities[2:]
    assert len(copied) == 2 and copied[0].x == 15.123456789123
    assert copied[1].construction and copied[1].id != shapes[1].id
    assert len(w.document._undo) == len(history)+1
    text = QLineEdit('clipboard text', w)
    text.show(); text.setFocus(); text.selectAll()
    qtbot.waitUntil(text.hasFocus)
    geometry_clipboard, committed = c.contents, w.document.features
    qtbot.keyClick(text, Qt.Key_C, Qt.ControlModifier)
    text.clear()
    qtbot.keyClick(text, Qt.Key_V, Qt.ControlModifier)
    assert text.text() == 'clipboard text' and c.contents is geometry_clipboard
    assert w.document.features == committed and not c.active
    w.undo(); assert w.document.features == baseline
    w.redo(); assert w.document.features == committed


def test_angle_preferences_persist_and_toolbar_matches_without_document_edits(qtbot, tmp_path):
    path = str(tmp_path/'preferences.ini')
    w = MainWindow(settings=QSettings(path,QSettings.IniFormat))
    qtbot.addWidget(w); w.show(); qtbot.waitExposed(w)
    sid = enter(w)
    before = w.document.features, tuple(w.document._undo)
    w.angle_snap_action.setChecked(False)
    w.preference_store.set_many({PREFIX+'tolerance_degrees':3.5,
                                PREFIX+'pixel_tolerance':12., PREFIX+'common_angles':True,
                                PREFIX+'free_modifier':'Control'})
    assert not w.viewport.sketch.inference_options['enabled']
    assert w.viewport.sketch.inference_options['free_modifier'] == 'Control'
    assert (w.document.features,tuple(w.document._undo)) == before
    w.open_preferences()
    assert not w.preferences_dialog.controls[PREFIX+'enabled'].isChecked()
    w.preferences_dialog.controls[PREFIX+'enabled'].setChecked(True)
    assert w.angle_snap_action.isChecked() and w.viewport.sketch.inference_options['enabled']
    other = MainWindow(settings=QSettings(path,QSettings.IniFormat))
    qtbot.addWidget(other)
    assert other.viewport.sketch.inference_options['tolerance_degrees'] == 3.5
    assert other.viewport.sketch.inference_options['common_angles']


def test_numeric_right_click_cancels_only_gesture_and_keeps_tool(qtbot):
    w = window(qtbot, empty=True)
    sid = enter(w)
    v = w.viewport
    frame = w.document.feature(sid).parameters.frame
    w.activate_tool('line')
    click(qtbot,v,frame,(2,3))
    hover(v,pixel(v,frame.to_world((15,3))))
    qtbot.keyClick(v, Qt.Key_Tab)
    qtbot.keyClicks(v.dimensions.input,'8.25')
    before = w.document.features, tuple(w.document._undo)
    qtbot.mouseClick(v.dimensions.input,Qt.RightButton)
    assert v.sketch.controller.name == 'line' and v.sketch.controller.tool.stage == 'start'
    assert not v.dimensions.editing and not v.dimensions.isVisible()
    assert (w.document.features,tuple(w.document._undo)) == before
    qtbot.mouseClick(v,Qt.RightButton)
    assert v.sketch.controller.name == 'select'


def test_smart_profile_command_enters_neutral_extrusion_with_exact_selected_region(qtbot, tmp_path):
    w = window(qtbot, empty=True)
    sid = enter(w)
    entity = Circle(0,0,5)
    w.document.add_entity(sid,entity); w.refresh(fit=True)
    w.finish_sketch(); v = w.viewport
    w.selection_choice.setCurrentIndex(w.selection_choice.findData('smart'))
    v.orient('Top')
    hover(v,pixel(v,(1,1,0)))
    assert v.preselection.current.kind == 'profile'
    qtbot.mouseClick(v,Qt.LeftButton,pos=pixel(v,(1,1,0)))
    chosen = v.profiles.selections
    assert chosen and not w.profile_action.isChecked() and w.extrude_action.isEnabled()
    w.extrude_action.trigger()
    panel = w.operation_panel
    assert panel.active and panel.quick_distance.text() == '0'
    assert v.profiles.selections == chosen
    panel.quick_distance.setText('7')
    panel.preview_timer.stop()
    assert panel.preview() and panel.commit()
    body, = w.document.active_body_ids
    assert BRepCheck_Analyzer(w.document.solid_shapes[body]).IsValid()
    assert volume(w.document.solid_shapes[body]) == pytest.approx(25*7*3.141592653589793)
    w.document.save(tmp_path/'smart-extrusion.hcad')
    assert Document.load(w.document.path).features == w.document.features


def test_acceptance_generator_validates_native_geometry_and_manufacturing(tmp_path):
    import importlib.util
    path = Path(__file__).resolve().parents[1]/'tools'/'build_core_interaction_acceptance.py'
    spec = importlib.util.spec_from_file_location('core_acceptance',path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    document, report = module.build(tmp_path)
    assert report['body_count'] == len(document.active_body_ids) == 5
    assert all(report['checks'].values())
    assert len(list(tmp_path.glob('*.stl'))) == 5
    assert (tmp_path/'cooperative-machine-slide.step').is_file()


@pytest.mark.parametrize('kind',['shell','split','numeric_arc'])
@pytest.mark.parametrize('cancel',['escape','right'])
def test_nonpreview_modeling_forms_cancel_from_viewport_without_mutation(qtbot, kind, cancel):
    from hero_cad.profiles import regions
    from hero_cad.ui.mobile_housing import shell, split, create_arc
    from shiboken6 import isValid
    w = window(qtbot)
    if kind in ('split','numeric_arc'):
        sid = enter(w)
        c = Circle(10,10,2)
        w.document.add_entity(sid,c); w.refresh()
        w.viewport.profiles.selection = (sid,regions(w.document.feature(sid).parameters)[0])
    dialog = {'shell':shell,'split':split,'numeric_arc':create_arc}[kind](w)
    assert dialog.isVisible() and w.viewport.operation_is_active()
    before = w.document.features,tuple(w.document._undo),tuple(w.document._redo)
    w.activateWindow(); w.viewport.setFocus()
    qtbot.waitUntil(w.viewport.hasFocus)
    if cancel == 'escape':
        qtbot.keyClick(w.viewport,Qt.Key_Escape)
    else:
        qtbot.mouseClick(w.viewport,Qt.RightButton)
    assert not isValid(dialog) or not dialog.isVisible()
    assert (w.document.features,tuple(w.document._undo),tuple(w.document._redo)) == before


def test_modeling_cleanup_preserves_applying_and_excluded_forms(qtbot):
    from hero_cad.ui.mobile_housing import shell
    w = window(qtbot)
    dialog = shell(w)
    before = w.document.features
    w.clear_operation_preview(exclude=dialog)
    assert dialog.isVisible()
    dialog._applying = True
    w.clear_operation_preview()
    assert dialog.isVisible() and w.document.features == before
    dialog._applying = False
    assert dialog.apply()
    assert w.document.features != before
    assert all(status.valid for status in w.document.statuses.values())


def test_invalid_move_then_valid_input_restores_cached_exact_outline(qtbot, monkeypatch):
    from hero_cad.ui.body_transform import move
    from hero_cad.transforms import current_body
    w = window(qtbot)
    original, = w.document.active_body_ids
    owner = w.document.body_identity(original)
    w.document.transform_body(original,w.document.body_pose(original).translated((100,0,0)))
    w.refresh(fit=True)
    dialog = move(w,current_body(w.document,owner))
    preview = dialog.live_preview
    mesh = preview.wire.mapper.GetInput()
    assert preview.wire.actor.GetVisibility() and mesh.GetNumberOfLines() == 12
    before = w.document.features,tuple(w.document._undo)
    with monkeypatch.context() as patch:
        patch.setattr('hero_cad.ui.preview_edges.edge_mesh',lambda *_:pytest.fail('Move rebuilt outlines during input'))
        dialog.fields['tX'].setValue(1000000)
        assert preview.wire.mapper.GetInput() is None and not preview.actor.GetVisibility()
        dialog.fields['tX'].setValue(10)
        assert preview.actor.GetVisibility() and preview.wire.actor.GetVisibility()
        assert preview.wire.mapper.GetInput() is mesh
        assert preview.wire.actor.GetUserMatrix() is preview.actor.GetUserMatrix()
    assert (w.document.features,tuple(w.document._undo)) == before
    dialog.reject()
