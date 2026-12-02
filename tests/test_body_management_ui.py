from math import isfinite
import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QInputDialog
from PySide6.QtTest import QTest
from hero_cad.document import Document
from hero_cad.features import BoxParameters
from hero_cad.geometry import volume
from test_sketch_ui import window


def boxes(w):
    a = w.document.add_box(BoxParameters(12,14,16))
    b = w.document.add_box(BoxParameters(8,10,6))
    w.refresh(fit=True)
    return a,b


def select(w,identifier):
    item = w.browser_items[('body',identifier)]
    w.browser.scrollToItem(item)
    QTest.mouseClick(w.browser.viewport(),Qt.LeftButton,pos=w.browser.visualItemRect(item).center())
    QApplication.processEvents()


def test_new_empty_model_explicit_box_creation_and_second_box_parameters(qtbot):
    w = window(qtbot,empty=True)
    assert not w.document.features and not w.document.active_body_ids
    assert w.visible_volume == 0 and not w.viewport.faces
    assert 'Empty model' in w.property_info.text()
    assert w.create_box_action.isEnabled()
    w.create_box_action.trigger()
    dialog = w.housing_dialog
    for name,value in [('width',12),('depth',14),('height',16)]:
        dialog.fields[name].setValue(value)
    qtbot.mouseClick(dialog.apply_button,Qt.LeftButton)
    a = w.document.features[-1].id
    assert w.document.body_name(a) == 'Box 1'
    assert w.current_visible_body_ids() == (a,)
    assert volume(w.document.solid_shapes[a]) == pytest.approx(12*14*16)
    b = w.document.add_box(BoxParameters(8,10,6))
    w.refresh()
    w.browser.setCurrentItem(w.browser_items[('box',b)])
    assert w.fields['width'].value() == 8
    w.fields['width'].setValue(9)
    qtbot.mouseClick(w.apply_button,Qt.LeftButton)
    assert w.document.feature(b).parameters.width == 9
    assert w.document.feature(a).parameters.width == 12
    assert set(w.current_visible_body_ids()) == {a,b}
    assert w.document.body_name(b) == 'Box 2'
    assert all(isfinite(x) for x in w.viewport.renderer.GetActiveCamera().GetPosition())


def test_real_rename_dialog_changes_logical_name_without_regeneration(qtbot,monkeypatch,tmp_path):
    w = window(qtbot,empty=True)
    a,b = boxes(w)
    select(w,a)
    shape = w.document.shape
    undo = len(w.document._undo)
    def forbidden(*args,**kwargs):
        raise AssertionError('Body metadata must not regenerate geometry')
    monkeypatch.setattr(w.document,'_regenerate',forbidden)
    def rename_dialog():
        dialog = next(widget for widget in QApplication.topLevelWidgets() if isinstance(widget,QInputDialog) and widget.isVisible())
        dialog.setTextValue('Sun shell')
        dialog.accept()
    QTimer.singleShot(0,rename_dialog)
    w.rename_body_action.trigger()
    assert w.document.body_name(a) == 'Sun shell'
    assert w.document.body_name(b) == 'Box 2'
    assert w.document.shape is shape
    assert len(w.document._undo) == undo+1
    assert w.browser_items[('body',a)].text(0) == 'Sun shell'
    assert w.body_label(a) == 'Sun shell'
    path = tmp_path/'named-bodies.hcad'
    w.document.save(path)
    loaded = Document.load(path)
    assert loaded.body_name(a) == 'Sun shell'


def test_body_visibility_all_hidden_retains_geometry_and_native_preferences(qtbot,tmp_path):
    w = window(qtbot,empty=True)
    a,b = boxes(w)
    shapes = dict(w.document.solid_shapes)
    assert w.set_body_visibility((a,),False)
    assert w.current_visible_body_ids() == (b,)
    assert w.visible_volume == pytest.approx(8*10*6)
    assert w.set_body_visibility((b,),False)
    assert not w.current_visible_body_ids() and not w.viewport.faces
    assert w.visible_volume == 0
    assert w.document.active_body_ids == {a,b}
    assert all(w.document.solid_shapes[i] is shape for i,shape in shapes.items())
    path = tmp_path/'hidden-bodies.hcad'
    w.document.save(path)
    loaded = Document.load(path)
    assert not loaded.visible_body_ids and loaded.active_body_ids == {a,b}
    assert w.set_body_visibility((a,b),True)
    assert set(w.current_visible_body_ids()) == {a,b}


