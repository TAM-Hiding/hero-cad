"""Real grid-family coverage, CAD preview outlines and appearance restoration."""
from dataclasses import replace

import numpy as np
import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QPushButton

from hero_cad.document import Document
from hero_cad.features import BoxParameters
from hero_cad.palette import PREFIX as PALETTE_PREFIX
from hero_cad.persistence import serialize
from hero_cad.preferences import Preferences
from hero_cad.presentation_options import PREFIX, validated_options
from hero_cad.sketch import Circle, FaceReference
from hero_cad.ui.display_geometry import edge_mesh
from hero_cad.ui.main_window import MainWindow
from hero_cad.ui.preferences_dialog import PreferencesDialog
from test_sketch_ui import enter
from test_sketch_visibility import capture


def window(qtbot, tmp_path):
    w = MainWindow(document=Document(BoxParameters()),
                   settings=QSettings(str(tmp_path/'appearance.ini'), QSettings.IniFormat))
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    return w


def family_coverage(v, frame, pixels):
    """Peak contrast and integrated coverage across each full line footprint."""
    background = np.array(v.renderer.GetBackground())*255
    values = []
    for axis in (0, 1):
        measurements = []
        for index in (-7, -3, 3, 7):
            local = (index, .43) if axis == 0 else (.43, index)
            v.renderer.SetWorldPoint(*frame.to_world(local), 1)
            v.renderer.WorldToDisplay()
            x, y, _ = v.renderer.GetDisplayPoint()
            x, y = round(x), round(y)
            patch = pixels[y-2:y+3, x-3:x+4] if axis == 0 else pixels[y-3:y+4, x-2:x+3]
            # Average along the line, integrate perpendicular to it. Each sample
            # is remote from grid intersections and covers both MSAA edge pixels.
            stripe = (patch-background).mean(axis=0 if axis == 0 else 1).mean(axis=1)
            measurements.append((stripe.max(), stripe.sum()))
        values.append(np.mean(measurements, axis=0))
    return np.array(values)


@pytest.mark.parametrize('support', ['XY', 'XZ', 'face', 'offset'])
def test_grid_two_families_keep_equal_coverage_after_fractional_pan_and_tiny_roll(qtbot, tmp_path, support, monkeypatch):
    w = window(qtbot, tmp_path)
    d, v = w.document, w.viewport
    if support in ('XY', 'XZ'):
        sid = enter(w, support)
    else:
        if support == 'face':
            sid = d.add_face_sketch(FaceReference(d.features[0].id, '+Z'))
        else:
            plane = d.add_offset_plane('plane:XY', 100)
            sid = d.add_plane_sketch(plane)
        w.refresh()
        w.browser.setCurrentItem(w.browser_items[('sketch', sid)])
        w.edit_sketch()
    w.show_base_box.setChecked(False)
    w.axes_action.setChecked(False)
    w.tool_island.hide()
    w.auto_grid_action.setChecked(False)
    w.manual_grid_spacing.setValue(1)
    v.sketch.origin_actor.VisibilityOff()
    v.support_actor.VisibilityOff()
    for _, actor in (w.construction_planes.normal, w.construction_planes.selected):
        actor.VisibilityOff()
    # The negative control reproduces a specific physical-pixel phase. Settle
    # native layout before choosing a 10-physical-pixel interval; a pending
    # three-pixel viewport resize would otherwise change that phase on CI.
    v.setFixedSize(672, 696)
    QApplication.processEvents()
    qtbot.waitUntil(lambda: tuple(v.GetRenderWindow().GetSize()) == (672, 696))
    frame = d.feature(sid).parameters.frame
    camera, g = v.renderer.GetActiveCamera(), v.sketch.guides
    camera.SetViewUp(*frame.v)
    camera.SetFocalPoint(*frame.to_world((0, .05)))
    camera.SetPosition(*(camera.GetFocalPoint()[i]+100*frame.normal[i] for i in range(3)))
    camera.Roll(.001)
    camera.SetParallelScale(v.GetRenderWindow().GetSize()[1]/20)
    v.clamp_zoom()
    g.update()
    before = serialize(d.features)
    corrected = family_coverage(v, frame, capture(v))
    assert np.min(corrected[:, 0]) > 20  # Both families are visibly nonblank.
    assert abs(corrected[0, 0]-corrected[1, 0]) <= 2
    assert abs(corrected[0, 1]-corrected[1, 1]) <= 2
    # Reproduce the former raster phase: one family's coverage is spread over
    # two half-strength pixels, the other concentrated in one. Total coverage
    # stays equal, so this is a legibility defect, not lost geometric lines.
    uniforms = g.minor_actor.GetShaderProperty().GetVertexCustomUniforms()
    with monkeypatch.context() as patch:
        # Camera/layout observers must not restore the corrected uniform while
        # deliberately rendering its former value for this negative control.
        patch.setattr(g, 'update', lambda: None)
        uniforms.SetUniformf('gridAlign', 1.)
        uniforms.SetUniformf('gridCenter', .5)
        original = family_coverage(v, frame, capture(v))
    assert abs(original[0, 0]-original[1, 0]) >= 10
    assert abs(original[0, 1]-original[1, 1]) <= 2
    g.update()
    for mode in ('Orange', 'Celadon', 'Off'):
        v.set_xray_mode(mode)
        w.presentation.set_high_vis(mode != 'Off')
        image = capture(v)
        measured = family_coverage(v, frame, image)
        assert abs(measured[0, 0]-measured[1, 0]) <= 2
        assert measured.min() > 15
    assert serialize(d.features) == before
    for mapper in (g.grid_mapper, g.minor_mapper):
        mesh = mapper.GetInput()
        for index in range(mesh.GetNumberOfLines()):
            cell = mesh.GetCell(index)
            a, b = (frame.to_local(mesh.GetPoint(cell.GetPointId(j))) for j in (0, 1))
            coordinate = a[0] if abs(a[0]-b[0]) < 1e-8 else a[1]
            assert coordinate == pytest.approx(round(coordinate), abs=1e-10)


