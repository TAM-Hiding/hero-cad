"""Exact rigid body placements and owner-scoped saved positions.

A pose maps the body's defined local frame into world millimetres. Quaternions
are (w, x, y, z), right handed. New history features store desired absolute poses;
they evaluate the delta from the preceding pose, never mutate an existing B-rep.
Saved positions are global poses owned by one logical creator, not constraints.
"""
from dataclasses import dataclass, field, replace
from hashlib import sha256
import json
from math import cos, isfinite, radians, sin, sqrt

from hero_cad.sketch import new_id, valid_id
from hero_cad.perf import timed


def _vector(value, size=3):
    if (not isinstance(value, tuple) or len(value) != size
            or any(type(x) not in (int, float) or not isfinite(x) for x in value)):
        raise ValueError('Expected finite immutable coordinate values')
    return value


def _multiply(a, b):
    w,x,y,z = a
    v,i,j,k = b
    return (w*v-x*i-y*j-z*k, w*i+x*v+y*k-z*j,
            w*j-x*k+y*v+z*i, w*k+x*j-y*i+z*v)


def _quaternion(value):
    """Normalize calculated unit rotations, using a deterministic double cover."""
    length = sqrt(sum(x*x for x in value))
    if length < 1e-15:
        raise ValueError('Rotation quaternion is undefined')
    sign = next((1 if x > 0 else -1 for x in value if abs(x) > 1e-15),1)
    return tuple(sign*x/length for x in value)


def _rotate(rotation, vector):
    conjugate = (rotation[0], *(-x for x in rotation[1:]))
    return _multiply(_multiply(rotation,(0.,*vector)),conjugate)[1:]


@dataclass(frozen=True)
class RigidPose:
    translation: tuple = (0.,0.,0.)
    rotation: tuple = (1.,0.,0.,0.)

    def __post_init__(self):
        _vector(self.translation)
        _vector(self.rotation,4)
        # Internal deltas may span two opposite allowed world positions.
        # Committed poses are bounded separately in their parameter records.
        if any(abs(x) > 1e9 for x in self.translation):
            raise ValueError('Rigid translation exceeds the supported numerical range')
        magnitude2 = sum(x*x for x in self.rotation)
        if abs(magnitude2-1) > 1e-10:
            raise ValueError('Body orientation must be a unit quaternion')
        # Scale is not part of a rigid orientation. Canonicalize tolerated
        # serialization noise so point(), matrix4 and OCCT agree exactly enough
        # at large coordinates; already-unit generated rotations stay untouched.
        if abs(magnitude2-1) > 1e-15:
            magnitude = sqrt(magnitude2)
            object.__setattr__(self,'rotation',tuple(x/magnitude for x in self.rotation))

    @property
    def matrix4(self):
        w,x,y,z = self.rotation
        tx,ty,tz = self.translation
        return ((1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),tx),
                (2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),ty),
                (2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y),tz),
                (0.,0.,0.,1.))

    def vector(self, value):
        return _rotate(self.rotation,_vector(value))

    def point(self, value):
        return tuple(a+b for a,b in zip(self.vector(value),self.translation))

    def inverse(self):
        rotation = (self.rotation[0], *(-x for x in self.rotation[1:]))
        return RigidPose(tuple(-x for x in _rotate(rotation,self.translation)),rotation)

    def compose(self, other):
        if type(other) is not RigidPose:
            raise ValueError('Expected a rigid body pose')
        return RigidPose(self.point(other.translation),_quaternion(_multiply(self.rotation,other.rotation)))

    def with_position(self, value):
        return replace(self,translation=_vector(value))

    def translated(self, delta, space='world'):
        delta = _vector(delta)
        if space not in ('world','local'):
            raise ValueError('Choose World or Body Local coordinates')
        if space == 'local':
            delta = self.vector(delta)
        return self.with_position(tuple(a+b for a,b in zip(self.translation,delta)))

    def rotated(self, axis, angle, pivot=None, space='world'):
        """Rotate about a world point; by default the defined body origin.

        World rotations pre-multiply, local rotations follow the current local
        axis. Repeated X, Y, Z commands therefore use fixed-world extrinsic or
        moving-local intrinsic X-then-Y-then-Z conventions respectively.
        """
        if axis not in ('X','Y','Z') or space not in ('world','local'):
            raise ValueError('Choose X, Y or Z in World or Body Local coordinates')
        if type(angle) not in (int,float) or not isfinite(angle) or abs(angle) > 1e6:
            raise ValueError('Rotation angle must be finite and within ±1000000 degrees')
        vector = {'X':(1.,0.,0.),'Y':(0.,1.,0.),'Z':(0.,0.,1.)}[axis]
        if space == 'local':
            vector = self.vector(vector)
        half = radians(angle)/2
        delta = (cos(half), *(sin(half)*x for x in vector))
        pivot = self.translation if pivot is None else _vector(pivot)
        displacement = tuple(a-b for a,b in zip(self.translation,pivot))
        position = tuple(a+b for a,b in zip(_rotate(delta,displacement),pivot))
        return RigidPose(position,_quaternion(_multiply(delta,self.rotation)))

    @classmethod
    def from_frame(cls, frame):
        # Columns of the orientation matrix are the local U, V and N axes.
        columns = (frame.u,frame.v,frame.normal)
        m = tuple(tuple(columns[j][i] for j in range(3)) for i in range(3))
        trace = sum(m[i][i] for i in range(3))
        if trace > 0:
            scale = sqrt(trace+1)*2
            q = (scale/4,(m[2][1]-m[1][2])/scale,
                 (m[0][2]-m[2][0])/scale,(m[1][0]-m[0][1])/scale)
        else:
            i = max(range(3),key=lambda n:m[n][n])
            j,k = (i+1)%3,(i+2)%3
            scale = sqrt(1+m[i][i]-m[j][j]-m[k][k])*2
            xyz = [0.,0.,0.]
            xyz[i],xyz[j],xyz[k] = scale/4,(m[j][i]+m[i][j])/scale,(m[k][i]+m[i][k])/scale
            q = ((m[k][j]-m[j][k])/scale,*xyz)
        return cls(frame.origin,_quaternion(q))

    def native(self):
        from OCP.gp import gp_Quaternion, gp_Trsf, gp_Vec
        w,x,y,z = self.rotation
        trsf = gp_Trsf()
        trsf.SetRotation(gp_Quaternion(x,y,z,w))
        trsf.SetTranslationPart(gp_Vec(*self.translation))
        return trsf


