"""Explicit-edge native chamfers and conservative, body-scoped edge witnesses."""
from dataclasses import dataclass
from math import dist, pi, cos, radians
from hashlib import sha256
import json
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepTools import BRepTools
from OCP.BRep import BRep_Tool
from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer, BRepFilletAPI_MakeFillet
from OCP.GeomAbs import GeomAbs_Line, GeomAbs_Circle
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_WIRE, TopAbs_VERTEX
from OCP.TopoDS import TopoDS
from hero_cad.sketch import numbers, decode_face_origin
from hero_cad.face_history import subshapes, propagate, primitive_lineage
from hero_cad.booleans import OperationError, one_solid
from hero_cad.geometry import volume, surface_area


@dataclass(frozen=True)
class EdgeReference:
    """Checked line/circle/arc geometry and two adjacent construction ancestries.

    The owning feature UUID is ChamferParameters.target_id. No enumeration index
    or nearest-edge search is used. Geometry remains the original witness; two
    unmixed principal box faces may resolve a unique moved straight edge.
    """
    endpoints: tuple
    neighbors: tuple
    curve_type: str = 'line'
    center: tuple | None = None
    radius: float | None = None
    axis: tuple | None = None
    midpoint: tuple | None = None

    def __post_init__(self):
        if self.curve_type not in ('line', 'circle', 'arc'):
            raise ValueError('Expected line, circle or circular arc geometry')
        if not isinstance(self.endpoints, tuple):
            raise ValueError('Expected immutable edge endpoints')
        if self.curve_type == 'circle':
            if self.endpoints or self.midpoint is not None:
                raise ValueError('A full circle must not store a seam or midpoint')
        else:
            if len(self.endpoints) != 2:
                raise ValueError('Expected two immutable edge endpoints')
            for point in self.endpoints:
                checked_point(point)
            if self.endpoints != tuple(sorted(self.endpoints)) or dist(*self.endpoints) < 1e-6:
                raise ValueError('Expected canonical distinct edge endpoints')
        if self.curve_type == 'line':
            if any(v is not None for v in (self.center, self.radius, self.axis, self.midpoint)):
                raise ValueError('A straight edge cannot contain circular geometry')
        else:
            checked_point(self.center)
            checked_point(self.axis)
            numbers(self.radius)
            if self.radius < 1e-6:
                raise ValueError('Expected a positive circle radius')
            if (abs(sum(x*x for x in self.axis)-1) > 2e-9
                    or self.axis != canonical_axis(self.axis)):
                raise ValueError('Expected a canonical unit circle axis')
            if self.curve_type == 'arc':
                checked_point(self.midpoint)
                tolerance = max(2e-8, self.radius * 3e-9)
                for point in (*self.endpoints, self.midpoint):
                    delta = tuple(x-c for x,c in zip(point, self.center))
                    if (abs(dist(point, self.center)-self.radius) > tolerance
                            or abs(sum(x*n for x,n in zip(delta, self.axis))) > tolerance):
                        raise ValueError('Arc points must lie on the referenced circle')
                if (min(dist(self.midpoint, p) for p in self.endpoints) < 1e-6
                        or abs(dist(self.midpoint, self.endpoints[0])
                               - dist(self.midpoint, self.endpoints[1])) > tolerance):
                    raise ValueError('Expected a circular arc midpoint')
        if (not isinstance(self.neighbors, tuple) or len(self.neighbors) != 2
                or any(not isinstance(tokens, tuple) or not 1 <= len(tokens) <= 512
                       or any(not isinstance(t, str) for t in tokens)
                       or tokens != tuple(sorted(set(tokens))) for tokens in self.neighbors)
                or self.neighbors != tuple(sorted(self.neighbors))):
            raise ValueError('Expected two canonical adjacent face ancestries')
        for tokens in self.neighbors:
            for token in tokens:
                decode_face_origin(token)


