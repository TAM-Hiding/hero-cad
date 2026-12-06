"""Temporary viewport presentation; never reads or mutates CAD parameters.

Contexts are an ordered stack of initial policies and optional manual overrides.
Removing a context recomputes inheritance, including out-of-order dialog closure.
Only an ordinary-model manual X-Ray choice changes the stored normal mode.
"""
from dataclasses import dataclass
from PySide6.QtCore import QObject, QTimer, Signal, QSignalBlocker
from hero_cad.palette import rgb
from hero_cad.presentation_options import PREFIX, OPTIONS, CONTEXTS
from hero_cad.snap_appearance import PREFIX as SNAP_PREFIX, OPTIONS as SNAP_OPTIONS


@dataclass
class Context:
    name: str
    owner: object
    manual: str | None = None


def brightness(color, percent):
    if percent==100:return tuple(color)
    return tuple(min(1.,max(0.,channel*percent/100)) for channel in color)


class PresentationController(QObject):
    highVisChanged=Signal(bool)
    changed=Signal()

    def __init__(self,window):
        super().__init__(window)
        self.window,self.viewport,self.store=window,window.viewport,window.preference_store
        self.contexts=[]
        self.high_vis=False
        self.applying=False
        self.normal_mode=self.store.get('viewport/v1/xray')
        self._model_manual=None
        self._effective_override=None
        self._previews=[]
        self._snap_key=None
        self._outline_source=None
        self._outline_mapper,self._outline_actor=self.viewport.add_actor((1.,.65,.15))
        self._outline_actor.PickableOff();self._outline_actor.UseBoundsOff()
        self._outline_actor.VisibilityOff();self._outline_actor.GetProperty().LightingOff()
        self._outline_mapper.SetResolveCoincidentTopologyToPolygonOffset()
        self._outline_mapper.SetRelativeCoincidentTopologyLineOffsetParameters(-1,-2)
        self._sketch_widths={actor:actor.GetProperty().GetLineWidth() for actor in
                             (self.viewport.sketch.actor,self.viewport.sketch.foreground_actor,
                              self.viewport.sketch.preview_actor)}
        self._refresh_timer=QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.timeout.connect(self.refresh)
        self.viewport.presentation=self
        window.presentation=self
        self._cache_preferences()
        action=getattr(window,'high_vis_action',None)
        if action is not None:action.setShortcut(self.options['high_vis_shortcut'])
        self.viewport.xrayChanged.connect(self.manual_xray_changed)
        self.store.batch_changed.connect(self.preferences_changed)
        self._apply_context()

    def _cache_preferences(self):
        self.options={key:self.store.get(PREFIX+key) for key in OPTIONS}
        self.colors=self.window.palette_controller.colors()
        self.overrides=self.window.palette_controller.overrides()
        self._base_palette={key:rgb(value) for key,value in self.overrides.items()}
        self._snap_options={key:self.store.get(SNAP_PREFIX+key) for key in SNAP_OPTIONS}

    def push_context(self,name,owner=None):
        if name not in CONTEXTS or name=='model':
            raise ValueError('Unknown temporary viewport context')
        owner=object() if owner is None else owner
        existing=next((row for row in self.contexts if row.owner is owner or row.owner==owner),None)
        if existing:
            if existing.name==name:return owner
            existing.name,existing.manual=name,None
        else:self.contexts.append(Context(name,owner))
        self._apply_context()
        return owner

    push=push_context

    def pop_context(self,owner):
        kept=[row for row in self.contexts if not (row.owner is owner or row.owner==owner)]
        if len(kept)!=len(self.contexts):
            self.contexts=kept
            self._apply_context()

    pop=pop_context

    def set_context(self,name,active):
        owner=('named',name)
        if active:return self.push_context(name,owner)
        self.pop_context(owner)

    def reset_contexts(self):
        self.contexts.clear()
        self._apply_context()

    def normal_preference_changed(self,mode):
        if mode!=self.normal_mode:
            self.normal_mode=mode
            if not self.contexts:self._model_manual=mode
        self._apply_context()

    def manual_xray_changed(self,mode):
        if self.applying:return
        if self.contexts:self.contexts[-1].manual=mode
        else:
            self.normal_mode=self._model_manual=mode
            self.store.set('viewport/v1/xray',mode)
        self._apply_context()

    def _apply_context(self):
        mode=self.normal_mode
        policy=self.options['xray_model']
        forced=None
        if policy!='Inherit':mode,forced=policy,policy!='Off'
        if self._model_manual is not None:mode,forced=self._model_manual,None
        for row in self.contexts:
            policy=self.options['xray_'+row.name]
            if policy!='Inherit':mode,forced=policy,policy!='Off'
            if row.manual is not None:
                mode=row.manual
                # Inherited sketch transparency retains its existing enable
                # control. Explicit context policies can always be overridden.
                forced=False if mode=='Off' else (True if forced is not None else None)
        self._effective_override=forced
        if mode!=self.viewport.xray_mode:
            self.applying=True
            try:self.viewport.set_xray_mode(mode)
            finally:self.applying=False
        self.request_refresh()

    def preferences_changed(self,keys):
        if not any(key.startswith((PREFIX,'palette/v1/',SNAP_PREFIX)) for key in keys):return
        self._cache_preferences()
        for row in self.contexts:
            if PREFIX+'xray_'+row.name in keys:row.manual=None
        if PREFIX+'xray_model' in keys:self._model_manual=None
        if any(key.startswith(PREFIX+'xray_') for key in keys):self._apply_context()
        else:self.request_refresh()
        action=getattr(self.window,'high_vis_action',None)
        if action is not None:action.setShortcut(self.options['high_vis_shortcut'])
        self.changed.emit()

    def set_high_vis(self,enabled):
        enabled=bool(enabled)
        if enabled==self.high_vis:return
        self.high_vis=enabled
        action=getattr(self.window,'high_vis_action',None)
        if action is not None:
            with QSignalBlocker(action):action.setChecked(enabled)
        self._snap_key=None
        self.refresh()
        self.highVisChanged.emit(enabled)
        self.changed.emit()

    def reset_high_vis_defaults(self):
        """Reset only High Vis overrides, preserving normal presentation."""
        from hero_cad.palette import PREFIX as PALETTE_PREFIX
        values={PREFIX+key:row[2] for key,row in OPTIONS.items() if key.startswith('high_vis_')}
        values.update({PALETTE_PREFIX+key:None for key in self.colors if key.startswith('highvis.')})
        self.store.set_many(values)
        self.refresh()

    def request_refresh(self):
        if not self._refresh_timer.isActive():self._refresh_timer.start(0)

    def refresh(self):
        from shiboken6 import isValid
        if not isValid(self.viewport) or not self.window.isVisible():return
        self.viewport.apply_solid_style()
        self.window.update_sketch_face()
        # The support updater may assign its original color/opacity.
        self.apply_actor_styles()
        sketch=self.viewport.sketch
        if sketch.feature and sketch.snap_result is not None:
            sketch.show_snap(sketch.feature.parameters.frame)
        self.viewport.GetRenderWindow().Render()

    def color(self,key):
        return rgb(self.colors[key])

    def selection_style(self,actor,role='face'):
        intensity=self.options['high_vis_selection_intensity'] if self.high_vis else self.options['highlight_intensity']
        key='viewport.selected_edges' if role=='edge' else 'viewport.faces' if role=='face' else None
        if self.high_vis:color=self.color('highvis.selection')
        elif key in self.overrides:color=self.color(key)
        else:color=actor.GetProperty().GetColor()
        actor.GetProperty().SetColor(*color)
        actor.GetProperty().SetLineWidth(max(1.,2*intensity/100))

    def body_style(self,actor):
        intensity=self.options['high_vis_selection_intensity'] if self.high_vis else self.options['highlight_intensity']
        color=self.color('highvis.selection' if self.high_vis else 'viewport.body')
        actor.GetProperty().SetColor(*color)
        actor.GetProperty().SetEdgeColor(*color)
        actor.GetProperty().SetOpacity(min(.9,.32*intensity/100))
        actor.GetProperty().SetLineWidth(max(1.,2*intensity/100))

    def _selection_outline(self):
        """Emphasis survives bright colors without drawing tessellation diagonals."""
        v=self.viewport
        intensity=self.options['high_vis_selection_intensity'] if self.high_vis else self.options['highlight_intensity']
        shown=bool(v.highlight_actor.GetVisibility() and v.selections and
                   any(row.kind=='face' for row in v.selections) and intensity>100)
        self._outline_actor.SetVisibility(shown)
        if not shown:return
        source=v.highlight_mapper.GetInput()
        if source is not self._outline_source:
            from vtkmodules.vtkFiltersCore import vtkFeatureEdges
            edges=vtkFeatureEdges()
            edges.SetInputData(source);edges.BoundaryEdgesOn()
            edges.FeatureEdgesOff();edges.ManifoldEdgesOff();edges.NonManifoldEdgesOff()
            edges.Update();self._outline_mapper.SetInputData(edges.GetOutput())
            self._outline_source=source
        self._outline_actor.GetProperty().SetColor(*v.highlight_actor.GetProperty().GetColor())
        self._outline_actor.GetProperty().SetLineWidth(max(1.,2*intensity/100))

    def register_preview(self,preview):
        if preview not in self._previews:self._previews.append(preview)
        self.apply_actor_styles()

    def unregister_preview(self,preview):
        if preview in self._previews:self._previews.remove(preview)

    def apply_actor_styles(self):
        """Called after ordinary VTK style application, with no render/evaluation."""
        v,s=self.viewport,self.viewport.sketch
        # Every pass restores underlying palette roles before layering High Vis.
        v.palette_colors=dict(self._base_palette)
        high=self.high_vis
        if high:
            # Ordinary bodies are the subject while modeling; only an active
            # sketch makes surrounding bodies secondary. The old global 45%
            # dimming made the actual model unreadable in ordinary High Vis.
            inactive=self.options['high_vis_inactive_brightness' if s.active_id else 'high_vis_body_brightness']
        else:
            inactive=self.options['inactive_brightness']
        if any(row.name=='isolation' for row in self.contexts):
            inactive=min(150,inactive*self.options['isolation_contrast']/100)
        model_key={'Orange':'xray.orange','Celadon':'xray.celadon'}.get(v.xray_mode,'viewport.model')
        model_fallback=(1.,.65,.15) if v.xray_mode=='Orange' else (.65,.79,.86)
        model=self._base_palette.get(model_key,model_fallback)
        normal=self._base_palette.get('sketch.normal',(.32,.72,.88))
        normal=self._base_palette.get('sketch.'+v.xray_mode.lower()+'.normal',normal)
        active=self._base_palette.get('sketch.active',(.4,.85,.95))
        active=self._base_palette.get('sketch.'+v.xray_mode.lower()+'.active',active)
        v.actor.GetProperty().SetColor(*brightness(model,inactive))
        s.actor.GetProperty().SetColor(*brightness(normal,inactive))
        if self._effective_override is not None:
            editing=bool(s.active_id)
            opacity=(v.sketch_opacity if editing else v.xray_opacity) if self._effective_override else 1.
            v.actor.GetProperty().SetOpacity(opacity)
            if not v.high_contrast():v.edge_actor.GetProperty().SetOpacity(opacity)
        active_color=(brightness(self.color('highvis.active'),self.options['high_vis_active_brightness'])
                      if high else brightness(active,self.options['active_brightness']))
        s.foreground_actor.GetProperty().SetColor(*active_color)
        plane_color=self.color('highvis.plane') if high else self.color('sketch.support')
        v.support_actor.GetProperty().SetColor(*plane_color)
        v.support_actor.GetProperty().SetOpacity(self.options['high_vis_plane_opacity' if high else 'plane_opacity']/100)
        self.selection_style(v.highlight_actor,'edge' if v.selections and all(row.kind=='edge' for row in v.selections) else 'face')
        self._selection_outline()
        candidate=getattr(self.window,'_face_candidate_preview_actor',None)
        if candidate is not None and candidate.GetVisibility():
            # Candidate preview may outlive a manual High Vis/palette toggle;
            # reset from the current native highlight before layering its style.
            candidate.GetProperty().SetColor(*v.highlight_actor.GetProperty().GetColor())
            self.selection_style(candidate,'face')
        self.selection_style(s.highlight_actor,'sketch')
        body=getattr(self.window,'body_highlight',None)
        if body is not None:self.body_style(body.actor)
        for actor,width in self._sketch_widths.items():
            actor.GetProperty().SetLineWidth(self.options['high_vis_line_weight'] if high else width)
        v.preview_color=self.color('highvis.preview' if high else 'operation.preview')
        v.preview_opacity=self.options['high_vis_preview_opacity' if high else 'preview_opacity']/100
        self.window.operation_panel.actor.GetProperty().SetColor(*v.preview_color)
        self.window.operation_panel.actor.GetProperty().SetOpacity(v.preview_opacity)
        self.window.operation_panel.wire.apply_appearance(v.preview_color,v.preview_opacity)
        s.guides.apply_colors()
        for preview in tuple(self._previews):preview.apply_appearance()
        snap=dict(self._snap_options)
        if high:
            snap.update(size=self.options['high_vis_snap_size'],weight=self.options['high_vis_snap_weight'],color='Palette')
            for role in ('grid','origin','center','endpoint','midpoint','edge','guide'):
                v.palette_colors['snap.'+role]=self.color('highvis.snap')
        if snap!=s.indicators.options:s.indicators.options=snap
