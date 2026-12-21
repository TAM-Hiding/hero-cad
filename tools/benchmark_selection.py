"""Repeat real Qt edge clicks against the same saved stress model on both revisions."""
import argparse
from collections import defaultdict
from contextlib import ExitStack
import json
from math import ceil, cos, sin, radians
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from OCP.TopAbs import TopAbs_EDGE
from PySide6.QtCore import QPoint, QSettings, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from hero_cad.document import Document
from hero_cad.features import BoxParameters, Feature
from hero_cad.perf import capture_timings, timed
from hero_cad.profiles import regions
from hero_cad.sketch import Arc, Circle, Line, SketchParameters
from hero_cad.ui.main_window import MainWindow
from hero_cad.ui.display_geometry import subshapes
from hero_cad.ui import boundary_selection, viewport


def housing(sides=24):
    """Tangent lines alternating with arcs, six through bores and 48 sketch features."""
    doc = Document()
    sid = doc.add_sketch('XY')
    pitch = 360 / sides
    arcs = [Arc(40*cos(radians(i*pitch)), 40*sin(radians(i*pitch)), 4,
                (i-.5)*pitch, pitch) for i in range(sides)]
    profile = []
    for arc, following in zip(arcs, arcs[1:] + arcs[:1]):
        profile.extend((arc, Line(*arc.endpoints[1], *following.endpoints[0])))
    doc.add_entities(sid, profile)
    region, = regions(doc.feature(sid).parameters)
    target = doc.add_multi_extrusion(sid, (region.reference,), distance=10.)
    for x in (-20., 0., 20.):
        for y in (-10., 10.):
            sid = doc.add_sketch('XY')
            hole = Circle(x, y, 3.)
            doc.add_entity(sid, hole)
            target = doc.add_extrusion(sid, hole.id, distance=12., operation='cut', target_id=target)
    doc.set_body_name(target, 'Rounded instrument housing')
    layout = tuple(Feature('sketch', SketchParameters('XY', (Line(-10, i, 10, i, construction=True),)),
                           ('plane:XY',), sketch_visible=False) for i in range(-20, 21))
    doc.set_features(doc.features + layout)
    return doc


def pixel(v, point):
    v.renderer.SetWorldPoint(*point, 1)
    v.renderer.WorldToDisplay()
    x, y, _ = v.renderer.GetDisplayPoint()
    width, height = v.GetRenderWindow().GetSize()
    return QPoint(round(x*v.width()/width), round((height-1-y)*v.height()/height))


def stats(values):
    return dict(median=round(median(values), 2), p95=round(sorted(values)[ceil(.95*len(values))-1], 2),
                worst=round(max(values), 2), samples=[round(t, 2) for t in values])


def measure(doc, settings, samples, loop_size, point, second):
    app = QApplication.instance()
    with patch.object(boundary_selection, 'double_click_boundary',
                      timed('bench.loop_dispatch')(boundary_selection.double_click_boundary)):
        window = MainWindow(document=doc, settings=settings)
    window.resize(1100, 800)
    window.show()
    window.show_base_box.setChecked(True)
    v = window.viewport
    v.orient('Top')
    v.set_selection_mode('edge')
    app.processEvents()
    p, q = pixel(v, point), pixel(v, second)
    history = doc.features, tuple(doc._undo), tuple(doc._redo)
    elapsed, spans = defaultdict(list), defaultdict(list)

    def action(label, callback, count):
        # Queue a zero-delay event immediately before dispatch. The interval includes
        # selection, all synchronous Qt slots, rendering, and queued work ahead of it.
        tick = []
        app.processEvents()
        with capture_timings() as records:
            start = perf_counter()
            QTimer.singleShot(0, lambda: tick.append((perf_counter()-start)*1000))
            callback()
            app.processEvents()
        assert tick and len(v.selections) == count, (label, len(v.selections), count)
        assert v.highlight_actor.GetVisibility() == bool(count)
        assert not any(r['phase'].startswith(('document.regenerate','kernel.')) for r in records)
        elapsed[label].append(tick[0])
        for record in records:
            spans[record['phase']].append(record['elapsed_ms'])

    def double():
        QTest.mouseClick(v, Qt.LeftButton, pos=p)
        QTest.mouseDClick(v, Qt.LeftButton, pos=p)
        QTest.mouseRelease(v, Qt.LeftButton, pos=p)

    with ExitStack() as stack:
        for owner, name in [(type(v), 'edge_hits_at'), (type(v), 'show_selection'),
                            (MainWindow, 'update_actions'), (MainWindow, 'selected_body_ids'),
                            (Document, 'edge_references'), (boundary_selection, 'facing_camera'),
                            (viewport, 'selected_mesh')]:
            stack.enter_context(patch.object(owner, name, timed('bench.'+name)(getattr(owner, name))))
        for _ in range(samples):
            for key in ('_selection_topology', '_treatment_lineage_cache'):
                doc.__dict__.pop(key, None)
            window._boundary_cycle = None
            action('cold_click', lambda: QTest.mouseClick(v, Qt.LeftButton, pos=p), 1)
            action('warm_click', lambda: QTest.mouseClick(v, Qt.LeftButton, pos=p), 1)
            action('shift_click', lambda: QTest.mouseClick(v, Qt.LeftButton, Qt.ShiftModifier, pos=q), 2)
            action('double_click', double, loop_size)
            action('cycle', double, 4)
            action('cycle_back', double, loop_size)
            action('clear', v.clear_selection, 0)
    assert history == (doc.features, tuple(doc._undo), tuple(doc._redo))
    window.hide()
    return dict(edges=len(subshapes(doc.shape, TopAbs_EDGE)), loop=loop_size,
                dispatch_ms={k:stats(vs) for k,vs in elapsed.items()},
                inclusive_phases_ms={k:dict(calls=len(vs), median=round(median(vs),3),
                                            worst=round(max(vs),3)) for k,vs in spans.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--samples', type=int, default=5)
    args = parser.parse_args()
    if not args.fixture.exists():
        housing().save(args.fixture)
    model = Document.load(args.fixture)
    app = QApplication.instance() or QApplication([])
    with TemporaryDirectory() as temp:
        results = {}
        for name, doc, count, point, second in [
                ('block', Document(BoxParameters()), 4, (20, 0, 20), (40, 15, 20)),
                ('housing', model, 48, (44, 0, 10), (0, 44, 10))]:
            settings = QSettings(str(Path(temp)/(name+'.ini')), QSettings.IniFormat)
            results[name] = measure(doc, settings, args.samples, count, point, second)
            args.output.write_text(json.dumps(results, indent=2)+'\n')
