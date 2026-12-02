"""Conservative analytic OCCT operations: one connected solid, explicit inputs."""
from itertools import product
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse, BRepAlgoAPI_Cut, BRepAlgoAPI_Common
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from hero_cad.geometry import volume


from hero_cad.perf import timed

class OperationError(ValueError):
    def __init__(self, message, *, stage=None):
        self.stage = stage  # Transient evaluation diagnostic, never serialized.
        super().__init__(message)


def bounds(shape):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    b = box.Get()
    return b[0],b[3],b[1],b[4],b[2],b[5]


@timed('kernel.boolean.run')
def run(operator, a, b, *, with_history=False):
    builder = operator()
    from OCP.TopTools import TopTools_ListOfShape
    arguments, tools = TopTools_ListOfShape(), TopTools_ListOfShape()
    arguments.Append(a)
    tools.Append(b)
    builder.SetArguments(arguments)
    builder.SetTools(tools)
    builder.SetNonDestructive(True)
    builder.SetRunParallel(False)
    builder.Build()
    if not builder.IsDone() or builder.Shape().IsNull():
        raise OperationError('OCCT Boolean operation failed')
    return builder if with_history else builder.Shape()


def one_solid(shape):
    ex, solids = TopExp_Explorer(shape, TopAbs_SOLID), []
    while ex.More():
        solids.append(TopoDS.Solid_s(ex.Current()))
        ex.Next()
    if len(solids) != 1 or not BRepCheck_Analyzer(shape).IsValid() or volume(shape) <= 1e-15:
        raise OperationError('Operation must produce one valid connected positive-volume solid')
    return solids[0]


@timed('kernel.boolean.combine')
def combine(operation, target, tools, *, lineages=None):
    result, pending = target,list(tools)
    # Optional face ancestry travels through the very same OCCT builders that
    # produce the accepted solid, including each step of a multi-tool Join.
    ancestry = lineages[0] if lineages is not None else None
    pending_ancestry = list(lineages[1:]) if lineages is not None else None
    while pending:
        chosen = None
        for i, tool in enumerate(pending):
            if operation == 'join':
                # Face contact has zero intersection volume. The fuse itself
                # decides connectivity/manifold validity, not an overlap proxy.
                candidate = run(BRepAlgoAPI_Fuse, result, tool, with_history=True)
                try:
                    accepted = one_solid(candidate.Shape())
                except OperationError:
                    continue  # A later tool may bridge this disconnected input.
                builder, chosen = candidate, i
                break
            overlap = run(BRepAlgoAPI_Common, result, tool)
            if volume(overlap) > max(1e-15, min(volume(result), volume(tool))*1e-10):
                builder = run({'cut': BRepAlgoAPI_Cut, 'intersect': BRepAlgoAPI_Common}[operation],
                              result, tool, with_history=True)
                accepted, chosen = one_solid(builder.Shape()), i
            break
        if chosen is None:
            raise OperationError('Bodies require volume overlap or valid face contact for Join; operation must produce one valid connected solid')
        pending.pop(chosen)
        result = accepted
        if ancestry is not None:
            from hero_cad.face_history import propagate
            ancestry = propagate(builder, result, (*ancestry, *pending_ancestry.pop(chosen)))
    return (result, ancestry) if lineages is not None else result


def through_distance(frame, target, direction):
    b = bounds(target)
    axis = tuple(direction*n for n in frame.normal)
    depths = [sum((p[i]-frame.origin[i])*axis[i] for i in range(3))
              for p in product(*[(b[2*i],b[2*i+1]) for i in range(3)])]
    if max(depths) <= 1e-7:
        raise OperationError('Through All direction does not enter the target; reverse Direction')
    return direction*(max(depths)+max(max(depths)-min(depths),1)*1e-5)