def checked_point(point):
    if not isinstance(point, tuple) or len(point) != 3:
        raise ValueError('Expected an immutable coordinate triple')
    numbers(*point)


def rounded_point(point):
    return tuple(round(float(x), 9) for x in point.Coord())


def canonical_axis(axis):
    # Largest component gives a stable sign even when another component is tiny.
    axis = tuple(round(float(x), 9) for x in axis)
    dominant = max(range(3), key=lambda i: abs(axis[i]))
    return tuple(-x for x in axis) if axis[dominant] < 0 else axis


def edge_neighbors(edge, lineage):
    if hasattr(lineage, "adjacent"):
        return tuple(sorted(tokens for _, tokens in lineage.adjacent(edge)))
    return tuple(sorted(tuple(sorted(tokens)) for face, tokens in lineage
                        if any(edge.IsSame(candidate) for candidate in subshapes(face, TopAbs_EDGE))))


def _curve_witness(edge):
    edge = TopoDS.Edge_s(edge)
    if BRep_Tool.Degenerated_s(edge):
        raise OperationError('Collapsed surface pole has no mechanical edge curve')
    curve = BRepAdaptor_Curve(edge)
    kind = curve.GetType()
    if kind not in (GeomAbs_Line, GeomAbs_Circle):
        raise OperationError('Chamfer supports one straight, circular or circular-arc edge; ellipses and freeform curves are unsupported')
    first, last = curve.FirstParameter(), curve.LastParameter()
    points = tuple(sorted(rounded_point(curve.Value(t)) for t in (first, last)))
    geometry = {}
    if kind == GeomAbs_Circle:
        circle = curve.Circle()
        span = last-first
        if not 0 < span <= 2*pi+1e-12:
            raise OperationError('Chamfer requires a single circular turn or partial arc')
        full = abs(span-2*pi) <= 1e-12 and BRep_Tool.IsClosed_s(edge)
        geometry = dict(curve_type='circle' if full else 'arc',
                        center=rounded_point(circle.Location()), radius=round(circle.Radius(), 9),
                        axis=canonical_axis(circle.Axis().Direction().Coord()),
                        midpoint=None if full else rounded_point(curve.Value((first+last)/2)))
        if full:
            points = ()  # A full circle has no persistent seam/start parameter.
    return points, geometry


def edge_reference(edge, lineage):
    points, geometry = _curve_witness(edge)
    adjacent = edge_neighbors(edge, lineage)
    if len(adjacent) != 2:
        raise OperationError(f'Edge has {len(adjacent)} adjacent faces; a manifold treatment edge requires two')
    if any(not tokens for tokens in adjacent):
        missing = sum(not tokens for tokens in adjacent)
        raise OperationError(f'Native edge has two adjacent faces, but {missing} lack a unique persistent '
                             'face reference (unsupported or ambiguous trimmed surface)')
    try:
        return EdgeReference(points, tuple(sorted(adjacent)), **geometry)
    except ValueError as error:
        raise OperationError(f'Unsupported chamfer edge geometry: {error}') from error


def edge_description(reference):
    if reference.curve_type == 'line':
        return 'Straight edge endpoints: ' + str(reference.endpoints)
    text = f'{"Circle" if reference.curve_type == "circle" else "Circular arc"}: center {reference.center}, radius {reference.radius} mm, axis {reference.axis}'
    if reference.curve_type == 'arc':
        text += f'; endpoints {reference.endpoints}, midpoint {reference.midpoint}'
    return text


def edge_sort_key(reference):
    def point(values):
        return tuple(0.0 if x == 0 else x for x in values) if values else ()
    return (reference.curve_type, point(reference.center), reference.radius or 0.,
            point(reference.axis), tuple(point(p) for p in reference.endpoints),
            point(reference.midpoint), reference.neighbors)


def bevel_segment(reference):
    return sha256(json.dumps(edge_sort_key(reference), separators=(',', ':')).encode()).hexdigest()


