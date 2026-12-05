"""New feature outputs use the existing browser, Properties and export gates."""
from dataclasses import replace
import pytest
from hero_cad.booleans import bounds
from hero_cad.document import Document
from hero_cad.geometry import volume
from hero_cad.manufacturing_export import export_document
from hero_cad.profiles import regions
from hero_cad.sketch import Rectangle
from test_sketch_ui import window


def extrusion(qtbot, extent, **distances):
    w = window(qtbot, empty=True)
    sid = w.document.add_sketch('XY')
    rectangle = Rectangle(0, 0, 8, 5)
    w.document.add_entity(sid, rectangle)
    identifier = w.document.add_extrusion(sid, rectangle.id, extent=extent, **distances)
    w.refresh()
    return w, sid, identifier


@pytest.mark.parametrize('extent,values,edited,limits',[
    ('symmetric', {'distance':4}, {'distance':8}, (-4,4)),
    ('two_sides', {'distance':4,'distance2':2}, {'distance':7,'distance2':3}, (-3,7)),
])
def test_bilateral_properties_edit_exact_geometry_and_reopen(qtbot,tmp_path,extent,values,edited,limits):
    w,sid,identifier = extrusion(qtbot, extent, **values)
    w.browser.setCurrentItem(w.browser_items[('extrude',identifier)])
    previous = w.document.features
    for name,value in edited.items():
        assert w.entity_fields[name].isEnabled()
        w.entity_fields[name].setValue(value)
    w.entity_apply.click()
    shape = w.document.solid_shapes[identifier]
    assert bounds(shape)[4:] == pytest.approx(limits, abs=1e-12)
    assert volume(shape) == pytest.approx(40*(limits[1]-limits[0]), abs=1e-9)
    accepted = w.document.features
    w.undo(); assert w.document.features == previous
    w.redo(); assert w.document.features == accepted
    w.document.save(tmp_path/'bilateral.hcad')
    assert Document.load(w.document.path).features == accepted


def test_disconnected_output_browser_edit_and_unresolved_export_are_conservative(qtbot,tmp_path):
    w = window(qtbot, empty=True)
    d = w.document
    sid = d.add_sketch('XY')
    rectangles = Rectangle(0,0,4,5), Rectangle(12,0,4,5)
    d.add_entities(sid, rectangles)
    primary = d.add_multi_extrusion(sid, tuple(r.reference for r in regions(d.feature(sid).parameters)), distance=6)
    part = next(f for f in d.features if f.type == 'extrude_part')
    w.refresh()
    assert len(d.active_body_ids) == 2
    assert all(('body',identifier) in w.browser_items for identifier in d.active_body_ids)
    w.browser.setCurrentItem(w.browser_items[('extrude_part',part.id)])
    w.edit_operation()
    assert w.operation_panel.edit_id == primary
    w.operation_panel.cancel()
    # Remove the source of one persisted component. Recoverable invalid history
    # must never result in an all-bodies export silently omitting that component.
    removed = next(entity for entity in rectangles if entity.id in part.parameters.profile_ids)
    d.update_entity(sid, replace(removed, construction=True))
    assert any(not status.valid for status in d.statuses.values())
    destination = tmp_path/'invalid.step'
    destination.write_bytes(b'previous export')
    with pytest.raises(ValueError, match='Resolve|Repair|resolve'):
        export_document(d, destination, 'step')
    assert destination.read_bytes() == b'previous export'
    d.undo()
    assert all(status.valid for status in d.statuses.values()) and len(d.active_body_ids) == 2


def test_acceptance_model_visibility_isolation_and_named_body_reopen(qtbot,tmp_path):
    from tools.build_direct_acceptance import model
    from hero_cad.transforms import current_body
    from hero_cad.persistence import serialize
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
    from vtkmodules.util.numpy_support import vtk_to_numpy
    w = window(qtbot, empty=True)
    w.document, metadata = model()
    d = w.document
    w.refresh(fit=True)
    body = current_body(d, metadata['carriage_owner'])
    w.browser.setCurrentItem(w.browser_items[('body',body)])
    definitions, shape = serialize(d.features), d.shape
    assert w.isolate_selected_bodies()
    assert w.current_visible_body_ids() == (body,)
    assert serialize(d.features) == definitions and d.shape is shape
    assert w.restore_body_visibility()
    assert len(w.current_visible_body_ids()) == 4
    assert w.set_body_visibility((body,),False)
    assert body not in w.current_visible_body_ids() and d.shape is shape
    d.save(tmp_path/'hidden-body.hcad')
    loaded = Document.load(d.path)
    assert not loaded.body_visible(body) and loaded.body_name(body) == 'Sliding Carriage'
    assert len(loaded.saved_positions(metadata['carriage_owner'])) == 4
    assert w.set_body_visibility((body,),True)
    w.viewport.GetRenderWindow().Render()
    capture = vtkWindowToImageFilter()
    capture.SetInput(w.viewport.GetRenderWindow()); capture.Update()
    pixels = vtk_to_numpy(capture.GetOutput().GetPointData().GetScalars())
    assert (pixels.max(axis=0)-pixels.min(axis=0)).max() > 30
