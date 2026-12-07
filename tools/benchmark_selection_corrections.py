"""Measure desktop selection and panel activation on the shipped instrument housing."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from build_edge_treatment_acceptance import level_face
from hero_cad.document import Document
from hero_cad.perf import capture_timings, timing
from hero_cad.profiles import regions
from hero_cad.sketch import Circle
from hero_cad.ui.boundary_selection import double_click_boundary
from hero_cad.ui.main_window import MainWindow


def profile(source, settings, samples):
    doc = Document.load(source)
    # Use the machined stock before edge finishing so the top face has two openings.
    first = next(i for i, f in enumerate(doc.features) if f.type == 'chamfer')
    doc.set_features(doc.features[:first])
    target, = doc.active_body_ids
    plane = doc.add_offset_plane('plane:XY', 4.)
    sid = doc.add_plane_sketch(plane)
    circle = Circle(10, 10, 1)
    doc.add_entity(sid, circle)
    region, = regions(doc.feature(sid).parameters)
    w = MainWindow(document=doc, settings=settings)
    w.resize(1000, 720)
    w.show()
    QApplication.processEvents()
    v, panel = w.viewport, w.operation_panel
    v.orient('Top')
    camera = v.renderer.GetActiveCamera()
    cx, cy, cz = camera.GetFocalPoint()
    camera.SetPosition(cx, cy, cz - camera.GetDistance())
    v.clamp_zoom()
    v.GetRenderWindow().Render()
    face = level_face(doc.solid_shapes[target], 26.)
    termination = level_face(doc.solid_shapes[target], 0.)
    v.renderer.SetWorldPoint(10, 10, 0, 1)
    v.renderer.WorldToDisplay()
    x, y, _ = v.renderer.GetDisplayPoint()
    before = doc.features
    with capture_timings() as records:
        for _ in range(samples):
            with timing('sample.face_perimeter'):
                w.select_face_perimeter(face, 'outer')
            assert len(v.selections) == 4
            w._boundary_cycle = None
            with timing('sample.double_click_loop'):
                double_click_boundary(w, v.selections[0])
            assert len(v.selections) == 4
            with timing('sample.open_extrude'):
                panel.open(source=(sid, region.outer_id, region.hole_ids), profiles=(region.reference,))
            panel.operation.setCurrentIndex(panel.operation.findData('cut'))
            panel.target.setCurrentIndex(panel.target.findData(target))
            panel.extent.setCurrentIndex(panel.extent.findData('to_face'))
            panel.direction.setCurrentIndex(panel.direction.findData(-1))
            picker = panel.termination_picker
            assert picker.acquiring
            with capture_timings() as hover_spans:
                with timing('sample.first_hover'):
                    hit = v.face_selection_at(x, y)
                    picker.hover(hit)
            records.extend(hover_spans)
            assert hit is not None and hit.shape.IsSame(termination) and picker.hover_actor.GetVisibility()
            assert not any(span['phase'].startswith(('document.regenerate', 'preview.extrude', 'display.tessellate'))
                           for span in hover_spans)
            with timing('sample.confirm_target'):
                picker.confirm(hit)
            assert panel.termination.currentData().parent_id == target
            panel.cancel()
            assert doc.features is before
    w.hide()
    metrics = {}
    for key in sorted({r['phase'] for r in records if r['phase'].startswith('sample.')}):
        values = [round(r['elapsed_ms'], 3) for r in records if r['phase'] == key]
        metrics[key[7:]] = {'median_ms': median(values), 'samples_ms': values}
    return {'platform': QApplication.platformName(), 'size_px': [1000, 720], 'metrics': metrics}


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('housing', type=Path)
    parser.add_argument('--samples', type=int, default=5)
    args = parser.parse_args()
    application = QApplication([])
    with TemporaryDirectory() as directory:
        settings = QSettings(str(Path(directory)/'preferences.ini'), QSettings.IniFormat)
        print(json.dumps(profile(args.housing, settings, args.samples), indent=2))