TANGENT_ANGLE = 1e-5  # radians; ~0.00057 degrees, safely above numerical noise.
CHAIN_ENDPOINT_TOLERANCE = 1e-7  # Existing kernel/profile tolerance, in mm.


def tangent_chain(seed, body, lineage):
    """Transient analytic endpoint traversal; never runs a modeling builder.

    Tangents point away from each endpoint, so continuation requires opposite
    directions. Compute choices before visiting; a loop cannot hide a branch.
    """
    entries = []
    for raw in subshapes(body, TopAbs_EDGE):
        edge = TopoDS.Edge_s(raw)
        try:
            edge_reference(edge, lineage)
            curve = BRepAdaptor_Curve(edge)
            ends = []
            for parameter, sense in ((curve.FirstParameter(), 1), (curve.LastParameter(), -1)):
                tangent = curve.DN(parameter, 1)
                if tangent.Magnitude() < 1e-12:
                    raise OperationError('Undefined endpoint tangent')
                tangent.Normalize()
                ends.append((tuple(curve.Value(parameter).Coord()),
                             tuple(sense*x for x in tangent.Coord())))
            entries.append((edge, ends))
        except (ValueError, RuntimeError):
            continue  # Unsupported curves/non-manifold edges are boundaries.
    initial = [i for i,(edge,_) in enumerate(entries) if edge.IsSame(seed)]
    if len(initial) != 1:
        raise OperationError('Select one eligible current edge to expand its tangent chain')
    visited, pending = set(), initial[:]
    while pending:
        i = pending.pop()
        if i in visited:
            continue
        visited.add(i)
        if len(visited) > 256:
            raise OperationError('Tangent chain exceeds the 256-edge chamfer limit')
        for point, tangent in entries[i][1]:
            choices = set()
            for j,(_,ends) in enumerate(entries):
                if i == j:
                    continue
                if any(dist(point,p) <= CHAIN_ENDPOINT_TOLERANCE
                       and sum(a*b for a,b in zip(tangent,t)) <= -cos(TANGENT_ANGLE)
                       for p,t in ends):
                    choices.add(j)
            if len(choices) > 1:
                raise OperationError('Ambiguous tangent-chain junction; selection unchanged. Select edges manually.')
            pending.extend(choices - visited)
    return tuple(entries[i][0] for i in sorted(visited))


def face_perimeter(face, lineage, scope='all'):
    """Acquire exact wire edges; reject an incomplete or unsupported boundary."""
    if not any(face.IsSame(current) for current, _ in lineage):
        raise OperationError('Select a face on the current body')
    edges = perimeter_edges(face, scope)
    for edge in edges:
        edge_reference(edge, lineage)
    return edges


def native_adjacent_faces(edge, body):
    return tuple(TopoDS.Face_s(face) for face in subshapes(body, TopAbs_FACE)
                 if any(edge.IsSame(boundary) for boundary in subshapes(face, TopAbs_EDGE)))


def perimeter_edges(face, scope='all', seed=None):
    """Enumerate mechanical wire boundaries independently of naming eligibility."""
    if scope not in ('all', 'outer', 'inner'):
        raise OperationError('Unknown face perimeter scope')
    face = TopoDS.Face_s(face)
    outer = BRepTools.OuterWire_s(face)
    result = []
    for wire in subshapes(face, TopAbs_WIRE):
        if scope != 'all' and (scope == 'outer') != wire.IsSame(outer):
            continue
        raw_edges = subshapes(wire, TopAbs_EDGE)
        if seed is not None and not any(seed.IsSame(edge) for edge in raw_edges):
            continue
        for raw in raw_edges:
            edge = TopoDS.Edge_s(raw)
            # A periodic surface seam or collapsed pole is a parameter-space
            # boundary, not a mechanical edge between two adjacent faces.
            if BRep_Tool.IsClosed_s(edge, face) or BRep_Tool.Degenerated_s(edge):
                continue
            if not any(edge.IsSame(existing) for existing in result):
                result.append(edge)
    if seed is None:
        return tuple(result)

    # An OCCT wire on a periodic face may join disjoint mechanical boundaries
    # by a seam traversed in both directions. Work on the remaining graph.
    selected = {i for i, edge in enumerate(result) if seed.IsSame(edge)}
    if not selected:
        return ()
    vertices = [subshapes(edge, TopAbs_VERTEX) for edge in result]
    pending = list(selected)
    while pending:
        current = pending.pop()
        for index, other in enumerate(vertices):
            if index not in selected and any(a.IsSame(b) for a in vertices[current] for b in other):
                selected.add(index)
                pending.append(index)
    return tuple(edge for i, edge in enumerate(result) if i in selected)


