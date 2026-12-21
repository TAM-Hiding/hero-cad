"""Explicit, sketch-local dimensions. Hover never calls the constraint solver."""
from dataclasses import replace
from math import dist

from PySide6.QtCore import QObject, QEvent, QPoint, QSignalBlocker, Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QFormLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout)
from vtkmodules.vtkRenderingCore import vtkTextActor

from hero_cad.constraints import Anchor, Constraint, constraint_status, fixed, measure, point
from hero_cad.sketch import Arc, Circle, Line, Rectangle, Slot
from hero_cad.ui.display_geometry import paths_mesh
from hero_cad.ui.model_references import ReferenceLine
from hero_cad.ui.operation_appearance import INLINE_STYLE

NAMES = {
    'length': 'Length', 'width': 'Width', 'height': 'Height',
    'radius': 'Radius', 'diameter': 'Diameter',
    'normal': 'Signed normal', 'distance_u': 'Horizontal (U)', 'distance_v': 'Vertical (V)',
    'horizontal': 'Horizontal', 'vertical': 'Vertical', 'coincident': 'Coincident',
    'parallel': 'Parallel', 'perpendicular': 'Perpendicular', 'fix': 'Fix point',
}
RELATIONS = {'horizontal', 'vertical', 'coincident', 'parallel', 'perpendicular', 'fix'}


def _line(anchor):
    return anchor.part == 'line' or anchor.part.startswith('edge')


def _ends(entity, part):
    if part == 'line':
        return entity.points
    i = int(part[-1])
    return entity.points[i:i+2]


def _choices(entities, anchors):
    first = anchors[0]
    entity = entities[first.entity_id]
    if len(anchors) == 2:
        second = anchors[1]
        if _line(first) and _line(second):
            return ('parallel', 'perpendicular') if isinstance(entity, Line) else ()
        if _line(second) and not _line(first):
            return ('normal',)
        if not _line(first) and not _line(second):
            return ('distance_u', 'distance_v', 'coincident')
        return ()
    if isinstance(entity, Line) and _line(first):
        return ('length', 'horizontal', 'vertical')
    if isinstance(entity, Rectangle) and _line(first):
        return ('width', 'height') if int(first.part[-1]) % 2 == 0 else ('height', 'width')
    if first.part == 'center':
        if isinstance(entity, Circle):
            return ('diameter', 'radius', 'fix')
        if isinstance(entity, Arc):
            return ('radius', 'fix')
        if isinstance(entity, Slot):
            return ('width', 'length', 'fix')
        if isinstance(entity, Rectangle):
            return ('width', 'height', 'fix')
    return ('fix',)


def _label(c, entities):
    label = NAMES[c.kind]
    if c.kind in RELATIONS:
        return label
    number = c.value if c.driving else measure(entities, c)
    return f"{'' if c.driving else 'REF '}{label} {number:.9g} mm"


