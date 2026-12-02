"""Reproducible local operation timings for three production-sized documents.

Run from the repository: python -m tools.benchmark_production --samples 3
Add --qt under a real Linux xcb display/Xvfb to include real widget/render input.
Output uses milliseconds. Nested phase durations are inclusive, not additive.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
from dataclasses import replace
import json
import os
import platform
from importlib.metadata import version
from pathlib import Path
from statistics import median
import tempfile
from time import perf_counter

from hero_cad.document import Document
from hero_cad.features import BoxParameters,Feature
from hero_cad.manufacturing_export import export_document
from hero_cad.perf import capture_timings,timing
from hero_cad.sketch import Circle,Line,Rectangle,SketchParameters

REPOSITORY=Path(__file__).resolve().parents[1]


def build_models(directory,sun=None,dependent=False):
    """Write deterministic model *structures*; UUIDs are ordinary new identifiers."""
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    simple=Document(BoxParameters(40,30,20))
    target=simple.features[0].id
    sid=simple.add_sketch('XY')
    circle=Circle(10,10,2)
    simple.add_entity(sid,circle)
    simple.add_extrusion(sid,circle.id,distance=20,operation='cut',target_id=target)
    sid=simple.add_sketch('XY')
    simple.add_entity(sid,Line(50,50,60,55,construction=True))
    simple.save(directory/'simple.hcad')

    sun=Path(sun) if sun else REPOSITORY/'artifacts/mobile-housing/sun-housing.hcad'
    supplied=Document.load(sun)
    supplied.save(directory/'sun.hcad')
    # The supplied model already exercises Revolve, Shell, Split, a curved
    # To-Face multi-pillar Join and a Cut. Add twenty independently editable
    # sketches without changing or duplicating the two manufactured bodies.
    additions=[]
    for index in range(20):
        x=70+index*7
        entities=(Rectangle(x,0,4,4),Circle(x+2,2,1,construction=True),
                  Line(x,6,x+4,6,construction=True))
        additions.append(Feature('sketch',SketchParameters('XY',entities),('plane:XY',)))
    complex_document=Document(features=(*supplied.features,*additions))
    complex_document.save(directory/'complex.hcad')
    paths={name:directory/f'{name}.hcad' for name in ('simple','sun','complex')}
    if dependent:
        build_dependent_model(paths['complex'],directory/'dependent.hcad')
        paths['dependent']=directory/'dependent.hcad'
    return paths


def build_dependent_model(source,destination):
    """Separate production fixture: sketch-first, named parts and eight wall cuts.

    This intentionally does not change the three before/after benchmark fixtures.
    """
    from hero_cad.booleans import bounds
    document=Document.load(source)
    seed=next(f for f in document.features if f.type=='box')
    sphere=next(f for f in document.features if f.type=='revolve' and f.parameters.target_id==seed.id)
    parameters=replace(sphere.parameters,operation='new',target_id=None)
    sphere=replace(sphere,parameters=parameters,references=parameters.dependencies)
    document=Document(features=tuple(sphere if f.id==sphere.id else f for f in document.features if f.id!=seed.id))
    bodies=sorted(document.active_body_ids,key=lambda identifier:bounds(document.solid_shapes[identifier])[4])
    if len(bodies)!=2:raise ValueError('Dependent fixture requires the two sun housing parts')
    for index,target in enumerate(bodies):
        plane=document.add_offset_plane('plane:XY',-60 if index==0 else 60)
        for x,y in ((-15,-8),(15,-8),(-15,8),(15,8)):
            sid=document.add_plane_sketch(plane)
            hole=Circle(x,y,1)
            document.add_entity(sid,hole)
            target=document.add_extrusion(sid,hole.id,distance=35 if index==0 else -35,
                                           operation='cut',target_id=target)
        document.set_body_name(target,'Lower Housing' if index==0 else 'Upper Housing')
    if any(not status.valid for status in document.statuses.values()):
        raise ValueError('Dependent production fixture contains unresolved geometry')
    document.save(destination)
    return document


def _last_sketch(document):
    return next(feature for feature in reversed(document.features) if feature.type=='sketch')


def _add_line(document):
    source=_last_sketch(document)
    return document.add_entity(source.id,Line(60,60,63,62,construction=True))


def _edit_dimension(document):
    for feature in document.features:
        if feature.type=='sketch':
            entity=next((e for e in feature.parameters.entities if type(e) is Circle and not e.construction),None)
            if entity:
                document.update_entity(feature.id,replace(entity,radius=entity.radius+.05))
                return
    raise ValueError('Benchmark fixture requires an editable circle')


def _clear_profile_caches():
    from hero_cad.profiles import regions,sketch_cells
    regions.cache_clear()
    sketch_cells.cache_clear()


def _measure(operation,model,callback):
    with capture_timings() as spans:
        start=perf_counter()
        with timing('operation.'+operation,model=model):
            value=callback()
        elapsed=(perf_counter()-start)*1000
    phases=defaultdict(float)
    counts=defaultdict(int)
    for row in spans:
        if not row['phase'].startswith('operation.'):
            phases[row['phase']]+=row['elapsed_ms']
            counts[row['phase']]+=1
    return {'elapsed_ms':elapsed,'phase_inclusive_ms':dict(phases),'phase_calls':dict(counts)},value


def core_sample(path,model,operation,directory):
    path,directory=Path(path),Path(directory)
    if operation=='open_cold':
        _clear_profile_caches()
        return _measure(operation,model,lambda:Document.load(path))[0]
    document=Document.load(path)
    if operation=='open_warm':callback=lambda:Document.load(path)
    elif operation=='edit_dimension':callback=lambda:_edit_dimension(document)
    elif operation=='add_construction_line':callback=lambda:_add_line(document)
    elif operation in ('undo','redo'):
        _add_line(document)
        if operation=='redo':document.undo()
        callback=document.undo if operation=='undo' else document.redo
    elif operation in ('stl','step'):
        callback=lambda:export_document(document,directory/f'{model}.{operation}',operation)
    else:raise ValueError('Unknown benchmark operation')
    result,_=_measure(operation,model,callback)
    if any(not status.valid for status in document.statuses.values()):
        raise AssertionError(f'{model} {operation} left an unresolved feature')
    return result


def qt_sample(path,model,operation):
    """Actual Qt widgets and VTK render calls; caller supplies an xcb display."""
    from PySide6.QtCore import QEvent,QPointF,Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from hero_cad.ui.main_window import MainWindow
    app=QApplication.instance() or QApplication([])
    window=MainWindow()
    window.show()
    app.processEvents()
    window.document=Document.load(path)
    window.browser_key=None
    window.entity_context=None
    try:
        if operation=='ui_open':
            callback=lambda:window.refresh(fit=True)
        else:
            window.refresh(fit=True)
            if operation in ('ui_body_visibility','ui_face_selection','ui_rotation'):
                viewport=window.viewport
                if operation=='ui_body_visibility':
                    target=next(iter(window.document.active_body_ids))
                    from hero_cad.ui.body_management import set_visibility
                    callback=lambda:set_visibility(window,(target,),False)
                elif operation=='ui_face_selection':
                    viewport.set_selection_mode('face')
                    from hero_cad.booleans import bounds
                    shape=window.document.solid_shapes[next(iter(window.document.active_body_ids))]
                    limits=bounds(shape)
                    viewport.renderer.SetWorldPoint(*((limits[i]+limits[i+1])/2 for i in (0,2,4)),1)
                    viewport.renderer.WorldToDisplay()
                    x,y,_=viewport.renderer.GetDisplayPoint()
                    def callback():
                        viewport.pick_at(x,y)
                        if viewport.selection is None:
                            raise AssertionError('Face benchmark did not acquire geometry')
                else:
                    def callback():
                        viewport.renderer.GetActiveCamera().Azimuth(5)
                        viewport.renderer.ResetCameraClippingRange()
                        viewport.GetRenderWindow().Render()
                result,_=_measure(operation,model,callback)
                app.processEvents()
                return result
            window.browser.setCurrentItem(window.browser_items[('plane','XY')])
            if operation=='ui_new_sketch':callback=window.new_sketch_action.trigger
            else:
                window.new_sketch_action.trigger()
                if not window.viewport.sketch.active_id:
                    raise AssertionError('New Sketch did not enter sketch mode')
                viewport=window.viewport
                if operation=='ui_finish_sketch':
                    result,_=_measure(operation,model,window.finish_sketch)
                    app.processEvents()
                    return result
                window.tool_island.set_collapsed(True)
                window.tool_choice.setCurrentText('Circle')
                viewport.sketch.guides.snap_grid=False
                viewport.sketch.guides.snap_origin=False
                frame=viewport.sketch.feature.parameters.frame
                def pixel(local):
                    viewport.renderer.SetWorldPoint(*frame.to_world(local),1)
                    viewport.renderer.WorldToDisplay()
                    x,y,_=viewport.renderer.GetDisplayPoint()
                    width,height=viewport.GetRenderWindow().GetSize()
                    return QPointF(x*viewport.width()/width,(height-1-y)*viewport.height()/height).toPoint()
                start,end=pixel((5,5)),pixel((20,5))
                if operation=='ui_hover':
                    QTest.mousePress(viewport,Qt.LeftButton,pos=start)
                    def callback():
                        event=QMouseEvent(QEvent.MouseMove,QPointF(end),QPointF(viewport.mapToGlobal(end)),Qt.NoButton,Qt.LeftButton,Qt.NoModifier)
                        QApplication.sendEvent(viewport,event)
                elif operation=='ui_draw_circle':
                    before=len(viewport.sketch.feature.parameters.entities)
                    def callback():
                        QTest.mousePress(viewport,Qt.LeftButton,pos=start)
                        QTest.mouseRelease(viewport,Qt.LeftButton,pos=end)
                        if len(viewport.sketch.feature.parameters.entities)!=before+1:
                            raise AssertionError('Circle gesture did not commit geometry')
                else:raise ValueError('Unknown Qt benchmark operation')
        result,_=_measure(operation,model,callback)
        app.processEvents()
        return result
    finally:
        window.document._saved_features=window.document.features
        window.close()
        window.deleteLater()
        app.processEvents()


def summarize(samples):
    values=sorted(row['elapsed_ms'] for row in samples)
    keys=sorted({key for row in samples for key in row['phase_inclusive_ms']})
    return {'median_ms':median(values),'min_ms':values[0],'max_ms':values[-1],
            'samples_ms':[row['elapsed_ms'] for row in samples],
            'phase_inclusive_medians_ms':{key:median(row['phase_inclusive_ms'].get(key,0) for row in samples) for key in keys},
            'phase_call_medians':{key:median(row['phase_calls'].get(key,0) for row in samples) for key in keys}}


def run(directory,samples=3,qt=False,sun=None,dependent=False):
    paths=build_models(directory,sun,dependent)
    result={'units':'milliseconds','samples':samples,'qt':qt,
            'runtime':{'python':platform.python_version(),'platform':platform.system()+' '+platform.release(),
                       'pyside6':version('PySide6'),'ocp':version('cadquery-ocp'),'vtk':version('vtk'),
                       'software_gl':os.environ.get('LIBGL_ALWAYS_SOFTWARE','unset')},
            'note':'In-process repeated timings; phase durations are inclusive. open_cold clears analytic profile caches. No telemetry or network.',
            'models':{}}
    operations=('open_cold','open_warm','edit_dimension','add_construction_line','undo','redo','stl','step')
    if qt:operations+=('ui_open','ui_new_sketch','ui_hover','ui_draw_circle')
    for model,path in paths.items():
        document=Document.load(path)
        result['models'][model]={'features':len(document.features),'sketches':sum(f.type=='sketch' for f in document.features),
                                 'bodies':len(document.active_body_ids),'operations':{}}
        for operation in operations:
            rows=[]
            for _ in range(samples):
                row=qt_sample(path,model,operation) if operation.startswith('ui_') else core_sample(path,model,operation,directory)
                rows.append(row)
            result['models'][model]['operations'][operation]=summarize(rows)
            print(f'{model}: {operation}: {median(row["elapsed_ms"] for row in rows):.3f} ms',flush=True)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples',type=int,default=3)
    parser.add_argument('--qt',action='store_true')
    parser.add_argument('--dependent',action='store_true',help='Also build the separate sketch-first eight-Cut production fixture')
    parser.add_argument('--sun',type=Path,default=None)
    parser.add_argument('--output',type=Path,default=Path('production-benchmark.json'))
    parser.add_argument('--models',type=Path,default=None,help='Optional directory retaining generated native fixtures')
    args=parser.parse_args()
    if not 1<=args.samples<=20:parser.error('--samples must be between 1 and 20')
    with tempfile.TemporaryDirectory(prefix='hero-production-') as temporary:
        if args.qt:
            os.environ.setdefault('XDG_CONFIG_HOME',str(Path(temporary)/'settings'))
        result=run(args.models or Path(temporary),args.samples,args.qt,args.sun,args.dependent)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(f'Wrote {args.output}',flush=True)


if __name__=='__main__':main()
