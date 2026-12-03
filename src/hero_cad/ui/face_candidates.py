"""Exact ray/face disambiguation, with temporary preview before confirmation."""
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.gp import gp_Lin,gp_Pnt,gp_Dir
from hero_cad.geometry import compound


def face_candidates(viewport,x,y):
    from hero_cad.ui.viewport import Selection
    if not viewport.faces:
        return ()
    if getattr(viewport,'_candidate_faces',None) is not viewport.faces:
        intersector = IntCurvesFace_ShapeIntersector()
        intersector.Load(compound(viewport.faces),1e-7)
        viewport._candidate_faces,viewport._candidate_intersector = viewport.faces,intersector
    points=[]
    for z in (0.,1.):
        viewport.renderer.SetDisplayPoint(x,y,z)
        viewport.renderer.DisplayToWorld()
        p=viewport.renderer.GetWorldPoint()
        if not p[3]: return ()
        points.append(tuple(v/p[3] for v in p[:3]))
    direction=tuple(b-a for a,b in zip(*points))
    length=sum(v*v for v in direction)**.5
    if length<=1e-12:return ()
    query=viewport._candidate_intersector
    query.Perform(gp_Lin(gp_Pnt(*points[0]),gp_Dir(*direction)),0,length)
    if not query.IsDone():return ()
    rows=[]
    for n in range(1,query.NbPnt()+1):
        face=query.Face(n)
        index=next((i for i,f in enumerate(viewport.faces) if face.IsSame(f)),None)
        if index is not None and not any(hit.index==index for _,hit in rows):
            p=query.Pnt(n)
            rows.append((query.WParameter(n),Selection('face',index,viewport.faces[index],(p.X(),p.Y(),p.Z()))))
    return tuple(hit for _,hit in sorted(rows,key=lambda row:row[0]))


def face_label(window,hit):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from hero_cad.face_history import subshapes
    from hero_cad.surface_references import descriptor
    owners=[i for i in window.document.active_body_ids if any(hit.shape.IsSame(f) for f in subshapes(window.document.solid_shapes[i],TopAbs_FACE))]
    owner=window.document.body_name(owners[0]) if len(owners)==1 else 'Ambiguous owning bodies'
    kind=descriptor(hit.shape)
    if kind:
        surface,outward,normal=kind
        text=(surface+' · '+('outer' if outward else 'inner')) if surface!='plane' else 'planar · normal '+','.join(f'{x:g}' for x in normal)
    else:
        text=str(BRepAdaptor_Surface(hit.shape).GetType()).split('_')[-1]+' surface'
    return owner+' · '+text


def open_face_candidates(window,position):
    from PySide6.QtWidgets import QMenu
    from hero_cad.ui.display_geometry import selected_mesh
    v=window.viewport
    local=v.mapFromGlobal(position)
    width,height=v.GetRenderWindow().GetSize()
    rows=face_candidates(v,local.x()*width/max(v.width(),1),(v.height()-1-local.y())*height/max(v.height(),1))
    if not rows:
        window.statusBar().showMessage('No visible-body faces intersect this cursor ray.',6000)
        return None
    menu=QMenu('Faces under cursor',window)
    presentation=getattr(window,'presentation',None)
    if presentation is not None:
        presentation.push_context('face_selection',owner=menu)
    mapper,actor=v.add_actor(v.highlight_actor.GetProperty().GetColor())
    actor.PickableOff();actor.UseBoundsOff();actor.GetProperty().SetOpacity(.55)
    actor.VisibilityOff();v.sketch_foreground(actor,True)
    def preview(hit):
        if presentation is not None:
            presentation.selection_style(actor,'face')
        mapper.SetInputData(selected_mesh(v.mapper.GetInput(),'face_id',hit.index))
        actor.VisibilityOn();v.GetRenderWindow().Render()
    def choose(hit):
        v.selections=[hit];v.show_selection()
        window.statusBar().showMessage('Selected '+face_label(window,hit),6000)
    for index,hit in enumerate(rows,1):
        submenu=menu.addMenu(f'{index}. '+face_label(window,hit))
        submenu.menuAction().hovered.connect(lambda h=hit:preview(h))
        select=submenu.addAction('Select this face')
        select.hovered.connect(lambda h=hit:preview(h))
        select.triggered.connect(lambda checked=False,h=hit:choose(h))
        try:
            reference=window.document.face_reference(hit.shape,point=hit.point)
        except ValueError:
            continue
        sketch=submenu.addAction('New Sketch here')
        sketch.hovered.connect(lambda h=hit:preview(h))
        sketch.triggered.connect(lambda checked=False,r=reference:window.create_face_sketch(r))
    cleaned=False
    def cleanup():
        nonlocal cleaned
        if cleaned:
            return
        cleaned=True
        if presentation is not None:
            presentation.pop_context(menu)
        actor.VisibilityOff();v.sketch_foreground(actor,False);v.renderer.RemoveActor(actor)
        # Hiding a popup can also occur during window teardown, after VTK's
        # native context is finalized. Let Qt schedule a repaint when visible.
        v.update();menu.deleteLater()
    menu.aboutToHide.connect(cleanup)
    window.face_candidate_menu=menu
    window._face_candidate_preview_actor=actor
    menu.popup(position)
    return menu
