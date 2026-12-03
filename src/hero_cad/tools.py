"""UI-independent construction state machines; Shift is sampled only at initiation."""
from dataclasses import dataclass, replace
from math import hypot, atan2, degrees, isfinite, radians, cos, sin
from hero_cad.sketch import Arc, Circle, Line, Rectangle, Slot, diagonal_rectangle, edge_rectangle


@dataclass(frozen=True)
class ToolEvent:
    phase: str  # press, move, release, cancel
    point: tuple = (0.0, 0.0)
    shift: bool = False


class ConstructionTool:
    def __init__(self):
        self.construction = False
        self.cancel()

    def cancel(self):
        self.stage = 'start'
        self.a = self.b = self.cursor = None
        self.preview = ()
        self.preview_entity = None
        self.dimensions = {}
        self.last_point = None

    def dimension_values(self):
        return {}

    def set_dimension(self, name, value):
        if name not in self.dimension_values():
            raise ValueError('Dimension is unavailable at this construction stage')
        if not isfinite(value) or not 1e-6 <= value <= 1e6:
            raise ValueError('Dimension must be finite and between 0.000001 and 1000000 mm')
        self.dimensions[name] = value

    def constrained(self, point):
        return point

    def numeric_phase(self):
        return 'press'

    def finish(self, entity):
        self.cancel()
        return entity


class LineTool(ConstructionTool):
    def dimension_values(self):
        return {'Length': hypot(*(self.last_point[i]-self.a[i] for i in range(2)))} if self.a and self.last_point else {}

    def constrained(self, point):
        return directed_point(self.a, point, self.dimensions.get('Length'))

    @property
    def hint(self):
        return 'LINE | ' + ('Click first point' if self.stage == 'start' else 'Click second point') + ' | Esc: Cancel'

    def handle(self, event):
        if event.phase == 'press':
            if self.stage == 'start':
                self.a = event.point
                self.stage = 'end'
            else:
                return self.finish(Line(*self.a, *event.point, construction=self.construction))
        elif event.phase == 'move' and self.a is not None:
            self.preview = (self.a, event.point)


class RectangleTool(ConstructionTool):
    def dimension_values(self):
        if self.a is None or self.last_point is None:
            return {}
        if self.stage == 'diagonal':
            return dict(Width=abs(self.last_point[0]-self.a[0]), Depth=abs(self.last_point[1]-self.a[1]))
        if self.stage == 'edge':
            return dict(Width=hypot(*(self.last_point[i]-self.a[i] for i in range(2))))
        if self.stage == 'depth':
            dx, dy = self.b[0]-self.a[0], self.b[1]-self.a[1]
            return dict(Depth=abs(((self.last_point[0]-self.a[0])*(-dy)+(self.last_point[1]-self.a[1])*dx)/hypot(dx, dy)))
        return {}

    def constrained(self, point):
        if self.a is None:
            return point
        if self.stage == 'diagonal':
            return tuple(self.a[i]+(-1 if point[i] < self.a[i] else 1)*self.dimensions.get(n, abs(point[i]-self.a[i]))
                         for i, n in enumerate(('Width', 'Depth')))
        if self.stage == 'edge':
            return directed_point(self.a, point, self.dimensions.get('Width'))
        if self.stage == 'depth' and 'Depth' in self.dimensions:
            dx, dy = self.b[0]-self.a[0], self.b[1]-self.a[1]
            length = hypot(dx, dy)
            nx, ny = -dy/length, dx/length
            sign = -1 if (point[0]-self.a[0])*nx+(point[1]-self.a[1])*ny < 0 else 1
            return self.b[0]+nx*sign*self.dimensions['Depth'], self.b[1]+ny*sign*self.dimensions['Depth']
        return point

    def rectangle(self, point):
        rectangle = (diagonal_rectangle(self.a, point, construction=self.construction) if self.stage == 'diagonal'
                     else edge_rectangle(self.a, self.b, point, construction=self.construction))
        return replace(rectangle, width=self.dimensions.get('Width', rectangle.width), height=self.dimensions.get('Depth', rectangle.height))

    def numeric_phase(self):
        return 'release' if self.stage == 'diagonal' else 'press'

    @property
    def hint(self):
        return {'start': 'RECTANGLE | Drag: Corner-to-corner | Shift: Edge-first | Esc: Cancel',
                'diagonal': 'RECTANGLE | Release at opposite corner | Esc: Cancel',
                'edge': 'RECTANGLE: EDGE-FIRST | Select first edge endpoint | Esc: Cancel',
                'depth': 'RECTANGLE: EDGE-FIRST | Specify perpendicular depth | Esc: Cancel'}[self.stage]

    def handle(self, event):
        if event.phase == 'press':
            if self.stage == 'start':
                self.a = event.point
                self.stage = 'edge' if event.shift else 'diagonal'
            elif self.stage == 'edge':
                # Validate the first edge before accepting it, without constructing depth yet.
                Line(*self.a, *event.point)
                self.b = event.point
                self.stage = 'depth'
            elif self.stage == 'depth':
                return self.finish(self.rectangle(event.point))
        elif event.phase == 'release' and self.stage == 'diagonal':
            result = self.rectangle(event.point)
            return self.finish(result)
        elif event.phase == 'move' and self.stage != 'start':
            if self.stage == 'edge':
                self.preview = (self.a, event.point)
            else:
                try:
                    rectangle = self.rectangle(event.point)
                    self.preview = rectangle.points
                except ValueError:
                    self.preview = (self.a, event.point) if self.b is None else (self.a, self.b)