def test_temporary_isolation_does_not_change_document_history_or_persist(qtbot,tmp_path):
    w = window(qtbot,empty=True)
    a,b = boxes(w)
    path = tmp_path/'isolation.hcad'
    w.document.save(path)
    before = w.document.features,tuple(w.document._undo)
    select(w,a)
    w.isolate_bodies_action.trigger()
    assert w.current_visible_body_ids() == (a,)
    assert (w.document.features,tuple(w.document._undo)) == before
    assert not w.document.dirty
    assert Document.load(path).visible_body_ids == {a,b}
    w.restore_bodies_action.trigger()
    assert set(w.current_visible_body_ids()) == {a,b}
    assert w.set_body_visibility((b,),False)
    select(w,a)
    w.isolate_selected_bodies()
    w.restore_body_visibility()
    assert w.current_visible_body_ids() == (a,)


def test_browser_and_target_highlighting_is_cached_temporary_and_exact(qtbot,monkeypatch):
    w = window(qtbot,empty=True)
    a,b = boxes(w)
    d = w.document
    state = d.features,tuple(d._undo),d.shape
    def forbidden(*args,**kwargs):
        raise AssertionError('Target feedback must not regenerate')
    monkeypatch.setattr(d,'_regenerate',forbidden)
    select(w,a)
    assert w.body_highlight.ids == (a,)
    assert w.body_highlight.actor.GetVisibility()
    assert w.body_highlight.mapper.GetInput().GetNumberOfPolys() == 12
    built = w.body_highlight.builds
    for _ in range(4):
        w.highlight_bodies((a,))
    assert w.body_highlight.builds == built
    w.highlight_bodies((a,b))
    assert w.body_highlight.mapper.GetInput().GetNumberOfPolys() == 24
    assert (d.features,tuple(d._undo),d.shape) == state
    w.shell_action.trigger()
    dialog = w.housing_dialog
    dialog.target.setCurrentIndex(dialog.target.findData(b))
    assert w.body_highlight.ids == (b,)
    qtbot.mouseClick(dialog.cancel_button,Qt.LeftButton)
    assert not w.body_highlight.actor.GetVisibility()
    assert (d.features,tuple(d._undo),d.shape) == state


def test_legacy_unnamed_box_can_be_deleted_deliberately_and_undone(qtbot):
    w = window(qtbot)
    identifier = w.document.features[0].id
    select(w,identifier)
    w.browser.setFocus()
    qtbot.keyClick(w.browser,Qt.Key_Delete)
    assert not w.document.features and not w.document.active_body_ids
    w.undo()
    assert identifier in w.document.active_body_ids
    assert ('body',identifier) in w.browser_items


def test_same_geometry_new_sketch_and_rename_reuse_native_display(qtbot,monkeypatch):
    w = window(qtbot,empty=True)
    a = w.document.add_box(BoxParameters(12,14,16))
    w.refresh()
    original = w.viewport.prepare_shape
    meshes = []
    def prepare(*args,**kwargs):
        meshes.append(1)
        return original(*args,**kwargs)
    monkeypatch.setattr(w.viewport,'prepare_shape',prepare)
    w.browser.setCurrentItem(w.browser_items[('plane','XY')])
    w.new_sketch_action.trigger()
    assert w.viewport.sketch.active_id
    assert not meshes
    w.finish_sketch()
    select(w,a)
    def forbidden(*args,**kwargs):
        raise AssertionError('Presentation must not regenerate the feature history')
    monkeypatch.setattr(w.document,'_regenerate',forbidden)
    assert w.rename_body('Housing')
    assert not meshes
    assert w.set_body_visibility((a,),False)
    assert len(meshes) == 1  # A changed visible-body filter needs a new display.
    assert w.set_body_visibility((a,),True)
    assert len(meshes) == 2
    select(w,a)
    w.isolate_selected_bodies()
    assert not w.document.body_visible(a) is False
    w.restore_body_visibility()
    assert w.document.body_name(a) == 'Housing'


def test_optional_highlight_failure_preserves_model_and_reports_display_limit(qtbot,monkeypatch):
    import hero_cad.ui.body_highlight as module
    w = window(qtbot,empty=True)
    a,b = boxes(w)
    state = w.document.features,tuple(w.document._undo),w.document.shape
    w.body_highlight.cache.clear()
    def unavailable(*args,**kwargs):
        raise ValueError('test display failure')
    monkeypatch.setattr(module,'tessellate',unavailable)
    w.highlight_bodies((a,))
    assert not w.body_highlight.actor.GetVisibility()
    assert 'highlight unavailable' in w.statusBar().currentMessage()
    assert (w.document.features,tuple(w.document._undo),w.document.shape) == state