def connected_candidates(selected, body, lineage):
    """One topological step. Leave every branch choice to the operator."""
    vertices = [v for edge in selected for v in subshapes(edge, TopAbs_VERTEX)]
    result = []
    for edge in subshapes(body, TopAbs_EDGE):
        if any(edge.IsSame(item) for item in selected):
            continue
        if any(a.IsSame(b) for a in subshapes(edge, TopAbs_VERTEX) for b in vertices):
            try:
                edge_reference(edge, lineage)
            except OperationError:
                continue
            result.append(TopoDS.Edge_s(edge))
    return tuple(result)


def adjacent_faces(edge, lineage):
    if hasattr(lineage, "adjacent"):
        return lineage.adjacent(edge)
    return tuple((TopoDS.Face_s(face), tuple(sorted(tokens))) for face, tokens in lineage
                 if any(edge.IsSame(candidate) for candidate in subshapes(face, TopAbs_EDGE)))


def reference_face_tokens(edge, face, lineage):
    adjacent = adjacent_faces(edge, lineage)
    matches = [tokens for candidate, tokens in adjacent if candidate.IsSame(face)]
    if len(adjacent) != 2 or len(matches) != 1 or not matches[0] or adjacent[0][1] == adjacent[1][1]:
        raise OperationError('Unresolved reference face: select a uniquely identified adjacent face')
    return matches[0]


def oriented_faces(edge, tokens, flipped, lineage):
    pair = adjacent_faces(edge, lineage)
    if len(pair) != 2 or sum(candidate == tokens for _, candidate in pair) != 1:
        raise OperationError('Unresolved reference face: adjacent ancestry is missing or ambiguous')
    first, second = pair
    if (first[1] == tokens) == flipped:
        first, second = second, first
    return first[0], second[0]


def base_edge_identity(reference):
    """Only two unmixed principal faces of one box qualify for transport.

    A Boolean/chamfer face union, bevel, extrusion cap or same-axis face pair
    is not proof of an exterior box edge. No new persistent identity is stored.
    """
    if reference.curve_type != 'line' or any(len(tokens) != 1 for tokens in reference.neighbors):
        return None
    origins = [decode_face_origin(tokens[0]) for tokens in reference.neighbors]
    (owner, a), (other, b) = origins
    if (owner != other or not isinstance(a, str) or not isinstance(b, str)
            or a[1] == b[1]):
        return None
    fixed = ['XYZ'.index(face[1]) for face in (a, b)]
    if any(reference.endpoints[0][axis] != reference.endpoints[1][axis] for axis in fixed):
        return None  # Contradictory curve direction, even if ancestry looks eligible.
    return reference.neighbors


def _edge_candidates(body, lineage):
    # Classify the target once per collection; this is transient query data,
    # not a geometry cache or a different reference-resolution policy.
    candidates, semantic_candidates = {}, {}
    for raw in subshapes(body, TopAbs_EDGE):
        edge = TopoDS.Edge_s(raw)
        try:
            candidate = edge_reference(edge, lineage)
        except OperationError:
            candidate = None
        neighbors = candidate.neighbors if candidate is not None else edge_neighbors(edge, lineage)
        semantic_candidates.setdefault(neighbors, []).append((candidate, edge))
        if candidate is not None:
            candidates.setdefault(candidate, []).append(edge)
    return candidates, semantic_candidates