class CircleTool(ConstructionTool):
    def __init__(self, *, slot_mode=False):
        self.slot_mode = slot_mode
        super().__init__()

    def dimension_values(self):
        if self.a is None or self.last_point is None:
            return {}
        name = 'Center distance' if self.stage == 'center' else 'Radius'
        return {name: hypot(self.last_point[0]-self.a[0], self.last_point[1]-self.a[1])}

    def constrained(self, point):
        name = 'Center distance' if self.stage == 'center' else 'Radius'
        return directed_point(self.a, point, self.dimensions.get(name))

    def slot(self, point):
        return Slot(*self.a, self.radius, self.dimensions.get('Center distance', hypot(point[0]-self.a[0], point[1]-self.a[1])),
                    degrees(atan2(point[1]-self.a[1], point[0]-self.a[0])), construction=self.construction)

    def numeric_phase(self):
        return 'press' if self.stage == 'center' else 'release'

    @property
    def hint(self):
        if self.stage == 'start' and self.slot_mode:
            return 'SLOT | Drag radius, then place second center | Esc: Cancel'
        return {'start': 'CIRCLE | Drag radius | Shift: Slot | Esc: Cancel',
                'radius': 'CIRCLE | Release to finish | Esc: Cancel',
                'slot_radius': 'SLOT | Release to lock radius | Esc: Cancel',
                'center': 'SLOT | Click second end center | Esc: Cancel'}[self.stage]

    def handle(self, event):
        if event.phase == 'press':
            if self.stage == 'start':
                self.a = event.point
                self.stage = 'slot_radius' if event.shift or self.slot_mode else 'radius'
            elif self.stage == 'center':
                return self.finish(self.slot(event.point))
        elif event.phase == 'release' and self.stage in ('radius', 'slot_radius'):
            radius = self.dimensions.get('Radius', hypot(event.point[0]-self.a[0], event.point[1]-self.a[1]))
            circle = Circle(*self.a, radius, construction=self.construction)
            if self.stage == 'radius':
                return self.finish(circle)
            self.radius = radius
            self.preview = circle.points
            self.preview_entity = circle
            self.stage = 'center'
        elif event.phase == 'move' and self.stage != 'start':
            try:
                entity = (self.slot(event.point) if self.stage == 'center'
                          else Circle(*self.a, self.dimensions.get('Radius', hypot(event.point[0]-self.a[0], event.point[1]-self.a[1])),
                                      construction=self.construction))
                self.preview = entity.points
                self.preview_entity = entity
            except ValueError:
                self.preview = ()
                self.preview_entity = None


class CenterRectangleTool(RectangleTool):
    """One acquired center and full overall dimensions, stored as Rectangle."""
    def dimension_values(self):
        if self.a is None or self.last_point is None:
            return {}
        return dict(Width=2*abs(self.last_point[0]-self.a[0]),
                    Depth=2*abs(self.last_point[1]-self.a[1]))

    def constrained(self, point):
        if self.a is None:
            return point
        return tuple(self.a[i]+(-1 if point[i] < self.a[i] else 1)*
                     self.dimensions.get(name,2*abs(point[i]-self.a[i]))/2
                     for i,name in enumerate(('Width','Depth')))

    def rectangle(self, point):
        width=self.dimensions.get('Width',2*abs(point[0]-self.a[0]))
        height=self.dimensions.get('Depth',2*abs(point[1]-self.a[1]))
        return Rectangle(self.a[0]-width/2,self.a[1]-height/2,width,height,
                         construction=self.construction)

    @property
    def hint(self):
        return 'CENTER RECTANGLE | '+('Press center, drag to corner' if self.stage=='start'
                                     else 'Release corner · Width/Depth are full dimensions')+' | Esc: Cancel'

    def handle(self,event):
        # Center-first is one unambiguous gesture; rotation remains editable in
        # the existing Rectangle parameters rather than changing Shift's meaning.
        return super().handle(ToolEvent(event.phase,event.point,False))


