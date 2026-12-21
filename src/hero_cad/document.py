"""Transactional feature history, regeneration and local parameter files (mm)."""
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import tempfile
from hero_cad.perf import timed, timing
from hero_cad.features import BoxParameters, ExtrudeParameters, BooleanParameters, ChamferParameters, FilletParameters, OffsetPlaneParameters, RevolveParameters, ShellParameters, SplitParameters, SplitPartParameters, ExtrudePartParameters, SurfaceReference, ProfileReference, Feature, FeatureError, FeatureStatus
from hero_cad.geometry import make_box, make_sketch, compound
from hero_cad.profiles import extrude_region, resolve_region, regions, legacy_regions, ProfileError
from hero_cad.persistence import deserialize, require_document_extension, serialize
from hero_cad.sketch import Arc, Circle, Line, Rectangle, Slot, PLANES, SketchParameters
from hero_cad.booleans import combine, through_distance, OperationError
from hero_cad.attachments import AttachmentError, resolve_attachment, resolve_offset_support, identify_face
from hero_cad.face_history import primitive_lineage, evaluated_faces
from hero_cad.chamfers import make_chamfer, make_fillet, tangent_chain
from hero_cad.surface_references import resolve_surface, targets as surface_targets, housing_faces, housing_sources

SOLID_TYPES = ('box', 'extrude', 'boolean', 'chamfer', 'fillet', 'revolve', 'shell', 'split', 'split_part', 'extrude_part', 'transform')


def _validate_position_ids(features):
    positions = [position.id for row in features if row.body_spatial is not None
                 for position in row.body_spatial.positions]
    reserved = {row.id for row in features} | {entity.id for row in features
                if row.type == 'sketch' for entity in
                (*row.parameters.entities, *row.parameters.constraints, *row.parameters.path_slots)}
    if len(set(positions)) != len(positions) or set(positions).intersection(reserved):
        raise FeatureError('document', 'Saved position identifiers must be globally unique')


def _validate_extrusion_outputs(features):
    """Check persistent output structure independently of evaluated-shape reuse.

    A cached primary may keep its native solid, but that cannot make a missing,
    duplicate or overlapping output definition valid. The complete selected
    profile set must be owned exactly once before any publication fast path.
    """
    definitions = {row.id:row for row in features}
    parts = {}
    for row in features:
        if row.type != 'extrude_part':
            continue
        p = row.parameters
        parent = definitions.get(p.extrude_id)
        if (parent is None or parent.type != 'extrude' or parent.parameters.operation != 'new'
                or not parent.parameters.component_profiles or row.references != (p.extrude_id,)):
            raise FeatureError(row.id, 'Extrusion output must reference its explicit originating New Body operation')
        parts.setdefault(p.extrude_id, []).append(p.profile_ids)
    for row in features:
        if row.type != 'extrude' or not row.parameters.component_profiles:
            continue
        groups = (row.parameters.component_profiles, *parts.get(row.id, ()))
        identifiers = [identifier for group in groups for identifier in group]
        if (len(set(identifiers)) != len(identifiers)
                or set(identifiers) != {profile.outer_id for profile in row.parameters.profiles}):
            raise FeatureError(row.id, 'Extrusion output definitions must retain every selected profile exactly once')