def resolve_edges(references, body, lineage):
    candidates, semantic_candidates = _edge_candidates(body, lineage)
    result = []
    for reference in references:
        matches = candidates.get(reference, ())
        if not matches and base_edge_identity(reference) is not None:
            # Search only this explicit target. Count the whole ancestry pair
            # before filtering curve type: contradictory topology must not turn
            # into an apparently unique line candidate.
            semantic = semantic_candidates.get(reference.neighbors, ())
            if (len(semantic) == 1 and semantic[0][0] is not None
                    and base_edge_identity(semantic[0][0]) == base_edge_identity(reference)):
                matches = (semantic[0][1],)
            elif len(semantic) > 1:
                raise OperationError('Unresolved chamfer edge: ambiguous semantic Base Model edge; automatic edge substitution refused')
        if len(matches) != 1:
            reason = 'ambiguous' if matches else 'missing or changed'
            raise OperationError(f'Unresolved chamfer edge: {reason}; automatic edge substitution refused')
        if any(matches[0].IsSame(edge) for edge in result):
            raise OperationError('Duplicate resolved chamfer edges')
        result.append(matches[0])
    return tuple(result)


def resolve_edge(reference, body, lineage):
    return resolve_edges((reference,), body, lineage)[0]


def treatment_lineage(body, lineage, owner):
    """Complete native adjacency for edge queries without changing feature history.

    Historical tokens take precedence. A previously unnamed face can receive an
    exact, owner-scoped geometric witness only if its complete support and trim
    are distinguishable throughout that body. Unrepresentable faces stay in the
    adjacency map with empty tokens, so their native manifold count is accurate.
    """
    from collections import Counter
    from hero_cad.surface_references import trimmed_support_witness
    native = [TopoDS.Face_s(f) for f in subshapes(body, TopAbs_FACE)]
    if len(native) == len(lineage) and all(tokens for _, tokens in lineage):
        return lineage
    by_face = {face: tokens for face, tokens in lineage}
    # Native shape hashes ignore orientation; TopoDS equality may include it.
    # IsSame handles reversed occurrences independently of Python wrappers.
    def tokens_for(face):
        if face in by_face:
            return by_face[face]
        return next((ts for source, ts in lineage if source.IsSame(face)), frozenset())
    rows = [(face, tokens_for(face)) for face in native]
    keys = [trimmed_support_witness(face) for face, _ in rows]
    counts = Counter(keys)
    result = []
    for (face, tokens), key in zip(rows, keys):
        if not tokens and key is not None and counts[key] == 1:
            token = json.dumps([owner, ['evaluated', None, key]], separators=(',', ':'))
            tokens = frozenset((token,))
        result.append((face, tokens))
    return tuple(result)


def make_chamfer(parameters, body, lineage, identifier):
    return _make_treatment(parameters, body, lineage, identifier, 'chamfer')


def make_fillet(parameters, body, lineage, identifier):
    return _make_treatment(parameters, body, lineage, identifier, 'fillet')


def _contour_sides_follow(first, second, joints):
    if first.IsSame(second):
        return True
    # Across a split of a supporting face the two patches meet on a native
    # boundary incident to this particular contour joint. A common point or
    # matching normal alone would not establish which side continues.
    left = subshapes(first, TopAbs_EDGE)
    right = subshapes(second, TopAbs_EDGE)
    return any(a.IsSame(b) and any(vertex.IsSame(joint)
               for vertex in subshapes(a, TopAbs_VERTEX) for joint in joints)
               for a in left for b in right)


