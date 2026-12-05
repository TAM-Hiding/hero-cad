"""Exact extrusion evaluation shared by previews and document regeneration.

Outputs are identified by contributing source profile UUIDs. Temporary solids
never become document bodies until the ordinary transaction publishes them.
"""
from dataclasses import dataclass, replace
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse, BRepAlgoAPI_Common
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Trsf, gp_Vec
from hero_cad.booleans import OperationError, bounds, combine, one_solid, run, through_distance
from hero_cad.face_history import primitive_lineage, propagate, evaluated_faces, subshapes
from hero_cad.features import ProfileReference
from hero_cad.geometry import volume
from hero_cad.profiles import TOLERANCE, extrude_region, legacy_regions, resolve_region, ProfileError
from hero_cad.surface_references import resolve_surface, housing_faces
from hero_cad.perf import timed


@dataclass(frozen=True)
class ExtrusionOutput:
    profile_ids: tuple
    shape: object
    faces: dict
    lineage: tuple
    sources: dict


def _shift_tool(shape, mapping, offset, normal):
    if not offset:
        return shape, mapping
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(*(offset*n for n in normal)))
    builder = BRepBuilderAPI_Transform(shape, trsf, True)
    if not builder.IsDone():
        raise OperationError('Could not place the bilateral extrusion')
    result = one_solid(builder.Shape())
    return result, {key: TopoDS.Face_s(builder.ModifiedShape(face)) for key, face in mapping.items()}


def _component_outputs(tools):
    """Fuse only connected material, keeping unrelated valid solids independent."""
    pending = list(tools)
    boxes = [bounds(item.shape) for item in pending]
    while True:
        merged = False
        for i in range(len(pending)):
            if merged:
                break
            for j in range(i+1, len(pending)):
                a, b = pending[i], pending[j]
                # Bounds come from exact B-reps, not viewport meshes. A gap
                # greater than the existing kernel/profile tolerance proves
                # these solids cannot share material or a joining face. Keep
                # the expensive exact path for every potentially meeting pair.
                if any(boxes[i][2*axis+1] < boxes[j][2*axis]-TOLERANCE
                       or boxes[j][2*axis+1] < boxes[i][2*axis]-TOLERANCE
                       for axis in range(3)):
                    continue
                builder = run(BRepAlgoAPI_Fuse, a.shape, b.shape, with_history=True)
                try:
                    result = one_solid(builder.Shape())
                except OperationError:
                    # A failed connected union must not masquerade as two good
                    # independent bodies. Edge/point contact alone is not volume.
                    common = run(BRepAlgoAPI_Common, a.shape, b.shape)
                    properties = GProp_GProps()
                    BRepGProp.SurfaceProperties_s(common, properties)
                    if volume(common) > 1e-15 or properties.Mass() > 1e-14:
                        raise OperationError('Connected extrusion regions could not form a valid solid')
                    continue
                ancestry = propagate(builder, result, (*a.lineage, *b.lineage))
                source = {**a.sources, **b.sources}
                faces = evaluated_faces(ancestry)
                actual = subshapes(result, TopAbs_FACE)
                faces.update({key: face for key, face in source.items()
                              if any(face.IsSame(current) for current in actual)})
                pending[i] = ExtrusionOutput(tuple(sorted((*a.profile_ids, *b.profile_ids))),
                                             result, faces, ancestry, source)
                boxes[i] = bounds(result)
                pending.pop(j)
                boxes.pop(j)
                merged = True
                break
        if not merged:
            return tuple(sorted(pending, key=lambda item: item.profile_ids))


@timed('preview.extrude.evaluate')
def evaluate_extrusion(sketch, parameters, bodies, *, lineages=None, identifier='preview'):
    """Return exact connected outputs without evaluating any document history.

    Symmetric distance is TOTAL thickness. Two Sides uses distance along +normal
    and distance2 opposite normal, both nonnegative. One Side remains signed.
    """
    p = parameters
    if p.extent == 'through_all':
        p = replace(p, distance=through_distance(sketch.frame, bodies[p.target_id], p.direction))
    try:
        available = legacy_regions(sketch) if p.additional_profiles and any(
            not ref.region_sources for ref in p.profiles) else None
    except ValueError as error:
        if any(ref.line_ids or ref.region_sources for ref in p.profiles):
            raise ProfileError(f'Unresolved profile: {error}') from error
        raise
    outputs = []
    for ref in p.profiles:
        tool_parameters = replace(p, outer_id=ref.outer_id, hole_ids=ref.hole_ids,
                                  line_ids=ref.line_ids, additional_profiles=(),
                                  region_sources=ref.region_sources, component_profiles=())
        if p.extent == 'to_face':
            from hero_cad.housing_geometry import extrude_to_face
            termination = resolve_surface(p.termination, bodies)
            region = resolve_region(sketch, ref.outer_id, ref.hole_ids, region_sources=ref.region_sources)
            tool = extrude_to_face(region.face, tuple(p.direction*n for n in sketch.frame.normal), termination)
            tool_faces, _ = housing_faces(identifier, tool)
        else:
            lower, upper = p.distance_span
            if p.extent in ('symmetric', 'two_sides'):
                tool_parameters = replace(tool_parameters, extent='distance', distance=upper-lower, distance2=0)
            tool, tool_faces = extrude_region(sketch, tool_parameters, with_faces=True,
                                             available=None if ref.region_sources else available)
            if p.extent in ('symmetric', 'two_sides'):
                tool, tool_faces = _shift_tool(tool, tool_faces, lower, sketch.frame.normal)
        if p.additional_profiles and p.extent != 'to_face':
            tool_faces = {(face, ref.outer_id if face in ('start', 'end') else boundary, segment): shape
                          for (face, boundary, segment), shape in tool_faces.items()}
        ancestry = primitive_lineage(identifier, tool_faces)
        outputs.append(ExtrusionOutput((ref.outer_id,), tool, tool_faces, ancestry, tool_faces))
    if p.operation == 'new':
        return _component_outputs(outputs) if len(outputs) > 1 else tuple(outputs)
    if p.operation == 'intersect' and p.additional_profiles:
        outputs = _component_outputs(outputs)
        if len(outputs) != 1:
            raise OperationError('Intersect requires one connected extrusion tool')
    tools = [item.shape for item in outputs]
    target_lineage = lineages[p.target_id] if lineages is not None else ()
    result, ancestry = combine(p.operation, bodies[p.target_id], tools,
                              lineages=[target_lineage, *(item.lineage for item in outputs)])
    return (ExtrusionOutput(tuple(ref.outer_id for ref in p.profiles), result,
                            evaluated_faces(ancestry), ancestry,
                            {key: value for item in outputs for key, value in item.sources.items()}),)
