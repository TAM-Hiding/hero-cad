"""Bounded Qt/VTK feedback timings and software-rendered acceptance screenshots."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import tempfile
from time import perf_counter

import numpy as np
from PySide6.QtCore import QEvent, QPointF, QSettings, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication
from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
from vtkmodules.vtkIOImage import vtkPNGWriter
from vtkmodules.util.numpy_support import vtk_to_numpy

from hero_cad.document import Document
from hero_cad.perf import capture_timings
from hero_cad.ui.main_window import MainWindow


def display(viewport, frame, local):
    renderer = viewport.renderer
    renderer.SetWorldPoint(*frame.to_world(local),1)
    renderer.WorldToDisplay()
    x,y,_ = renderer.GetDisplayPoint()
    width,height = viewport.GetRenderWindow().GetSize()
    return QPointF(x*viewport.width()/width,(height-1-y)*viewport.height()/height)


def pointer(viewport, position, kind=QEvent.MouseMove):
    button = Qt.LeftButton if kind != QEvent.MouseMove else Qt.NoButton
    event = QMouseEvent(kind, position, QPointF(viewport.mapToGlobal(position.toPoint())),
                        button, Qt.NoButton, Qt.NoModifier)
    QApplication.sendEvent(viewport,event)


def screenshot(viewport, path):
    viewport.GetRenderWindow().Render()
    capture = vtkWindowToImageFilter()
    capture.SetInput(viewport.GetRenderWindow())
    capture.ReadFrontBufferOff()
    capture.Update()
    pixels = vtk_to_numpy(capture.GetOutput().GetPointData().GetScalars())
    assert np.ptp(pixels.astype(int),axis=0).max() > 40
    writer = vtkPNGWriter()
    writer.SetFileName(str(path)); writer.SetInputData(capture.GetOutput()); writer.Write()
    assert path.stat().st_size > 1000


def run(destination):
    destination = Path(destination)
    app = QApplication.instance() or QApplication([])
    document = Document.load(destination/'cooperative-machine-slide.hcad')
    report = json.loads((destination/'validation.json').read_text())
    with tempfile.TemporaryDirectory(prefix='hero-core-feedback-') as tmp:
        window = MainWindow(document=document,settings=QSettings(str(Path(tmp)/'preferences.ini'),QSettings.IniFormat))
        window.resize(1400,900); window.show(); app.processEvents()
        v = window.viewport
        window.tool_island.set_collapsed(True)
        screenshots = []
        for enabled,name in ((False,'machine-slide.png'),(True,'machine-slide-high-vis.png')):
            window.presentation.set_high_vis(enabled)
            screenshot(v,destination/name); screenshots.append(name)
        window.presentation.set_high_vis(False)
        sid = report['identifiers']['copied_sketch']
        window.browser.setCurrentItem(window.browser_items[('sketch',sid)])
        window.edit_sketch()
        window.auto_grid_action.setChecked(False)
        window.manual_grid_spacing.setValue(2)
        frame = v.sketch.feature.parameters.frame
        camera = v.renderer.GetActiveCamera()
        camera.SetParallelScale(50)
        camera.SetFocalPoint(*frame.to_world((10,30)))
        camera.SetPosition(*(camera.GetFocalPoint()[i]+200*frame.normal[i] for i in range(3)))
        camera.SetViewUp(*frame.v)
        window.activate_tool('line')
        start = display(v,frame,(8,20.3))
        pointer(v,start,QEvent.MouseButtonPress); pointer(v,start,QEvent.MouseButtonRelease)
        before = document.features,tuple(document._undo),tuple(document._redo)
        pointer(v,display(v,frame,(8.08,10.32)))  # Warm target/cache paths.
        assert v.sketch.snap_result.angle is not None
        grid_buffers = v.sketch.guides.grid_mapper.GetInput(),v.sketch.guides.minor_mapper.GetInput()
        edge_buffer = v.edge_mapper.GetInput()
        rows=[]
        with capture_timings() as phases:
            for index in range(60):
                position = display(v,frame,(8.08+(index%3)*.01,10.32))
                start_time = perf_counter(); pointer(v,position)
                rows.append((perf_counter()-start_time)*1000)
        assert (document.features,tuple(document._undo),tuple(document._redo)) == before
        assert all(not p['phase'].startswith(('document.regenerate','kernel.')) for p in phases)
        assert edge_buffer is v.edge_mapper.GetInput()
        assert grid_buffers == (v.sketch.guides.grid_mapper.GetInput(),v.sketch.guides.minor_mapper.GetInput())
        screenshot(v,destination/'combined-inference.png'); screenshots.append('combined-inference.png')
        snap = v.sketch.snap_result
        feedback=dict(samples=60, elapsed_ms=rows, median_ms=median(rows),max_ms=max(rows),
                      phases=phases, last_point=snap.point, last_reference=snap.target,
                      last_direction=snap.angle.kind,
                      checks=dict(no_history_mutation=True,no_kernel_or_regeneration_phases=True,
                                  reused_grid_buffers=True,reused_solid_edge_buffer=True),
                      screenshots=screenshots,
                      limitations='Actual Qt events and VTK offscreen readback under Linux xcb/Xvfb software GL; no physical desktop/NVIDIA acceptance. Shared-host samples overlap other verification; not isolated latency measurements.',
                      display=os.environ.get('DISPLAY'),rendering='software GL, LP_NUM_THREADS='+os.environ.get('LP_NUM_THREADS',''))
        (destination/'performance'/'feedback.json').write_text(json.dumps(feedback,indent=2)+'\n')
        window.clear_operation_preview(); v.sketch.set_tool('select')
        assert not document.dirty
        window.close(); app.processEvents()
    return feedback


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path)
    result=run(parser.parse_args().destination)
    print(json.dumps(dict(samples=result['samples'],median_ms=result['median_ms'],checks=result['checks'])))
