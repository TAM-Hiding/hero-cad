"""Bounded, read-only construction tests for an explicitly parameterized treatment."""
from dataclasses import dataclass, replace

from OCP.BRepAdaptor import BRepAdaptor_Surface

from hero_cad.chamfers import (
    adjacent_faces, edge_description, edge_reference, make_chamfer, make_fillet, oriented_faces,
    reference_face_tokens, required_contours, resolve_edges,
)
from hero_cad.edge_diagnostics import geometry_description
from hero_cad.features import FilletParameters
from hero_cad.sketch import decode_face_origin


@dataclass(frozen=True)
class DiagnosticEntry:
    name: str
    edges: tuple
    outcome: str
    stage: str
    detail: str

    def named(self, name, edges, detail=''):
        return replace(self, name=name, edges=tuple(edges), detail=(detail + '\n' + self.detail).strip())


@dataclass(frozen=True)
class TreatmentDiagnosis:
    combined: DiagnosticEntry
    edges: tuple
    contours: tuple
    additional: tuple
    covered: tuple


def _error_entry(error, stage='input_validation'):
    stage = getattr(error, 'stage', None) or stage
    classifications = {
        'edge_resolution': 'Reference unresolved',
        'reference_resolution': 'Reference face unresolved',
        'contour_orientation': 'Inconsistent reference-face assignment',
        'contour_configuration': 'Native contour configuration failed',
        'contour_registration': 'Native contour registration failed',
        'contour_expansion': 'Additional contour required',
        'chamfer_construction': 'Native builder failed',
        'fillet_construction': 'Native builder failed',
        'result_validation': 'Result validation failed',
        'reference_publication': 'Historical publication failed',
    }
    label = classifications.get(stage, 'Operation rejected')
    if stage == 'result_validation':
        native_status = 'Native build returned a shape. Result failed validation.'
    elif stage == 'reference_publication':
        native_status = 'Native build returned a shape. Historical faces could not be published.'
    elif stage in ('chamfer_construction', 'fillet_construction'):
        native_status = 'No completed native solid was available for validation.'
    else:
        native_status = 'Native solid construction and result validation were not evaluated.'
    return DiagnosticEntry('', (), label, stage, f'{error}\n{native_status}')


def _build(params, body, lineage, identifier):
    build = make_fillet if isinstance(params, FilletParameters) else make_chamfer
    try:
        build(params, body, lineage, identifier)
    except ValueError as error:
        return _error_entry(error)
    return DiagnosticEntry('', (), 'Succeeded', 'complete',
                           'Native construction, solid validation and historical publication succeeded.')


def shape_index(edge, items):
    return next((i for i, item in enumerate(items) if edge.IsSame(item)), None)


def _subset(params, indices):
    faces = getattr(params, 'reference_faces', ())
    options = {'reference_faces': tuple(faces[i] for i in indices)} if faces else {}
    return replace(params, edges=tuple(params.edges[i] for i in indices), **options)


def _contour_parameters(params, contour, selected, lineage):
    """Keep all explicit side choices. Infer extra sides only from a shared native face."""
    indices = [shape_index(e, selected) for e in contour]
    if all(i is not None for i in indices):
        return _subset(params, indices)
    refs = tuple(params.edges[i] if i is not None else edge_reference(edge, lineage)
                 for edge, i in zip(contour, indices))
    faces = getattr(params, 'reference_faces', ())
    if not faces:
        return replace(params, edges=refs)
    chosen = [oriented_faces(selected[i], faces[i], False, lineage)
              for i in indices if i is not None]
    for side in (0, 1):
        common = chosen[0][side]
        if not all(common.IsSame(pair[side]) for pair in chosen):
            continue
        # One seed has two possible common faces. Its wall can stop at the
        # tangent transition while the opposite cap spans the whole contour.
        try:
            common_tokens = [reference_face_tokens(edge, common, lineage) for edge in contour]
        except ValueError:
            continue
        oriented = []
        for edge, i, tokens in zip(contour, indices, common_tokens):
            if i is not None:
                oriented.append(faces[i])
                continue
            if side == 1:
                neighbors = edge_reference(edge, lineage).neighbors
                tokens = next(other for other in neighbors if other != tokens)
            oriented.append(tokens)
        return replace(params, edges=refs, reference_faces=tuple(oriented))
    raise ValueError('An added contour edge needs an explicit A/B assignment.')


def approved_contour_parameters(params, groups, body, lineage):
    """Keep the exact side assignments established during explicit contour diagnosis."""
    selected = resolve_edges(params.edges, body, lineage)
    parameters = [_contour_parameters(params, group, selected, lineage) for group in groups]
    refs = tuple(ref for part in parameters for ref in part.edges)
    if not all(ref in refs for ref in params.edges):
        raise ValueError('Contour selection omits an originally selected edge.')
    if getattr(params, 'reference_faces', ()):
        sides = tuple(side for part in parameters for side in part.reference_faces)
        return replace(params, edges=refs, reference_faces=sides)
    return replace(params, edges=refs)


