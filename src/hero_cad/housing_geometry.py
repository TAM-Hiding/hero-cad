"""Exact OCCT kernels for the bounded mobile-housing workflow.

Coordinates are world millimetres. These functions build and validate candidate
B-reps only; callers own document references, transactions and persistence.
"""
from math import isfinite, sqrt, radians
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform, BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeHalfSpace, BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol
from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Sphere, GeomAbs_Intersection
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopTools import TopTools_ListOfShape
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax1, gp_Ax2, gp_Circ, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from hero_cad.booleans import OperationError, bounds, one_solid, run
from hero_cad.geometry import volume

TOLERANCE = 1e-7


def _finite(value, label, lower=1e-6, upper=100000):
    if type(value) not in (int, float) or not isfinite(value) or not lower <= value <= upper:
        raise OperationError(f'{label} must be finite and between {lower} and {upper}')
    return float(value)


def _vector(values):
    if len(values) != 3 or any(type(v) not in (int,float) or not isfinite(v) for v in values):
        raise OperationError('Expected a finite world-coordinate vector')
    length = sqrt(sum(v*v for v in values))
    if length < 1e-12:
        raise OperationError('Direction must be nonzero')
    return tuple(v/length for v in values)


def _faces(shape):
    result, explorer = [], TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        result.append(TopoDS.Face_s(explorer.Current()))
        explorer.Next()
    return result


def _area(shape):
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape,props)
    return props.Mass()


def _center(shape):
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape,props)
    p = props.CentreOfMass()
    return (p.X(),p.Y(),p.Z())


def _dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def _xyz(point):
    return (point.X(),point.Y(),point.Z())


def _planar(face):
    if face.IsNull() or not BRepCheck_Analyzer(face).IsValid() or _area(face) <= 1e-12:
        raise OperationError('Expected a valid positive-area profile face')
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() != GeomAbs_Plane:
        raise OperationError('The sketch profile must be planar')
    return surface.Plane()


def _same_surface(face, reference):
    a,b = BRepAdaptor_Surface(face),BRepAdaptor_Surface(reference)
    if a.GetType() != b.GetType():
        return False
    if a.GetType() == GeomAbs_Plane:
        pa,pb = a.Plane(),b.Plane()
        return (abs(pa.Axis().Direction().Dot(pb.Axis().Direction())) > 1-1e-10
                and abs(_dot(tuple(x-y for x,y in zip(_xyz(pa.Location()),_xyz(pb.Location()))),_xyz(pb.Axis().Direction()))) <= TOLERANCE)
    if a.GetType() == GeomAbs_Sphere:
        pa,pb = a.Sphere(),b.Sphere()
        return abs(pa.Radius()-pb.Radius()) <= TOLERANCE and pa.Location().Distance(pb.Location()) <= TOLERANCE
    if a.GetType() == GeomAbs_Cylinder:
        pa,pb = a.Cylinder(),b.Cylinder()
        return (abs(pa.Radius()-pb.Radius()) <= TOLERANCE
                and abs(pa.Axis().Direction().Dot(pb.Axis().Direction())) > 1-1e-10
                and pb.Axis().Location().Distance(pa.Axis().Location().Translated(
                    gp_Vec(pa.Axis().Direction()).Multiplied(gp_Vec(pa.Axis().Location(),pb.Axis().Location()).Dot(gp_Vec(pa.Axis().Direction()))))) <= TOLERANCE)
    return False


