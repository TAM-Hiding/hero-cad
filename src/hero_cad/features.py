"""Ordered immutable feature definitions; no UI or display references."""
from dataclasses import dataclass, field
from math import isfinite
from hero_cad.sketch import FaceReference, PlaneFrame, PLANES, SketchParameters, new_id, valid_id
from hero_cad.transforms import BodySpatial, TransformParameters


@dataclass(frozen=True)
class BoxParameters:
    width: float = 40.0
    depth: float = 30.0
    height: float = 20.0

    def __post_init__(self):
        for value in (self.width, self.depth, self.height):
            if type(value) not in (int, float) or not isfinite(value) or not 0.001 <= value <= 100000:
                raise ValueError('Dimensions must be finite numbers between 0.001 and 100000 mm')


@dataclass(frozen=True)
class ProfileReference:
    outer_id: str
    hole_ids: tuple = ()
    line_ids: tuple = ()
    region_sources: tuple = ()

    def __post_init__(self):
        valid_id(self.outer_id)
        for values, limit in ((self.hole_ids, 255), (self.line_ids, 256), (self.region_sources, 256)):
            if not isinstance(values, tuple) or len(values) > limit:
                raise ValueError('Invalid immutable profile boundary references')
            for identifier in values:
                valid_id(identifier)
            if len(set(values)) != len(values):
                raise ValueError('Duplicate profile boundary references')
        if self.region_sources and (self.hole_ids or self.line_ids or tuple(sorted(self.region_sources)) != self.region_sources):
            raise ValueError('A bounded cell requires sorted source IDs and its own boundary identity')
        if self.outer_id in self.hole_ids:
            raise ValueError('Profile boundaries must be distinct')
        if self.line_ids != tuple(sorted(self.line_ids)):
            raise ValueError('Line-profile membership must be unique and sorted')
        object.__setattr__(self, 'hole_ids', tuple(sorted(self.hole_ids)))


@dataclass(frozen=True)
class SurfaceReference:
    """Unique analytic surface class in an explicit body; no mesh/face index."""
    parent_id: str
    surface: str
    outward: bool = True
    normal: tuple = ()

    def __post_init__(self):
        valid_id(self.parent_id)
        if self.surface not in ('plane', 'sphere', 'cylinder') or type(self.outward) is not bool:
            raise ValueError('Unsupported termination surface')
        if not isinstance(self.normal, tuple):
            raise ValueError('Surface normal must be immutable')
        if self.surface == 'plane':
            if (len(self.normal) != 3 or any(type(x) not in (int,float) or not isfinite(x) for x in self.normal)
                    or abs(sum(x*x for x in self.normal)-1) > 1e-9):
                raise ValueError('Expected a unit outward planar normal')
        elif self.normal:
            raise ValueError('Curved references use solid-relative inward/outward sense')


@dataclass(frozen=True)
class RevolveParameters:
    sketch_id: str
    profile: ProfileReference
    axis_id: str
    angle: float = 360.0
    operation: str = 'new'
    target_id: str | None = None

    def __post_init__(self):
        valid_id(self.sketch_id)
        valid_id(self.axis_id)
        if type(self.profile) is not ProfileReference:
            raise ValueError('Expected a selected region')
        if type(self.angle) not in (int,float) or not isfinite(self.angle) or not 1e-6 <= abs(self.angle) <= 360:
            raise ValueError('Revolution angle must be nonzero and within ±360 degrees')
        if self.operation not in ('new','join','cut'):
            raise ValueError('Revolve supports New Body, Join or Cut')
        if self.operation == 'new':
            if self.target_id is not None:
                raise ValueError('New Body must not have a target')
        else:
            valid_id(self.target_id)

    @property
    def dependencies(self):
        return (self.sketch_id,) + ((self.target_id,) if self.target_id else ())


@dataclass(frozen=True)
class ShellParameters:
    target_id: str
    thickness: float
    removed_faces: tuple = ()

    @property
    def dependencies(self):
        return (self.target_id,)

    def __post_init__(self):
        valid_id(self.target_id)
        if type(self.thickness) not in (int,float) or not isfinite(self.thickness) or not 1e-6 <= self.thickness <= 100000:
            raise ValueError('Wall thickness must be positive and finite')
        if (not isinstance(self.removed_faces,tuple) or len(self.removed_faces)>64
                or any(type(f) is not SurfaceReference or f.parent_id != self.target_id for f in self.removed_faces)
                or len(set(self.removed_faces)) != len(self.removed_faces)):
            raise ValueError('Opening faces must be unique references on the shell target')