def _edge_detail(edge, index, params, lineage):
    reference = params.edges[index]
    text = (geometry_description(edge, lineage) + '\nPersistent reference resolved. '
            + edge_description(reference))
    faces = getattr(params, 'reference_faces', ())
    if faces:
        tokens = faces[index]
        try:
            effective, _ = oriented_faces(edge, tokens, params.flipped, lineage)
        except ValueError as error:
            return text + '\n' + str(error)
        labels = [str(decode_face_origin(token)[1]) for token in tokens]
        effective_tokens = next(ts for face, ts in adjacent_faces(edge, lineage) if face.IsSame(effective))
        effective_label = ', '.join(str(decode_face_origin(token)[1]) for token in effective_tokens)
        kind = BRepAdaptor_Surface(effective).GetType().name.removeprefix('GeomAbs_')
        text += (f'\nAssigned reference face: {", ".join(labels)}. '
                 f'Flip {"on" if params.flipped else "off"}; effective A face: {kind} {effective_label}.')
    return text


def diagnose_treatment(params, body, lineage, identifier, *, trial_limit=12, checkpoint=lambda: None):
    """One combined evaluation and at most twelve distinct additional solid builds."""
    checkpoint()
    limit = min(12, max(0, trial_limit))
    pending = DiagnosticEntry('', (), 'Not evaluated', 'not_evaluated', '')
    try:
        selected = resolve_edges(params.edges, body, lineage)
    except ValueError as error:
        combined = _error_entry(error, 'edge_resolution').named('Combined selection', ())
        rows = []
        for i, ref in enumerate(params.edges):
            checkpoint()
            try:
                edge, = resolve_edges((ref,), body, lineage)
            except ValueError as failure:
                entry = _error_entry(failure, 'edge_resolution').named(f'Edge {i+1}', (), edge_description(ref))
            else:
                entry = pending.named(f'Edge {i+1}', (edge,), _edge_detail(edge, i, params, lineage))
            rows.append(entry)
        return TreatmentDiagnosis(combined, tuple(rows), (), (), ())

    registration_errors = {}
    try:
        groups = required_contours(params, body, lineage)
    except ValueError as error:
        combined = _error_entry(error, 'contour_configuration')
        # A combined configuration conflict must not turn each edge into a
        # builder failure. Discover native partitions using individually requested modes.
        groups = []
        for i in range(min(len(selected), 12)):
            checkpoint()
            try:
                for group in required_contours(_subset(params, [i]), body, lineage):
                    if not any(shape_index(group[0], previous) is not None for previous in groups):
                        groups.append(group)
            except ValueError as registration_error:
                registration_errors[i] = _error_entry(registration_error, 'contour_registration')
        inferred = True
    else:
        combined = None
        inferred = False

    covered = tuple(e for group in groups for e in group)
    additional = tuple(e for e in covered if shape_index(e, selected) is None)
    expansion = DiagnosticEntry('', (), 'Additional contour required', 'contour_selection',
                                'An individual Build was not attempted on a partial native contour.')
    if combined is None:
        if additional:
            combined = replace(expansion, detail=f'{len(additional)} additional edges require explicit selection.')
        else:
            checkpoint()
            combined = _build(params, body, lineage, identifier)
    combined = combined.named('Combined selection', selected)
    rows = [pending.named(f'Edge {i+1}', (e,), _edge_detail(e, i, params, lineage)) for i, e in enumerate(selected)]
    for i, error in registration_errors.items():
        rows[i] = error.named(rows[i].name, rows[i].edges, rows[i].detail)
    contours = []
    for number, group in enumerate(groups, 1):
        checkpoint()
        indices = [i for i, e in enumerate(selected) if shape_index(e, group) is not None]
        extra = len(group) - len(indices)
        caption = (f'Selected edges: {", ".join(str(i+1) for i in indices)}. '
                   f'Native contour: {len(group)} edges; {extra} additional.')
        if len(groups) == 1 and not extra and not inferred:
            result = combined
        elif limit <= 0:
            result = replace(pending, detail='Additional construction trial limit reached.')
        else:
            try:
                part = _contour_parameters(params, group, selected, lineage)
            except ValueError as error:
                result = _error_entry(error, 'reference_resolution')
            else:
                limit -= 1
                result = _build(part, body, lineage, identifier)
        contours.append(result.named(f'Contour {number}', group, caption))
        for index in indices:
            item = expansion if len(group) > 1 else result
            detail = rows[index].detail + f'\nContour {number}: this edge requires {len(group)-1} other edges.'
            rows[index] = item.named(f'Edge {index+1}', (selected[index],), detail)
    return TreatmentDiagnosis(combined, tuple(rows), tuple(contours), additional,
                              () if inferred else covered)
