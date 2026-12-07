"""Non-mutating inspection of current native edges, including unnameable ones."""
from dataclasses import dataclass

from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopoDS import TopoDS
from hero_cad.chamfers import (
    EdgeReference, _edge_candidates, edge_reference, adjacent_faces, required_contour_edges,
)
from hero_cad.face_history import subshapes
from hero_cad.features import ChamferParameters, FilletParameters


@dataclass(frozen=True)
class EdgeDiagnosis:
    edge: object
    owner: str | None
    curve: str
    adjacent_count: int | None
    reference: EdgeReference | None
    reason: str = ''
    orientation_note: str = ''

    @property
    def eligible(self):
        return self.reference is not None


@dataclass(frozen=True)
class SelectionDiagnosis:
    rows: tuple
    additional_edges: tuple = ()
    contour_note: str = ''


def diagnose_edges(doc, edges, *, contour=False, kind='chamfer'):
    body_edges = {owner: subshapes(doc.solid_shapes[owner], TopAbs_EDGE)
                  for owner in doc.active_body_ids}
    indexes, rows = {}, []
    for edge in edges:
        matches = [owner for owner, candidates in body_edges.items()
                   if any(edge.IsSame(candidate) for candidate in candidates)]
        native = TopoDS.Edge_s(edge)
        curve = ('collapsed pole' if BRep_Tool.Degenerated_s(native) else
                 BRepAdaptor_Curve(native).GetType().name.removeprefix('GeomAbs_'))
        if len(matches) != 1:
            reason = ('Stale selection: this edge is absent from the current solid bodies' if not matches
                      else 'Ambiguous ownership: the edge belongs to multiple current bodies')
            rows.append(EdgeDiagnosis(edge, None, curve, None, None, reason))
            continue
        owner = matches[0]
        lineage = doc.treatment_lineage(owner)
        adjacent = adjacent_faces(edge, lineage)
        try:
            ref = edge_reference(edge, lineage)
            if owner not in indexes:
                indexes[owner] = _edge_candidates(doc.solid_shapes[owner], lineage)[0]
            if len(indexes[owner].get(ref, ())) != 1:
                raise ValueError('Ambiguous persistent reference: several current edges match this witness')
        except ValueError as error:
            rows.append(EdgeDiagnosis(edge, owner, curve, len(adjacent), None, str(error)))
            continue
        orientation = ('Both adjacent faces share the same ancestry; asymmetric reference-face '
                       'orientation is unresolved' if ref.neighbors[0] == ref.neighbors[1] else '')
        rows.append(EdgeDiagnosis(edge, owner, ref.curve_type, len(adjacent), ref, '', orientation))
    rows = tuple(rows)
    if not contour or not rows:
        return SelectionDiagnosis(rows)
    if any(not row.eligible for row in rows):
        return SelectionDiagnosis(rows, contour_note='Contour requires an eligible selection.')
    if len({row.owner for row in rows}) != 1:
        return SelectionDiagnosis(rows, contour_note='Select edges on one current solid body.')
    owner = rows[0].owner
    params_type = FilletParameters if kind == 'fillet' else ChamferParameters
    try:
        params = params_type(owner, tuple(row.reference for row in rows))
        covered = required_contour_edges(params, doc.solid_shapes[owner], doc.treatment_lineage(owner))
    except ValueError as error:
        return SelectionDiagnosis(rows, contour_note=str(error))
    additional = tuple(e for e in covered if not any(e.IsSame(chosen) for chosen in edges))
    return SelectionDiagnosis(rows, additional, f'{len(additional)} additional native contour edges required.')


def geometry_description(edge, lineage):
    """Describe native adjacency and length independently of Build success."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.TopExp import TopExp_Explorer
    native = TopoDS.Edge_s(edge)
    properties = GProp_GProps()
    BRepGProp.LinearProperties_s(native, properties)
    faces = adjacent_faces(native, lineage)
    uses = 0
    for face, _ in faces:
        explorer = TopExp_Explorer(face, TopAbs_EDGE)
        while explorer.More():
            if native.IsSame(explorer.Current()):
                uses += 1
            explorer.Next()
    surfaces = ', '.join(BRepAdaptor_Surface(face).GetType().name.removeprefix('GeomAbs_')
                         for face, _ in faces) or 'none identified'
    if BRep_Tool.Degenerated_s(native):
        adjacency = 'degenerate'
    elif len(faces) == uses == 2:
        adjacency = 'two-sided manifold edge'
    elif len(faces) == 1 and uses == 2 and BRep_Tool.IsClosed_s(native, faces[0][0]):
        adjacency = 'seam on one face'
    elif uses == 1:
        adjacency = 'open boundary'
    else:
        adjacency = 'non-manifold or unresolved adjacency'
    curve = ('collapsed pole' if BRep_Tool.Degenerated_s(native) else
             BRepAdaptor_Curve(native).GetType().name.removeprefix('GeomAbs_'))
    return (f'Native {curve} · length {properties.Mass():.9g} mm. '
            f'Adjacent faces: {surfaces}. {adjacency} ({uses} native uses).')