@dataclass(frozen=True)
class SplitParameters:
    target_id: str
    sketch_id: str
    profile: ProfileReference
    distance: float
    direction: int = 1
    through: bool = False

    def __post_init__(self):
        valid_id(self.target_id)
        valid_id(self.sketch_id)
        if type(self.profile) is not ProfileReference:
            raise ValueError('Expected a selected region')
        if type(self.distance) not in (int,float) or not isfinite(self.distance) or not 1e-6 <= self.distance <= 100000:
            raise ValueError('Split extent must be positive and finite')
        if type(self.direction) is not int or self.direction not in (-1,1) or type(self.through) is not bool:
            raise ValueError('Invalid split direction/extent')

    @property
    def dependencies(self):
        return (self.target_id,self.sketch_id)


@dataclass(frozen=True)
class SplitPartParameters:
    split_id: str

    def __post_init__(self):
        valid_id(self.split_id)


@dataclass(frozen=True)
class ExtrudePartParameters:
    """One persistent connected output, identified by contributing profiles."""
    extrude_id: str
    profile_ids: tuple

    def __post_init__(self):
        valid_id(self.extrude_id)
        if (not isinstance(self.profile_ids, tuple) or not 1 <= len(self.profile_ids) <= 256
                or tuple(sorted(set(self.profile_ids))) != self.profile_ids):
            raise ValueError('Extrusion output requires unique sorted profile identities')
        for identifier in self.profile_ids:
            valid_id(identifier)


@dataclass(frozen=True)
class ExtrudeParameters:
    sketch_id: str
    outer_id: str
    hole_ids: tuple = ()
    distance: float = 10.0
    operation: str = 'new'
    target_id: str | None = None
    extent: str = 'distance'
    direction: int = 1
    line_ids: tuple = ()
    additional_profiles: tuple = ()
    region_sources: tuple = ()
    termination: SurfaceReference | None = None
    distance2: float = 0.0  # Opposite-normal amount for Two Sides.
    component_profiles: tuple = ()  # Explicit primary output identity; absent in legacy files.

    @property
    def dependencies(self):
        return tuple(dict.fromkeys((self.sketch_id,) + ((self.target_id,) if self.target_id else ())
                                   + ((self.termination.parent_id,) if self.termination else ())))

    @property
    def profiles(self):
        return (ProfileReference(self.outer_id, self.hole_ids, self.line_ids, self.region_sources), *self.additional_profiles)

    def __post_init__(self):
        if (not isinstance(self.additional_profiles, tuple) or len(self.additional_profiles) > 255
                or any(type(p) is not ProfileReference for p in self.additional_profiles)):
            raise ValueError("Invalid additional profile references")
        if len({p.outer_id for p in self.profiles}) != len(self.profiles):
            raise ValueError("Duplicate selected profile")
        if self.additional_profiles:
            ordered = tuple(sorted(self.profiles, key=lambda p: p.outer_id))
            object.__setattr__(self, "outer_id", ordered[0].outer_id)
            object.__setattr__(self, "hole_ids", ordered[0].hole_ids)
            object.__setattr__(self, "line_ids", ordered[0].line_ids)
            object.__setattr__(self, "region_sources", ordered[0].region_sources)
            object.__setattr__(self, "additional_profiles", ordered[1:])
        if self.operation not in ('new', 'join', 'cut', 'intersect'):
            raise ValueError('Unsupported extrusion operation')
        if self.operation == 'new':
            if self.target_id is not None:
                raise ValueError('New Body must not reference a target')
        else:
            valid_id(self.target_id)
        if self.extent not in ('distance', 'through_all', 'to_face', 'symmetric', 'two_sides') or (self.extent == 'through_all' and self.operation != 'cut'):
            raise ValueError('Through All is supported only for Cut')
        if (self.extent == 'to_face') != (type(self.termination) is SurfaceReference):
            raise ValueError('To Face requires exactly one supported termination reference')
        if self.termination is not None and type(self.termination) is not SurfaceReference:
            raise ValueError('Invalid termination reference')
        if type(self.direction) is not int or self.direction not in (-1, 1):
            raise ValueError('Direction must be +1 or -1')
        if self.extent in ('distance', 'symmetric', 'two_sides'):
            # Signed distance already encodes direction; keep the legacy form canonical.
            object.__setattr__(self, 'direction', 1)
        valid_id(self.sketch_id)
        valid_id(self.outer_id)
        if not isinstance(self.line_ids, tuple) or len(self.line_ids) > 256:
            raise ValueError('Invalid line-profile membership')
        for identifier in self.line_ids:
            valid_id(identifier)
        if self.line_ids != tuple(sorted(set(self.line_ids))):
            raise ValueError('Line-profile membership must be unique and sorted')
        if not isinstance(self.hole_ids, tuple) or len(self.hole_ids) > 255:
            raise ValueError('Invalid profile holes')
        for identifier in self.hole_ids:
            valid_id(identifier)
        if len(set(self.hole_ids)) != len(self.hole_ids) or self.outer_id in self.hole_ids:
            raise ValueError('Profile boundaries must be distinct')
        if (type(self.distance2) not in (int, float) or not isfinite(self.distance2)
                or not 0 <= self.distance2 <= 100000
                or self.extent != 'two_sides' and self.distance2 != 0):
            raise ValueError('Opposite distance belongs to Two Sides and must be within 0–100000 mm')
        if type(self.distance) not in (int, float) or not isfinite(self.distance) or abs(self.distance) > 100000:
            raise ValueError('Extrusion distance must be finite and within ±100000 mm')
        if self.extent == 'two_sides':
            if self.distance < 0 or self.distance+self.distance2 < 1e-6:
                raise ValueError('Two Sides uses nonnegative distances with positive total thickness')
        elif abs(self.distance) < 1e-6 or self.extent == 'symmetric' and self.distance < 0:
            raise ValueError('Extrusion distance must be nonzero; symmetric thickness must be positive')
        if (not isinstance(self.component_profiles, tuple)
                or tuple(sorted(set(self.component_profiles))) != self.component_profiles
                or not set(self.component_profiles) <= {p.outer_id for p in self.profiles}
                or self.component_profiles and self.operation != 'new'):
            raise ValueError('Invalid persistent extrusion output identity')

    @property
    def distance_span(self):
        if self.extent == 'symmetric':
            return (-self.distance/2, self.distance/2)
        if self.extent == 'two_sides':
            return (-self.distance2, self.distance)
        return (0., self.distance)