def three_point_arc(start,end,through,*,construction=False):
    """Exact circumcircle through three local points, traversing the third point.

    Coordinates are translated/scaled before solving so large world offsets do
    not enter the determinant. The relative collinearity guard rejects unstable
    circles; display polylines never participate in the calculation.
    """
    bx,by=end[0]-start[0],end[1]-start[1]
    cx,cy=through[0]-start[0],through[1]-start[1]
    scale=max(hypot(bx,by),hypot(cx,cy),hypot(cx-bx,cy-by))
    if not isfinite(scale) or hypot(bx,by)<1e-6 or min(hypot(cx,cy),hypot(cx-bx,cy-by))<1e-7:
        raise ValueError('Arc requires three distinct points and a nonzero chord')
    bx,by,cx,cy=(value/scale for value in (bx,by,cx,cy))
    determinant=2*(bx*cy-by*cx)
    if abs(determinant)<=2e-12:
        raise ValueError('Arc points are collinear or too close to collinear')
    b2,c2=bx*bx+by*by,cx*cx+cy*cy
    ux,uy=(b2*cy-c2*by)/determinant,(bx*c2-cx*b2)/determinant
    center=start[0]+scale*ux,start[1]+scale*uy
    angle=lambda point:degrees(atan2(point[1]-center[1],point[0]-center[0]))
    first,last,middle=map(angle,(start,end,through))
    sweep=(last-first)%360
    if (middle-first)%360>sweep:
        sweep-=360
    return Arc(*center,hypot(scale*ux,scale*uy),first,sweep,construction=construction)


class ThreePointArcTool(ConstructionTool):
    def dimension_values(self):
        if self.a is None or self.last_point is None:
            return {}
        if self.stage=='end':
            return {'Chord length':hypot(self.last_point[0]-self.a[0],self.last_point[1]-self.a[1])}
        if self.stage=='through':
            return {'Through U':self.last_point[0],'Through V':self.last_point[1]}
        return {}

    def set_dimension(self,name,value):
        if name in ('Through U','Through V') and name in self.dimension_values():
            if not isfinite(value) or not -1e6<=value<=1e6:
                raise ValueError('Through-point coordinate must be finite and within ±1000000 mm')
            self.dimensions[name]=value
        else:
            super().set_dimension(name,value)

    def constrained(self,point):
        if self.stage=='end':
            return directed_point(self.a,point,self.dimensions.get('Chord length'))
        if self.stage=='through':
            return tuple(self.dimensions.get(name,point[i]) for i,name in enumerate(('Through U','Through V')))
        return point

    @property
    def hint(self):
        return 'THREE-POINT ARC | '+{'start':'Click start point','end':'Click end point',
                                    'through':'Click a point on the intended arc · either side selects curvature'}[self.stage]+' | Esc: Cancel'

    def handle(self,event):
        if event.phase=='press':
            if self.stage=='start':
                self.a=event.point
                self.stage='end'
            elif self.stage=='end':
                Line(*self.a,*event.point)
                self.b=event.point
                self.stage='through'
                self.preview=(self.a,self.b)
                self.preview_entity=None
            elif self.stage=='through':
                self.preview=()
                self.preview_entity=None
                return self.finish(three_point_arc(self.a,self.b,event.point,construction=self.construction))
        elif event.phase=='move' and self.stage!='start':
            self.preview_entity=None
            self.preview=()
            if self.stage=='end':
                self.preview=(self.a,event.point)
            else:
                arc=three_point_arc(self.a,self.b,event.point,construction=self.construction)
                self.preview_entity=arc
                self.preview=arc.points


