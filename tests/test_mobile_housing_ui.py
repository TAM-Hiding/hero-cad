from math import pi
from dataclasses import replace
import pytest
from PySide6.QtCore import Qt
from hero_cad.document import Document
from hero_cad.geometry import volume
from hero_cad.profiles import regions
from hero_cad.sketch import Arc, Line, Rectangle, Circle
from test_sketch_ui import window, enter


def select_profile(w,sid):
    region = regions(w.document.feature(sid).parameters)[0]
    w.viewport.profiles.selection = (sid,region)
    w.update_actions()
    return region


def test_numeric_semicircle_is_atomic_editable_and_persistent(qtbot,tmp_path):
    w = window(qtbot)
    sid = enter(w)
    assert w.arc_action.isEnabled()
    w.arc_action.trigger()
    dialog = w.housing_dialog
    dialog.fields['radius'].setValue(12.345678901)
    before = len(w.document._undo)
    qtbot.mouseClick(dialog.apply_button,Qt.LeftButton)
    arc,line = w.document.feature(sid).parameters.entities
    assert isinstance(arc,Arc) and isinstance(line,Line)
    assert arc.radius == 12.345678901 and arc.endpoints == line.points
    assert len(w.document._undo) == before+1
    assert len(regions(w.document.feature(sid).parameters)) == 1
    w.browser.setCurrentItem(w.browser_items[('entity',sid,arc.id)])
    assert w.entity_fields['start'].suffix() == ' °'
    assert w.entity_fields['sweep'].suffix() == ' °'
    path = tmp_path/'semicircle.hcad'
    w.document.save(path)
    assert Document.load(path).features == w.document.features
    w.undo()
    assert not w.document.feature(sid).parameters.entities
    w.redo()
    assert w.document.feature(sid).parameters.entities == (arc,line)


def test_invalid_arc_does_not_change_document_and_cancel_preserves(qtbot):
    w = window(qtbot)
    enter(w)
    w.arc_action.trigger()
    dialog = w.housing_dialog
    before = w.document.features
    dialog.fields['sweep'].setValue(90)
    qtbot.mouseClick(dialog.apply_button,Qt.LeftButton)
    assert '180' in dialog.feedback.text()
    assert w.document.features == before
    qtbot.mouseClick(dialog.cancel_button,Qt.LeftButton)
    assert w.document.features == before


def test_revolve_and_shell_real_forms_edit_history_and_bodies(qtbot,tmp_path):
    w = window(qtbot)
    sid = enter(w)
    arc = Arc(0,0,10,-90,180)
    a,b = arc.endpoints
    axis = Line(*a,*b)
    w.document.add_entities(sid,(arc,axis))
    w.refresh()
    select_profile(w,sid)
    w.revolve_action.trigger()
    dialog = w.housing_dialog
    assert dialog.axis.currentData() == axis.id
    qtbot.mouseClick(dialog.apply_button,Qt.LeftButton)
    revolved = w.document.features[-1]
    assert revolved.type == 'revolve'
    assert volume(w.document.solid_shapes[revolved.id]) == pytest.approx(4*pi*1000/3)
    assert not w.viewport.sketch.active_id
    assert not w.show_base_box.isChecked()
    assert ('revolve',revolved.id) in w.browser_items
    w.shell_action.trigger()
    dialog = w.housing_dialog
    dialog.target.setCurrentIndex(dialog.target.findData(revolved.id))
    dialog.fields['thickness'].setValue(2)
    qtbot.mouseClick(dialog.apply_button,Qt.LeftButton)
    shelled = w.document.features[-1]
    assert shelled.type == 'shell'
    assert volume(w.document.solid_shapes[shelled.id]) == pytest.approx(4*pi*(10**3-8**3)/3)
    assert ('shell',shelled.id) in w.browser_items
    w.edit_operation()
    dialog = w.housing_dialog
    dialog.fields['thickness'].setValue(1)
    qtbot.mouseClick(dialog.apply_button,Qt.LeftButton)
    assert w.document.feature(shelled.id).parameters.thickness == 1
    assert volume(w.document.solid_shapes[shelled.id]) == pytest.approx(4*pi*(10**3-9**3)/3)
    path = tmp_path/'sphere-shell.hcad'
    w.document.save(path)
    assert Document.load(path).features == w.document.features


