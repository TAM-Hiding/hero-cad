"""Temporary whole-body feedback. Cached display meshes never enter documents."""
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from vtkmodules.vtkFiltersCore import vtkAppendPolyData
from hero_cad.ui.display_geometry import tessellate


class BodyHighlight:
    def __init__(self, window):
        self.window = window
        self.mapper,self.actor = window.viewport.add_actor((1.,.65,.15))
        self.actor.PickableOff()
        self.actor.UseBoundsOff()
        self.actor.VisibilityOff()
        p = self.actor.GetProperty()
        p.LightingOff()
        p.SetOpacity(.32)
        p.EdgeVisibilityOn()
        p.SetLineWidth(2)
        self.mapper.SetResolveCoincidentTopologyToPolygonOffset()
        self.mapper.SetRelativeCoincidentTopologyPolygonOffsetParameters(-2,-2)
        self.cache = {}
        self.ids = ()
        self._key = None
        self.builds = 0

    def show(self, identifiers):
        try:
            return self._show(identifiers)
        except Exception as error:
            # Display feedback is optional; failure must never prevent a valid
            # modeling operation or a STEP export of the authoritative B-rep.
            self.clear(render=False)
            self.window.statusBar().showMessage('Body highlight unavailable: '+str(error),5000)
            return False

    def _show(self, identifiers):
        d = self.window.document
        ids = tuple(i for i in d.solid_shapes if i in set(identifiers) and i in d.active_body_ids)
        if not ids:
            self.clear()
            return
        # Shape object identity changes after regeneration, but presentation-only
        # edits retain it. A retained native copy prevents meshing the model itself.
        self.cache = {i: entry for i,entry in self.cache.items()
                      if i in d.solid_shapes and entry[0] is d.solid_shapes[i]}
        for identifier in ids:
            shape = d.solid_shapes[identifier]
            if identifier not in self.cache:
                copied = BRepBuilderAPI_Copy(shape,True,False).Shape()
                self.cache[identifier] = (shape,tessellate(copied))
                self.builds += 1
        key = tuple((i,id(d.solid_shapes[i])) for i in ids)
        if key != self._key:
            append = vtkAppendPolyData()
            for identifier in ids:
                append.AddInputData(self.cache[identifier][1])
            append.Update()
            self.mapper.SetInputData(append.GetOutput())
            self._key = key
        self.ids = ids
        color = self.window.viewport.palette_rgb('viewport.faces',(1.,.65,.15))
        self.actor.GetProperty().SetColor(*color)
        self.actor.GetProperty().SetEdgeColor(*color)
        presentation = getattr(self.window, 'presentation', None)
        if presentation is not None:
            presentation.body_style(self.actor)
        self.actor.VisibilityOn()
        self.window.viewport.GetRenderWindow().Render()

    def clear(self, *, render=True):
        shown = self.actor.GetVisibility()
        self.actor.VisibilityOff()
        self.ids = ()
        if shown and render:
            self.window.viewport.GetRenderWindow().Render()


def bind_target_highlight(window, combo, *, active=None):
    """Same feedback for browser, operation targets and export scope pickers."""
    def show(index):
        if not combo.isVisible() or not combo.isEnabled() or (active is not None and not active()):
            return
        value = combo.itemData(index)
        identifier = getattr(value,'parent_id',value)
        window.highlight_bodies((identifier,) if identifier is not None else ())
    combo.currentIndexChanged.connect(show)
    combo.highlighted.connect(show)