def test_unchanged_grid_reuses_buffers_on_pointer_updates_and_camera_rotation(qtbot, tmp_path, monkeypatch):
    w = window(qtbot, tmp_path)
    enter(w)
    v, g = w.viewport, w.viewport.sketch.guides
    g.update()
    buffers = tuple(mapper.GetInput() for mapper in (g.grid_mapper, g.minor_mapper, *[m for m, _ in g.axes]))
    with monkeypatch.context() as patch:
        patch.setattr('hero_cad.ui.guides.paths_mesh', lambda *_: pytest.fail('Unchanged lattice was rebuilt'))
        for _ in range(30):
            g.update()
        v.renderer.GetActiveCamera().Azimuth(17)
        g.update()
        w.snap_grid_action.setChecked(False)
        g.update()
    assert tuple(mapper.GetInput() for mapper in (g.grid_mapper, g.minor_mapper, *[m for m, _ in g.axes])) == buffers
    assert g.grid_actor.GetVisibility() and g.minor_actor.GetVisibility()
    v.renderer.GetActiveCamera().SetParallelScale(v.renderer.GetActiveCamera().GetParallelScale()*2)
    assert g.grid_mapper.GetInput() is not buffers[0]


def test_high_vis_readable_body_and_independent_sketch_brightness_reset(qtbot, tmp_path, monkeypatch):
    w = window(qtbot, tmp_path)
    v, store = w.viewport, w.preference_store
    before = serialize(w.document.features), tuple(w.document._undo), tuple(w.document._redo)
    monkeypatch.setattr(w.document, '_regenerate', lambda *_a, **_k: pytest.fail('Appearance evaluated document'))
    original_color = v.actor.GetProperty().GetColor()
    original = capture(v)
    w.presentation.set_high_vis(True)
    assert v.actor.GetProperty().GetColor() == pytest.approx(original_color)
    store.set(PREFIX+'high_vis_body_brightness', 120)
    expected = tuple(min(1, c*1.2) for c in original_color)
    qtbot.waitUntil(lambda: np.allclose(v.actor.GetProperty().GetColor(), expected))
    store.set(PREFIX+'high_vis_inactive_brightness', 35)
    store.set(PALETTE_PREFIX+'highvis.active', '#FF00FF')
    store.set('grid/v1/color', 'Purple')
    dialog = PreferencesDialog(store, w)
    qtbot.addWidget(dialog)
    labels = tuple(dialog.categories.item(i).text() for i in range(dialog.categories.count()))
    assert {'X-ray Appearance', 'Automatic X-ray Behavior', 'Sketch Visibility', 'High Visibility Mode'} <= set(labels)
    reset = next(b for b in dialog.findChildren(QPushButton) if b.text() == 'Reset High Vis Defaults')
    reset.click()
    assert store.get(PREFIX+'high_vis_body_brightness') == 100
    assert store.get(PREFIX+'high_vis_inactive_brightness') == 85
    assert store.get(PALETTE_PREFIX+'highvis.active') is None
    assert store.get('grid/v1/color') == 'Purple'
    w.presentation.set_high_vis(False)
    restored = capture(v)
    assert np.max(abs(restored-original)) <= 2
    assert (serialize(w.document.features), tuple(w.document._undo), tuple(w.document._redo)) == before


def test_existing_high_vis_explicit_brightness_and_old_palette_remain_effective(tmp_path):
    settings = QSettings(str(tmp_path/'legacy.ini'), QSettings.IniFormat)
    settings.setValue(PREFIX+'high_vis_inactive_brightness', 32)
    preferences = Preferences(settings)
    assert preferences.get(PREFIX+'high_vis_inactive_brightness') == 32
    assert preferences.get(PREFIX+'high_vis_body_brightness') == 32
    assert not settings.contains(PREFIX+'high_vis_body_brightness')
    assert validated_options({'high_vis_inactive_brightness': 32}) == {
        'high_vis_inactive_brightness': 32, 'high_vis_body_brightness': 32}
    assert validated_options({'high_vis_inactive_brightness': 32, 'high_vis_body_brightness': 100})['high_vis_body_brightness'] == 100


