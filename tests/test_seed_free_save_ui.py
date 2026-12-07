"""Saving through File preserves committed geometry in each Properties context."""
import json

import pytest
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMessageBox

from hero_cad.document import Document
from hero_cad.features import BoxParameters
from hero_cad.geometry import volume
from hero_cad.persistence import serialize
from hero_cad.sketch import Rectangle
from hero_cad.ui.export_dialog import ExportDialog
from test_manufacturing_export import read_step, read_stl
from test_sketch_ui import window


def save_as_action(w):
    return next(action for action in w.findChildren(QAction) if action.text() == 'Save &As…')


def assert_save_preserves(w, path, action):
    document = w.document
    features, shape = document.features, document.shape
    history = tuple(document._undo), tuple(document._redo)
    active = frozenset(document.active_body_ids)
    visible = w.current_visible_body_ids()
    action.trigger()
    assert document.path == path
    assert document.features is features and document.shape is shape
    assert history == (tuple(document._undo), tuple(document._redo))
    assert frozenset(document.active_body_ids) == active
    assert w.current_visible_body_ids() == visible
    assert json.loads(path.read_text()) == serialize(features)
    reopened = Document.load(path)
    assert reopened.features == features
    assert reopened.active_body_ids == active
    for identifier in active:
        assert reopened.body_identity(identifier) == document.body_identity(identifier)
        assert reopened.body_name(identifier) == document.body_name(identifier)
        assert reopened.body_visible(identifier) == document.body_visible(identifier)
        assert reopened.saved_positions(identifier) == document.saved_positions(identifier)
        assert volume(reopened.solid_shapes[identifier]) == pytest.approx(volume(document.solid_shapes[identifier]))


def test_empty_seed_free_and_intentional_box_save(qtbot, tmp_path, monkeypatch):
    w = window(qtbot, empty=True)
    original, copy = tmp_path/'empty.hcad', tmp_path/'copy.hcad'
    destinations = iter([original, copy])
    monkeypatch.setattr(w, 'select_document_save_path', lambda *args: str(next(destinations)))
    assert_save_preserves(w, original, w.save_action)
    assert_save_preserves(w, copy, save_as_action(w))
    assert not w.document.active_body_ids
    box = w.document.add_box(BoxParameters())
    w.refresh()
    assert volume(w.document.solid_shapes[box]) == pytest.approx(24000)
    assert_save_preserves(w, copy, w.save_action)
    assert not Document.load(original).features


@pytest.mark.parametrize('legacy', [False, True], ids=['seed-free', 'deleted-legacy-box'])
def test_repeated_save_and_export_of_507mm3_component(qtbot, tmp_path, monkeypatch, legacy):
    w = window(qtbot, empty=not legacy)
    d = w.document
    monkeypatch.setattr(QMessageBox, 'warning', lambda *args: pytest.fail(args[2]))
    box = d.features[0].id if legacy else None
    # A disjoint prism with the same intended volume as the operator's report.
    sketch = d.add_sketch('XY')
    rect = Rectangle(60, 10, 6, 7)
    d.add_entity(sketch, rect)
    body = d.add_extrusion(sketch, rect.id, distance=507.18/42)
    d.set_body_name(body, 'Housing')
    d.set_saved_position(body, 'Assembly')
    d.set_body_visibility(body, False)
    w.refresh()
    original, copy = tmp_path/'housing.hcad', tmp_path/'revision.hcad'
    destinations = iter([original, copy])
    monkeypatch.setattr(w, 'select_document_save_path', lambda *args: str(next(destinations)))
    assert_save_preserves(w, original, w.save_action)
    if legacy:
        assert volume(d.shape) == pytest.approx(24507.18)
        for cycle in range(2):
            w.browser.setFocus()
            w.browser.setCurrentItem(w.browser_items[('box', box)])
            w.delete_action.trigger()
            assert d.active_body_ids == {body}
            assert_save_preserves(w, original, w.save_action)
            if cycle == 0:
                w.undo_action.trigger()
                assert d.active_body_ids == {box, body}
                assert_save_preserves(w, original, w.save_action)
    for key in [('body', body), ('sketch', sketch), ('extrude', body)]:
        w.browser.setCurrentItem(w.browser_items[key])
        assert_save_preserves(w, original, w.save_action)
    assert_save_preserves(w, copy, save_as_action(w))
    assert original.read_bytes() == copy.read_bytes()
    w.new_action.trigger()
    monkeypatch.setattr(w, 'select_document_open_path', lambda *args: str(copy))
    w.open_action.trigger()
    assert w.document.active_body_ids == {body}
    assert volume(w.document.shape) == pytest.approx(507.18)
    assert ('body', body) in w.browser_items
    assert not any(key[0] == 'box' for key in w.browser_items)
    assert not w.current_visible_body_ids()
    for kind in ('step', 'stl'):
        output = tmp_path/f'housing.{kind}'
        monkeypatch.setattr(ExportDialog, 'export_options', lambda self: (output, False, 'Standard'))
        assert w.export_manufacturing(kind)
        if kind == 'step':
            solids = read_step(output)
            assert len(solids) == 1 and volume(solids[0]) == pytest.approx(507.18)
        else:
            _, actual_volume, components = read_stl(output)
            assert components == 1 and actual_volume == pytest.approx(507.18)