def test_named_new_body_edit_and_operation_transitions_preserve_correct_owner(qtbot,tmp_path):
    from hero_cad.sketch import Circle
    from hero_cad.profiles import regions
    w = window(qtbot,empty=True)
    target = w.document.add_box(BoxParameters(12,14,16))
    plane = w.document.add_offset_plane('plane:XY',16)
    sid = w.document.add_plane_sketch(plane)
    w.document.add_entity(sid,Circle(5,5,1))
    w.refresh()
    region = regions(w.document.feature(sid).parameters)[0]
    panel = w.operation_panel
    panel.open(source=(sid,region.outer_id,region.hole_ids),profiles=(region.reference,))
    panel.distance.setValue(4)
    qtbot.mouseClick(panel.preview_button,Qt.LeftButton)
    qtbot.mouseClick(panel.apply_button,Qt.LeftButton)
    feature = w.document.features[-1]
    assert feature.type == 'extrude'
    select(w,feature.id)
    assert w.rename_body('Mount pillar')
    assert w.set_body_visibility((feature.id,),False)
    w.edit_operation()
    panel.distance.setValue(6)
    qtbot.mouseClick(panel.preview_button,Qt.LeftButton)
    qtbot.mouseClick(panel.apply_button,Qt.LeftButton)
    assert w.document.body_name(feature.id) == 'Mount pillar'
    assert not w.document.body_visible(feature.id)
    assert w.document.feature(feature.id).parameters.distance == 6
    assert w.document.body_identity(feature.id) == feature.id
    w.edit_operation()
    panel.operation.setCurrentIndex(panel.operation.findData('join'))
    panel.target.setCurrentIndex(panel.target.findData(target))
    qtbot.mouseClick(panel.preview_button,Qt.LeftButton)
    qtbot.mouseClick(panel.apply_button,Qt.LeftButton)
    assert w.document.feature(feature.id).parameters.operation == 'join'
    assert w.document.body_identity(feature.id) == target
    assert w.document.body_name(feature.id) == 'Box 1'
    w.edit_operation()
    panel.operation.setCurrentIndex(panel.operation.findData('new'))
    qtbot.mouseClick(panel.preview_button,Qt.LeftButton)
    qtbot.mouseClick(panel.apply_button,Qt.LeftButton)
    assert w.document.feature(feature.id).parameters.operation == 'new'
    assert w.document.body_identity(feature.id) == feature.id
    assert w.document.body_name(feature.id) != 'Box 1'
    assert {target,feature.id} == w.document.active_body_ids
    path = tmp_path/'operation-bodies.hcad'
    w.document.save(path)
    loaded = Document.load(path)
    assert loaded.features == w.document.features


def test_isolation_can_inspect_hidden_body_and_restore_exact_previous_visibility(qtbot,tmp_path):
    w = window(qtbot,empty=True)
    a,b = boxes(w)
    assert w.set_body_visibility((a,),False)
    path = tmp_path/'hidden-isolation.hcad'
    w.document.save(path)
    before = w.document.features,tuple(w.document._undo),w.document.shape
    assert w.current_visible_body_ids() == (b,)
    select(w,a)
    w.isolate_bodies_action.trigger()
    assert w.current_visible_body_ids() == (a,)
    assert not w.document.body_visible(a)
    assert w.document.body_visible(b)
    assert not w.document.dirty
    assert (w.document.features,tuple(w.document._undo),w.document.shape) == before
    w.document.save(path)
    assert Document.load(path).visible_body_ids == {b}
    w.restore_bodies_action.trigger()
    assert w.current_visible_body_ids() == (b,)
    assert not w.document.body_visible(a)
    assert (w.document.features,tuple(w.document._undo),w.document.shape) == before


def test_clicking_already_current_body_overrides_previous_viewport_face(qtbot):
    w = window(qtbot,empty=True)
    a,b = boxes(w)
    select(w,a)
    face = w.document.face_maps[b]['+Z']
    w.viewport.select_face(face,(4,5,6))
    assert w.selected_body_ids() == (b,)
    assert not w.body_highlight.actor.GetVisibility()
    select(w,a)
    assert not w.viewport.selections
    assert w.selected_body_ids() == (a,)
    assert w.body_highlight.ids == (a,)