def revolve(face, axis_origin, axis_direction, angle=360):
    """Revolve one planar region about a coplanar line, rejecting axis crossings."""
    if type(angle) not in (int,float) or not isfinite(angle):
        raise OperationError('Revolution angle must be finite and within ±360 degrees')
    sense = -1 if angle < 0 else 1
    angle = _finite(abs(angle),'Revolution angle magnitude',1e-6,360)
    axis = _vector(tuple(sense*v for v in axis_direction))
    if len(axis_origin) != 3 or any(not isfinite(v) for v in axis_origin):
        raise OperationError('Expected a finite revolution-axis origin')
    plane = _planar(face)
    normal = _xyz(plane.Axis().Direction())
    if abs(_dot(axis,normal)) > 1e-9 or abs(_dot(tuple(a-b for a,b in zip(axis_origin,_xyz(plane.Location()))),normal)) > TOLERANCE:
        raise OperationError('Revolution axis must lie in the sketch plane')
    radial = (axis[1]*normal[2]-axis[2]*normal[1],axis[2]*normal[0]-axis[0]*normal[2],axis[0]*normal[1]-axis[1]*normal[0])
    transform = gp_Trsf()
    transform.SetValues(*radial,-_dot(radial,axis_origin),*axis,-_dot(axis,axis_origin),*normal,-_dot(normal,axis_origin))
    local = BRepBuilderAPI_Transform(face,transform,True).Shape()
    extent = bounds(local)
    if extent[0] < -TOLERANCE and extent[1] > TOLERANCE:
        raise OperationError('Revolution profile crosses the axis and would overlap itself')
    try:
        builder = BRepPrimAPI_MakeRevol(face,gp_Ax1(gp_Pnt(*axis_origin),gp_Dir(*axis)),radians(angle),True)
        if not builder.IsDone():
            raise OperationError('OCCT could not construct the revolution')
        return one_solid(builder.Shape())
    except OperationError:
        raise
    except Exception as error:
        raise OperationError(f'OCCT revolution failed: {error}') from error


def shell(target, thickness, removed_faces=()):
    """Inward shell preserving exterior; an empty removal set retains a cavity."""
    thickness = _finite(thickness,'Wall thickness')
    one_solid(target)
    faces = _faces(target)
    if len(removed_faces) >= len(faces):
        raise OperationError('Shell cannot remove every boundary face')
    for face in removed_faces:
        if not any(face.IsSame(candidate) for candidate in faces):
            raise OperationError('Opening face does not belong to the selected body')
    extent = bounds(target)
    if min(extent[i+1]-extent[i] for i in (0,2,4)) <= 2*thickness+TOLERANCE:
        raise OperationError('Wall thickness consumes the body interior')
    closing = TopTools_ListOfShape()
    for face in removed_faces:
        closing.Append(face)
    try:
        builder = BRepOffsetAPI_MakeThickSolid()
        builder.MakeThickSolidByJoin(target,closing,-thickness,TOLERANCE,Join=GeomAbs_Intersection)
        if not builder.IsDone():
            raise OperationError('OCCT could not offset this body inward')
        offset = one_solid(builder.Shape())
        if removed_faces:
            result = offset
        else:
            # With no removed faces OCCT returns the inward offset body, not
            # the material between boundaries. Retain the exterior explicitly.
            if abs(volume(run(BRepAlgoAPI_Common,target,offset))-volume(offset)) > max(1e-7,volume(offset)*1e-8):
                raise OperationError('Inward shell offset leaves the source body')
            result = one_solid(run(BRepAlgoAPI_Cut,target,offset))
        if volume(result) >= volume(target)-max(1e-9,volume(target)*1e-10):
            raise OperationError('Shell did not create an internal cavity')
        if abs(volume(run(BRepAlgoAPI_Common,target,result))-volume(result)) > max(1e-7,volume(result)*1e-8):
            raise OperationError('Shell would alter the exterior dimensions')
        return result
    except OperationError:
        raise
    except Exception as error:
        raise OperationError(f'OCCT inward shell failed: {error}') from error


