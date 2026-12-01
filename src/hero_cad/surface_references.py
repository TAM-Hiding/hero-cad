"""Conservative analytic surface selectors for housing operations.

A selector must match exactly one current face. Topological face indices and
nearest-point substitution are deliberately excluded. Multiple faces with the
same supported class are unresolved rather than silently retargeted.
"""
from hashlib import sha256
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Cylinder
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from hero_cad.features import SurfaceReference
from hero_cad.face_history import subshapes, primitive_lineage, evaluated_faces
from hero_cad.booleans import OperationError


def descriptor(face):
    face = TopoDS.Face_s(face)
    surface = BRepAdaptor_Surface(face)
    reverse = face.Orientation() == TopAbs_REVERSED
    if surface.GetType() == GeomAbs_Plane:
        position = surface.Plane().Position()
        axis = position.XDirection().Crossed(position.YDirection())
        normal = tuple((-1 if reverse else 1)*axis.Coord(i) for i in (1,2,3))
        return 'plane',True,normal
    if surface.GetType() in (GeomAbs_Sphere,GeomAbs_Cylinder):
        # Both analytic parameterizations have radial outward geometric normals;
        # OCCT face orientation reverses the material's inner cavity boundaries.
        primitive = surface.Sphere() if surface.GetType() == GeomAbs_Sphere else surface.Cylinder()
        return ('sphere' if surface.GetType() == GeomAbs_Sphere else 'cylinder'),primitive.Position().Direct() != reverse,()
    return None


def matches(reference, face):
    value = descriptor(face)
    if value is None or value[:2] != (reference.surface,reference.outward):
        return False
    return not reference.normal or sum((a-b)**2 for a,b in zip(value[2],reference.normal)) < 1e-16


def resolve_surface(reference, bodies):
    body = bodies.get(reference.parent_id)
    if body is None:
        raise OperationError('Termination body is unresolved or missing')
    faces = [TopoDS.Face_s(f) for f in subshapes(body,TopAbs_FACE) if matches(reference,f)]
    if len(faces) != 1:
        raise OperationError('Surface reference is missing or ambiguous; select a unique supported surface again')
    return faces[0]


def targets(identifier, body):
    result = []
    for face in subshapes(body,TopAbs_FACE):
        value = descriptor(face)
        if value is None:
            continue
        kind,outward,normal = value
        ref = SurfaceReference(identifier,kind,outward,normal)
        try:
            resolved = resolve_surface(ref,{identifier:body})
        except OperationError:
            continue
        if not any(old[0] == ref for old in result):
            name = ('plane normal '+','.join(f'{v:g}' for v in normal) if kind == 'plane'
                    else ('outer ' if outward else 'inner ')+kind)
            result.append((ref,resolved,name))
    return tuple(result)


def housing_faces(identifier, body):
    """Name only unique analytic classes; ambiguous topology stays unattached."""
    lineage = primitive_lineage(identifier,housing_sources(identifier,body))
    return evaluated_faces(lineage),lineage


def housing_sources(identifier, body):
    return {('evaluated',None,sha256(repr((r.surface,r.outward,tuple(round(x,9) for x in r.normal))).encode()).hexdigest()): f
            for r,f,_ in targets(identifier,body)}