@dataclass(frozen=True)
class BooleanParameters:
    operation: str
    target_id: str
    tool_ids: tuple

    def __post_init__(self):
        if self.operation not in ('join', 'cut', 'intersect'):
            raise ValueError('Unsupported Boolean operation')
        valid_id(self.target_id)
        if not isinstance(self.tool_ids, tuple) or not 1 <= len(self.tool_ids) <= 31:
            raise ValueError('Combine requires 1–31 tool bodies')
        for identifier in self.tool_ids:
            valid_id(identifier)
        if len(set((self.target_id, *self.tool_ids))) != len(self.tool_ids)+1:
            raise ValueError('Boolean target and tools must be distinct')


def _ordered_edges(target_id, edges):
    from hero_cad.chamfers import EdgeReference, edge_sort_key
    valid_id(target_id)
    edges = (edges,) if type(edges) is EdgeReference else edges
    if (not isinstance(edges, tuple) or not 1 <= len(edges) <= 256
            or any(type(edge) is not EdgeReference for edge in edges)):
        raise ValueError('Expected 1–256 immutable persistent edge references')
    if len(set(edges)) != len(edges):
        raise ValueError('Duplicate chamfer or fillet edge references')
    order = sorted(range(len(edges)), key=lambda index: edge_sort_key(edges[index]))
    return tuple(edges[index] for index in order), order


def _check_treatment_dimension(value, label):
    if type(value) not in (int, float) or not isfinite(value) or not 1e-6 <= value <= 100000:
        raise ValueError(f'{label} must be positive, from 0.000001 to 100000 mm')


@dataclass(frozen=True)
class ChamferParameters:
    target_id: str
    edges: tuple
    distance: float = 1.0
    mode: str = 'equal'
    distance_b: float | None = None
    angle: float | None = None
    reference_faces: tuple = ()
    flipped: bool = False

    def __post_init__(self):
        canonical, order = _ordered_edges(self.target_id, self.edges)
        object.__setattr__(self, 'edges', canonical)
        _check_treatment_dimension(self.distance, 'Chamfer distance')
        if type(self.flipped) is not bool or type(self.reference_faces) is not tuple:
            raise ValueError('Expected immutable chamfer orientation and a Boolean flip')
        if self.mode == 'equal':
            if self.distance_b is not None or self.angle is not None or self.reference_faces or self.flipped:
                raise ValueError('Equal chamfer accepts only a single setback')
            return
        if self.mode == 'two_distances' and self.angle is None:
            _check_treatment_dimension(self.distance_b, 'Chamfer distance B')
        elif self.mode == 'distance_angle' and self.distance_b is None:
            if type(self.angle) not in (int, float) or not isfinite(self.angle) or not 0 < self.angle < 90:
                raise ValueError('Chamfer angle must be between 0 and 90 degrees, exclusive')
        else:
            raise ValueError('Invalid chamfer mode or incompatible parameters')
        if len(self.reference_faces) != len(canonical):
            raise ValueError('Select one adjacent reference face for every oriented edge')
        faces = tuple(self.reference_faces[index] for index in order)
        if any(type(face) is not tuple or edge.neighbors.count(face) != 1
               for edge, face in zip(canonical, faces)):
            raise ValueError('Reference face must uniquely identify one adjacent face for each edge')
        object.__setattr__(self, 'reference_faces', faces)

    @property
    def edge(self):
        """Compatibility accessor for existing single-edge callers."""
        if len(self.edges) != 1:
            raise ValueError('This chamfer contains multiple edges; use edges')
        return self.edges[0]