def extrude_to_face(profile_face, direction, termination_face):
    """Exact planar/spherical/cylindrical termination with complete coverage.

    Inside sources use their unique forward exit. For outside curved sources,
    retain only the connected near-side portion sharing the complete source
    profile; the far-side exterior is not an eligible continuation. The entire
    generated cap must belong to the selected trimmed face.
    """
    plane = _planar(profile_face)
    direction = _vector(direction)
    if abs(_dot(direction,_xyz(plane.Axis().Direction()))) < 1-1e-9:
        raise OperationError('To Face direction must be normal to the sketch plane')
    surface = BRepAdaptor_Surface(termination_face)
    if surface.GetType() not in (GeomAbs_Plane,GeomAbs_Cylinder,GeomAbs_Sphere):
        raise OperationError('To Face supports planar, cylindrical and spherical surfaces only')
    origin = _center(profile_face)
    outside = False
    if surface.GetType() == GeomAbs_Sphere:
        distance = gp_Pnt(*origin).Distance(surface.Sphere().Location())
        radius = surface.Sphere().Radius()
        if abs(distance-radius) <= TOLERANCE:
            raise OperationError('To Face begins on the selected spherical surface')
        outside = distance > radius
        if outside:
            # The silhouette is an exact circle in the source plane. Refuse
            # grazing boundary rays rather than accepting a zero-angle cap seam.
            center = _xyz(surface.Sphere().Location())
            depth = _dot(tuple(a-b for a,b in zip(center,origin)),direction)
            projected = tuple(a-depth*b for a,b in zip(center,direction))
            rim = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(*projected),gp_Dir(*direction)),radius)).Edge()
            clearance = BRepExtrema_DistShapeShape(profile_face,rim)
            if not clearance.IsDone() or clearance.Value() <= TOLERANCE:
                raise OperationError('External To Face profile crosses or grazes the spherical silhouette')
    elif surface.GetType() == GeomAbs_Cylinder:
        cylinder = surface.Cylinder()
        delta = tuple(a-b for a,b in zip(origin,_xyz(cylinder.Location())))
        axial = _dot(delta,_xyz(cylinder.Axis().Direction()))
        distance = sqrt(max(0,sum(v*v for v in delta)-axial*axial))
        if abs(distance-cylinder.Radius()) <= TOLERANCE:
            raise OperationError('To Face begins on the selected cylindrical surface')
        outside = distance > cylinder.Radius()
        if outside:
            axis = _xyz(cylinder.Axis().Direction())
            across = (axis[1]*direction[2]-axis[2]*direction[1],axis[2]*direction[0]-axis[0]*direction[2],axis[0]*direction[1]-axis[1]*direction[0])
            if sum(v*v for v in across) <= 1e-20:
                raise OperationError('External To Face direction is parallel to the cylindrical surface')
            across = _vector(across)
            along = (direction[1]*across[2]-direction[2]*across[1],direction[2]*across[0]-direction[0]*across[2],direction[0]*across[1]-direction[1]*across[0])
            center = _xyz(cylinder.Location())
            transform = gp_Trsf()
            transform.SetValues(*across,-_dot(across,center),*along,-_dot(along,center),*direction,-_dot(direction,center))
            local = BRepBuilderAPI_Transform(profile_face,transform,True).Shape()
            extent = bounds(local)
            if extent[0] <= -cylinder.Radius()+TOLERANCE or extent[1] >= cylinder.Radius()-TOLERANCE:
                raise OperationError('External To Face profile crosses or grazes the cylindrical silhouette')
    else:
        normal = _xyz(surface.Plane().Axis().Direction())
        denominator = _dot(direction,normal)
        if abs(denominator) <= 1e-10:
            raise OperationError('Extrusion is parallel to the selected termination face')
        travel = _dot(tuple(a-b for a,b in zip(_xyz(surface.Plane().Location()),origin)),normal)/denominator
        if travel <= TOLERANCE:
            raise OperationError('To Face points away from or begins on the selected face')
    try:
        support = termination_face
        if outside:
            # A trimmed patch can make OCCT's half-space skip an earlier
            # intersection with its supporting analytic surface. Clip against
            # that full surface first, then require the near cap in the trim.
            support = BRepBuilderAPI_MakeFace(surface.Sphere() if surface.GetType() == GeomAbs_Sphere else surface.Cylinder()).Face()
        halfspace = BRepPrimAPI_MakeHalfSpace(support,gp_Pnt(*origin)).Solid()
        source_area = _area(profile_face)
        if abs(_area(run(BRepAlgoAPI_Common,profile_face,halfspace))-source_area) > max(1e-8,source_area*1e-8):
            raise OperationError('Termination surface crosses or incompletely covers the source profile')
        b = bounds(termination_face)
        length = 2*(sqrt(sum((b[i+1]-b[i])**2 for i in (0,2,4)))+sqrt(sum((origin[i]-(b[2*i]+b[2*i+1])/2)**2 for i in range(3)))+1)
        builder = BRepPrimAPI_MakePrism(profile_face,gp_Vec(*(length*d for d in direction)),True)
        clipped = run(BRepAlgoAPI_Common,builder.Shape(),halfspace)
        if outside:
            # An exterior half-space can produce both the near and far prism
            # portions. OCCT connected solids and exact source-face overlap
            # identify the intended portion without ray samples or face order.
            candidates, explorer = [], TopExp_Explorer(clipped,TopAbs_SOLID)
            while explorer.More():
                solid = TopoDS.Solid_s(explorer.Current())
                contact = _area(run(BRepAlgoAPI_Common,profile_face,solid))
                if abs(contact-source_area) <= max(1e-8,source_area*1e-8):
                    candidates.append(solid)
                explorer.Next()
            if len(candidates) != 1:
                raise OperationError('No unique complete near-side termination from the source profile')
            result = one_solid(candidates[0])
        else:
            result = one_solid(clipped)
        if _area(run(BRepAlgoAPI_Common,builder.LastShape(),result)) > max(1e-8,source_area*1e-8):
            raise OperationError('No unique complete forward termination on the selected face')
        cap_faces = [face for face in _faces(result) if _same_surface(face,termination_face)]
        area = sum(_area(face) for face in cap_faces)
        covered = sum(_area(run(BRepAlgoAPI_Common,face,termination_face)) for face in cap_faces)
        if area <= 1e-10 or abs(area-covered) > max(1e-8,area*1e-8):
            raise OperationError('Extrusion extends beyond the selected trimmed termination face')
        return result
    except OperationError:
        raise
    except Exception as error:
        raise OperationError(f'OCCT To Face failed: {error}') from error