class Document:
    # Candidate publication copies evaluated state and the existing history,
    # never widgets, persisted metadata or a second set of feature definitions.
    _evaluation_fields = ('features', 'shape', 'sketch_shapes', 'statuses', 'solid_shapes',
                          'active_body_ids', '_extrusion_outputs', '_regenerated_features', 'face_maps',
                          'face_lineages', 'source_faces', 'plane_frames', 'plane_centers', 'last_failure', '_undo', '_redo')

    def candidate(self):
        """Stage an ordinary edit using the same evaluator and rejection policy.

        Native shapes/maps are read-only inputs until existing mutators replace
        them. Only history lists require copying; no geometry is regenerated here.
        """
        from copy import copy
        result = copy(self)
        result._undo, result._redo = self._undo[:], self._redo[:]
        result._candidate_owner = self
        result._candidate_baseline = self._publication_token()
        return result

    def _publication_token(self):
        return (self.features, tuple(self._undo), tuple(self._redo), self.path, self._saved_features)

    def adopt_candidate(self, candidate):
        """Publish already evaluated state once; do not regenerate on adoption."""
        if (getattr(candidate, '_candidate_owner', None) is not self
                or candidate._candidate_baseline != self._publication_token()):
            raise ValueError('Document changed; prepare the operation again')
        self.__dict__ = {**self.__dict__, **{name: getattr(candidate, name) for name in self._evaluation_fields}}

    def __init__(self, parameters=None, *, features=None):
        self.features = tuple(features) if features is not None else ((Feature('box',parameters),) if parameters is not None else ())
        self.shape, self.sketch_shapes, self.statuses, self.solid_shapes = self._regenerate(self.features)
        self.features = self._regenerated_features
        self.last_failure = None
        self.path = None
        self._saved_features = self.features
        self._undo, self._redo = [], []

    @property
    def parameters(self):
        return next((f.parameters for f in self.features if f.type == 'box'),BoxParameters())

    def body_identity(self, identifier):
        from hero_cad.bodies import body_owners
        if getattr(self,'_body_owner_features',None) is not self.features:
            self._body_owners = body_owners(self.features)
            self._body_owner_features = self.features
        if identifier not in self._body_owners:
            raise ValueError('Expected a solid feature')
        return self._body_owners[identifier]

    def body_name(self, identifier):
        owner = self.feature(self.body_identity(identifier))
        return owner.body_name or ('Box ' if owner.type == 'box' else 'Body ')+owner.id[:8]

    def body_visible(self, identifier):
        return self.feature(self.body_identity(identifier)).body_visible

    @property
    def visible_body_ids(self):
        return frozenset(i for i in self.active_body_ids if self.body_visible(i))

    def set_body_name(self, identifier, name):
        if not isinstance(name,str):
            raise ValueError('Body name must be text')
        feature = self.feature(self.body_identity(identifier))
        self.replace_feature(replace(feature,body_name=name.strip()))

    def set_body_visibility(self, identifiers, visible):
        if type(visible) is not bool:
            raise ValueError('Visibility must be boolean')
        if isinstance(identifiers,str):
            identifiers = (identifiers,)
        owners = {self.body_identity(i) for i in identifiers}
        self.set_features(tuple(replace(f,body_visible=visible,
                                      body_name=self.body_name(f.id) if f.type == 'box' and f.body_name is None else f.body_name)
                                if f.id in owners else f for f in self.features))

    def next_body_name(self, prefix='Body'):
        names = {f.body_name for f in self.features}
        index = 1
        while f'{prefix} {index}' in names:
            index += 1
        return f'{prefix} {index}'

    def add_box(self, parameters=None):
        feature = Feature('box',parameters or BoxParameters(),body_name=self.next_body_name('Box'))
        self.set_features(self.features+(feature,))
        return feature.id

    @property
    def sketches(self):
        return tuple(f for f in self.features if f.type == 'sketch')

    @property
    def dirty(self):
        return self.features != self._saved_features

    @property
    def can_undo(self):
        return bool(self._undo)

    @property
    def can_redo(self):
        return bool(self._redo)

    def feature(self, identifier):
        return next(f for f in self.features if f.id == identifier)

    @timed('document.regenerate')
    def _regenerate(self, features, *, restoring=False):
        if not 0 <= len(features) <= 1000:
            raise FeatureError('document', 'Expected 0–1000 features')
        _validate_extrusion_outputs(features)
        origin_frames = {f'plane:{name}': frame for name, frame in PLANES.items()}
        known = set(origin_frames)
        plane_frames, plane_centers = {}, {}
        statuses, sketch_shapes, solids, definitions = {}, {}, {}, {}
        entity_ids, active = set(), set()
        # Restored snapshots may contain failed features deleted from the current
        # model. They are accepted history, not newly requested operations.
        existing = {f.id for f in self.features} if hasattr(self, 'statuses') and not restoring else None
        face_maps, lineages, resolved, source_faces = {}, {}, [], {}
        inputs = {f.id: f for f in features}
        split_outputs, extrusion_outputs = {}, {}
        previous = {f.id:f for f in getattr(self,'features',())} if hasattr(self,'statuses') else {}
        changed = set()
        from hero_cad.bodies import body_owners
        owners = body_owners(features)
        for row in features:
            if (row.body_name is not None or not row.body_visible or row.body_spatial is not None) and owners.get(row.id) != row.id:
                raise FeatureError(row.id,'Body metadata must belong to its logical creation feature')

        _validate_position_ids(features)

        def face_options(reference, previous_frame):
            parent = definitions[reference.parent_id]
            previous_source = inputs[parent.parameters.sketch_id].parameters.frame if parent.type == 'extrude' else None
            return dict(previous_frame=previous_frame, previous_source_frame=previous_source,
                        lineages=lineages, source_faces=source_faces, bodies=solids)

        for feature in features:
            try:
                with timing('document.dependencies',kind=feature.type):
                    if feature.id in known:
                        raise ValueError('Duplicate feature identifier')
                    if any(ref not in known for ref in feature.references):
                        raise ValueError('Missing, cyclic or forward feature dependency')
                    if feature.type == 'sketch':
                        p = feature.parameters
                        if p.attachment:
                            if feature.references != (p.attachment.parent_id,):
                                raise ValueError('Face sketch must reference exactly its parent feature')
                            if definitions[p.attachment.parent_id].type not in SOLID_TYPES:
                                raise ValueError('Attachment parent must be a solid feature')
                        elif p.plane_id:
                            if feature.references != (p.plane_id,) or definitions[p.plane_id].type != 'offset_plane':
                                raise ValueError('Sketch must reference its construction plane')
                        elif 'plane:' + p.plane not in feature.references:
                            raise ValueError('Sketch must reference its origin plane')
                        for entity in (*p.entities, *p.constraints, *p.path_slots):
                            if entity.id in entity_ids or entity.id in known:
                                raise ValueError('Duplicate entity identifier')
                            entity_ids.add(entity.id)
                    if feature.type == 'offset_plane':
                        p = feature.parameters
                        if feature.references != (p.parent_id,):
                            raise ValueError('Offset plane must reference exactly its support')
                        parent = definitions.get(p.parent_id)
                        if isinstance(p.reference, str):
                            if p.parent_id not in origin_frames and (parent is None or parent.type != 'offset_plane'):
                                raise ValueError('Offset plane requires an earlier plane')
                        elif parent is None or parent.type not in SOLID_TYPES:
                            raise ValueError('Offset plane face support must be an earlier solid feature')
                    if feature.type == 'extrude':
                        expected = feature.parameters.dependencies
                        if feature.references != expected:
                            raise ValueError('Extrusion must reference its source sketch and explicit target')
                        source = definitions.get(feature.parameters.sketch_id)
                        if source is None or source.type != 'sketch':
                            raise ValueError('Extrusion source must be an earlier sketch')
                    if feature.type == 'extrude_part':
                        p = feature.parameters
                        parent = definitions.get(p.extrude_id)
                        if (feature.references != (p.extrude_id,) or parent is None or parent.type != 'extrude'
                                or parent.parameters.operation != 'new' or not parent.parameters.component_profiles):
                            raise ValueError('Extrusion output must reference its explicit originating New Body operation')
                    if feature.type == 'transform' and feature.references != feature.parameters.dependencies:
                        raise ValueError('Transform must reference exactly its earlier target body')
                    if feature.type == 'boolean':
                        p = feature.parameters
                        if feature.references != (p.target_id, *p.tool_ids):
                            raise ValueError('Boolean references must match target and tools')
                    if feature.type in ('chamfer', 'fillet') and feature.references != (feature.parameters.target_id,):
                        raise ValueError(f'{feature.type.title()} must reference exactly its target body')
                    if feature.type in ('revolve','split'):
                        p = feature.parameters
                        if feature.references != p.dependencies or definitions[p.sketch_id].type != 'sketch':
                            raise ValueError('Operation must reference its earlier source sketch and target')
                    if feature.type == 'shell' and feature.references != (feature.parameters.target_id,):
                        raise ValueError('Shell must reference exactly its target body')
                    if feature.type == 'split_part':
                        p = feature.parameters
                        if feature.references != (p.split_id,) or definitions[p.split_id].type != 'split':
                            raise ValueError('Split second part requires its originating split')
                        if sum(f.type == 'split_part' and f.parameters.split_id == p.split_id for f in features) != 1:
                            raise ValueError('A split must have exactly one second output')
                    if feature.type == 'split' and sum(f.type == 'split_part' and f.parameters.split_id == feature.id for f in features) != 1:
                        raise ValueError('A split must retain both output bodies')
                    targets = ((feature.parameters.target_id, *feature.parameters.tool_ids) if feature.type == 'boolean'
                               else (feature.parameters.target_id,) if feature.type in ('extrude','chamfer','fillet','revolve','shell','split','transform') and feature.parameters.target_id else ())
                    if any(definitions[t].type not in SOLID_TYPES for t in targets):
                        raise ValueError('Operation inputs must be earlier solid features')
                    geometry = lambda row: replace(row, sketch_visible=True, plane_visible=True,
                                                   body_name=None, body_visible=True, body_spatial=None)
                    reusable = (feature.id in previous and geometry(previous[feature.id]) == geometry(feature)
                                and feature.id in getattr(self,'statuses',{}) and self.statuses[feature.id].valid
                                and not changed.intersection(feature.references))
                    if not reusable:
                        changed.add(feature.id)
                blocked = next((ref for ref in feature.references if ref in statuses and not statuses[ref].valid), None)
                if blocked:
                    if (existing is not None and (feature.type in ('chamfer', 'fillet') or
                            feature.type == 'extrude' and (feature.parameters.additional_profiles or feature.parameters.extent == 'to_face'))
                            and (feature.id not in existing or feature != self.feature(feature.id))):
                        raise OperationError(f"Cannot commit {feature.type if feature.type in ('chamfer', 'fillet') else 'multi-profile extrusion'}: target body is unresolved")
                    statuses[feature.id] = FeatureStatus(False, f'Unresolved dependency {blocked}: {statuses[blocked].error}', blocked_by=blocked)
                else:
                    try:
                        if feature.type == 'extrude' and feature.parameters.extent == 'to_face' and feature.parameters.termination.parent_id not in active:
                            raise OperationError('To Face requires a current termination body')
                        if reusable:
                            if feature.type == 'sketch':
                                sketch_shapes[feature.id] = self.sketch_shapes[feature.id]
                            elif feature.type == 'offset_plane':
                                plane_frames[feature.id] = self.plane_frames[feature.id]
                                plane_centers[feature.id] = self.plane_centers[feature.id]
                            else:
                                if any(t not in active for t in targets):
                                    raise OperationError('Target/tool is not a current resulting body')
                                solids[feature.id] = self.solid_shapes[feature.id]
                                face_maps[feature.id] = self.face_maps[feature.id]
                                lineages[feature.id] = self.face_lineages[feature.id]
                                if feature.id in self.source_faces:
                                    source_faces[feature.id] = self.source_faces[feature.id]
                                if feature.type == 'extrude' and feature.id in getattr(self,'_extrusion_outputs',{}):
                                    extrusion_outputs[feature.id] = self._extrusion_outputs[feature.id]
                                if feature.type == 'split':
                                    other = next(f.id for f in self.features if f.type == 'split_part' and f.parameters.split_id == feature.id)
                                    split_outputs[feature.id] = (self.solid_shapes[feature.id],self.solid_shapes[other])
                                active.difference_update(targets)
                                active.add(feature.id)
                        else:
                            if feature.type == 'box':
                                solids[feature.id], face_maps[feature.id] = make_box(**asdict(feature.parameters), with_faces=True)
                                source_faces[feature.id] = face_maps[feature.id]
                                lineages[feature.id] = primitive_lineage(feature.id, face_maps[feature.id])
                                active.add(feature.id)
                            elif feature.type == 'offset_plane':
                                p = feature.parameters
                                if isinstance(p.reference, str):
                                    frame = origin_frames.get(p.reference) or plane_frames[p.reference]
                                    center = plane_centers.get(p.reference, frame.origin)
                                else:
                                    previous_support_frame = None if p.outward else p.support_frame
                                    frame, center = resolve_offset_support(
                                        p.reference, face_maps, definitions, outward=p.outward,
                                        **face_options(p.reference, previous_support_frame))
                                    feature = replace(feature, parameters=replace(p, support_frame=frame))
                                frame = p.offset_frame(frame)
                                plane_frames[feature.id] = frame
                                plane_centers[feature.id] = frame.to_world(frame.to_local(center))
                            elif feature.type == 'sketch':
                                p = feature.parameters
                                if p.attachment:
                                    frame = resolve_attachment(p.attachment, face_maps, definitions,
                                                               **face_options(p.attachment, p.attached_frame))
                                    feature = replace(feature, parameters=replace(p, attached_frame=frame))
                                elif p.plane_id:
                                    feature = replace(feature, parameters=replace(p, attached_frame=plane_frames[p.plane_id]))
                                sketch_shapes[feature.id] = make_sketch(feature.parameters)
                            else:
                                if any(t not in active for t in targets):
                                    raise OperationError('Target/tool is not a current resulting body')
                                if feature.type == 'boolean':
                                    result, lineage = combine(feature.parameters.operation, solids[targets[0]],
                                                              [solids[t] for t in targets[1:]],
                                                              lineages=[lineages[t] for t in targets])
                                    faces = evaluated_faces(lineage)
                                elif feature.type in ('chamfer', 'fillet'):
                                    builder = make_chamfer if feature.type == 'chamfer' else make_fillet
                                    result, lineage, sources = builder(feature.parameters, solids[targets[0]],
                                                                       lineages[targets[0]], feature.id)
                                    source_faces[feature.id] = sources
                                    faces = evaluated_faces(lineage)
                                    faces.update(sources)
                                elif feature.type == 'transform':
                                    from hero_cad.transforms import pose_at, transform_result
                                    p = feature.parameters
                                    result, faces, lineage, sources = transform_result(
                                        solids[p.target_id], pose_at(tuple(definitions.values()), p.target_id), p.pose,
                                        face_maps[p.target_id], lineages[p.target_id], feature.id)
                                    source_faces[feature.id] = sources
                                elif feature.type == 'extrude_part':
                                    p = feature.parameters
                                    output = next((item for item in extrusion_outputs[p.extrude_id]
                                                   if item.profile_ids == p.profile_ids), None)
                                    if output is None:
                                        raise OperationError('Extrusion output disappeared or merged; restore its contributing profiles')
                                    lineage = tuple((face, frozenset(
                                        json.dumps([feature.id, json.loads(token)[1]], separators=(',', ':'))
                                        if json.loads(token)[0] == p.extrude_id else token for token in tokens))
                                        for face, tokens in output.lineage)
                                    result, faces = output.shape, evaluated_faces(lineage)
                                    source_faces[feature.id] = output.sources
                                elif feature.type in ('revolve','shell','split','split_part'):

                                    from hero_cad.housing_geometry import revolve, shell, split_by_profile
                                    p = feature.parameters
                                    if feature.type == 'shell':
                                        removed = tuple(resolve_surface(r,solids) for r in p.removed_faces)
                                        result = shell(solids[p.target_id],p.thickness,removed)
                                    elif feature.type == 'split_part':
                                        result = split_outputs[p.split_id][1]
                                    else:
                                        source = definitions[p.sketch_id]
                                        profile = resolve_region(source.parameters,p.profile.outer_id,p.profile.hole_ids,
                                                                 region_sources=p.profile.region_sources)
                                        if feature.type == 'revolve':
                                            axis = next((e for e in source.parameters.entities if e.id == p.axis_id and type(e) is Line),None)
                                            if axis is None:
                                                raise OperationError('Revolve axis line is missing; restore it or select another axis')
                                            frame = source.parameters.frame
                                            origin = frame.to_world(axis.points[0])
                                            end = frame.to_world(axis.points[1])
                                            direction = tuple(b-a for a,b in zip(origin,end))
                                            result = revolve(profile.face,origin,direction,p.angle)
                                            if p.operation != 'new':
                                                result = combine(p.operation,solids[p.target_id],[result])
                                        else:
                                            direction = tuple(p.direction*n for n in source.parameters.frame.normal)
                                            outputs = split_by_profile(solids[p.target_id],profile.face,direction,p.distance,p.through)
                                            split_outputs[feature.id] = outputs
                                            result = outputs[0]
                                    faces,lineage = housing_faces(feature.id,result)
                                    source_faces[feature.id] = housing_sources(feature.id,result)
                                else:
                                    from hero_cad.extrusion_geometry import evaluate_extrusion
                                    p = feature.parameters
                                    outputs = evaluate_extrusion(source.parameters, p, solids,
                                                                 lineages=lineages, identifier=feature.id)
                                    extrusion_outputs[feature.id] = outputs
                                    if p.operation == 'new':
                                        if p.component_profiles:
                                            parts = [row.parameters.profile_ids for row in features
                                                     if row.type == 'extrude_part' and row.parameters.extrude_id == feature.id]
                                            expected = [p.component_profiles, *parts]
                                            if set(expected) != {item.profile_ids for item in outputs}:
                                                raise OperationError('Extrusion component topology changed; restore the original connected profile groups')
                                            output = next(item for item in outputs if item.profile_ids == p.component_profiles)
                                        elif len(outputs) != 1:
                                            raise OperationError('Disconnected New Body outputs require explicit body definitions; prepare the extrusion again')
                                        else:
                                            output = outputs[0]
                                    else:
                                        if any(row.type == 'extrude_part' and row.parameters.extrude_id == feature.id for row in features):
                                            raise ValueError('A modifying extrusion cannot own independent output bodies')
                                        output = outputs[0]
                                    result, faces, lineage = output.shape, output.faces, output.lineage
                                    source_faces[feature.id] = output.sources
                                solids[feature.id], face_maps[feature.id] = result, faces
                                lineages[feature.id] = lineage
                                active.difference_update(targets)
                                active.add(feature.id)
                        referenced = (feature.type in ('chamfer', 'fillet', 'offset_plane')
                                      or feature.type == 'sketch' and (feature.parameters.attachment or feature.parameters.plane_id))
                        statuses[feature.id] = FeatureStatus(True, reference_state='resolved' if referenced else None)
                    except (OperationError, ProfileError) as error:
                        if existing is not None and feature.id not in existing:
                            raise
                        # Direct distance edits must not replace a valid model
                        # with failed output. Upstream invalidation and accepted
                        # history restoration instead preserve unresolved features.
                        if (existing is not None and (feature.type in ('chamfer','fillet','revolve','shell','split','split_part','extrude_part','transform') or
                                feature.type == 'extrude' and (feature.parameters.additional_profiles or feature.parameters.extent == 'to_face'))
                                and feature != self.feature(feature.id)):
                            raise
                        statuses[feature.id] = FeatureStatus(False, str(error), diagnostic_stage=getattr(error, 'stage', None))
                    except AttachmentError as error:
                        # Lost semantic faces remain in history, never substituted.
                        statuses[feature.id] = FeatureStatus(False, str(error), error.state.value)
                known.add(feature.id)
                definitions[feature.id] = feature
                resolved.append(feature)
            except Exception as error:
                raise FeatureError(feature.id, str(error), stage=getattr(error, 'stage', None)) from error
        if entity_ids.intersection(f.id for f in features):
            raise FeatureError('document', 'Entity and feature identifiers must be distinct')
        # Construct the final display-independent compound before publishing any
        # candidate cache. A failure must preserve the entire previous model.
        try:
            if (active == getattr(self,'active_body_ids',None)
                    and all(solids[i] is self.solid_shapes.get(i) for i in active)):
                shape = self.shape
            else:
                shape = compound(solids[i] for i in solids if i in active)
        except Exception as error:
            raise FeatureError('document', str(error)) from error
        self._extrusion_outputs = extrusion_outputs
        self.active_body_ids = frozenset(active)
        self._regenerated_features, self.face_maps = tuple(resolved), face_maps
        self.face_lineages, self.source_faces = lineages, source_faces
        self.plane_frames, self.plane_centers = plane_frames, plane_centers
        return shape, sketch_shapes, statuses, solids

    def _leaf_sketch_shapes(self, features):
        """Evaluate one entity-only leaf edit without replacing any solid state.

        Definitions/references remain authoritative. Anything outside this narrow
        boundary (including unresolved history) uses ordered regeneration.
        Return a candidate sketch map; publish nothing until evaluation succeeds.
        """
        if len(features) != len(self.features) or not all(s.valid for s in self.statuses.values()):
            return None
        changes = [(old, new) for old, new in zip(self.features, features) if old != new]
        if len(changes) != 1:
            return None
        old, new = changes[0]
        if old.type != 'sketch' or new.type != 'sketch':
            return None
        # A solved sketch must never be compared by mixing new relations with old points.
        if old.parameters.constraints or new.parameters.constraints or old.parameters.path_slots or new.parameters.path_slots:
            return None
        if replace(new, parameters=replace(new.parameters, entities=old.parameters.entities)) != old:
            return None
        if any(old.id in f.references for f in features):
            return None
        # Match full regeneration's global entity/feature identifier validation.
        identifiers = ({f.id for f in features} | {'plane:XY', 'plane:XZ', 'plane:YZ'}
                       | {position.id for f in features if f.body_spatial is not None
                          for position in f.body_spatial.positions})
        for feature in features:
            if feature.type == 'sketch':
                p = feature.parameters
                for entity in (*p.entities, *p.constraints, *p.path_slots):
                    if entity.id in identifiers:
                        raise FeatureError(feature.id, 'Duplicate entity identifier')
                    identifiers.add(entity.id)
        try:
            shape = make_sketch(new.parameters)
        except Exception as error:
            raise FeatureError(new.id, str(error)) from error
        return {**self.sketch_shapes, new.id: shape}

    @timed('document.edit')
    def set_features(self, features):
        features = tuple(features)
        _validate_extrusion_outputs(features)
        _validate_position_ids(features)
        from hero_cad.bodies import body_owners
        old_owners,new_owners = body_owners(self.features),body_owners(features)
        normalized=[]
        previous = {f.id:f for f in self.features}
        for f in features:
            if f.id in old_owners and f.id in new_owners and (old_owners[f.id] == f.id) != (new_owners[f.id] == f.id):
                if new_owners[f.id] != f.id:
                    f=replace(f,body_name=None,body_visible=True,body_spatial=None)
                elif f.body_name is None:
                    f=replace(f,body_name=self.next_body_name(),body_visible=True)
            # Saved initial frames define the rigid delta used by regeneration.
            # Treating a changed frame as ordinary presentation metadata would
            # make the in-memory solid disagree with the same native document.
            old = previous.get(f.id)
            if (old is not None and old.body_spatial is not None
                    and old_owners.get(f.id) == f.id == new_owners.get(f.id)
                    and (f.body_spatial is None
                         or f.body_spatial.initial_pose != old.body_spatial.initial_pose)):
                raise FeatureError(f.id, 'The defined body initial frame is immutable; use Move / Rotate instead')
            if (old is not None and old.body_spatial is None and f.body_spatial is not None
                    and old_owners.get(f.id) == f.id == new_owners.get(f.id)):
                from hero_cad.transforms import initial_pose_at
                if f.body_spatial.initial_pose != initial_pose_at(self.features, f.id):
                    raise FeatureError(f.id, 'The defined body initial frame is immutable; first capture must preserve it')
            if (f.body_name is not None or not f.body_visible or f.body_spatial is not None) and new_owners.get(f.id) != f.id:
                raise FeatureError(f.id,'Body metadata must belong to its logical creation feature')
            normalized.append(f)
        features=tuple(normalized)
        if features == self.features:
            return
        presentation_only = tuple(replace(f, sketch_visible=True, plane_visible=True,body_name=None,body_visible=True,body_spatial=None) for f in features) == tuple(
            replace(f, sketch_visible=True, plane_visible=True,body_name=None,body_visible=True,body_spatial=None) for f in self.features)
        try:
            if presentation_only:
                shape, sketch_shapes, statuses, solids = self.shape, self.sketch_shapes, self.statuses, self.solid_shapes
                self._regenerated_features = features
            else:
                sketch_shapes = self._leaf_sketch_shapes(features)
                if sketch_shapes is None:
                    shape, sketch_shapes, statuses, solids = self._regenerate(features)
                else:
                    shape, statuses, solids = self.shape, self.statuses, self.solid_shapes
                    self._regenerated_features = features
        except FeatureError as error:
            self.last_failure = error
            raise
        self._undo.append(self.features)
        self._redo.clear()
        self.features, self.shape, self.sketch_shapes, self.statuses = self._regenerated_features, shape, sketch_shapes, statuses
        self.solid_shapes = solids
        self.last_failure = None

    def set_sketch_visibility(self, identifier, visible):
        feature = self.feature(identifier)
        if feature.type != 'sketch' or type(visible) is not bool:
            raise ValueError('Expected sketch and boolean visibility')
        self.replace_feature(replace(feature, sketch_visible=visible))

    def set_plane_visibility(self, identifier, visible):
        feature = self.feature(identifier)
        if feature.type != 'offset_plane' or type(visible) is not bool:
            raise ValueError('Expected construction plane and boolean visibility')
        self.replace_feature(replace(feature, plane_visible=visible))

    def offset_plane_parameters(self, reference, offset, *, editing=None):
        if editing is not None:
            existing = editing.parameters
            parameters = replace(existing, offset=offset)
            center = self.plane_centers[editing.id]
            support = existing.support_frame or (
                PLANES.get(reference[6:]) if reference.startswith('plane:') else self.plane_frames[reference])
        else:
            parameters = OffsetPlaneParameters(reference, offset, outward=not isinstance(reference, str))
            if isinstance(reference, str):
                support = PLANES.get(reference[6:]) if reference.startswith('plane:') else self.plane_frames.get(reference)
                if support is None:
                    raise ValueError('Select a resolved plane')
                center = self.plane_centers.get(reference, support.origin)
            else:
                support, center = resolve_offset_support(
                    reference, self.face_maps, {f.id: f for f in self.features},
                    outward=True, bodies=self.solid_shapes,
                    lineages=self.face_lineages, source_faces=self.source_faces)
                parameters = replace(parameters, support_frame=support)
        frame = parameters.offset_frame(support)
        return parameters, frame, frame.to_world(frame.to_local(center))

    def add_offset_plane(self, reference, offset):
        parameters, _, _ = self.offset_plane_parameters(reference, offset)
        feature = Feature('offset_plane', parameters, (parameters.parent_id,))
        self.set_features(self.features + (feature,))
        return feature.id

    def add_plane_sketch(self, plane_id):
        if plane_id not in self.plane_frames:
            raise ValueError('Select a resolved construction plane')
        parameters = SketchParameters('CONSTRUCTION', attached_frame=self.plane_frames[plane_id], plane_id=plane_id)
        feature = Feature('sketch', parameters, (plane_id,))
        self.set_features(self.features + (feature,))
        return feature.id

    def set_box(self, parameters):
        if not any(f.type == 'box' for f in self.features):
            return self.add_box(parameters)
        box = next(f for f in self.features if f.type == 'box')
        self.replace_feature(replace(box, parameters=parameters))

    def replace_feature(self, feature):
        self.feature(feature.id)  # Reject a nonexistent target.
        self.set_features(tuple(feature if f.id == feature.id else f for f in self.features))

    def add_sketch(self, plane):
        feature = Feature('sketch', SketchParameters(plane), ('plane:' + plane,))
        self.set_features(self.features + (feature,))
        return feature.id

    def face_reference(self, face, *, point=None):
        return identify_face(face, self.face_maps, {f.id: f for f in self.features},
                             active_ids=self.active_body_ids, lineages=self.face_lineages,
                             source_faces=self.source_faces, point=point, bodies=self.solid_shapes)

    def face_descendants(self, source_reference, evaluated_id):
        """Current faces descended from a semantic construction face at a history stage.

        This is an ancestry query, never a promise that one descendant is the
        intended attachment. Geometry and traversal order are not identities.
        """
        if source_reference.face == 'evaluated':
            raise ValueError('Descendant query requires a construction face reference')
        parent = self.feature(source_reference.parent_id)
        self.feature(evaluated_id)
        key = (source_reference.face if parent.type == 'box' else
               (source_reference.face, source_reference.boundary_id, source_reference.segment))
        token = json.dumps([parent.id, key], separators=(',', ':'))
        return tuple(face for face,tokens in self.face_lineages.get(evaluated_id, ()) if token in tokens)

    def add_face_sketch(self, reference):
        definitions = {f.id: f for f in self.features}
        frame = resolve_attachment(reference, self.face_maps, definitions,
                                   lineages=self.face_lineages, source_faces=self.source_faces, bodies=self.solid_shapes)
        feature = Feature('sketch', SketchParameters('FACE', attachment=reference, attached_frame=frame),
                          (reference.parent_id,))
        self.set_features(self.features + (feature,))
        return feature.id

    def add_entity(self, sketch_id, entity):
        feature = self.feature(sketch_id)
        parameters = replace(feature.parameters, entities=feature.parameters.entities + (entity,))
        self.replace_feature(replace(feature, parameters=parameters))

    def update_entity(self, sketch_id, entity):
        feature = self.feature(sketch_id)
        if not any(e.id == entity.id for e in feature.parameters.entities):
            raise ValueError('Unknown sketch entity')
        entities = tuple(entity if e.id == entity.id else e for e in feature.parameters.entities)
        if feature.parameters.constraints:
            from hero_cad.constraints import solve
            entities = solve(entities, feature.parameters.constraints)
            if entity not in entities:
                raise ValueError('Edit the driving dimension or release the constraint first')
        self.replace_feature(replace(feature, parameters=replace(feature.parameters, entities=entities)))

    def _edit_sketch_record(self, sketch_id, key, identifier, record):
        feature = self.feature(sketch_id)
        if feature.type != 'sketch':
            raise ValueError('Select a sketch')
        p = feature.parameters
        previous = getattr(p, key)
        existing = any(item.id == identifier for item in previous)
        if not existing and record is None:
            raise ValueError('Unknown sketch relationship')
        records = tuple(record if item.id == identifier else item for item in previous
                        if record is not None or item.id != identifier)
        if not existing:
            records += (record,)
        entities = p.entities
        if key == 'constraints':
            from hero_cad.constraints import solve
            entities = solve(entities, records)
        elif record is not None:
            if existing:
                old = next(item for item in previous if item.id == identifier)
                if old.source_ids != record.source_ids:
                    raise ValueError('Remove the old Path Slot before replacing its centerline')
            sources = set(record.source_ids)
            entities = tuple(replace(e, construction=True) if e.id in sources else e for e in entities)
        updated = replace(p, entities=entities, **{key: records})
        self.replace_feature(replace(feature, parameters=updated))
        return identifier

    def set_constraint(self, sketch_id, constraint):
        return self._edit_sketch_record(sketch_id, 'constraints', constraint.id, constraint)

    def remove_constraint(self, sketch_id, identifier):
        self._edit_sketch_record(sketch_id, 'constraints', identifier, None)

    def set_path_slot(self, sketch_id, slot):
        return self._edit_sketch_record(sketch_id, 'path_slots', slot.id, slot)

    def remove_path_slot(self, sketch_id, identifier):
        self._edit_sketch_record(sketch_id, 'path_slots', identifier, None)

    def toggle_construction(self, sketch_id, identifiers):
        feature = self.feature(sketch_id)
        selected = set(identifiers)
        compatible = {e.id for e in feature.parameters.entities if isinstance(e, (Line, Circle, Arc, Rectangle, Slot))}
        if not selected or not selected <= compatible:
            raise ValueError('Select compatible sketch entities')
        entities = tuple(replace(e, construction=not e.construction) if e.id in selected else e
                         for e in feature.parameters.entities)
        self.replace_feature(replace(feature, parameters=replace(feature.parameters, entities=entities)))

    def add_entities(self, sketch_id, entities, *, constraints=(), path_slots=()):
        feature = self.feature(sketch_id)
        p = feature.parameters
        updated = replace(p, entities=p.entities + tuple(entities),
                          constraints=p.constraints + tuple(constraints),
                          path_slots=p.path_slots + tuple(path_slots))
        self.replace_feature(replace(feature, parameters=updated))

    def surface_targets(self):
        return tuple((reference,face,self.body_name(feature.id)+' · '+label)
                     for feature in self.features if feature.id in self.active_body_ids
                     for reference,face,label in surface_targets(feature.id,self.solid_shapes[feature.id]))

    def surface_reference(self, face):
        candidates = [reference for reference,shape,_ in self.surface_targets() if face.IsSame(shape)]
        if len(candidates) != 1:
            raise ValueError('Select a unique supported planar, cylindrical or spherical face')
        return candidates[0]

    def add_revolve(self, sketch_id, profile, axis_id, angle=360, operation='new', target_id=None):
        p = RevolveParameters(sketch_id,profile,axis_id,angle,operation,target_id)
        f = Feature('revolve',p,p.dependencies,body_name=self.next_body_name() if p.operation == 'new' else None)
        self.set_features(self.features+(f,))
        return f.id

    def add_shell(self, target_id, thickness, removed_faces=()):
        p = ShellParameters(target_id,thickness,tuple(removed_faces))
        f = Feature('shell',p,(target_id,))
        self.set_features(self.features+(f,))
        return f.id

    def add_split(self, target_id, sketch_id, profile, distance, direction=1, through=False):
        p = SplitParameters(target_id,sketch_id,profile,distance,direction,through)
        f = Feature('split',p,p.dependencies)
        other = Feature('split_part',SplitPartParameters(f.id),(f.id,),body_name=self.next_body_name())
        self.set_features(self.features+(f,other))
        return f.id,other.id

    def plan_extrusion(self, feature, features=None):
        """Prepare one operation and its persistent output rows, without history edits.

        Existing component identity is retained rather than guessed across a merge
        or split. Unchanged groups keep body UUIDs, names, visibility and positions.
        """
        if feature.type != 'extrude':
            raise ValueError('Expected an extrusion feature')
        rows = list(self.features if features is None else features)
        existing = next((row for row in rows if row.id == feature.id), None)
        old_parts = [row for row in rows if row.type == 'extrude_part' and row.parameters.extrude_id == feature.id]
        p = feature.parameters
        if p.operation == 'new' and p.additional_profiles:
            if existing is not None and existing.parameters.component_profiles:
                feature = replace(feature, parameters=replace(p, component_profiles=existing.parameters.component_profiles))
                parts = old_parts
            else:
                from hero_cad.extrusion_geometry import evaluate_extrusion
                source = next(row for row in rows if row.id == p.sketch_id and row.type == 'sketch')
                outputs = evaluate_extrusion(source.parameters, p, self.solid_shapes,
                                             lineages=self.face_lineages, identifier=feature.id)
                feature = replace(feature, parameters=replace(p, component_profiles=outputs[0].profile_ids))
                used_names = {row.body_name for row in rows} | {feature.body_name}
                parts = []
                for output in outputs[1:]:
                    old = next((row for row in old_parts if row.parameters.profile_ids == output.profile_ids), None)
                    if old is not None:
                        parts.append(old)
                        continue
                    index = 1
                    while f'Body {index}' in used_names:
                        index += 1
                    name = f'Body {index}'
                    used_names.add(name)
                    parameters = ExtrudePartParameters(feature.id, output.profile_ids)
                    parts.append(Feature('extrude_part', parameters, (feature.id,), body_name=name))
        else:
            feature = replace(feature, parameters=replace(p, component_profiles=()))
            parts = []
        result, inserted = [], False
        for row in rows:
            if row.id == feature.id:
                result.extend((feature, *parts))
                inserted = True
            elif row not in old_parts:
                result.append(row)
        if not inserted:
            result.extend((feature, *parts))
        return tuple(result)

    def body_pose(self, identifier):
        """Exact pose at this historical feature; resolve current_body for latest placement."""
        from hero_cad.transforms import pose_at
        return pose_at(self.features, identifier)

    def body_initial_pose(self, identifier):
        from hero_cad.transforms import initial_pose_at
        return initial_pose_at(self.features, identifier)

    def transform_body(self, identifier, pose):
        from hero_cad.transforms import transform_body
        return transform_body(self, identifier, pose)

    def saved_positions(self, identifier):
        from hero_cad.transforms import saved_positions
        return saved_positions(self, identifier)

    def set_saved_position(self, identifier, name=None, position_id=None):
        from hero_cad.transforms import set_saved_position
        return set_saved_position(self, identifier, name, position_id)

    def rename_saved_position(self, identifier, position_id, name):
        from hero_cad.transforms import rename_saved_position
        return rename_saved_position(self, identifier, position_id, name)

    def delete_saved_position(self, identifier, position_id):
        from hero_cad.transforms import delete_saved_position
        return delete_saved_position(self, identifier, position_id)

    def recall_saved_position(self, identifier, position_id, mode='both'):
        from hero_cad.transforms import recall_saved_position
        return recall_saved_position(self, identifier, position_id, mode)

    def add_multi_extrusion(self, sketch_id, profiles, distance=10.0, **options):
        """One history transaction, using exact existing classifier references."""
        refs = tuple(profiles)
        if not refs:
            raise ValueError('Select at least one material profile')
        p = ExtrudeParameters(sketch_id, refs[0].outer_id, refs[0].hole_ids, distance,
                              line_ids=refs[0].line_ids, additional_profiles=refs[1:],
                              region_sources=refs[0].region_sources, **options)
        feature = Feature('extrude', p, p.dependencies,body_name=self.next_body_name() if p.operation == 'new' else None)
        self.set_features(self.plan_extrusion(feature))
        return feature.id

    def add_extrusion(self, sketch_id, outer_id, hole_ids=(), distance=10.0, *,
                      operation='new', target_id=None, extent='distance', direction=1, distance2=0.0):
        parameters = ExtrudeParameters(sketch_id, outer_id, tuple(sorted(hole_ids)), distance,
                                       operation, target_id, extent, direction, distance2=distance2)
        refs = (sketch_id,) + ((target_id,) if target_id else ())
        feature = Feature('extrude', parameters, refs,body_name=self.next_body_name() if parameters.operation == 'new' else None)
        try:
            source = next((f for f in self.features if f.id == sketch_id and f.type == 'sketch'), None)
            if source is None:
                raise ValueError('Extrusion source must be an earlier sketch')
            try:
                region = resolve_region(source.parameters, outer_id, hole_ids)
            except ValueError as legacy_error:
                region = next((r for r in regions(source.parameters) if r.region_sources
                               and r.outer_id == outer_id and r.hole_ids == tuple(sorted(hole_ids))), None)
                if region is None:
                    raise legacy_error
        except ValueError as error:
            self.last_failure = FeatureError(feature.id, str(error))
            raise self.last_failure from error
        feature = replace(feature, parameters=replace(parameters, line_ids=region.line_ids, region_sources=region.region_sources))
        self.set_features(self.plan_extrusion(feature))
        return feature.id

    def add_boolean(self, operation, target_id, tool_ids):
        parameters = BooleanParameters(operation, target_id, tuple(tool_ids))
        feature = Feature('boolean', parameters, (target_id, *parameters.tool_ids))
        self.set_features(self.features + (feature,))
        return feature.id

    def selection_topology(self):
        from hero_cad.selection_topology import SelectionTopology
        topology = getattr(self, '_selection_topology', None)
        if topology is None or not topology.current(self):
            self._selection_topology = topology = SelectionTopology(self)
        return topology

    def treatment_lineage(self, target):
        from hero_cad.chamfers import treatment_lineage
        body, history = self.solid_shapes[target], self.face_lineages[target]
        cache = getattr(self, '_treatment_lineage_cache', None)
        if cache is None or cache[0] is not body or cache[1] is not history or cache[2] != target:
            from hero_cad.selection_topology import IndexedLineage
            cache = (body, history, target, IndexedLineage(treatment_lineage(body, history, target)))
            self._treatment_lineage_cache = cache
        return cache[3]

    def diagnose_edges(self, edges, *, contour=False, kind='chamfer'):
        from hero_cad.edge_diagnostics import diagnose_edges
        return diagnose_edges(self, tuple(edges), contour=contour, kind=kind)

    def probe_edge_treatment_sizes(self, kind, parameters):
        """Evaluate at most two smaller settings against the exact requested selection."""
        from uuid import uuid4

        expected = {'fillet': FilletParameters, 'chamfer': ChamferParameters}.get(kind)
        if type(parameters) is not expected or expected is None:
            raise ValueError('Treatment kind and parameters must agree')
        target = parameters.target_id
        body = self.solid_shapes[target]
        lineage = self.treatment_lineage(target)
        identifier = str(uuid4())
        results = []
        for scale in (0.5, 0.1):
            if kind == 'fillet':
                dimensions = {'radius': parameters.radius * scale}
                build = make_fillet
            else:
                dimensions = {'distance': parameters.distance * scale}
                if parameters.distance_b is not None:
                    dimensions['distance_b'] = parameters.distance_b * scale
                build = make_chamfer
            try:
                trial = replace(parameters, **dimensions)
            except ValueError:
                # Dimensions below the supported minimum cannot be evaluated.
                continue
            try:
                build(trial, body, lineage, identifier)
            except OperationError as error:
                outcome = str(error)
            else:
                outcome = 'Valid solid'
            results.append((trial, outcome))
        return tuple(results)

    def edge_reference(self, edge):
        target, references = self.edge_references((edge,))
        return target, references[0]

    def edge_references(self, edges):
        from OCP.TopAbs import TopAbs_EDGE
        edges = tuple(edges)
        if not edges:
            raise OperationError('Select at least one straight, circular or arc edge on a current solid body')
        if len(edges) > 256:
            raise OperationError('Chamfer supports at most 256 selected edges')
        topology = self.selection_topology()
        targets = []
        for edge in edges:
            owners = topology.owners(edge, TopAbs_EDGE)
            if len(owners) != 1:
                raise OperationError('Each selected edge must belong to exactly one current solid body')
            targets.append(owners[0])
        if len(set(targets)) != 1:
            raise OperationError('All chamfer edges must belong to the same current solid body')
        target = targets[0]
        lineage = self.treatment_lineage(target)
        references = tuple(topology.reference(target, edge, lineage) for edge in edges)
        parameters = ChamferParameters(target, references)
        return target, parameters.edges

    def tangent_edges(self, seed):
        target, _ = self.edge_reference(seed)
        edges = tangent_chain(seed, self.solid_shapes[target], self.treatment_lineage(target))
        self.edge_references(edges)  # Reject ambiguous/duplicate witnesses before selection publication.
        return edges

    def add_chamfer(self, target_id, edge, distance=1.0, **options):
        if target_id not in self.active_body_ids:
            raise OperationError('Chamfer target must be a current resolved solid body')
        feature = Feature('chamfer', ChamferParameters(target_id, edge, distance, **options), (target_id,))
        self.set_features(self.features + (feature,))
        return feature.id

    def add_fillet(self, target_id, edges, radius=1.0):
        if target_id not in self.active_body_ids:
            raise OperationError('Fillet target must be a current resolved solid body')
        feature = Feature('fillet', FilletParameters(target_id, edges, radius), (target_id,))
        self.set_features(self.features + (feature,))
        return feature.id

    def delete(self, *, features=(), entities=()):
        """Delete feature IDs and (sketch ID, entity ID) pairs atomically."""
        feature_ids, entity_keys = set(features), set(map(tuple, entities))
        known = {f.id: f for f in self.features}
        if feature_ids - known.keys():
            raise ValueError('Unknown feature to delete')
        for sketch_id, entity_id in entity_keys:
            if sketch_id not in known or known[sketch_id].type != 'sketch' or not any(
                    e.id == entity_id for e in known[sketch_id].parameters.entities):
                raise ValueError('Unknown sketch entity to delete')
        feature_ids.update(f.id for f in self.features if f.type == 'extrude_part'
                           and f.parameters.extrude_id in feature_ids)
        if any(f.type == 'extrude_part' and f.id in feature_ids and f.parameters.extrude_id not in feature_ids
               for f in self.features):
            raise ValueError('Delete the originating extrusion to remove its output body')
        removed = feature_ids | {e for _, e in entity_keys}
        for feature in self.features:
            if feature.id not in feature_ids and removed.intersection(feature.references):
                raise ValueError(f'Cannot delete: {feature.type} {feature.id} references the selected feature')
            if feature.type == 'extrude' and feature.id not in feature_ids:
                p = feature.parameters
                if any((p.sketch_id, identifier) in entity_keys for ref in p.profiles
                       for identifier in (ref.outer_id, *ref.hole_ids, *ref.line_ids)):
                    raise ValueError('Cannot delete: extrusion references the selected profile boundary')
        candidate = []
        for feature in self.features:
            if feature.id in feature_ids:
                continue
            if feature.type == 'sketch':
                remaining = tuple(e for e in feature.parameters.entities if (feature.id, e.id) not in entity_keys)
                feature = replace(feature, parameters=replace(feature.parameters, entities=remaining))
            candidate.append(feature)
        self.set_features(candidate)

    def undo(self):
        self._restore(self._undo, self._redo)

    def redo(self):
        self._restore(self._redo, self._undo)

    def _restore(self, source, destination):
        if not source:
            return
        features = source[-1]
        try:
            _validate_extrusion_outputs(features)
            geometry = lambda rows: tuple(replace(f,sketch_visible=True,plane_visible=True,body_name=None,body_visible=True,body_spatial=None) for f in rows)
            if geometry(features) == geometry(self.features):
                shape,sketch_shapes,statuses,solids = self.shape,self.sketch_shapes,self.statuses,self.solid_shapes
                self._regenerated_features = features
            else:
                shape, sketch_shapes, statuses, solids = self._regenerate(features, restoring=True)
        except FeatureError as error:
            self.last_failure = error
            raise
        destination.append(self.features)
        source.pop()
        self.features, self.shape, self.sketch_shapes, self.statuses = self._regenerated_features, shape, sketch_shapes, statuses
        self.solid_shapes = solids
        self.last_failure = None

    @timed('document.save')
    def save(self, path):
        """Replace only after a complete, flushed file exists in the same directory."""
        path = Path(path).expanduser().absolute()
        require_document_extension(path)
        payload = serialize(self.features)
        contents = json.dumps(payload, indent=2, allow_nan=False) + '\n'
        if len(contents.encode('utf-8')) > 4 * 1024 * 1024:
            raise ValueError('Document exceeds the 4 MiB format limit')
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                             prefix=f".{path.name}.", suffix=".tmp", delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(contents)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        self.path = path
        self._saved_features = self.features

    @classmethod
    def load(cls, path):
        path = Path(path).expanduser().absolute()
        require_document_extension(path)
        with path.open('rb') as stream:
            contents = stream.read(4 * 1024 * 1024 + 1)
        if len(contents) > 4 * 1024 * 1024:
            raise ValueError('Document exceeds the 4 MiB format limit')
        def unique_object(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError(f'Duplicate document field: {key}')
                result[key] = value
            return result
        data = json.loads(contents.decode('utf-8'), object_pairs_hook=unique_object)
        features = deserialize(data)
        if data['version'] == 1 and len(contents) > 65536:
            raise ValueError('Legacy document exceeds the 64 KiB limit')
        document = cls(features=features)
        document.path = path
        return document

