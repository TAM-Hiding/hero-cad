"""Disposable CAD outlines for shaded previews, never triangle diagonals.

Surface tessellation remains the shaded display input. This separate mapper
samples actual B-rep edges once per evaluated result. Visibility and rigid
display transforms follow the associated surface actor without kernel work.
"""
from hero_cad.ui.display_geometry import edge_mesh


class PreviewEdges:
    def __init__(self, viewport, surface):
        self.viewport, self.surface = viewport, surface
        self.mapper, self.actor = viewport.add_actor((.3, .9, 1.))
        self.actor.PickableOff()
        self.actor.UseBoundsOff()
        self.actor.GetProperty().LightingOff()
        self.actor.GetProperty().SetLineWidth(1.5)
        self.actor.VisibilityOff()
        self.mapper.SetResolveCoincidentTopologyToPolygonOffset()
        self.mapper.SetRelativeCoincidentTopologyLineOffsetParameters(-1, -2)
        surface.GetProperty().EdgeVisibilityOff()
        self._observer = surface.AddObserver('ModifiedEvent', self.sync)

    def set_shape(self, shape):
        self.set_mesh(edge_mesh(shape))

    def set_mesh(self, mesh):
        self.mapper.SetInputData(mesh)
        self.sync()

    def apply_appearance(self, color, opacity):
        self.actor.GetProperty().SetColor(*(min(1., .25+.75*c) for c in color))
        self.actor.GetProperty().SetOpacity(opacity)
        # Mesh Debug is the existing explicit developer triangulation view.
        self.surface.GetProperty().SetEdgeVisibility(self.viewport.display_mode == 'Mesh Debug')
        self.sync()

    def sync(self, *_):
        mesh = self.mapper.GetInput()
        self.actor.SetVisibility(bool(self.surface.GetVisibility() and mesh is not None
                                      and mesh.GetNumberOfLines()))
        self.actor.SetUserMatrix(self.surface.GetUserMatrix())

    def clear(self):
        self.actor.VisibilityOff()
        self.mapper.SetInputData(None)

    def remove(self):
        self.surface.RemoveObserver(self._observer)
        self.viewport.renderer.RemoveActor(self.actor)