def _check_contour_orientation(contour, edges, oriented):
    assignments = [next((pair for edge, pair in zip(edges, oriented) if edge.IsSame(member)), None)
                   for member in contour]
    # Incomplete contours can be inspected but cannot enter Build(). Recheck
    # every assignment after the operator explicitly accepts the entire group.
    if any(pair is None for pair in assignments) or len(assignments) < 2:
        return
    if any(all(pair[side].IsSame(assignments[0][side]) for pair in assignments)
           for side in (0, 1)):
        return
    vertices = [subshapes(e, TopAbs_VERTEX) for e in contour]
    for i, previous in enumerate(assignments):
        j = (i + 1) % len(contour)
        joints = [a for a in vertices[i] if any(a.IsSame(b) for b in vertices[j])]
        if not joints and j == 0:
            continue  # Open native contour.
        current = assignments[j]
        aligned = all(_contour_sides_follow(previous[k], current[k], joints) for k in (0, 1))
        swapped = all(_contour_sides_follow(previous[k], current[1-k], joints) for k in (0, 1))
        if not joints or not aligned or swapped:
            raise OperationError('Inconsistent or ambiguous A/B reference-face assignment along '
                                 'native tangent contour', stage='contour_orientation')


def _prepare_contours(parameters, body, lineage, kind):
    """Resolve exact references and query the native contour without building a solid."""
    stage = 'edge_resolution'
    try:
        lineage = treatment_lineage(body, lineage, parameters.target_id)
        edges = resolve_edges(parameters.edges, body, lineage)
        if any(a.IsSame(b) for i, a in enumerate(edges) for b in edges[i+1:]):
            raise OperationError(f'Duplicate resolved {kind} edges')
        stage = 'input_validation'
        one_solid(body)
        mode = getattr(parameters, 'mode', 'equal')
        oriented = ()
        if kind == 'chamfer' and mode != 'equal':
            stage = 'reference_resolution'
            if len(parameters.reference_faces) != len(edges):
                raise OperationError('Each asymmetric chamfer edge needs a reference face')
            oriented = tuple(oriented_faces(edge, tokens, parameters.flipped, lineage)
                             for edge, tokens in zip(edges, parameters.reference_faces))
        stage = f'{kind}_construction'
        builder = BRepFilletAPI_MakeFillet(body) if kind == 'fillet' else BRepFilletAPI_MakeChamfer(body)
        stage = 'contour_registration'
        for index, edge in enumerate(edges):
            if builder.Contour(edge):
                continue
            if kind == 'fillet':
                builder.Add(parameters.radius, edge)
            elif mode == 'equal' or (mode == 'two_distances'
                                     and parameters.distance == parameters.distance_b):
                # OCCT uses different corner algorithms for its symmetric and
                # two-setback overloads, even when the supplied values match.
                # Preserve the user's reference orientation and exact equality.
                builder.Add(parameters.distance, edge)
            elif mode == 'two_distances':
                builder.Add(parameters.distance, parameters.distance_b, edge, oriented[index][0])
            elif mode == 'distance_angle':
                builder.AddDA(parameters.distance, radians(parameters.angle), edge, oriented[index][0])
            else:
                raise OperationError('Unknown chamfer mode')
        contours = tuple(tuple(builder.Edge(i, j) for j in range(1, builder.NbEdges(i)+1))
                         for i in range(1, builder.NbContours()+1))
        if oriented:
            for contour in contours:
                _check_contour_orientation(contour, edges, oriented)
        covered = tuple(edge for contour in contours for edge in contour)
        if (not covered or any(not any(edge.IsSame(item) for item in covered) for edge in edges)):
            raise OperationError(f'OCCT could not include every selected {kind} edge; no partial {kind} applied')
        return builder, edges, contours
    except OperationError as error:
        raise OperationError(str(error), stage=error.stage or stage) from error
    except Exception as error:
        raise OperationError(f'OCCT {kind} failed during {stage.replace("_", " ")}: {error}', stage=stage) from error



def required_contours(parameters, body, lineage):
    """Ordered native groups; this query only registers contours."""
    from hero_cad.features import FilletParameters
    kind = 'fillet' if isinstance(parameters, FilletParameters) else 'chamfer'
    return _prepare_contours(parameters, body, lineage, kind)[2]


