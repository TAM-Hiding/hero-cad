"""Exact sprint fixture plus optional automated Qt presentation/performance checks."""
from dataclasses import replace
import json
from math import pi
from pathlib import Path
import tempfile
import platform
import os
from importlib.metadata import version
from time import perf_counter

from OCP.BRepCheck import BRepCheck_Analyzer
from hero_cad.document import Document
from hero_cad.geometry import volume
from hero_cad.manufacturing_export import export_document, export_separate_bodies
from hero_cad.perf import capture_timings
from hero_cad.persistence import serialize
from hero_cad.profiles import regions
from hero_cad.sketch import Circle, Line
from hero_cad.tools import ToolController, ToolEvent


def constructed(name, events, *, construction=False):
    controller=ToolController()
    controller.construction=construction
    controller.set_tool(name)
    result=None
    for phase,point in events:
        value=controller.handle(ToolEvent(phase,point))
        if value is not None:result=value
    if result is None:raise ValueError(controller.error or 'Incomplete acceptance geometry')
    return result


def model():
    d=Document()
    sid=d.add_sketch('XZ')
    arc=constructed('center_arc', [('press',(0,0)),('press',(0,-50.8)),
                                 ('move',(50.8,0)),('press',(0,50.8))])
    a,b=arc.endpoints
    diameter=Line(*a,*b)
    d.add_entities(sid,(arc,diameter))
    profile=regions(d.feature(sid).parameters)[0].reference
    sphere=d.add_revolve(sid,profile,diameter.id)
    d.set_body_name(sphere,'Housing and Collar')
    shell=d.add_shell(sphere,2.4)
    outside=d.add_offset_plane('plane:XY',52)
    collar_sketch=d.add_plane_sketch(outside)
    d.add_entities(collar_sketch,(Circle(0,0,20),Circle(0,0,15)))
    annulus=next(r.reference for r in regions(d.feature(collar_sketch).parameters) if r.hole_ids)
    termination=next(ref for ref,_,_ in d.surface_targets()
                     if ref.parent_id==shell and ref.surface=='sphere' and ref.outward)
    housing=d.add_multi_extrusion(collar_sketch,(annulus,),operation='join',target_id=shell,
                                   extent='to_face',direction=-1,termination=termination)
    inside=d.add_offset_plane('plane:XY',-12)
    layout=d.add_plane_sketch(inside)
    guide=constructed('three_point_arc',[('press',(0,-12)),('press',(0,12)),
                                          ('move',(12,0)),('press',(12,0))],construction=True)
    rectangle=constructed('center_rectangle',[('press',(0,0)),('move',(4,2)),
                                                 ('release',(4,2))],construction=True)
    d.add_entities(layout,(guide,rectangle))
    pad_sketch=d.add_sketch('XY')
    pad=constructed('center_rectangle',[('press',(85,0)),('move',(100,10)),('release',(100,10))])
    d.add_entity(pad_sketch,pad)
    pad_body=d.add_extrusion(pad_sketch,pad.id,distance=6)
    d.set_body_name(pad_body,'Centered Mounting Sample')
    assert len(d.active_body_ids)==2
    assert all(s.valid for s in d.statuses.values())
    assert all(BRepCheck_Analyzer(d.solid_shapes[i]).IsValid() for i in d.active_body_ids)
    expected_shell=4*pi*(50.8**3-48.4**3)/3
    expected_collar=pi*52*(20**2-15**2)+2*pi/3*((50.8**2-20**2)**1.5-(50.8**2-15**2)**1.5)
    assert abs(volume(d.solid_shapes[housing])-(expected_shell+expected_collar))<1e-5
    assert abs(volume(d.solid_shapes[pad_body])-3600)<1e-6
    return d,dict(sphere_profile=sid,axis=diameter.id,layout=layout,housing=housing,
                  shell=shell,outside_plane=outside,pad=pad_body,
                  expected_shell_mm3=expected_shell,expected_collar_mm3=expected_collar)


