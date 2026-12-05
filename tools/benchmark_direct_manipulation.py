"""Controlled before/after interaction samples on the same 47-sketch structure.

Run under Linux xcb/Xvfb. PYTHONPATH can select the frozen baseline source.
Fixed idle intervals are reported separately from synchronous callback latency.
Inclusive nested phases must not be added as exclusive CPU measurements.
"""
import argparse
import json
import os
from pathlib import Path
import platform
from statistics import median
import tempfile
from time import perf_counter

from hero_cad.document import Document
from hero_cad.features import BoxParameters, Feature
from hero_cad.perf import capture_timings
from hero_cad.sketch import Circle, FaceReference, Line, Rectangle, SketchParameters


def fixture():
    document = Document()
    owner = document.add_box(BoxParameters(40, 30, 20))
    source = document.add_face_sketch(FaceReference(owner, '+Z'))
    circle = Circle(10, 10, 2)
    document.add_entity(source, circle)
    for x in (65, 90):
        sid = document.add_sketch('XY')
        entity = Circle(x, 10, 4)
        document.add_entity(sid, entity)
        document.add_extrusion(sid, entity.id, distance=12)
    extra = tuple(Feature('sketch', SketchParameters('XY', (
        Rectangle(110+index*6, 0, 4, 4),
        Line(110+index*6, 6, 114+index*6, 6, construction=True),
    )), ('plane:XY',)) for index in range(44))
    document = Document(features=(*document.features, *extra))
    assert len(document.sketches) == 47 and len(document.active_body_ids) == 3
    assert all(status.valid for status in document.statuses.values())
    return document, (source, circle.id, ())


def sample(app):
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest
    from hero_cad.ui.main_window import MainWindow
    document, source = fixture()
    with tempfile.TemporaryDirectory(prefix='hero-direct-benchmark-') as tmp:
        window = MainWindow(document=document, settings=QSettings(str(Path(tmp)/'settings.ini'), QSettings.IniFormat))
        window.show()
        app.processEvents()
        rows = []

        def measure(name, callback):
            with capture_timings() as phases:
                start = perf_counter()
                result = callback()
                elapsed = (perf_counter()-start)*1000
            rows.append(dict(operation=name, elapsed_ms=elapsed, phases=phases))
            app.processEvents()
            return result

        try:
            panel = window.operation_panel
            before = document.features, tuple(document._undo), tuple(document._redo)
            measure('extrude_activation_sync', lambda: panel.open(source=source, quick=True))
            assert panel.operation.currentData() == 'join'
            measure('initial_idle_260ms', lambda: QTest.qWait(260))
            assert (document.features, tuple(document._undo), tuple(document._redo)) == before
            initial = dict(distance_text=panel.quick_distance.text(), operation=panel.operation.currentData(),
                           candidate_created=panel.candidate is not None,
                           preview_timer_active=panel.preview_timer.isActive())
            panel.quick_distance.setText('5')
            panel.preview_timer.stop()
            assert measure('explicit_exact_preview', panel.preview)
            assert measure('extrusion_commit', panel.commit)
            assert len(document._undo) == len(before[1])+1
            measure('undo', window.undo)
            measure('redo', window.redo)
            assert all(status.valid for status in document.statuses.values())
            return dict(sketch_count=47, initial_bodies=3, initial=initial, operations=rows)
        finally:
            panel = window.operation_panel
            panel.cancel()
            document._saved_features = document.features
            window.close()
            app.processEvents()


def placement_sample(app):
    """After-only matrix updates/recall on the same complex fixture structure."""
    from PySide6.QtCore import QSettings
    from hero_cad.ui.main_window import MainWindow
    from hero_cad.ui.body_transform import move
    from hero_cad.transforms import current_body
    document, _ = fixture()
    owner = next(f.id for f in document.features if f.type == 'extrude')
    rows = []
    with tempfile.TemporaryDirectory(prefix='hero-placement-benchmark-') as tmp:
        window = MainWindow(document=document, settings=QSettings(str(Path(tmp)/'settings.ini'),QSettings.IniFormat))
        window.show(); app.processEvents()
        def measure(name, callback):
            with capture_timings() as phases:
                start = perf_counter(); result = callback(); elapsed = (perf_counter()-start)*1000
            rows.append(dict(operation=name, elapsed_ms=elapsed, phases=phases))
            app.processEvents()
            return result
        try:
            dialog = measure('move_activation', lambda:move(window,owner))
            assert dialog is not None
            before = document.features,tuple(document._undo),tuple(document._redo)
            measure('translation_matrix_preview',lambda:dialog.fields['tX'].setValue(15))
            measure('rotation_matrix_preview',lambda:dialog.fields['angle'].setValue(37))
            assert (document.features,tuple(document._undo),tuple(document._redo)) == before
            assert all(p['phase'] not in ('document.regenerate','kernel.body_transform')
                       for row in rows if 'matrix_preview' in row['operation'] for p in row['phases'])
            assert measure('move_commit',dialog.apply)
            dialog = move(window,current_body(document,owner)); app.processEvents()
            position = measure('store_position_metadata',dialog.set_origin)
            assert position
            dialog.fields['tY'].setValue(5)
            assert dialog.apply()
            dialog = move(window,current_body(document,owner)); app.processEvents()
            dialog.positions.setCurrentRow(0)
            assert measure('saved_position_recall',dialog.return_origin)
            measure('placement_undo',window.undo)
            measure('placement_redo',window.redo)
            assert all(status.valid for status in document.statuses.values())
            body = current_body(document,owner)
            window.browser.setCurrentItem(window.browser_items[('body',body)])
            assert measure('body_isolation',window.isolate_selected_bodies)
            assert window.current_visible_body_ids() == (body,)
            assert measure('restore_body_visibility',window.restore_body_visibility)
        finally:
            window.clear_operation_preview()
            document._saved_features = document.features
            window.close(); app.processEvents()
    return dict(sketch_count=47, operations=rows)


def main():
    from PySide6.QtWidgets import QApplication
    from importlib.metadata import version
    import hero_cad
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--samples', type=int, default=3)
    parser.add_argument('--placement',action='store_true',help='Also measure after-only Move/Rotate and position recall.')
    args = parser.parse_args()
    if not 1 <= args.samples <= 10:
        parser.error('--samples must be from 1 to 10')
    app = QApplication.instance() or QApplication([])
    results = [sample(app) for _ in range(args.samples)]
    names = [row['operation'] for row in results[0]['operations']]
    medians = {name: median(row['elapsed_ms'] for result in results
                           for row in result['operations'] if row['operation'] == name)
               for name in names}
    report = dict(source=hero_cad.__file__, samples=results, median_ms=medians,
                  semantics='Synchronous callback samples with Render; fixed 260ms initial idle separately includes event delivery and any automatically scheduled evaluation. Phases are inclusive. No physical workstation claim.',
                  runtime=dict(python=platform.python_version(), os=platform.platform(),
                               qt=version('PySide6'), ocp=version('cadquery-ocp'), vtk=version('vtk'),
                               display=os.environ.get('DISPLAY'), rendering='Xvfb software GL, LP_NUM_THREADS='+os.environ.get('LP_NUM_THREADS','')))
    if args.placement:
        report['placement'] = [placement_sample(app) for _ in range(args.samples)]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(output=str(args.output), medians=medians)))


if __name__ == '__main__':
    main()