def split_by_profile(target, profile_face, direction, distance, through=False):
    """Return exactly (inside cutter, outside cutter), without removing material.

    Finite mode sweeps from the sketch in the chosen direction by distance. It
    never silently extends to the opposite wall. Through mode spans the target
    in both directions and is explicit. Each side must remain one solid.
    """
    _planar(profile_face)
    one_solid(target)
    direction = _vector(direction)
    distance = _finite(distance,'Split extent')
    try:
        source = profile_face
        if through:
            b = bounds(target)
            center = _center(profile_face)
            length = 2*(sqrt(sum((b[i+1]-b[i])**2 for i in (0,2,4)))+sqrt(sum((center[i]-(b[2*i]+b[2*i+1])/2)**2 for i in range(3)))+1)
            transform = gp_Trsf()
            transform.SetTranslation(gp_Vec(*(-length*d for d in direction)))
            source = BRepBuilderAPI_Transform(profile_face,transform,True).Shape()
            distance = 2*length
        cutter = BRepPrimAPI_MakePrism(source,gp_Vec(*(distance*d for d in direction)),True).Shape()
        inside = one_solid(run(BRepAlgoAPI_Common,target,cutter))
        outside = one_solid(run(BRepAlgoAPI_Cut,target,cutter))
        total = volume(target)
        if abs(volume(inside)+volume(outside)-total) > max(1e-6,total*1e-8):
            raise OperationError('Split did not conserve material volume')
        return inside,outside
    except OperationError:
        raise
    except Exception as error:
        raise OperationError(f'OCCT split failed: {error}') from error
