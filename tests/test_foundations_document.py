from dataclasses import replace
import json

import pytest

from hero_cad.constraints import Anchor, Constraint, fixed
from hero_cad.document import Document
from hero_cad.path_slot import PathSlot
from hero_cad.sketch import Line, Circle
from hero_cad.sketch_copy import internal_records, paste_records, translated_entities


def test_copy_with_datum_and_path_is_one_independent_transaction(tmp_path):
    doc = Document()
    key = doc.add_sketch('XZ')
    line, circle = Line(0, 0, 12, 0), Circle(3, 7, 1)
    doc.add_entities(key, (line, circle))
    datum = fixed((line,), Anchor(line.id, 'start'))
    doc.set_constraint(key, datum)
    height = Constraint('normal', (Anchor(circle.id), Anchor(line.id, 'line')), 8)
    doc.set_constraint(key, height)
    doc.set_path_slot(key, PathSlot((line.id,), 2))
    p = doc.feature(key).parameters
    with pytest.raises(ValueError, match='entire'):
        internal_records(p, {circle.id})
    with pytest.raises(ValueError):
        doc.delete(entities=[(key, line.id)])
    assert doc.feature(key).parameters == p
    dest = doc.add_sketch('YZ')
    before = doc.features
    copies = translated_entities(p.entities, 10, 12)
    paste_records(doc, dest, p.entities, copies, internal_records(p, {line.id, circle.id}), (10, 12))
    after = doc.features
    q = doc.feature(dest).parameters
    assert q.path_slots[0].source_ids == (copies[0].id,)
    assert q.path_slots[0].id != p.path_slots[0].id
    assert q.constraints[0].location == (10, 12)
    assert q.constraints[1].anchors[1].entity_id == copies[0].id
    doc.undo()
    assert doc.features == before
    doc.redo()
    assert doc.features == after
    doc.set_constraint(dest, replace(q.constraints[1], value=9))
    assert doc.feature(dest).parameters.entities[1].y == pytest.approx(21)
    assert doc.feature(key).parameters == p
    path = tmp_path / 'copy.hcad'
    doc.save(path)
    assert Document.load(path).features == doc.features
    raw = json.loads(path.read_text())
    assert raw['version'] == 22
    raw['features'][0]['parameters']['constraints'][0]['future'] = True
    path.write_text(json.dumps(raw))
    with pytest.raises(ValueError):
        Document.load(path)


def test_removing_constraint_and_slot_restores_legacy_schema():
    doc = Document()
    key = doc.add_sketch('XY')
    line = Line(0, 1, 5, 1, construction=True)
    doc.add_entity(key, line)
    original = doc.features
    c = Constraint('length', (Anchor(line.id, 'line'),), 5)
    doc.set_constraint(key, c)
    slot = PathSlot((line.id,), 2)
    doc.set_path_slot(key, slot)
    doc.remove_path_slot(key, slot.id)
    doc.remove_constraint(key, c.id)
    assert doc.features == original


def test_slot_paste_rejects_out_of_range_outline_before_render(qtbot):
    from PySide6.QtWidgets import QDialogButtonBox
    from test_sketch_ui import window
    w = window(qtbot, empty=True)
    key = w.document.add_sketch('XY')
    line = Line(0, 0, 10, 0)
    w.document.add_entity(key, line)
    w.document.set_path_slot(key, PathSlot((line.id,), 4))
    w.refresh(fit=True)
    w.viewport.sketch.enter(key)
    w.viewport.sketch.entity_ids = {line.id}
    w.viewport.setFocus()
    clip = w.sketch_clipboard
    before = w.document.features
    assert clip.copy() and clip.paste()
    clip.dialog.dv.setText('999999')
    clip.numeric_changed()
    assert not clip.dialog.buttons.button(QDialogButtonBox.Apply).isEnabled()
    assert not clip.commit()
    w.viewport.GetRenderWindow().Render()
    assert w.document.features is before
    clip.dialog.dv.setText('20')
    clip.numeric_changed()
    assert clip.commit()
    assert len(w.document.feature(key).parameters.path_slots) == 2