@dataclass(frozen=True)
class TransformParameters:
    target_id: str
    pose: RigidPose

    def __post_init__(self):
        valid_id(self.target_id)
        if type(self.pose) is not RigidPose:
            raise ValueError('Expected an exact rigid body pose')
        _bounded_pose(self.pose)

    @property
    def dependencies(self):
        return (self.target_id,)


@dataclass(frozen=True)
class SavedPosition:
    name: str
    pose: RigidPose
    id: str = field(default_factory=new_id)

    def __post_init__(self):
        valid_id(self.id)
        if (not isinstance(self.name,str) or not self.name.strip() or len(self.name)>128
                or any(ord(c)<32 for c in self.name)):
            raise ValueError('Saved position name must contain 1–128 printable characters')
        if type(self.pose) is not RigidPose:
            raise ValueError('Saved position requires an exact rigid pose')
        _bounded_pose(self.pose)


@dataclass(frozen=True)
class BodySpatial:
    initial_pose: RigidPose
    positions: tuple = ()

    def __post_init__(self):
        if type(self.initial_pose) is not RigidPose:
            raise ValueError('Body initial frame must be a rigid pose')
        _bounded_pose(self.initial_pose)
        if (not isinstance(self.positions,tuple) or len(self.positions)>1024
                or any(type(p) is not SavedPosition for p in self.positions)
                or len({p.id for p in self.positions}) != len(self.positions)):
            raise ValueError('Saved positions must be unique immutable entries (maximum 1024 per body)')


def _bounded_pose(pose):
    if any(abs(x)>1e6 for x in pose.translation):
        raise ValueError('Body origin coordinates must be within ±1000000 mm')


def _definitions(features):
    return {f.id:f for f in features}