@dataclass(frozen=True)
class FilletParameters:
    target_id: str
    edges: tuple
    radius: float = 1.0

    def __post_init__(self):
        canonical, _ = _ordered_edges(self.target_id, self.edges)
        object.__setattr__(self, 'edges', canonical)
        _check_treatment_dimension(self.radius, 'Fillet radius')


@dataclass(frozen=True)
class OffsetPlaneParameters:
    reference: str | FaceReference
    offset: float
    support_frame: PlaneFrame | None = None
    outward: bool = False  # Missing on planes saved by the original schema 16 writer.

    def __post_init__(self):
        if type(self.outward) is not bool or (self.outward and type(self.reference) is not FaceReference):
            raise ValueError('Outward convention applies to face references only')
        if type(self.reference) is FaceReference:
            if self.support_frame is not None and (
                    type(self.support_frame) is not PlaneFrame or self.support_frame.name != 'FACE'):
                raise ValueError('Expected a face support frame')
        else:
            if not isinstance(self.reference, str) or self.support_frame is not None:
                raise ValueError('Expected an origin plane, construction plane, or planar face')
            if self.reference not in {f'plane:{name}' for name in PLANES}:
                valid_id(self.reference)
        if type(self.offset) not in (float, int) or not isfinite(self.offset) or abs(self.offset) > 100000:
            raise ValueError('Plane offset must be finite and within ±100000 mm')

    @property
    def parent_id(self):
        return self.reference.parent_id if isinstance(self.reference, FaceReference) else self.reference

    def offset_frame(self, frame):
        origin = tuple(a + self.offset*b for a, b in zip(frame.origin, frame.normal))
        return PlaneFrame('CONSTRUCTION', origin, frame.u, frame.v)


@dataclass(frozen=True)
class Feature:
    type: str
    parameters: object
    references: tuple = ()
    id: str = field(default_factory=new_id)
    sketch_visible: bool = True  # Presentation only; never suppresses evaluation.
    plane_visible: bool = True
    body_name: str | None = None
    body_visible: bool = True
    body_spatial: BodySpatial | None = None

    def __post_init__(self):
        valid_id(self.id)
        solid = self.type in ('box','extrude','boolean','chamfer','fillet','revolve','shell','split','split_part','extrude_part','transform')
        if self.body_spatial is not None and (not solid or type(self.body_spatial) is not BodySpatial):
            raise ValueError('Saved spatial metadata belongs to a solid body')
        if self.body_name is not None and (not solid or not isinstance(self.body_name,str)
                or not self.body_name.strip() or len(self.body_name)>128
                or any(ord(c)<32 for c in self.body_name)):
            raise ValueError('Body name must contain 1–128 printable characters')
        if type(self.body_visible) is not bool or (not solid and not self.body_visible):
            raise ValueError('Body visibility belongs to solid bodies only')
        if type(self.sketch_visible) is not bool or (self.type != 'sketch' and not self.sketch_visible):
            raise ValueError('Visibility metadata is a boolean for sketches only')
        if type(self.plane_visible) is not bool or (self.type != 'offset_plane' and not self.plane_visible):
            raise ValueError('Plane visibility metadata is a boolean for offset planes only')
        if not isinstance(self.type, str):
            raise ValueError('Feature type must be a string')
        expected = {'box': BoxParameters, 'sketch': SketchParameters, 'extrude': ExtrudeParameters,
                    'boolean': BooleanParameters, 'chamfer': ChamferParameters, 'fillet': FilletParameters,
                    'offset_plane': OffsetPlaneParameters, 'revolve': RevolveParameters,
                    'shell': ShellParameters, 'split': SplitParameters, 'split_part': SplitPartParameters,
                    'extrude_part': ExtrudePartParameters, 'transform': TransformParameters}.get(self.type)
        if expected is None or type(self.parameters) is not expected:
            raise ValueError('Unsupported feature or parameter type')
        if not isinstance(self.references, tuple) or any(not isinstance(r, str) for r in self.references):
            raise ValueError('Feature references must be an immutable sequence of IDs')
        if len(set(self.references)) != len(self.references):
            raise ValueError('Duplicate feature references')


@dataclass(frozen=True)
class FeatureStatus:
    valid: bool
    error: str | None = None
    reference_state: str | None = None
    blocked_by: str | None = None  # Transient authoritative evaluation result.
    diagnostic_stage: str | None = None


class FeatureError(ValueError):
    def __init__(self, feature_id, message, *, stage=None):
        self.feature_id = feature_id
        self.stage = stage
        self.status = FeatureStatus(False, str(message), diagnostic_stage=stage)
        super().__init__(f'Feature {feature_id}: {message}')