def qt_checks(document, metadata, destination):
    from PySide6.QtCore import QSettings,QPointF,QEvent,Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from hero_cad.ui.main_window import MainWindow
    from hero_cad.ui.island_configuration import defaults
    from hero_cad.ui.mobile_housing import revolve
    from hero_cad.presentation_options import PREFIX
    app=QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory(prefix='hero-interactive-settings-') as settings_dir:
        w=MainWindow(document=document,settings=QSettings(str(Path(settings_dir)/'settings.ini'),QSettings.IniFormat))
        w.show();app.processEvents()
        rows=[]
        def measure(label,callback):
            with capture_timings() as spans:
                start=perf_counter();callback();elapsed=(perf_counter()-start)*1000
            app.processEvents()
            rows.append({'operation':label,'elapsed_ms':elapsed,'phases':spans})
        try:
            saved=serialize(document.features)
            shape=document.shape
            stacks=tuple(document._undo),tuple(document._redo)
            w.preference_store.set_many({PREFIX+'xray_create_sketch':'Orange',PREFIX+'xray_edit_sketch':'Celadon',
                                         PREFIX+'xray_preview':'Off'})
            measure('High Vis on',lambda:w.high_vis_action.setChecked(True))
            assert w.presentation.high_vis
            measure('High Vis off',lambda:w.high_vis_action.setChecked(False))
            assert not w.presentation.high_vis
            measure('edit sketch entry',lambda:w.viewport.sketch.enter(metadata['layout']))
            assert w.viewport.xray_mode=='Celadon'
            viewport=w.viewport
            frame=viewport.sketch.feature.parameters.frame
            def pixel(local):
                viewport.renderer.SetWorldPoint(*frame.to_world(local),1)
                viewport.renderer.WorldToDisplay()
                x,y,_=viewport.renderer.GetDisplayPoint()
                width,height=viewport.GetRenderWindow().GetSize()
                return QPointF(x*viewport.width()/width,(height-1-y)*viewport.height()/height).toPoint()
            def hover(local,buttons=Qt.NoButton):
                point=pixel(local)
                QApplication.sendEvent(viewport,QMouseEvent(QEvent.MouseMove,QPointF(point),QPointF(viewport.mapToGlobal(point)),
                                                            Qt.NoButton,buttons,Qt.NoModifier))
            def draw_preview(name,points):
                w.activate_tool(name)
                if name=='center_rectangle':
                    QTest.mousePress(viewport,Qt.LeftButton,pos=pixel(points[0]))
                    hover(points[-1],Qt.LeftButton)
                else:
                    for point in points[:-1]:QTest.mouseClick(viewport,Qt.LeftButton,pos=pixel(point))
                    hover(points[-1])
                assert viewport.sketch.preview_actor.GetVisibility()
            for name,points in (
                    ('center_arc',((18,18),(23,18),(18,23))),
                    ('three_point_arc',((-25,-20),(-15,-20),(-20,-15))),
                    ('center_rectangle',((-18,18),(-12,22)))):
                measure(name+' uncommitted pointer preview',lambda n=name,p=points:draw_preview(n,p))
                w.activate_tool('select')
                if name=='center_rectangle':QTest.mouseRelease(viewport,Qt.LeftButton,pos=pixel(points[-1]))
            w.viewport.renderer.GetActiveCamera().Azimuth(28)
            measure('Look at Sketch',w.viewport.look_at_sketch)
            measure('sketch exit',w.finish_sketch)
            assert w.viewport.xray_mode=='Off'
            w.browser.setCurrentItem(w.browser_items[('body',metadata['housing'])])
            measure('body isolation',w.isolate_selected_bodies)
            measure('restore body visibility',w.restore_body_visibility)
            viewport.renderer.SetWorldPoint(0,0,0,1);viewport.renderer.WorldToDisplay()
            x,y,_=viewport.renderer.GetDisplayPoint()
            width,height=viewport.GetRenderWindow().GetSize()
            point=QPointF(x*viewport.width()/width,(height-1-y)*viewport.height()/height).toPoint()
            menus=[]
            measure('overlapping face candidates',lambda:menus.append(w.choose_face_candidates(viewport.mapToGlobal(point))))
            assert menus[-1] is not None and len(menus[-1].actions())>=2
            assert any('inner' in action.text() for action in menus[-1].actions())
            assert any('outer' in action.text() for action in menus[-1].actions())
            menus[-1].close()
            config=defaults(w.commands)
            order=config['contexts']['sketch']['order']
            config['contexts']['sketch']['order']=['sketch.finish','view.look_sketch',*[i for i in order if i not in ('sketch.finish','view.look_sketch')]]
            config['contexts']['sketch']['hidden']=['sketch.grid']
            w.tool_island.set_custom_layout(config)
            assert w.tool_island.preset=='Custom'
            w.palette_controller.export_file(destination/'acceptance-appearance.json')
            (destination/'acceptance-island-layout.json').write_text(json.dumps(config,indent=2)+'\n')
            feature=next(f for f in document.features if f.type=='revolve')
            dialog=revolve(w,feature)
            preview=dialog.live_preview
            for angle in (90,180,270):
                dialog.fields['angle'].setValue(angle)
                measure(f'Revolve preview {angle} degrees',preview.evaluate_now)
                assert preview.state=='valid'
            measure('preview cancellation',dialog.reject)
            assert w.temporary_preview is None
            assert serialize(document.features)==saved and document.shape is shape
            assert (tuple(document._undo),tuple(document._redo))==stacks
            assert all(not any(s['phase']=='document.regenerate' for s in row['phases']) for row in rows)
            return {'verification':'Automated real Qt/VTK callbacks under Linux xcb/Xvfb, not operator workstation interaction.',
                    'timing':'Single representative synchronous callback samples including Render; queued repaint excluded.',
                    'operations':rows,'document_and_history_unchanged':True}
        finally:
            document._saved_features=document.features
            w.close();w.deleteLater();app.processEvents()


