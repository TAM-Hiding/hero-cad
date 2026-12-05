"""Disposable screen-sized axial handles; exact world-axis drag coordinates.

Only pointer projection and temporary actors live here.  The caller owns the
operation parameters and the commit transaction.  Near view-parallel axes are
explicitly unavailable rather than amplified into arbitrary large movement.
"""
from math import sqrt

from PySide6.QtCore import QObject, QEvent, Qt
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
from vtkmodules.vtkRenderingCore import vtkActor2D, vtkPolyDataMapper2D, vtkTextActor


def _dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def project(viewport, point):
    """World point to Qt logical pixels, independent of device pixel ratio."""
    renderer = viewport.renderer
    renderer.SetWorldPoint(*point, 1.)
    renderer.WorldToDisplay()
    x, y, z = renderer.GetDisplayPoint()
    width, height = viewport.GetRenderWindow().GetSize()
    return (x*viewport.width()/width, (height-1-y)*viewport.height()/height, z)


def _axis_parameter(viewport, origin, axis, point):
    width, height = viewport.GetRenderWindow().GetSize()
    x, y = point
    x, y = x*width/viewport.width(), height-1-y*height/viewport.height()
    renderer = viewport.renderer
    ray = []
    for z in (0., 1.):
        renderer.SetDisplayPoint(x, y, z)
        renderer.DisplayToWorld()
        world = renderer.GetWorldPoint()
        if abs(world[3]) < 1e-15:
            return None
        ray.append(tuple(v/world[3] for v in world[:3]))
    direction = tuple(b-a for a, b in zip(*ray))
    length = sqrt(_dot(direction, direction))
    if not length:
        return None
    direction = tuple(v/length for v in direction)
    cosine = _dot(direction, axis)
    denominator = 1-cosine*cosine
    if denominator < .01:  # less than approximately 5.7 degrees from the eye
        return None
    delta = tuple(a-b for a, b in zip(ray[0], origin))
    return (_dot(axis, delta)-cosine*_dot(direction, delta))/denominator


def axis_drag_delta(viewport, origin, axis, start, end):
    """Signed millimetres along an axis, or None for ambiguous projection."""
    length = sqrt(_dot(axis, axis))
    if not length:
        return None
    axis = tuple(v/length for v in axis)
    before = _axis_parameter(viewport, origin, axis, start)
    after = _axis_parameter(viewport, origin, axis, end)
    return None if before is None or after is None else after-before