class CenterArcTool(ConstructionTool):
    """Center/start/end with continuously tracked signed pointer sweep."""
    def cancel(self):
        super().cancel()
        self.radius=None
        self.start_angle=None
        self.previous_angle=None
        self.sweep=0.

    def dimension_values(self):
        if self.a is None or self.last_point is None:
            return {}
        if self.stage=='radius':
            return {'Radius':hypot(self.last_point[0]-self.a[0],self.last_point[1]-self.a[1])}
        if self.stage=='sweep':
            return {'Sweep':self.sweep}
        return {}

    def set_dimension(self,name,value):
        if name=='Sweep' and name in self.dimension_values():
            if not isfinite(value) or not 1e-6<=abs(value)<360:
                raise ValueError('Arc sweep must be nonzero and within ±360 degrees; use Circle for a full circle')
            self.dimensions[name]=value
        else:
            super().set_dimension(name,value)

    def constrained(self,point):
        if self.stage=='radius':
            return directed_point(self.a,point,self.dimensions.get('Radius'))
        if self.stage=='sweep' and 'Sweep' in self.dimensions:
            angle=radians(self.start_angle+self.dimensions['Sweep'])
            return self.a[0]+self.radius*cos(angle),self.a[1]+self.radius*sin(angle)
        return point

    @property
    def hint(self):
        return 'CENTER ARC | '+{'start':'Click center','radius':'Click radius and start direction',
                               'sweep':'Move around center, then click endpoint · signed Sweep sets CW/CCW'}[self.stage]+' | Esc: Cancel'

    def arc(self,point):
        if 'Sweep' not in self.dimensions:
            if hypot(point[0]-self.a[0],point[1]-self.a[1])<1e-12:
                raise ValueError('Move away from the arc center to define its endpoint direction')
            angle=degrees(atan2(point[1]-self.a[1],point[0]-self.a[0]))
            delta=(angle-self.previous_angle+180)%360-180
            if delta==-180:
                delta=180.
            self.sweep+=delta
            self.previous_angle=angle
        return Arc(*self.a,self.radius,self.start_angle,self.dimensions.get('Sweep',self.sweep),
                   construction=self.construction)

    def handle(self,event):
        if event.phase=='press':
            if self.stage=='start':
                self.a=event.point
                self.stage='radius'
            elif self.stage=='radius':
                circle=Circle(*self.a,self.dimensions.get('Radius',hypot(event.point[0]-self.a[0],event.point[1]-self.a[1])))
                self.radius=circle.radius
                self.start_angle=degrees(atan2(event.point[1]-self.a[1],event.point[0]-self.a[0]))
                self.previous_angle=self.start_angle
                self.stage='sweep'
                self.preview_entity=None
                self.preview=(self.a,event.point)
            elif self.stage=='sweep':
                self.preview=()
                self.preview_entity=None
                return self.finish(self.arc(event.point))
        elif event.phase=='move' and self.stage!='start':
            self.preview_entity=None
            self.preview=()
            if self.stage=='radius':
                radius=self.dimensions.get('Radius',hypot(event.point[0]-self.a[0],event.point[1]-self.a[1]))
                if radius>=1e-6:
                    self.preview_entity=Circle(*self.a,radius,construction=self.construction)
                    self.preview=self.preview_entity.points
            else:
                arc=self.arc(event.point)
                self.preview_entity=arc
                self.preview=arc.points


class ToolController:
    """The viewport forwards events here, regardless of the active tool's stages.

    Future circle/slot tools can implement the same handle/hint/preview contract.
    Navigation is routed separately and never generates construction events.
    """
    def __init__(self):
        self.construction = False
        self.set_tool('select')

    def set_tool(self, name):
        factory = {'select': None, 'line': LineTool, 'rectangle': RectangleTool,
                   'circle': CircleTool, 'slot': lambda: CircleTool(slot_mode=True),
                   'center_rectangle':CenterRectangleTool,'center_arc':CenterArcTool,
                   'three_point_arc':ThreePointArcTool}
        if name not in factory:
            raise ValueError('Unknown tool')
        self.name = name
        self.tool = factory[name]() if factory[name] else None
        if self.tool:
            self.tool.construction = self.construction
        self.error = None

    @property
    def hint(self):
        text = self.tool.hint if self.tool else 'SKETCH | Select an entity to edit | Line / Rectangle to draw | Finish Sketch to return'
        return text if not self.error else f'{text} | {self.error}'

    @property
    def preview(self):
        return self.tool.preview if self.tool else ()

    def handle(self, event):
        self.error = None
        if event.phase == 'cancel':
            self.set_tool('select')
            return
        if self.tool:
            try:
                self.tool.construction = self.construction
                self.tool.last_point = event.point
                event = ToolEvent(event.phase, self.tool.constrained(event.point), event.shift)
                return self.tool.handle(event)
            except ValueError as error:
                self.error = str(error)


def directed_point(origin, point, length):
    if origin is None or length is None:
        return point
    dx, dy = point[0]-origin[0], point[1]-origin[1]
    norm = hypot(dx, dy)
    return (origin[0]+length*dx/norm, origin[1]+length*dy/norm) if norm else (origin[0]+length, origin[1])