def initial_pose_at(features, identifier):
    """Defined initial frame, independent of shape bounds and later placements."""
    from hero_cad.bodies import body_owners
    definitions = _definitions(features)
    owners = body_owners(features)
    owner = definitions.get(owners.get(identifier))
    if owner is None:
        raise ValueError('Expected a logical solid body')
    spatial = getattr(owner,'body_spatial',None)
    if spatial is not None:
        return spatial.initial_pose
    if owner.type in ('extrude','revolve'):
        return RigidPose.from_frame(definitions[owner.parameters.sketch_id].parameters.frame)
    if owner.type == 'split_part':
        split = definitions[owner.parameters.split_id]
        return pose_at(features,split.parameters.target_id)
    if owner.type == 'extrude_part':
        primary = definitions[owner.parameters.extrude_id]
        return RigidPose.from_frame(definitions[primary.parameters.sketch_id].parameters.frame)
    # Intentional boxes have a canonical world-aligned origin. New independent
    # outputs share their defining sketch frame when the core exposes it.
    p = owner.parameters
    sketch_id = getattr(p,'sketch_id',None)
    if sketch_id in definitions and definitions[sketch_id].type == 'sketch':
        return RigidPose.from_frame(definitions[sketch_id].parameters.frame)
    return RigidPose()


def pose_at(features, identifier):
    """Pose at an exact historical feature, without choosing another body."""
    definitions = _definitions(features)
    seen = set()
    while True:
        if identifier in seen:
            raise ValueError('Circular body placement dependency')
        seen.add(identifier)
        feature = definitions.get(identifier)
        if feature is None:
            raise ValueError('Body placement source is missing')
        if feature.type == 'transform':
            return feature.parameters.pose
        p = feature.parameters
        target = getattr(p,'target_id',None)
        if target and getattr(p,'operation',None) != 'new':
            identifier = target
        else:
            return initial_pose_at(features,identifier)


def current_body(document, identifier):
    """Resolve a logical creator or historical output to its unique current body."""
    if identifier in document.active_body_ids:
        return identifier
    owner = document.body_identity(identifier)
    candidates = [f.id for f in document.features if f.id in document.active_body_ids
                  and document.body_identity(f.id) == owner]
    if len(candidates) != 1:
        raise ValueError('Select one current body; consumed or missing bodies cannot be moved')
    return candidates[0]


def _spatial(document, identifier):
    owner = document.feature(document.body_identity(identifier))
    return owner, getattr(owner,'body_spatial',None) or BodySpatial(initial_pose_at(document.features,identifier))


def _metadata_rows(document, owner, spatial):
    return tuple(replace(f,body_spatial=spatial) if f.id == owner.id else f for f in document.features)


def transform_body(document, identifier, pose):
    from hero_cad.features import Feature
    if type(pose) is not RigidPose:
        raise ValueError('Expected an exact rigid body pose')
    target = current_body(document,identifier)
    if pose == pose_at(document.features,target):
        return target
    owner,spatial = _spatial(document,target)
    parameters = TransformParameters(target,pose)
    feature = Feature('transform',parameters,parameters.dependencies)
    document.set_features(_metadata_rows(document,owner,spatial)+(feature,))
    return feature.id


def saved_positions(document, identifier):
    owner = document.feature(document.body_identity(identifier))
    spatial = getattr(owner,'body_spatial',None)
    return spatial.positions if spatial else ()


def set_saved_position(document, identifier, name=None, position_id=None):
    target = current_body(document,identifier)
    owner,spatial = _spatial(document,target)
    pose = pose_at(document.features,target)
    if position_id is None:
        if name is None:
            used = {entry.name for entry in spatial.positions}
            index = 1
            while f'Origin {index}' in used:
                index += 1
            name = f'Origin {index}'
        entry = SavedPosition(name.strip() if isinstance(name,str) else name,pose)
        entries = spatial.positions+(entry,)
    else:
        valid_id(position_id)
        old = next((p for p in spatial.positions if p.id == position_id),None)
        if old is None:
            raise ValueError('Saved position does not belong to this body')
        entry = replace(old,pose=pose,**({'name':name.strip() if isinstance(name,str) else name} if name is not None else {}))
        entries = tuple(entry if p.id == position_id else p for p in spatial.positions)
    document.set_features(_metadata_rows(document,owner,replace(spatial,positions=entries)))
    return entry.id


def rename_saved_position(document, identifier, position_id, name):
    owner,spatial = _spatial(document,identifier)
    if not any(p.id == position_id for p in spatial.positions):
        raise ValueError('Saved position does not belong to this body')
    positions = tuple(replace(p,name=name.strip() if isinstance(name,str) else name) if p.id == position_id else p
                      for p in spatial.positions)
    document.set_features(_metadata_rows(document,owner,replace(spatial,positions=positions)))


def delete_saved_position(document, identifier, position_id):
    owner,spatial = _spatial(document,identifier)
    if not any(p.id == position_id for p in spatial.positions):
        raise ValueError('Saved position does not belong to this body')
    positions = tuple(p for p in spatial.positions if p.id != position_id)
    document.set_features(_metadata_rows(document,owner,replace(spatial,positions=positions)))


