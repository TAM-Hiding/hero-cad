"""Selection costs and revision safety without hardware-specific time thresholds."""
from pathlib import Path

import pytest
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopoDS import TopoDS
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QProgressDialog

from hero_cad.chamfers import edge_reference, perimeter_edges
from hero_cad.document import Document
from hero_cad.features import BoxParameters
from hero_cad.perf import capture_timings
from hero_cad.ui import viewport
from hero_cad.ui.display_geometry import subshapes
from test_multi_chamfer_ui import click, slot_window
from test_sketch_ui import window


def test_housing_indexes_all_exact_witnesses_once_and_reuses_for_diagnostics():
    doc = Document.load(Path(__file__).parents[1]/'artifacts/sketch-foundations/selection-housing.hcad')
    target, = doc.active_body_ids
    body = doc.solid_shapes[target]
    edges = subshapes(body, TopAbs_EDGE)
    assert len(edges) == 162
    with capture_timings() as spans:
        top = max((perimeter_edges(face, 'outer') for face, _ in doc.treatment_lineage(target)), key=len)
        assert len(top) == 48
        owner, refs = doc.edge_references(top)
        assert owner == target and len(refs) == 48
        assert {r.curve_type for r in refs} == {'line', 'arc'}
        assert doc.edge_references(tuple(TopoDS.Edge_s(e.Reversed()) for e in reversed(top))) == (owner, refs)
        rows = doc.diagnose_edges(top).rows
        assert len(rows) == 48 and {r.reference for r in rows} == set(refs)
        assert not any(r['phase'].startswith(('kernel.', 'document.regenerate')) for r in spans)
    assert sum(r['phase'] == 'selection.index_witnesses' for r in spans) == 1
    assert {edge_reference(e, tuple(doc.treatment_lineage(owner))) for e in top} == set(refs)


def test_topology_changes_after_dimension_undo_redo_and_rejects_stale_picks():
    doc = Document(BoxParameters())
    old = None
    for change in (lambda: None, lambda: doc.set_box(BoxParameters(width=43)), doc.undo, doc.redo):
        change()
        topology = doc.selection_topology()
        if old is not None:
            assert topology is not old
            with pytest.raises(ValueError, match='exactly one'):
                doc.edge_reference(edge)
        edge = subshapes(doc.shape, TopAbs_EDGE)[0]
        assert doc.edge_reference(edge)[0] in doc.active_body_ids
        old = topology


def test_one_highlight_batch_per_kind_and_one_selection_signal(qtbot, monkeypatch):
    w = window(qtbot)
    w.show_base_box.setChecked(True)
    v = w.viewport
    calls, signals = [], []
    original = viewport.selected_mesh

    def batch(mesh, key, ids):
        calls.append((key, ids))
        return original(mesh, key, ids)

    monkeypatch.setattr(viewport, 'selected_mesh', batch)
    v.selectionChanged.connect(signals.append)
    v.select_edges(v.edges)
    assert calls == [('edge_id', set(range(len(v.edges))))]
    assert signals == [v.selection]
    assert v.highlight_mapper.GetInput().GetNumberOfLines() == len(v.edges)


def test_cancel_diagnosis_before_build_never_publishes_a_report(qtbot, monkeypatch):
    from hero_cad import treatment_diagnostics
    w = slot_window(qtbot)
    click(qtbot, w.viewport, (16, 7, 20))
    w.chamfer_action.trigger()
    panel = w.operation_panel
    before = w.document.features
    monkeypatch.setattr(treatment_diagnostics, '_build', lambda *args: pytest.fail('unexpected build'))
    QTimer.singleShot(0, lambda: next(i for i in QApplication.topLevelWidgets()
                                    if isinstance(i, QProgressDialog) and i.isVisible()).cancel())
    panel.treatment.diagnose()
    assert panel.treatment.report_dialog is None and panel.active
    assert w.document.features is before and not panel.treatment.expanded
    panel.cancel()