def test_to_face_extent_available_for_new_and_join_and_retains_edit_reference(qtbot):
    w = window(qtbot)
    plane = w.document.add_offset_plane('plane:XY',30)
    sid = w.document.add_plane_sketch(plane)
    circle = Circle(5,5,1)
    w.document.add_entity(sid,circle)
    w.refresh()
    reference = next(r for r,_,_ in w.document.surface_targets()
                     if r.surface == 'plane' and r.normal == (0.,0.,1.))
    region = regions(w.document.feature(sid).parameters)[0]
    w.operation_panel.open(source=(sid,region.outer_id,region.hole_ids),profiles=(region.reference,))
    panel = w.operation_panel
    panel.extent.setCurrentIndex(panel.extent.findData('to_face'))
    panel.direction.setCurrentIndex(panel.direction.findData(-1))
    panel.termination.setCurrentIndex(panel.termination_index(reference))
    panel.distance.setValue(999)
    assert panel.termination.isVisible() and panel.termination.isEnabled()
    assert not panel.distance.isEnabled()
    for operation in ('new','join'):
        panel.operation.setCurrentIndex(panel.operation.findData(operation))
        assert panel.extent.isEnabled()
        assert panel.definition().parameters.extent == 'to_face'
    assert panel.preview()
    assert panel.commit()
    f = w.document.features[-1]
    assert f.parameters.termination == reference
    assert volume(w.document.solid_shapes[f.id]) == pytest.approx(24000+10*pi)
    w.edit_operation()
    assert panel.termination.currentData() == reference
    assert panel.extent.currentData() == 'to_face'
    panel.cancel()


def test_split_form_preserves_two_selectable_bodies_and_finite_default(qtbot):
    w = window(qtbot)
    target = w.document.features[0].id
    sid = w.document.add_sketch('XY')
    rectangle = Rectangle(0,0,20,30)
    w.document.add_entity(sid,rectangle)
    w.refresh()
    select_profile(w,sid)
    w.split_action.trigger()
    dialog = w.housing_dialog
    assert not dialog.through.isChecked()
    dialog.fields['distance'].setValue(20)
    qtbot.mouseClick(dialog.apply_button,Qt.LeftButton)
    first,second = w.document.features[-2:]
    assert (first.type,second.type) == ('split','split_part')
    assert target not in w.document.active_body_ids
    assert w.document.active_body_ids == {first.id,second.id}
    assert sum(volume(w.document.solid_shapes[i]) for i in w.document.active_body_ids) == pytest.approx(24000)
    for f in (first,second):
        w.browser.setCurrentItem(w.browser_items[(f.type,f.id)])
        assert w.selected_body_ids() == (f.id,)
    w.undo()
    assert target in w.document.active_body_ids


def test_negative_revolve_angle_survives_native_reopen_and_operation_edit(qtbot,tmp_path):
    w = window(qtbot)
    sid = w.document.add_sketch('XY')
    rectangle = Rectangle(0,0,4,8)
    axis = Line(0,-1,0,9,construction=True)
    w.document.add_entities(sid,(rectangle,axis))
    w.refresh()
    select_profile(w,sid)
    w.revolve_action.trigger()
    dialog = w.housing_dialog
    dialog.fields['angle'].setValue(-90)
    qtbot.mouseClick(dialog.apply_button,Qt.LeftButton)
    feature = w.document.features[-1]
    assert feature.type == 'revolve' and feature.parameters.angle == -90
    assert volume(w.document.solid_shapes[feature.id]) == pytest.approx(32*pi)
    path = tmp_path/'negative-revolve.hcad'
    w.document.save(path)
    w.document = Document.load(path)
    w.refresh()
    w.browser.setCurrentItem(w.browser_items[('revolve',feature.id)])
    w.edit_operation()
    dialog = w.housing_dialog
    assert dialog.fields['angle'].value() == -90
    dialog.fields['angle'].setValue(-180)
    qtbot.mouseClick(dialog.apply_button,Qt.LeftButton)
    assert w.document.feature(feature.id).parameters.angle == -180
    assert volume(w.document.solid_shapes[feature.id]) == pytest.approx(64*pi)
