"""Exact parameter copies, independent IDs and ordinary native transactions."""
from dataclasses import fields, replace
from math import pi

import pytest

from hero_cad.document import Document
from hero_cad.geometry import volume
from hero_cad.profiles import regions
from hero_cad.sketch import Arc, Circle, Line, Rectangle, Slot
from hero_cad.sketch_copy import copy_anchor, translated_entities


def entities():
    return (Line(1.123456789123, -2., 8., 3., construction=True),
            Rectangle(4., 9., 12.5, 8.125, 31., construction=True),
            Circle(-20., 6., 3.876543210987),
            Slot(22., -5., 2.3, 7.7, -43., construction=True),
            Arc(15., 10., 8.25, 23., -170., construction=True))


def test_mixed_collection_translation_preserves_exact_parameters_status_and_ids():
    source = entities()
    du, dv = 13.123456789987, -8.876543210987
    copies = translated_entities(source, du, dv)
    assert len({e.id for e in source+copies}) == 10
    for original, copied in zip(source, copies):
        assert type(original) is type(copied)
        coordinates = ('x1', 'x2', 'y1', 'y2') if type(original) is Line else ('x', 'y')
        for field in fields(original):
            name = field.name
            if name == 'id':
                continue
            expected = getattr(original, name)
            if name in coordinates:
                expected += du if name.startswith('x') else dv
            assert getattr(copied, name) == expected
    assert source == entities_with_ids(source)
    assert copy_anchor(source) == source[0].points[0]
    second = translated_entities(source)
    assert {e.id for e in second}.isdisjoint(e.id for e in copies+source)
    assert replace(copies[2], radius=4).radius != source[2].radius


def entities_with_ids(source):
    return tuple(replace(value, id=original.id) for value, original in zip(entities(), source))


def test_preview_translation_reuses_ids_and_does_not_change_source():
    source = entities()
    assert [e.id for e in translated_entities(source, 10, 12, fresh_ids=False)] == [e.id for e in source]
    assert translated_entities(source, fresh_ids=False) == source
    assert copy_anchor(source[2:]) == (-20, 6)


@pytest.mark.parametrize('du,dv', [(float('nan'), 0), (0, float('inf')), (1e7, 0), (999999, 999999)])
def test_bad_translation_rejects_without_mutating_input(du, dv):
    source = entities()
    with pytest.raises(ValueError):
        translated_entities(source, du, dv)
    assert source == entities_with_ids(source)


def test_empty_anchor_and_unsupported_entity_fail_cleanly():
    with pytest.raises(ValueError, match='Select sketch'):
        copy_anchor(())
    with pytest.raises(ValueError, match='Unsupported'):
        translated_entities((object(),))
    with pytest.raises(ValueError, match='Only lines'):
        copy_anchor((object(),))


def test_cross_plane_local_copy_native_reopen_one_undo_and_extrusion(tmp_path):
    document = Document()
    xy, yz = document.add_sketch('XY'), document.add_sketch('YZ')
    original = Circle(2.123456789123, 3.987654321987, 2.5)
    document.add_entity(xy, original)
    copies = translated_entities((original, Line(8, 0, 8, 20, construction=True)), 7.25, 4.5)
    before, undo_count = document.features, len(document._undo)
    document.add_entities(yz, copies)
    assert len(document._undo) == undo_count+1
    expected = document.features
    document.undo()
    assert document.features == before
    document.redo()
    assert document.features == expected
    local = document.feature(yz).parameters
    assert local.entities[0].x == original.x+7.25
    assert local.frame.to_world((local.entities[0].x, local.entities[0].y))[0] == 0
    assert len(regions(local)) == 1
    profile = regions(local)[0]
    identifier = document.add_extrusion(yz, profile.outer_id, profile.hole_ids, 6)
    assert volume(document.solid_shapes[identifier]) == pytest.approx(pi*2.5**2*6, rel=1e-10)
    path = tmp_path/'copied.hcad'
    document.save(path)
    restored = Document.load(path)
    assert restored.features == document.features
    assert volume(restored.solid_shapes[identifier]) == pytest.approx(volume(document.solid_shapes[identifier]), rel=1e-12)
