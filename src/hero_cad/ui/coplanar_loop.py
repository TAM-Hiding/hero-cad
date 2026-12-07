"""Explicit planar loop selection using native curves and shared vertices."""
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line, GeomAbs_Plane
from OCP.gp import gp_Dir, gp_Pln
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS
from OCP.TopTools import TopTools_IndexedDataMapOfShapeListOfShape, TopTools_IndexedMapOfShape

from hero_cad.perf import timed


def adjacent_face_map(body):
    mapping = TopTools_IndexedDataMapOfShapeListOfShape()
    TopExp.MapShapesAndUniqueAncestors_s(body, TopAbs_EDGE, TopAbs_FACE, mapping)
    return mapping


def curve_in_plane(curve, plane):
    """Return None for a curve whose complete support we cannot verify."""
    tolerance = 1e-7
    if curve.GetType() == GeomAbs_Line:
        return all(plane.Distance(curve.Value(t)) <= tolerance
                   for t in (curve.FirstParameter(), curve.LastParameter()))
    if curve.GetType() == GeomAbs_Circle:
        circle = curve.Circle()
        # Bound the distance of the entire supporting circle, including the
        # most distant point on a slightly tilted, large-radius circle.
        tilt = plane.Axis().Direction().XYZ().Crossed(circle.Axis().Direction().XYZ()).Modulus()
        return plane.Distance(circle.Location()) + circle.Radius() * tilt <= tolerance
    return None


def loop_planes(edge, faces):
    edge = TopoDS.Edge_s(edge)
    curve = BRepAdaptor_Curve(edge)
    anchor = curve.Value(curve.FirstParameter())
    options = []
    choices = [(f'Parallel to world {name}', gp_Pln(anchor, gp_Dir(*normal)))
               for name, normal in [('XY', (0, 0, 1)), ('XZ', (0, 1, 0)), ('YZ', (1, 0, 0))]]
    for face in faces:
        surface = BRepAdaptor_Surface(TopoDS.Face_s(face))
        if surface.GetType() == GeomAbs_Plane:
            plane = surface.Plane()
            nx, ny, nz = plane.Axis().Direction().Coord()
            choices.append((f'Adjacent plane · normal ({nx:.3g}, {ny:.3g}, {nz:.3g})', plane))
    for name, plane in choices:
        if curve_in_plane(curve, plane) and not any(
                plane.Axis().Direction().IsParallel(old.Axis().Direction(), 1e-12)
                and plane.Distance(old.Location()) <= 1e-7 for _, old in options):
            options.append((name, plane))
    return options


@timed('selection.coplanar_loop')
def coplanar_loop(seed, ancestry, plane):
    """Walk one closed nonbranching component on an explicitly chosen plane."""
    vertices = TopTools_IndexedMapOfShape()
    incident, ends, supported = {}, {}, {}
    for i in range(1, ancestry.Extent() + 1):
        edge = TopoDS.Edge_s(ancestry.FindKey(i))
        faces = ancestry.FindFromIndex(i)
        if BRep_Tool.Degenerated_s(edge) or (faces.Size() == 1 and
                BRep_Tool.IsClosed_s(edge, TopoDS.Face_s(faces.First()))):
            continue
        on_plane = curve_in_plane(BRepAdaptor_Curve(edge), plane)
        if on_plane is False:
            continue
        first, last = TopExp.FirstVertex_s(edge), TopExp.LastVertex_s(edge)
        if first.IsNull() or last.IsNull():
            raise ValueError('A boundary curve has no usable end vertex.')
        ends[i] = vertices.Add(first), vertices.Add(last)
        supported[i] = on_plane is True
        for vertex in ends[i]:
            incident.setdefault(vertex, []).append(i)
    start = ancestry.FindIndex(seed)
    if not supported.get(start):
        raise ValueError('The selected edge has no supported curve in this plane.')
    pending, component = [start], set()
    while pending:
        i = pending.pop()
        if i in component:
            continue
        component.add(i)
        for vertex in ends[i]:
            choices = incident[vertex]
            if not all(supported[n] for n in choices):
                raise ValueError('An unsupported curve meets this loop. Choose a face boundary explicitly.')
            if len(choices) != 2:
                reason = 'branches' if len(choices) > 2 else 'is open'
                raise ValueError(f'The coplanar path {reason}. Choose a face boundary or individual edges.')
            pending.extend(n for n in choices if n not in component)
    return tuple(TopoDS.Edge_s(ancestry.FindKey(i)) for i in sorted(component))


def add_coplanar_menu(window, menu, seed):
    submenu = menu.addMenu('Select Coplanar Loop')

    def select(ancestry, plane):
        try:
            edges = coplanar_loop(seed, ancestry, plane)
            window.document.edge_references(edges)
            window.viewport.select_edges(edges)
            window.statusBar().showMessage(f'Closed coplanar loop · {len(edges)} edges. Shift-click to adjust.', 8000)
        except ValueError as error:
            window.statusBar().showMessage(str(error), 8000)

    def populate():
        submenu.clear()
        try:
            target, _ = window.document.edge_reference(seed)
            ancestry = adjacent_face_map(window.document.solid_shapes[target])
            choices = loop_planes(seed, ancestry.FindFromKey(seed))
            if not choices:
                raise ValueError('No supported reference plane contains this edge.')
        except ValueError as error:
            submenu.addAction(str(error)).setEnabled(False)
            return
        for label, plane in choices:
            submenu.addAction(label, lambda checked=False, p=plane: select(ancestry, p))

    submenu.aboutToShow.connect(populate)