def test_explicit_version_one_box_survives_save_as(qtbot, tmp_path, monkeypatch):
    original, copy = tmp_path/'legacy.hcad', tmp_path/'copy.hcad'
    original.write_text(json.dumps({'format': 'hero-cad', 'version': 1, 'units': 'mm',
                                    'box': {'width': 40, 'depth': 30, 'height': 20}}))
    old_contents = original.read_bytes()
    w = window(qtbot, empty=True)
    monkeypatch.setattr(w, 'select_document_open_path', lambda *args: str(original))
    w.open_action.trigger()
    assert len(w.document.active_body_ids) == 1 and volume(w.document.shape) == pytest.approx(24000)
    monkeypatch.setattr(w, 'select_document_save_path', lambda *args: str(copy))
    assert_save_preserves(w, copy, save_as_action(w))
    assert original.read_bytes() == old_contents


def test_save_as_preserves_multiple_nonbox_bodies_and_export_scopes(qtbot, tmp_path, monkeypatch):
    from math import pi
    from hero_cad.manufacturing_export import export_document
    from hero_cad.sketch import Circle

    w = window(qtbot, empty=True)
    names = ('Locating pin', 'Press sleeve', 'Guide post')
    ids = []
    for index, name in enumerate(names, 1):
        sketch = w.document.add_sketch('XY')
        circle = Circle(index * 15, 5, index)
        w.document.add_entity(sketch, circle)
        body = w.document.add_extrusion(sketch, circle.id, distance=index + 2)
        w.document.set_body_name(body, name)
        w.document.set_saved_position(body, 'Installed')
        ids.append(body)
    w.document.set_body_visibility(ids[1], False)
    w.refresh()
    path, copy = tmp_path/'assembly.hcad', tmp_path/'revision.hcad'
    paths = iter([path, copy])
    monkeypatch.setattr(w, 'select_document_save_path', lambda *args: str(next(paths)))
    assert_save_preserves(w, path, w.save_action)
    assert_save_preserves(w, path, w.save_action)
    assert_save_preserves(w, copy, save_as_action(w))
    assert path.read_bytes() == copy.read_bytes()
    w.new_action.trigger()
    monkeypatch.setattr(w, 'select_document_open_path', lambda *args: str(copy))
    w.open_action.trigger()
    assert w.document.active_body_ids == set(ids)
    assert set(w.current_visible_body_ids()) == {ids[0], ids[2]}
    for name, scope, expected in [('all', ids, [3*pi, 16*pi, 45*pi]),
                                  ('visible', w.current_visible_body_ids(), [3*pi, 45*pi])]:
        step = export_document(w.document, tmp_path/(name+'.step'), 'step', body_ids=scope)
        assert sorted(volume(solid) for solid in read_step(step)) == pytest.approx(expected)