def recall_saved_position(document, identifier, position_id, mode='both'):
    target = current_body(document,identifier)
    saved = next((p for p in saved_positions(document,target) if p.id == position_id),None)
    if saved is None:
        raise ValueError('Saved position does not belong to this body')
    pose = saved.pose
    current = pose_at(document.features,target)
    if mode == 'position':
        pose = replace(current,translation=pose.translation)
    elif mode == 'orientation':
        pose = replace(current,rotation=pose.rotation)
    elif mode != 'both':
        raise ValueError('Choose position, orientation or both')
    return transform_body(document,target,pose)


@timed('kernel.body_transform')
def transform_result(shape, previous_pose, pose, face_map, lineage, identifier):
    """Build one exact rigid result with stable transported construction roots.

    The new roots use prior semantic keys, not face indices or world positions.
    Missing/ambiguous prior keys stay unavailable; no nearest-face repair occurs.
    """
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopoDS import TopoDS
    from hero_cad.booleans import one_solid, OperationError
    from hero_cad.face_history import subshapes
    from hero_cad.geometry import volume
    delta = pose.compose(previous_pose.inverse())
    builder = BRepBuilderAPI_Transform(shape,delta.native(),True)
    if not builder.IsDone() or builder.Shape().IsNull():
        raise OperationError('OCCT could not create the requested rigid transformation')
    result = one_solid(builder.Shape())
    if abs(volume(result)-volume(shape)) > max(1e-9,abs(volume(shape))*1e-10):
        raise OperationError('Rigid transformation changed body material volume')
    actual = subshapes(result,TopAbs_FACE)
    mapping, rows = {}, []
    for original in subshapes(shape,TopAbs_FACE):
        transformed = builder.ModifiedShape(original)
        matches = [face for face in actual if face.IsSame(transformed)]
        if len(matches) != 1:
            raise OperationError('Rigid transformation lost its exact face correspondence')
        face = TopoDS.Face_s(matches[0])
        tokens = next((tokens for source,tokens in lineage if source.IsSame(original)),frozenset())
        keys = sorted(repr(key) for key,source in face_map.items() if source.IsSame(original))
        if keys:
            key = ('evaluated',None,sha256(json.dumps(keys,separators=(',',':')).encode()).hexdigest())
            if key in mapping:
                raise OperationError('Ambiguous transformed face ancestry')
            mapping[key] = face
            tokens = tokens | frozenset((json.dumps([identifier,key],separators=(',',':')),))
        else:
            # A missing current semantic key must not acquire an old coplanar
            # construction ancestor whose frame does not follow this movement.
            tokens = frozenset()
        rows.append((face,tokens))
    return result,mapping,tuple(rows),mapping.copy()


def serialize_pose(pose):
    return {'translation':list(pose.translation),'rotation':list(pose.rotation)}


def deserialize_pose(data):
    if not isinstance(data,dict) or set(data) != {'translation','rotation'}:
        raise ValueError('Invalid rigid pose fields')
    if not isinstance(data['translation'],list) or not isinstance(data['rotation'],list):
        raise ValueError('Rigid pose coordinates must be lists')
    return RigidPose(tuple(data['translation']),tuple(data['rotation']))


def serialize_spatial(spatial):
    return {'initial_pose':serialize_pose(spatial.initial_pose),
            'positions':[{'id':p.id,'name':p.name,'pose':serialize_pose(p.pose)} for p in spatial.positions]}


def deserialize_spatial(data):
    if not isinstance(data,dict) or set(data) != {'initial_pose','positions'} or not isinstance(data['positions'],list):
        raise ValueError('Invalid saved body placement fields')
    positions = []
    for item in data['positions']:
        if not isinstance(item,dict) or set(item) != {'id','name','pose'}:
            raise ValueError('Invalid saved position fields')
        positions.append(SavedPosition(item['name'],deserialize_pose(item['pose']),item['id']))
    return BodySpatial(deserialize_pose(data['initial_pose']),tuple(positions))


def serialize_transform(parameters):
    return {'target_id':parameters.target_id,'pose':serialize_pose(parameters.pose)}


def deserialize_transform(data):
    if not isinstance(data,dict) or set(data) != {'target_id','pose'}:
        raise ValueError('Invalid body transform fields')
    return TransformParameters(data['target_id'],deserialize_pose(data['pose']))