class DimensionController(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window, self.v = window, window.viewport
        self.active = self._applying = False
        self.picks = ()
        self.hover = self.placement = self.editing = None
        self.labels, self.boxes = [], []
        self._draw_key = None
        self._snapshot = None
        self._reference_labels = {}
        self.mapper, self.actor = self.v.add_actor((.35, .94, .99))
        self.actor.PickableOff()
        self.actor.UseBoundsOff()
        self.actor.VisibilityOff()
        self.actor.GetProperty().LightingOff()
        self.v.sketch_foreground(self.actor, True)
        self.action = window.sketch_toolbar.addAction('Dimension')
        self.action.setToolTip('Place or edit sketch dimensions and persistent relationships')
        self.action.setCheckable(True)
        self.action.triggered.connect(self.start)
        window.model_menu.addAction(self.action)
        window.commands.register('sketch.dimension', self.action, contexts=('sketch',))
        self.action.setEnabled(False)
        self.v.toolChanged.connect(lambda _: self.action.setEnabled(bool(self.v.sketch.active_id)))
        self.dialog = QDialog(window, Qt.Tool)
        self.dialog.setWindowTitle('Sketch dimensions & relationships')
        self.dialog.setStyleSheet(INLINE_STYLE)
        layout = QVBoxLayout(self.dialog)
        self.state, self.message = QLabel(), QLabel()
        self.message.setWordWrap(True)
        self.message.setFixedWidth(295)
        self.dialog.setFixedWidth(340)
        self.message.setTextFormat(Qt.PlainText)
        layout.addWidget(self.state)
        hint = QLabel('Use sketch datums. For a fixed snapshot of a solid edge, snap a construction '
                      'line to its endpoints and fix both ends. It will not track solid edits.')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addWidget(self.message)
        form = QFormLayout()
        self.existing, self.kind = QComboBox(), QComboBox()
        self.existing.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.value = QLineEdit()
        self.value.setObjectName('drivingDimensionValue')
        self.reference = QCheckBox('Reference only (measure)')
        form.addRow('Dimension', self.existing)
        form.addRow('Relationship', self.kind)
        form.addRow('Value · mm', self.value)
        form.addRow(self.reference)
        layout.addLayout(form)
        self.remove = QPushButton('Remove / release')
        self.remove.clicked.connect(self.delete)
        layout.addWidget(self.remove)
        buttons = QDialogButtonBox(QDialogButtonBox.Apply | QDialogButtonBox.Close)
        self.apply = buttons.button(QDialogButtonBox.Apply)
        self.apply.clicked.connect(self.commit)
        buttons.rejected.connect(self.cancel)
        layout.addWidget(buttons)
        self.value.returnPressed.connect(self.commit)
        self.value.textEdited.connect(lambda *_: self.v.GetRenderWindow().Render())
        self.existing.activated.connect(self._choose_existing)
        self.kind.currentIndexChanged.connect(self._measure)
        self.reference.toggled.connect(self._measure)
        self.dialog.rejected.connect(self.cancel)
        self.v.installEventFilter(self)
        self.value.installEventFilter(self)
        self.dialog.installEventFilter(self)
        self.v.toolChanged.connect(self.cancel)
        self._observer = self.v.GetRenderWindow().AddObserver('StartEvent', self._draw)

    @property
    def params(self):
        return self.v.sketch.feature.parameters

    def start(self, enabled=True):
        if not enabled or not self.v.sketch.feature:
            self.cancel()
            return
        if self.window.has_pending_edits() and not self.window.apply_dimensions():
            self.action.setChecked(False)
            return
        self.window.activate_tool('select')
        self.active = True
        self.action.setChecked(True)
        self.baseline = self.params
        self.entities = {e.id: e for e in self.params.entities}
        self._reset()
        self.dialog.adjustSize()
        self.dialog.move(self.window.property_tabs.mapToGlobal(QPoint(0, 24)))
        self.dialog.show()
        self.dialog.raise_()
        self.window.activateWindow()
        self.v.setFocus(Qt.OtherFocusReason)

    def _reset(self):
        self.editing = self.placement = self.hover = None
        self.picks = ()
        self.kind.clear()
        self.existing.clear()
        self.existing.addItem('New…')
        for c in self.params.constraints:
            self.existing.addItem(_label(c, self.params.entities), c)
        self.remove.setEnabled(False)
        self.reference.setChecked(False)
        self.kind.setEnabled(True)
        self.value.clear()
        self.value.setEnabled(False)
        self.apply.setEnabled(False)
        self.state.setText(constraint_status(self.params.entities, self.params.constraints))
        self.message.setText('Pick the point or curve to change, then an optional reference. '
                             'Click empty space to place the label. Double-click labels to edit.')
        self.v.GetRenderWindow().Render()

    def cancel(self, *_):
        if self._applying:
            return
        self.action.setChecked(False)
        if self.active:
            self.active = False
            self.picks = ()
            self.hover = self.editing = self.placement = None
            self.dialog.hide()
            self.v.GetRenderWindow().Render()

    def _choose_existing(self, index):
        if not index:
            self._reset()
            return
        c = self.existing.itemData(index)
        self.editing = c
        self.picks, self.placement = c.anchors, c.placement
        self.hover = None
        self.remove.setEnabled(True)
        self.kind.setEnabled(False)
        with QSignalBlocker(self.reference):
            self.reference.setChecked(not c.driving)
        with QSignalBlocker(self.kind):
            self.kind.clear()
            self.kind.addItem(NAMES[c.kind], c.kind)
        self._measure()
        self._focus()

    def _measure(self, *_):
        kind = self.kind.currentData()
        if not kind or not self.picks:
            return
        numeric = kind not in RELATIONS
        self.reference.setEnabled(numeric)
        self.value.setEnabled(numeric and not self.reference.isChecked())
        self.apply.setEnabled(self.placement is not None)
        self.value.clear()
        if numeric:
            c = self.editing or Constraint(kind, self._anchors(kind))
            value = c.value if self.editing and c.driving else measure(self.params.entities, c)
            self.value.setText(str(value))
        self.message.setText({
            'normal': 'Positive is left of the directed edge. Keep the measured sign for the current side.',
            'distance_u': 'Signed U of first point minus reference U.',
            'distance_v': 'Signed V of first point minus reference V.',
            'fix': 'Locks this point at its current local coordinates.',
        }.get(kind, NAMES[kind]) + (' Click empty space to place the label.' if self.placement is None else ''))
        self.v.GetRenderWindow().Render()

    def _focus(self):
        self.dialog.activateWindow()
        if self.value.isEnabled():
            self.value.setFocus()
            self.value.selectAll()
        else:
            self.apply.setFocus()

    def _publish(self, operation):
        if not self.active or not self.v.sketch.feature or self.params is not self.baseline:
            self.cancel()
            return
        try:
            self._applying = True
            self.window.edit_document(operation)
        except Exception as error:
            self.state.setText('Conflict or unsupported edit')
            self.message.setText(str(error))
            return
        finally:
            self._applying = False
        self.cancel()
        self.window.refresh()
        self.v.setFocus()

    def commit(self):
        if not self.active or not self.apply.isEnabled():
            return
        kind = self.kind.currentData()
        sketch = self.v.sketch.active_id
        try:
            if kind == 'fix':
                c = fixed(self.baseline.entities, self.picks[0], placement=self.placement)
            else:
                driving = kind in RELATIONS or not self.reference.isChecked()
                value = 0. if kind in RELATIONS else float(self.value.text())
                c = Constraint(kind, self._anchors(kind), value, driving, self.placement)
            if self.editing:
                c = replace(c, id=self.editing.id)
        except ValueError as error:
            self.message.setText(str(error))
            return
        self._publish(lambda d: d.set_constraint(sketch, c))

    def delete(self):
        if self.editing:
            sketch, identifier = self.v.sketch.active_id, self.editing.id
            self._publish(lambda d: d.remove_constraint(sketch, identifier))

    def _screen(self, local):
        renderer = self.v.renderer
        renderer.SetWorldPoint(*self.params.frame.to_world(local), 1)
        renderer.WorldToDisplay()
        return renderer.GetDisplayPoint()[:2]

    def _scale(self):
        return self.v.GetRenderWindow().GetSize()[1] / max(1, self.v.height())

    def _pick(self, xy):
        # Endpoints and centers have priority over their owning curve.
        limit = 8 * self._scale()
        best = None
        for e in self.entities.values():
            if isinstance(e, Line):
                parts = ('start', 'end')
            elif isinstance(e, Arc):
                parts = ('start', 'end', 'center')
            elif isinstance(e, Rectangle):
                parts = ('center', 'corner0', 'corner1', 'corner2', 'corner3')
            elif isinstance(e, Slot):
                parts = ('center', 'second')
            elif isinstance(e, Circle):
                parts = ('center',)
            else:
                continue
            for part in parts:
                d = dist(xy, self._screen(point(e, part)))
                if d < limit:
                    best, limit = Anchor(e.id, part), d
        if best is not None:
            return best
        hit = self.v.sketch.hit(*xy)
        if not hit or hit[1] not in self.entities:
            return None
        e = self.entities[hit[1]]
        if isinstance(e, Line):
            return Anchor(e.id, 'line')
        if isinstance(e, Rectangle):
            def distance(i):
                p = ReferenceLine(*e.points[i:i+2]).nearest(xy, self._screen)
                return dist(xy, self._screen(p)) if p is not None else float('inf')
            return Anchor(e.id, f'edge{min(range(4), key=distance)}')
        if isinstance(e, (Arc, Slot, Circle)):
            return Anchor(e.id)
        return None

    def _pick_or_place(self, xy):
        location = self.v.sketch.point_at(*xy)
        if location is None:
            self.message.setText('Use Look at Sketch to see this plane.')
            return
        candidate = self._pick(xy)
        if self.editing or (self.picks and (candidate is None or len(self.picks) == 2)):
            self.placement = location
            self.hover = None
            self.apply.setEnabled(True)
            self._focus()
        elif not candidate:
            self.message.setText('Pick sketch geometry. Solid edges have no stable associative '
                                 'identity here. Snap a construction line to the endpoints and '
                                 'fix each end for an independent local snapshot.')
        else:
            anchors = self.picks + (candidate,)
            if len(anchors) == 2 and _line(anchors[0]) and not _line(candidate):
                anchors = anchors[::-1]
            kinds = _choices(self.entities, anchors)
            if not kinds or len(set(anchors)) != len(anchors):
                self.message.setText('Pick distinct points or a line to drive from a straight datum.')
                return
            self.picks, self.placement, self.hover = anchors, None, None
            with QSignalBlocker(self.kind):
                self.kind.clear()
                for key in kinds:
                    self.kind.addItem(NAMES[key], key)
            self._measure()
        self.v.GetRenderWindow().Render()

    def _anchors(self, kind):
        if kind in ('width', 'height'):
            return (Anchor(self.picks[0].entity_id),)
        return self.picks

    def _draw(self, *_):
        params = self.params if self.v.sketch.feature else None
        camera = self.v.renderer.GetActiveCamera()
        key = (camera.GetMTime(), self.v.GetRenderWindow().GetSize(), self.active,
               self.hover, self.placement, self.picks, self.editing,
               self.kind.currentData(), self.value.text())
        if self._snapshot is params and self._draw_key == key:
            return
        if self._snapshot is not params:
            self._reference_labels.clear()
        self._snapshot, self._draw_key = params, key
        self.boxes.clear()
        for label in self.labels:
            label.VisibilityOff()
        self.actor.VisibilityOff()
        if params is None or (not params.constraints and not self.active):
            return
        frame = params.frame
        index = {e.id: e for e in params.entities}
        paths = []
        scale = self._scale()

        def pin(a):
            entity = index[a.entity_id]
            if _line(a):
                p, q = _ends(entity, a.part)
                return tuple((x+y)/2 for x, y in zip(p, q))
            return point(entity, a.part)

        def annotate(at, text, color, anchors, c=None):
            x, y = self._screen(at)
            width, height = self.v.GetRenderWindow().GetSize()
            if x < 0 or y < 0 or x >= width or y >= height:
                return
            slot = len(self.boxes)
            if slot == len(self.labels):
                actor = vtkTextActor()
                actor.UseBoundsOff()
                actor.PickableOff()
                prop = actor.GetTextProperty()
                prop.SetBackgroundColor(.05, .08, .12)
                prop.SetBackgroundOpacity(.93)
                self.v.sketch_renderer.AddViewProp(actor)
                self.labels.append(actor)
            actor = self.labels[slot]
            actor.GetTextProperty().SetColor(*color)
            actor.GetTextProperty().SetFontSize(round(15*scale))
            actor.SetInput(text)
            actor.SetDisplayPosition(round(x), round(y))
            actor.VisibilityOn()
            bounds = [0., 0., 0., 0.]
            actor.GetBoundingBox(self.v.sketch_renderer, bounds)
            self.boxes.append((x, y, x+bounds[1], y+bounds[3], c))
            for anchor in anchors:
                paths.append((frame.to_world(at), frame.to_world(pin(anchor))))

        for c in params.constraints:
            if self.active and self.editing and c.id == self.editing.id:
                continue
            color = (.55, .98, .98) if c.driving else (.96, .85, .59)
            if c.id not in self._reference_labels:
                self._reference_labels[c.id] = _label(c, params.entities)
            annotate(c.placement, self._reference_labels[c.id], color, c.anchors, c)
        if self.active and params is self.baseline:
            if self.hover:
                xy, candidate = self.hover
                if candidate:
                    e = index[candidate.entity_id]
                    title = type(e).__name__ + ' ' + candidate.part
                    if _line(candidate):
                        paths.append(tuple(frame.to_world(p) for p in _ends(e, candidate.part)))
                    annotate(xy, title, (1., .8, .36), (candidate,))
            if self.picks and (self.placement or self.hover):
                xy = self.placement or self.hover[0]
                kind = self.kind.currentData()
                if kind:
                    label = NAMES[kind]
                    if kind not in RELATIONS:
                        label += ' ' + self.value.text() + ' mm'
                    if self.placement or not self.hover[1]:
                        annotate(xy, label, (1., .8, .36), self.picks)
        if paths:
            self.mapper.SetInputData(paths_mesh(paths))
            self.actor.VisibilityOn()

    def eventFilter(self, watched, event):
        kind = event.type()
        if watched is self.v and kind == QEvent.MouseButtonDblClick and event.button() == Qt.LeftButton:
            if self.v.sketch.feature and self.v.sketch.controller.name == 'select' and not self.v.operation_is_active():
                x, y = self.v.display_position(event)
                for x1, y1, x2, y2, c in self.boxes:
                    if c and x1 <= x <= x2 and y1 <= y <= y2:
                        self.start()
                        if self.active:
                            idx = self.params.constraints.index(c)+1
                            self.existing.setCurrentIndex(idx)
                            self._choose_existing(idx)
                        return True
        if not self.active:
            return False
        if not self.v.sketch.feature or self.params is not self.baseline:
            if not self._applying:
                self.cancel()
            return False
        if kind == QEvent.KeyPress and event.key() == Qt.Key_Escape:
            self._back()
            return True
        if watched is not self.v:
            return False
        if kind == QEvent.KeyPress and self.apply.isEnabled():
            if event.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.commit()
                return True
            if self.value.isEnabled() and event.key() == Qt.Key_Tab:
                self._focus()
                return True
        if kind == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            self._pick_or_place(self.v.display_position(event))
            return True
        if kind == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
            return True
        if kind == QEvent.MouseButtonRelease and event.button() == Qt.RightButton:
            origin = getattr(self.v, '_context_press', None)
            if (origin is not None and not self.v._shift_right_pan and not self.v._context_dragged
                    and (event.position().toPoint()-origin).manhattanLength() < QApplication.startDragDistance()):
                # Balance the VTK button press without invoking the Select context menu.
                self.v._context_dragged = True
                self.v.mouseReleaseEvent(event)
                self._back()
                return True
        if kind == QEvent.MouseMove and not event.buttons() and not self.placement:
            xy = self.v.display_position(event)
            local = self.v.sketch.point_at(xy[0]+12*self._scale(), xy[1]+12*self._scale())
            self.hover = (local, self._pick(xy)) if local is not None else None
            self.v.GetRenderWindow().Render()
            return True
        if kind == QEvent.Leave:
            self.hover = None
            self.v.GetRenderWindow().Render()
        return False

    def _back(self):
        if self.picks:
            self._reset()
            self.window.activateWindow()
            self.v.setFocus()
        else:
            self.cancel()