@pytest.mark.parametrize('kind', ['sphere', 'hollow'])
def test_revolve_preview_has_exact_cad_outlines_without_triangle_edges(qtbot, kind):
    from test_interactive_revolve import fixture, window as revolve_window, open_revolve, state
    d, p, _ = fixture(kind)
    p = replace(p, angle=180)
    w = revolve_window(qtbot, d)
    before = state(d)
    dialog = open_revolve(w, p)
    preview = dialog.live_preview
    qtbot.waitUntil(lambda: preview.state == 'valid')
    assert not preview.actor.GetProperty().GetEdgeVisibility()
    assert preview.wire.actor.GetVisibility()
    assert preview.wire.mapper.GetInput().GetNumberOfLines() == edge_mesh(preview.result.shape).GetNumberOfLines()
    w.viewport.orient('Isometric')
    shown = capture(w.viewport)
    wire_mesh = preview.wire.mapper.GetInput()
    preview.wire.clear()
    without = capture(w.viewport)
    assert np.count_nonzero(np.max(abs(shown-without), axis=2) > 3) > 10
    preview.wire.set_mesh(wire_mesh)
    assert np.ptp(shown) > 50
    w.presentation.set_high_vis(True)
    assert not preview.actor.GetProperty().GetEdgeVisibility()
    assert preview.wire.actor.GetProperty().GetOpacity() == pytest.approx(.8)
    w.presentation.set_high_vis(False)
    dialog.reject()
    assert not w.viewport.renderer.HasViewProp(preview.wire.actor)
    assert state(d) == before


def test_exact_extrusion_preview_outlines_and_debug_mode_do_not_enter_document(qtbot, tmp_path):
    w = window(qtbot, tmp_path)
    d, v = w.document, w.viewport
    sid = d.add_sketch('XY')
    circle = Circle(-8, -6, 5)
    d.add_entity(sid, circle)
    w.refresh()
    before = serialize(d.features), tuple(d._undo)
    panel = w.operation_panel
    panel.open(source=(sid, circle.id, ()))
    panel.operation.setCurrentIndex(panel.operation.findData('new'))
    panel.distance.setValue(12)
    assert panel.preview()
    assert not panel.actor.GetProperty().GetEdgeVisibility()
    assert panel.wire.actor.GetVisibility()
    assert panel.wire.mapper.GetInput().GetNumberOfLines() > 0
    shown = capture(v)
    wire_mesh = panel.wire.mapper.GetInput()
    panel.wire.clear()
    without = capture(v)
    assert np.count_nonzero(np.max(abs(shown-without), axis=2) > 3) > 20
    panel.wire.set_mesh(wire_mesh)
    v.set_display_mode('Mesh Debug')
    assert panel.actor.GetProperty().GetEdgeVisibility()
    v.set_display_mode('Shaded with CAD Edges')
    assert not panel.actor.GetProperty().GetEdgeVisibility()
    panel.cancel()
    assert not panel.wire.actor.GetVisibility()
    assert (serialize(d.features), tuple(d._undo)) == before


def test_rigid_preview_outlines_follow_cached_matrix_without_kernel_work(qtbot, monkeypatch):
    from hero_cad.ui.body_transform import move
    from test_body_transform_ui import setup, state
    w, _, _ = setup(qtbot)
    d, v = w.document, w.viewport
    before = state(d)
    dialog = move(w)
    preview = dialog.live_preview
    wire_mesh = preview.wire.mapper.GetInput()
    assert wire_mesh.GetNumberOfLines() == 12
    monkeypatch.setattr('hero_cad.ui.preview_edges.edge_mesh',
                        lambda *_: pytest.fail('Pointer movement rebuilt CAD preview edges'))
    monkeypatch.setattr(d, '_regenerate',
                        lambda *_a, **_k: pytest.fail('Pointer movement regenerated document'))
    dialog.fields['tX'].setValue(4)
    dialog.rotation_axis.setCurrentText('Z')
    dialog.fields['angle'].setValue(35)
    assert preview.wire.mapper.GetInput() is wire_mesh
    assert preview.wire.actor.GetUserMatrix() is preview.actor.GetUserMatrix()
    assert not preview.actor.GetProperty().GetEdgeVisibility()
    shown = capture(v)
    preview.wire.clear()
    without = capture(v)
    assert np.count_nonzero(np.max(abs(shown-without), axis=2) > 3) > 20
    dialog.reject()
    assert not v.renderer.HasViewProp(preview.wire.actor)
    assert state(d) == before
