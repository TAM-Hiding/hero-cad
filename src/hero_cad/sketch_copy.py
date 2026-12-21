"""Independent sketch copies in the destination's local millimetre coordinates.

The clipboard is an immutable parameter collection, not projected geometry or a
constraint. No source feature/frame reference survives copying. This intentionally
makes Paste in Place on another plane preserve local U/V, not world elevation.
"""
from dataclasses import replace

from hero_cad.sketch import Arc, Circle, Line, Rectangle, Slot, new_id, numbers

SUPPORTED = (Line, Rectangle, Circle, Slot, Arc)


def copy_anchor(entities):
    """Use the first selected entity's stored start/center as insertion anchor.

    Selection is ordered by source sketch history, rather than by set traversal,
    so repeated copies are deterministic and do not depend on clicking order.
    """
    if not entities:
        raise ValueError('Select sketch geometry to copy.')
    first = entities[0]
    if type(first) not in SUPPORTED:
        raise ValueError('Only lines, rectangles, circles, slots and circular arcs can be copied.')
    return (first.x1, first.y1) if type(first) is Line else (first.x, first.y)


def translated_entities(entities, du=0., dv=0., *, fresh_ids=True):
    """Copy or preview a rigid local translation without rounding parameters.

    Constructing the entire tuple validates every translated entity before any
    document mutation. Preview may retain IDs; each committed paste uses new IDs.
    """
    numbers(du, dv)
    result = []
    for entity in entities:
        if type(entity) not in SUPPORTED:
            raise ValueError('Unsupported sketch entity in clipboard.')
        values = ({'x1': entity.x1+du, 'y1': entity.y1+dv,
                   'x2': entity.x2+du, 'y2': entity.y2+dv}
                  if type(entity) is Line else {'x': entity.x+du, 'y': entity.y+dv})
        if fresh_ids:
            values['id'] = new_id()
        result.append(replace(entity, **values))
    return tuple(result)


def internal_records(sketch, ids):
    """A partial dependency is reported before replacing the clipboard."""
    selected = set(ids)
    def included(references):
        group = set(references)
        if selected & group and not group <= selected:
            raise ValueError('Copy the entire Path Slot or dimension group, or release its references first.')
        return group <= selected

    return (tuple(c for c in sketch.constraints if included(a.entity_id for a in c.anchors)),
            tuple(s for s in sketch.path_slots if included(s.source_ids)))


def paste_records(document, sketch_id, source, copies, records, delta):
    constraints, slots = records
    if not constraints and not slots:
        return document.add_entities(sketch_id, copies)
    from hero_cad.constraints import copied_constraints
    ids = {old.id: new.id for old, new in zip(source, copies, strict=True)}
    remapped = tuple(replace(s, id=new_id(), source_ids=tuple(ids[i] for i in s.source_ids))
                     for s in slots)
    document.add_entities(sketch_id, copies, constraints=copied_constraints(constraints, ids, *delta),
                          path_slots=remapped)