def build(destination,*,qt=False):
    destination=Path(destination);destination.mkdir(parents=True,exist_ok=True)
    document,metadata=model()
    document.save(destination/'interactive-housing.hcad')
    loaded=Document.load(document.path)
    assert loaded.features==document.features and all(s.valid for s in loaded.statuses.values())
    export_document(loaded,destination/'interactive-housing.step','step')
    exports=export_separate_bodies(loaded,destination,'stl',body_ids=loaded.active_body_ids)
    report={'purpose':'Illustrative software acceptance geometry, not a qualified fabrication design.',
            'runtime':{'python':platform.python_version(),'kernel':platform.release(),
                       'os':platform.freedesktop_os_release().get('PRETTY_NAME'),
                       'pyside6':version('PySide6'),'vtk':version('vtk'),'ocp':version('cadquery-ocp'),
                       'software_gl':os.environ.get('LIBGL_ALWAYS_SOFTWARE','unset')},
            'dimensions_mm':{'sphere_diameter':101.6,'wall':2.4,'collar_outer_radius':20,'collar_inner_radius':15,
                             'outside_plane_z':52,'inside_plane_z':-12,'centered_pad_width':30,'centered_pad_depth':20,'pad_height':6},
            'feature_count':len(loaded.features),'metadata':metadata,
            'bodies':[{'name':loaded.body_name(i),'logical_id':loaded.body_identity(i),'volume_mm3':volume(loaded.solid_shapes[i])}
                      for i in sorted(loaded.active_body_ids,key=loaded.body_name)],'exports':[p.name for p in exports]}
    if qt:report['qt']=qt_checks(loaded,metadata,destination)
    (destination/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path)
    parser.add_argument('--qt',action='store_true')
    args=parser.parse_args()
    print(json.dumps(build(args.destination,qt=args.qt),indent=2))
