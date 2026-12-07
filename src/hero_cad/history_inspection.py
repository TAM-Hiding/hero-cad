"""Read-only presentation of authoritative document history; no evaluation/cache."""
from collections import Counter
from hero_cad.chamfers import edge_description


TYPE_LABELS = {'box': 'Box', 'sketch': 'Sketch', 'extrude': 'Extrusion', 'extrude_part':'Extrusion component', 'transform':'Move / Rotate', 'boolean': 'Combine', 'chamfer': 'Chamfer', 'fillet': 'Fillet', 'offset_plane': 'Construction Plane', 'revolve':'Revolve', 'shell':'Shell', 'split':'Split first part', 'split_part':'Split second part'}


def first_failure(document):
    """Ordered direct evaluation failures first; unresolved fallback for callers."""
    unresolved = [f.id for f in document.features if not document.statuses[f.id].valid]
    return next((i for i in unresolved if not document.statuses[i].blocked_by),
                unresolved[0] if unresolved else None)


def feature_history_text(document, identifier):
    """Format one selection in linear history/reference time, without regeneration.

    Names and positions are derived labels, not persistent user names. All
    relationships are direct Feature.references, including canonical planes.
    """
    definitions = {f.id: f for f in document.features}
    feature = definitions[identifier]
    counts, labels, positions = Counter(), {}, {}
    for position, item in enumerate(document.features, 1):
        counts[item.type] += 1
        labels[item.id] = f'{TYPE_LABELS[item.type]} {counts[item.type]}'
        positions[item.id] = position

    def reference_label(ref):
        if ref in definitions:
            return f'#{positions[ref]} · {labels[ref]}'
        if ref in ('plane:XY', 'plane:XZ', 'plane:YZ'):
            return f'{ref[6:]} origin plane'
        return f'Missing reference: {ref}'

    def dependency_role(child, parent_id):
        p = child.parameters
        if child.type == 'sketch':
            if p.attachment and p.attachment.parent_id == parent_id:
                face = {'start': 'Start Face', 'end': 'End Face', 'side': 'Side Face',
                        'evaluated': 'Evaluated Planar Face'}.get(p.attachment.face, p.attachment.face)
                return f'Supporting face · {face}'
            return 'Sketch plane' if p.plane_id or parent_id.startswith('plane:') else 'Sketch dependency'
        if child.type == 'offset_plane':
            return 'Offset plane support'
        if child.type == 'extrude':
            if parent_id == p.sketch_id:
                return 'Source profile sketch'
            if parent_id == p.target_id:
                return f'Boolean target body · {p.operation.title()}'
        if child.type == 'boolean':
            return 'Boolean target body' if parent_id == p.target_id else 'Boolean tool body'
        if child.type in ('chamfer', 'fillet'):
            return f'{child.type.title()} target body / selected edge'
        return 'Feature dependency'

    status = document.statuses[identifier]
    blocked = status.blocked_by
    state = 'Valid' if status.valid else 'Blocked by unresolved dependencies' if blocked else 'Unresolved'
    lines = [labels[identifier], f'Type: {TYPE_LABELS[feature.type]}',
             f'History position: {positions[identifier]} of {len(document.features)}',
             '', f'Status: {state}']
    identifiers = [f'Feature UUID: {identifier}']
    if feature.type == 'offset_plane':
        lines.append('Construction plane visibility: ' + ('Shown' if feature.plane_visible else 'Hidden'))
        lines.append('Geometry: ' + ('Planar reference' if status.valid else 'No evaluated output'))
    elif feature.type != 'sketch':
        role = ('Current resulting body' if identifier in document.active_body_ids else
                'Historical geometry · consumed by a later operation') if status.valid else 'No evaluated output'
        lines.append(f'Geometry: {role}')
    else:
        lines.append('Sketch visibility: ' + ('Shown' if feature.sketch_visible else 'Hidden')
                     + ' (display only; does not suppress evaluation)')
        if not status.valid:
            lines.append('Geometry: No evaluated output')
    if status.reference_state:
        kind = ('Edge' if feature.type in ('chamfer','fillet') else 'Plane' if feature.type == 'offset_plane'
                or feature.type == 'sketch' and feature.parameters.plane_id else 'Face')
        lines.append(f'{kind} reference: {status.reference_state.title()}')
    if status.error:
        lines.extend(['', 'Regeneration error:', status.error])
    if status.diagnostic_stage:
        lines.append('Failure stage: ' + status.diagnostic_stage.replace('_', ' ').title())
    if blocked:
        lines.append('Blocked by: ' + reference_label(blocked))

    lines.extend(['', 'Direct parents:'])
    lines.extend(f'{reference_label(ref)} — {dependency_role(feature, ref)}' for ref in feature.references)
    if not feature.references:
        lines.append('None')
    lines.extend(['', 'Direct dependents:'])
    dependents = [f.id for f in document.features if identifier in f.references]
    lines.extend(f'{reference_label(ref)} — {dependency_role(definitions[ref], identifier)}' for ref in dependents)
    if not dependents:
        lines.append('None')

    lines.extend(['', 'Stored parameters:'])
    p = feature.parameters
    number = lambda value: format(value, '.17g')
    vector = lambda values: ', '.join(number(value) for value in values)
    if feature.type == 'box':
        lines.extend([f'Width · X: {number(p.width)} mm', f'Depth · Y: {number(p.depth)} mm',
                      f'Height · Z: {number(p.height)} mm'])
    elif feature.type == 'offset_plane':
        lines.extend([f'Signed offset: {number(p.offset)} mm', f'Support: {reference_label(p.parent_id)}'])
        if p.support_frame is not None:
            lines.append(f'Face: {p.reference.face}')
    elif feature.type == 'sketch':
        lines.append(f'Plane: {p.plane}')
        if p.attachment:
            ref = p.attachment
            strategy = 'Checked geometry snapshot' if ref.snapshot else 'Source ancestry and witness' if ref.support else 'Semantic / exact face reference'
            lines.extend([f'Attachment: {strategy}', f'Face: {ref.face}'])
            if ref.boundary_id:
                identifiers.append(f'Boundary ID: {ref.boundary_id}')
            if ref.segment:
                identifiers.append(f'Face segment / signature: {ref.segment}')
        lines.append('Local frame' + (' (last resolved)' if not status.valid and p.attachment else '') + ':')
        lines.extend([f'Origin: ({vector(p.frame.origin)}) mm', f'U direction: ({vector(p.frame.u)})',
                      f'V direction: ({vector(p.frame.v)})'])
        entities = Counter(type(e).__name__ for e in p.entities)
        lines.append(f'Entities: {len(p.entities)}' + (' · ' + ', '.join(f'{n} {kind}' for kind, n in sorted(entities.items())) if entities else ''))
        lines.append('Select a sketch entity in the browser to inspect/edit its dimensions in Edit.')
    elif feature.type == 'extrude':
        lines.extend([f'Source sketch: {reference_label(p.sketch_id)}',
                      f'Operation: {"New Body" if p.operation == "new" else p.operation.title()}',
                      f'Extent: { {"through_all":"Through All", "to_face":"To Face", "symmetric":"Symmetric", "two_sides":"Two Sides"}.get(p.extent,"Distance")}'])
        if p.extent == 'to_face':
            lines.extend([f'Termination: {reference_label(p.termination.parent_id)} · {p.termination.surface}', f'Direction: {p.direction:+d} along sketch normal'])
        elif p.extent == 'through_all':
            lines.extend([f'Direction: {p.direction:+d} along sketch normal',
                          f'Stored distance: {number(p.distance)} mm (not the evaluated Through All depth)'])
        elif p.extent == 'symmetric':
            lines.extend([f'Total thickness: {number(p.distance)} mm',
                          f'Each side: {number(p.distance/2)} mm'])
        elif p.extent == 'two_sides':
            lines.extend([f'Along normal (+): {number(p.distance)} mm',
                          f'Opposite normal (−): {number(p.distance2)} mm'])
        else:
            lines.append(f'Signed distance: {number(p.distance)} mm')
        if p.target_id:
            lines.append(f'Target: {reference_label(p.target_id)}')
        lines.append(f'Source profile: 1 outer boundary, {len(p.hole_ids)} hole boundaries, {len(p.line_ids)} line members')
        if p.region_sources:
            identifiers.extend([f'Bounded cell ID: {p.outer_id}', 'Source entity IDs:', *p.region_sources])
        else:
            identifiers.extend([f'Outer boundary ID: {p.outer_id}', f'Hole boundary IDs ({len(p.hole_ids)}):'])
            identifiers.extend(p.hole_ids or ('None',))
            identifiers.append(f'Line member IDs ({len(p.line_ids)}):')
            identifiers.extend(p.line_ids or ('None',))
        if p.additional_profiles:
            lines.append(f'Selected material regions: {len(p.profiles)}')
            for profile in p.additional_profiles:
                if profile.region_sources:
                    identifiers.extend([f'Additional bounded cell ID: {profile.outer_id}',
                                        'Source entity IDs:', *profile.region_sources])
                    continue
                identifiers.append(f'Additional outer boundary ID: {profile.outer_id}')
                identifiers.append(f'Hole boundary IDs ({len(profile.hole_ids)}):')
                identifiers.extend(profile.hole_ids or ('None',))
                identifiers.append(f'Line member IDs ({len(profile.line_ids)}):')
                identifiers.extend(profile.line_ids or ('None',))
    elif feature.type == 'revolve':
        lines.extend([f'Angle: {number(p.angle)} degrees', f'Axis entity: {p.axis_id}', f'Operation: {p.operation}',f'Source sketch: {reference_label(p.sketch_id)}'])
    elif feature.type == 'shell':
        lines.extend([f'Inward wall thickness: {number(p.thickness)} mm',f'Target: {reference_label(p.target_id)}',f'Removed faces: {len(p.removed_faces)}'])
    elif feature.type == 'split':
        lines.extend([f'Split extent: {"Through body (both directions)" if p.through else number(p.distance)+" mm"}',f'Direction: {p.direction:+d} along sketch normal',f'Target: {reference_label(p.target_id)}','Material: both parts retained without intentional clearance'])
    elif feature.type == 'split_part':
        lines.append(f'Second retained part of {reference_label(p.split_id)}')
    elif feature.type == 'extrude_part':
        lines.append(f'Retained disconnected component of {reference_label(p.extrude_id)}')
    elif feature.type == 'transform':
        lines.extend([f'Source: {reference_label(p.target_id)}',
                      f'Absolute defined origin: ({vector(p.pose.translation)}) mm',
                      f'Unit quaternion (w, x, y, z): ({vector(p.pose.rotation)})',
                      'Rigid pose: local body coordinates mapped into world millimetres'])
    elif feature.type == 'boolean':
        lines.extend([f'Operation: {p.operation.title()}', f'Target: {reference_label(p.target_id)}', 'Tools:'])
        lines.extend(reference_label(ref) for ref in p.tool_ids)
    elif feature.type in ('chamfer', 'fillet'):
        if feature.type == 'fillet':
            lines.append(f'Constant radius: {number(p.radius)} mm')
        elif p.mode == 'equal':
            lines.append(f'Equal distance: {number(p.distance)} mm')
        else:
            lines.append(f'Distance A: {number(p.distance)} mm')
            lines.append(f'Distance B: {number(p.distance_b)} mm' if p.mode == 'two_distances'
                         else f'Bevel angle from reference face: {number(p.angle)}°')
            lines.append(f'Flipped: {"Yes" if p.flipped else "No"}')
            identifiers.extend(f'Edge {index} reference face: {", ".join(face)}'
                               for index, face in enumerate(p.reference_faces, 1))
        lines.extend([f'Target: {reference_label(p.target_id)}',
                      f'Selected edges: {len(p.edges)}',
                      *([edge_description(p.edges[0])] if len(p.edges) == 1 else []),
                      'Edge identity: checked curve geometry and two adjacent face ancestries; unique principal Base Model edge fallback; no index fallback'])
        for i,edge in enumerate(p.edges,1):
            identifiers.append(f'Edge {i}: ' + edge_description(edge))
            identifiers.append('Adjacent construction-face ancestry:')
            identifiers.extend(', '.join(tokens) for tokens in edge.neighbors)
    lines.extend(['', 'Technical identifiers:', *identifiers])
    return '\n'.join(lines)