class AxisHandles(QObject):
    """A small reusable axis drag controller installed directly on a viewport.

    callback(index, value, phase) receives 'press', 'move' and 'release'. Values
    start at values[index] and add the exact axial pointer displacement. A caller
    may clamp/convert them and call set_handles again. numeric() requests precise
    entry when Tab/typing or a degenerate axis is encountered.
    """
    def __init__(self, viewport, callback, *, numeric=None, cancel=None, parent=None):
        super().__init__(parent or viewport)
        self.viewport, self.callback, self.numeric = viewport, callback, numeric
        self.cancel_callback = cancel
        self.origin, self.axes, self.values = (0., 0., 0.), (), ()
        self.active, self.drag = False, None
        self.active_index = 0
        self.hit_points = []
        self.labels = ()
        self.text_actors = []
        self.mapper, self.actor = vtkPolyDataMapper2D(), vtkActor2D()
        self.actor.SetMapper(self.mapper)
        self.actor.GetProperty().SetColor(.2, .9, 1.)
        self.actor.GetProperty().SetLineWidth(2.)
        self.actor.PickableOff()
        self.actor.VisibilityOff()
        viewport.renderer.AddActor(self.actor)
        viewport.installEventFilter(self)
        self._observer = viewport.renderer.AddObserver('StartEvent', self._draw)

    def set_handles(self, origin, axes, values=None, labels=None):
        self.origin = tuple(origin)
        self.axes = tuple(tuple(a/sqrt(_dot(axis, axis)) for a in axis) for axis in axes)
        self.values = tuple(values or (0.,)*len(self.axes))
        self.labels = tuple(labels or (('X','Y','Z') if len(self.axes) == 3 else ('+','−') if len(self.axes) == 2 else ('N',)))
        while len(self.text_actors) < len(self.axes):
            text = vtkTextActor()
            text.GetTextProperty().SetColor(.2,.9,1.)
            text.GetTextProperty().SetFontSize(14)
            text.PickableOff()
            self.viewport.renderer.AddActor(text)
            self.text_actors.append(text)
        for i, text in enumerate(self.text_actors):
            text.SetVisibility(i < len(self.axes))
        self.active = bool(self.axes)
        self.actor.SetVisibility(self.active)
        self._draw()

    def hide(self):
        self.active, self.drag = False, None
        self.actor.VisibilityOff()
        self.hit_points = []
        for text in self.text_actors:
            text.VisibilityOff()

    def dispose(self):
        self.hide()
        self.viewport.removeEventFilter(self)
        self.viewport.renderer.RemoveObserver(self._observer)
        self.viewport.renderer.RemoveActor(self.actor)
        for text in self.text_actors:
            self.viewport.renderer.RemoveActor(text)

    def _draw(self, *_):
        if not self.active:
            return
        v = self.viewport
        width, height = v.GetRenderWindow().GetSize()
        sx, sy = width/max(1, v.width()), height/max(1, v.height())
        points, cells = vtkPoints(), vtkCellArray()
        self.hit_points = []
        def line(vertices):
            cells.InsertNextCell(len(vertices))
            for x, y in vertices:
                cells.InsertCellPoint(points.InsertNextPoint(x*sx, height-1-y*sy, 0.))
        for index, (axis, value) in enumerate(zip(self.axes, self.values)):
            anchor = tuple(o+a*value for o, a in zip(self.origin, axis))
            x, y, _ = project(v, anchor)
            ex, ey, _ = project(v, tuple(o+a for o, a in zip(anchor, axis)))
            dx, dy = ex-x, ey-y
            length = sqrt(dx*dx+dy*dy)
            degenerate = _axis_parameter(v, self.origin, axis, (x, y)) is None
            if length < 1e-6 or degenerate:
                dx, dy = 0., -1.
                # Keep a view-parallel disabled axis distinct from a valid
                # screen-up axis; its label directs the operator to numerics.
                x += 22*(index+1)
            else:
                dx, dy = dx/length, dy/length
            # Separate opposing neutral handles at their own signed screen stub.
            tip = (x+44*dx, y+44*dy)
            line(((x, y), tip))
            tx, ty = tip
            line(((tx-7*dx+5*dy, ty-7*dy-5*dx), tip,
                  (tx-7*dx-5*dy, ty-7*dy+5*dx)))
            self.hit_points.append((tip[0], tip[1], index, degenerate))
            if index < len(self.text_actors):
                text = self.text_actors[index]
                text.SetInput(self.labels[index] + (' · enter' if degenerate else ''))
                text.SetDisplayPosition(round((tx+5)*sx), round(height-1-(ty-5)*sy))
        mesh = vtkPolyData()
        mesh.SetPoints(points);mesh.SetLines(cells)
        self.mapper.SetInputData(mesh)

    def eventFilter(self, obj, event):
        if obj is not self.viewport or not self.active:
            return False
        kind = event.type()
        if kind == QEvent.KeyPress and event.key() == Qt.Key_Escape and self.cancel_callback is not None:
            self.cancel_callback()
            return True
        if kind == QEvent.KeyPress and self.numeric is not None:
            if event.key() in (Qt.Key_Tab, Qt.Key_Backtab) or event.text()[:1] in '0123456789+-.':
                if event.text() or event.key() in (Qt.Key_Tab, Qt.Key_Backtab):
                    self.numeric(event.text() if event.key() not in (Qt.Key_Tab, Qt.Key_Backtab) else '')
                    return True
        if kind == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            point = event.position()
            candidates = sorted(((x-point.x())**2+(y-point.y())**2, index, bad)
                                for x, y, index, bad in self.hit_points)
            if not candidates or candidates[0][0] > 14**2:
                return False
            _, index, bad = candidates[0]
            self.active_index = index
            if bad:
                if self.numeric is not None:
                    self.numeric('')
                return True
            self.drag = (index, (point.x(), point.y()), self.values[index])
            self.callback(index, self.values[index], 'press')
            return True
        if self.drag is not None and kind in (QEvent.MouseMove, QEvent.MouseButtonRelease):
            if kind == QEvent.MouseButtonRelease and event.button() != Qt.LeftButton:
                return False
            index, start, initial = self.drag
            point = event.position()
            delta = axis_drag_delta(self.viewport, self.origin, self.axes[index], start, (point.x(), point.y()))
            if delta is not None:
                phase = 'release' if kind == QEvent.MouseButtonRelease else 'move'
                self.callback(index, initial+delta, phase)
            if kind == QEvent.MouseButtonRelease:
                self.drag = None
            return True
        return False
