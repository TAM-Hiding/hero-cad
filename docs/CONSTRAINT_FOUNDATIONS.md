# Findings for driving dimensions and constraints

This sprint adds exact placement and independent copies, **not** persistent
relationships or a constraint solver. Existing entity/feature UUIDs and local
parameters remain the authoritative design representation.

| Existing concept | Reuse in a dedicated dimensioning sprint |
| --- | --- |
| Immutable entity UUIDs | Refer to a line endpoint, circle center/radius, arc or compound entity without storing display-cell indices. |
| Sketch-local U/V frame | Solve internal relationships in one authoritative plane; transform only for evaluation/display. |
| Typed parameters and validation | Apply a complete solved parameter set atomically through existing document candidates. |
| Analytic transient snap provenance | Suggest a relationship, then explicitly create a separately persisted constraint if requested. |
| Semantic support-face dependency | Continue moving a whole attached sketch with its support independently of internal constraints. |
| Persistent region references | Reevaluate regions after a solve and retain conservative unresolved behavior for ambiguous/disappeared cells. |
| Fresh copy UUIDs | Remap future internal copied constraints through an explicit old→new map; never accidentally retain source links. |
| One add_entities transaction | Keep batch creation/solve, Undo/Redo and display publication indivisible. |

Acquisition's edge index is ephemeral and may be invalid after regeneration. A
future external dimension requires a validated semantic boundary/reference and
recoverable failure policy before it can become associative. Do not persist the
current `ReferenceLine.edge_index` or a viewport triangle ID as a constraint.

Practical first objectives should be locating a circle center from two eligible
straight edges, center-to-center offsets, radius/diameter and line length, with
explicit horizontal/vertical/perpendicular/parallel relationships. Distinguish
driving dimensions from measurements and show an intentional constrained state.
An ordinary snap glyph in this sprint promises exact initial placement only.

Keep future relationship IDs separate from entity IDs; identify the relevant
sub-element and local orientation explicitly. Validate missing endpoints, duplicate
relationships, conflicting dimensions, degrees of freedom and non-finite solutions
before publication. A failed solve must preserve the prior document rather than
partially move geometry. Avoid coupling solving to hover, pixels or camera state.

Rectangle/Slot are compound parameter entities, not independent permanent lines
and arcs. A constraint design must decide which internal dimensions/anchors they
expose without destructively expanding them. An Arc uses center/radius/start/sweep;
preserve meaningful signed sweep and avoid silently changing its branch.

No solver dependency, native constraint schema, implicit association, projection,
pattern or comprehensive naming redesign is introduced by this preparation.