def required_contour_edges(parameters, body, lineage):
    return tuple(edge for contour in required_contours(parameters, body, lineage) for edge in contour)


def _make_treatment(parameters, body, lineage, identifier, kind):
    """Build on candidate geometry; return validated solid and existing lineage."""
    builder, edges, contours = _prepare_contours(parameters, body, lineage, kind)
    covered = tuple(edge for contour in contours for edge in contour)
    stage = f'{kind}_construction'
    try:
        if any(not any(edge.IsSame(selected) for selected in edges) for edge in covered):
            raise OperationError('OCCT requires additional tangent-connected edges; edge-chain propagation requires explicit selection. Use Select Tangent Chain or select the full contour manually.', stage='contour_expansion')
        builder.Build()
        if not builder.IsDone():
            raise OperationError(f'OCCT could not build this {kind}; try a smaller dimension or another eligible edge')
        shape = builder.Shape()
        if shape.IsNull():
            raise OperationError(f'OCCT {kind} construction completed but returned a null shape')
        stage = 'result_validation'
        try:
            result = one_solid(shape)
        except OperationError as error:
            # Extra inspection only on failure; do not validate successful shapes twice.
            from OCP.BRepCheck import BRepCheck_Analyzer
            from OCP.TopAbs import TopAbs_SOLID
            details = (f'topology_valid={BRepCheck_Analyzer(shape).IsValid()}, '
                       f'solids={len(subshapes(shape, TopAbs_SOLID))}, volume_mm3={volume(shape):.9g}')
            raise OperationError(f'OCCT {kind} result validation failed: {error} ({details}); '
                                 'requested distance was not changed') from error
        stage = 'reference_publication'
        generated = [(reference, [TopoDS.Face_s(f) for f in builder.Generated(edge)
                                  if f.ShapeType() == TopAbs_FACE])
                     for reference,edge in zip(parameters.edges,edges)]
        stage = 'result_validation'
        original_volume = volume(body)
        if abs(volume(result)-original_volume) <= max(1e-15, original_volume*1e-12):
            # Convex removal and concave addition can cancel exactly. Confirm
            # every selected edge was replaced by positive-area native faces.
            result_edges = subshapes(result, TopAbs_EDGE)
            result_faces = subshapes(result, TopAbs_FACE)
            original_faces = subshapes(body, TopAbs_FACE)
            for edge, (_, faces) in zip(edges, generated):
                if (any(edge.IsSame(old) for old in result_edges) or
                    not any(any(face.IsSame(f) for f in result_faces)
                            and not any(face.IsSame(f) for f in original_faces)
                            and surface_area(face) > 0 for face in faces)):
                    raise OperationError(f'{kind.title()} did not produce a verifiable transition '
                                         'on every selected edge')
        stage = 'reference_publication'
        sources = {}
        for reference, faces in generated:
            # Publish only unique native generated faces. Multi-edge roots use
            # the persistent input witness, never an OCCT enumeration index.
            if len(faces) == 1 and not any(faces[0].IsSame(other) for ref,others in generated
                                          if ref != reference for other in others):
                segment = None if len(edges) == 1 else bevel_segment(reference)
                sources[('round' if kind == 'fillet' else 'bevel', None, segment)] = faces[0]
        ancestry = propagate(builder, result, lineage)
        # Seed only the native builder's generated bevel face. Existing faces
        # retain Modified/Generated ancestry through the established path.
        seeds = primitive_lineage(identifier, sources)
        ancestry = tuple((f, tokens | frozenset(t for face, ts in seeds if f.IsSame(face) for t in ts))
                         for f, tokens in ancestry)
        return result, ancestry, sources
    except OperationError as error:
        raise OperationError(str(error), stage=error.stage or stage) from error
    except Exception as error:
        raise OperationError(f'OCCT {kind} failed during {stage.replace("_", " ")}: {error}', stage=stage) from error

