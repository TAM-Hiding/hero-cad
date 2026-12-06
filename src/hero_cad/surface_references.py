"""Conservative analytic surface selectors for housing operations.

A selector must match exactly one current face. Topological face indices and
nearest-point substitution are deliberately excluded. Multiple faces with the
same supported class are unresolved rather than silently retargeted.
"""
from hashlib import sha256
from collections import Counter
import json
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Cylinder
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_WIRE, TopAbs_EDGE
from OCP.BRepTools import BRepTools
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
    original = housing_sources(identifier, body)
    lineage = primitive_lineage(identifier, original)
    # Preserve the original planar attachment keys, whose signatures include
    # their named neighbors. Edge selection can also identify repeated analytic
    # supports if the entire trimmed face has a unique geometric witness.
    attachments = evaluated_faces(lineage)
    witnesses = []
    for face in subshapes(body, TopAbs_FACE):
        if any(face.IsSame(old) for old in original.values()):
            continue
        key = trimmed_support_witness(face)
        if key is not None:
            witnesses.append((key, TopoDS.Face_s(face)))
    counts = Counter(key for key, _ in witnesses)
    additional = {('evaluated', None, key): face for key, face in witnesses if counts[key] == 1}
    return attachments, (*lineage, *primitive_lineage(identifier, additional))


def trimmed_support_witness(raw):
    """Exact analytic support and complete trim for previously unnamed faces.

    No proximity matching or traversal indices. Upstream changes to the
    supporting surface or any boundary require deliberate reselection.
    """
    from hero_cad.chamfers import _curve_witness, canonical_axis
    face = TopoDS.Face_s(raw)
    surface = BRepAdaptor_Surface(face)
    oriented = descriptor(face)
    if oriented is None:
        return None
    kind, outward, normal = oriented
    if kind == 'plane':
        location = surface.Plane().Location().Coord()
        support = (*normal, sum(x*n for x,n in zip(location, normal)))
    elif kind == 'cylinder':
        cylinder = surface.Cylinder()
        axis = canonical_axis(cylinder.Axis().Direction().Coord())
        location = cylinder.Location().Coord()
        offset = sum(x*n for x,n in zip(location, axis))
        support = (*axis, *(x-offset*n for x,n in zip(location, axis)), cylinder.Radius())
    else:
        sphere = surface.Sphere()
        support = (*sphere.Location().Coord(), sphere.Radius())
    def scalar(x):
        return round(float(x), 9) or 0.0
    outer = BRepTools.OuterWire_s(face)
    wires = []
    for wire in subshapes(face, TopAbs_WIRE):
        curves = []
        for edge in subshapes(wire, TopAbs_EDGE):
            try:
                geometry = _curve_witness(edge)
            except (ValueError, RuntimeError):
                return None
            curves.append(json.dumps(geometry, sort_keys=True, separators=(',', ':')))
        wires.append((wire.IsSame(outer), sorted(curves)))
    witness = ('trimmed-support-v1', kind, outward, tuple(map(scalar, support)), sorted(wires))
    return sha256(json.dumps(witness, separators=(',', ':')).encode()).hexdigest()


def housing_sources(identifier, body):
    return {('evaluated',None,sha256(repr((r.surface,r.outward,tuple(round(x,9) for x in r.normal))).encode()).hexdigest()): f
            for r,f,_ in targets(identifier,body)}
