"""Transient IsSame indexes scoped to one evaluated set of current solid bodies."""
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp
from OCP.TopTools import TopTools_IndexedMapOfShape
from OCP.TopoDS import TopoDS

from hero_cad.booleans import OperationError
from hero_cad.perf import timed


def shape_map(body, kind):
    mapping = TopTools_IndexedMapOfShape()
    TopExp.MapShapes_s(body, kind, mapping)
    return mapping


class IndexedLineage(tuple):
    """Preserve ordered lineage iteration and index unique face occurrences per edge."""

    def __init__(self, rows):
        self.keys = TopTools_IndexedMapOfShape()
        self.neighbors = {}
        for face, tokens in self:
            pair = TopoDS.Face_s(face), tuple(sorted(tokens))
            edges = shape_map(face, TopAbs_EDGE)
            for index in range(1, edges.Extent() + 1):
                key = self.keys.Add(edges.FindKey(index))
                self.neighbors.setdefault(key, []).append(pair)

    def adjacent(self, edge):
        return tuple(self.neighbors.get(self.keys.FindIndex(edge), ()))


class SelectionTopology:
    """Hold one revision only. No ordinal escapes into a persistent reference."""

    def __init__(self, document):
        self.bodies = {i: (document.solid_shapes[i], document.face_lineages[i])
                       for i in document.active_body_ids}
        self.maps = {}
        self.witnesses = {}

    def current(self, document):
        return (self.bodies.keys() == document.active_body_ids and
                all(document.solid_shapes[i] is body and document.face_lineages[i] is history
                    for i, (body, history) in self.bodies.items()))

    def owners(self, shape, kind):
        if kind not in self.maps:
            self.maps[kind] = {i: shape_map(body, kind) for i, (body, _) in self.bodies.items()}
        return tuple(i for i, mapping in self.maps[kind].items() if mapping.Contains(shape))

    @timed('selection.index_witnesses')
    def _index(self, target, lineage):
        from hero_cad.chamfers import edge_reference
        mapping = self.maps[TopAbs_EDGE][target]
        rows, duplicates, seen = {}, set(), set()
        for index in range(1, mapping.Extent() + 1):
            edge = TopoDS.Edge_s(mapping.FindKey(index))
            try:
                ref = edge_reference(edge, lineage)
            except OperationError as error:
                rows[index] = str(error)
                continue
            if ref in seen:
                duplicates.add(ref)
            seen.add(ref)
            rows[index] = ref
        return rows, duplicates

    def reference(self, target, edge, lineage):
        # Current picks always have an exact native witness. Count all matches
        # in this body, including hidden edges. Transport of historical edges
        # remains the responsibility of chamfers.resolve_edges.
        if target not in self.witnesses:
            self.witnesses[target] = self._index(target, lineage)
        rows, duplicates = self.witnesses[target]
        ref = rows[self.maps[TopAbs_EDGE][target].FindIndex(edge)]
        if isinstance(ref, str):
            raise OperationError(ref)
        if ref in duplicates:
            raise OperationError('Unresolved chamfer edge: ambiguous; automatic edge substitution refused')
        return ref
