"""Qt/VTK edge-treatment timings for a simple block and a pocketed housing."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from hero_cad.booleans import bounds
from hero_cad.chamfers import (connected_candidates, face_perimeter, reference_face_tokens,
                               required_contour_edges)
from hero_cad.document import Document
from hero_cad.features import BoxParameters, ChamferParameters, FilletParameters
from hero_cad.perf import capture_timings, timing
from hero_cad.ui.main_window import MainWindow
from build_edge_treatment_acceptance import has_edge_at, level_face


def measure(document, settings, samples):
    app = QApplication.instance()
    window = MainWindow(document=document, settings=settings)
    window.resize(1000, 720)
    window.show()
    app.processEvents()
    panel = window.operation_panel
    target, = document.active_body_ids
    shape, lineage = document.solid_shapes[target], document.face_lineages[target]
    top = level_face(shape, 26.)
    before = document.features
    pocket_edges = tuple(edge for edge in face_perimeter(top, lineage, 'inner') if bounds(edge)[1] < 70)
    pocket = None
    if pocket_edges:
        _, mixed_refs = document.edge_references(pocket_edges)
        assert sorted(ref.curve_type for ref in mixed_refs) == ['arc', 'arc', 'line', 'line']
        token = reference_face_tokens(pocket_edges[0], top, lineage)
        pocket = ChamferParameters(target, mixed_refs, .01, mode='two_distances',
                                   distance_b=.01, reference_faces=(token,) * 4)
    with capture_timings() as records:
        for _ in range(samples):
            with timing('bench.perimeter'):
                boundary = face_perimeter(top, lineage, 'outer')
            seed, = (e for e in boundary if has_edge_at(e, 1, 0))
            with timing('bench.connected_candidates'):
                assert connected_candidates((seed,), shape, lineage)
            with timing('bench.witness_acquisition'):
                _, refs = document.edge_references((seed,))
            token = reference_face_tokens(seed, top, lineage)
            definitions = {
                'equal': ChamferParameters(target, refs, 1.),
                'two_distances': ChamferParameters(target, refs, 2., mode='two_distances',
                                                  distance_b=10., reference_faces=(token,)),
                'fillet': FilletParameters(target, refs, 2.),
            }
            with timing('bench.identify_contour'):
                covered = required_contour_edges(definitions['equal'], shape, lineage)
                assert len(covered) == 1 and covered[0].IsSame(seed)
            if pocket is not None:
                with timing('bench.identify_mixed_pocket_contour'):
                    covered = required_contour_edges(pocket, shape, lineage)
                assert len(covered) == 4
                panel.open_chamfer(pocket)
                panel.preview_timer.stop()
                with timing('bench.diagnose_mixed_pocket_contour'):
                    panel.treatment.diagnose()
                panel.cancel()
            for name, definition in definitions.items():
                with timing('bench.activate.'+name):
                    panel.open_chamfer(definition)
                    panel.preview_timer.stop()
                before_preview = document.features, tuple(document._undo), tuple(document._redo)
                with capture_timings() as preview_spans:
                    with timing('bench.preview.'+name):
                        assert panel.automatic_preview(), panel.feedback.text()
                records.extend(preview_spans)
                assert not any(r['phase'].startswith('document.regenerate') for r in preview_spans)
                assert (document.features, tuple(document._undo), tuple(document._redo)) == before_preview
                if name == 'fillet':
                    with timing('bench.commit.fillet'):
                        assert panel.apply_input()
                    with timing('bench.undo'):
                        window.undo()
                    assert document.features == before
                    with timing('bench.redo'):
                        window.redo()
                    window.undo()
                else:
                    panel.cancel()
            _, perimeter_refs = document.edge_references(boundary)
            panel.open_chamfer(ChamferParameters(target, perimeter_refs, 1.))
            panel.preview_timer.stop()
            with timing('bench.diagnose_valid_combination'):
                panel.treatment.diagnose()
            panel.quick_distance.setText('999')
            panel.preview_timer.stop()
            with timing('bench.rejected_preview'):
                assert not panel.automatic_preview()
            with timing('bench.diagnose_four_edges'):
                panel.treatment.diagnose()
            assert document.features == before
            panel.cancel()
            panel.open_chamfer(ChamferParameters(target, refs, 999.))
            panel.preview_timer.stop()
            with timing('bench.diagnose_one_failing_contour'):
                panel.treatment.diagnose()
            assert document.features == before
            panel.cancel()
    measurements = {}
    for phase in sorted({r['phase'] for r in records if r['phase'].startswith('bench.')}):
        values = [r['elapsed_ms'] for r in records if r['phase'] == phase]
        measurements[phase.removeprefix('bench.')] = {
            'median_ms': round(median(values), 3), 'samples_ms': [round(v, 3) for v in values]}
    window.hide()
    return measurements


def run(directory, samples, output=None):
    app = QApplication.instance() or QApplication([])
    simple = Document(BoxParameters(100, 65, 26))
    complex_doc = Document.load(directory/'instrument-housing.hcad')
    features = complex_doc.features
    first_chamfer = next(i for i, feature in enumerate(features) if feature.type == 'chamfer')
    complex_doc.set_features(features[:first_chamfer])
    with TemporaryDirectory() as temp:
        result = {name: measure(doc, QSettings(str(Path(temp)/(name+'.ini')), QSettings.IniFormat), samples)
                  for name, doc in [('block', simple), ('housing', complex_doc)]}
    result['environment'] = {
        'qt_platform': app.platformName(), 'vtk_window_request': os.getenv('VTK_DEFAULT_OPENGL_WINDOW'),
        'window_px': [1000, 720], 'samples_per_operation': samples,
        'units': 'milliseconds; local inclusive single-operation wall time',
        'preview': 'synchronous panel evaluation, tessellation, display and render; debounce delay excluded',
        'rejected_preview': 'time to reject a 999 mm equal-distance request and display the failure'}
    (output or directory/'benchmark.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--samples', type=int, default=5)
    parser.add_argument('--output', type=Path, help='Write results here instead of the fixture directory')
    args = parser.parse_args()
    run(args.destination, args.samples, args.output)
