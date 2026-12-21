# Driving relationships in local sketch coordinates

Choose **Dimension** and select the geometry to move first. For a two-anchor
relationship, the next pick is the datum. Choose the relationship, click empty
space for the label, enter millimetres where applicable and apply. Double-click
a label to change its value. **Remove / release** leaves geometry at its last
solved position. A reference-only dimension measures its anchors again when
drawn. Only explicit driving dimensions or relationships move geometry.

## Locating a hole

1. Pick the circle and the bottom edge of an ordinary rectangle. Set **Signed
   normal** to 10 mm and place the label.
2. Repeat with that circle and the left edge, entering 12 mm. The center is now
   12 mm from the left and 10 mm from the bottom. These signs apply to the
   rectangle's stored counterclockwise boundary, even on a rotated sketch.
3. Select the circle alone to drive its diameter. To repeat a spacing, select a
   second circle first and the first circle second. Use Horizontal (U) for
   center spacing, then Vertical (V) with a value of zero for a common row.
4. Change a driving value. A downstream dimension follows its source. A datum
   can itself be free to move. Fix its points if its position must remain
   stationary when editing upstream geometry.

Normal distance uses the infinite support of the directed line. Positive lies
to the left when walking from start to end, and negative lies to the right.
Reversing a line reverses that sign convention. U and V are signed first point
minus datum point in local coordinates. Camera orientation has no effect.

| Target | Supported geometry |
| --- | --- |
| Line | Length, horizontal, vertical, parallel, perpendicular, start/end point |
| Circle | Radius or diameter, center point |
| Circular arc | Radius, center and endpoint coordinates, unchanged start angle and signed sweep |
| Rectangle | Width, height, center and four corners, four directed datum edges |
| Ordinary slot | Full width, center spacing and both center points |

Point rules include fix, coincidence, signed U/V and normal distance. Two
different points of the same line can also define signed U/V components.
A solid snap has no persisted semantic edge identity in this layer. For a fixed
local datum, draw a construction line snapped to its endpoints and fix both ends.
This snapshot stays local to the sketch and will not follow later solid edge
edits. The existing sketch support still controls the entire plane.

## Evaluation limits and data integrity

Each record has a UUID, ordered entity UUIDs and sub-elements, typed relationship,
value, driving flag and absolute local annotation point. A fixed point also
records its local coordinates. Partial copies and deletion of a referenced
anchor are refused. Copy the entire related group to remap every internal ID
and translate fixed coordinates and annotations. Release a link before copying
an individual member.

The dependency graph is directed. Evaluation visits datums before dependents,
independently of creation order. Cycles are rejected. Size changes use the
entity's own dimensions. Position uses a small linear system with two unknowns
for translation or four for line start and displacement. NumPy, already in
the locked environment, supplies singular value decomposition. Intersect the
allowed displacement space with a prescribed length circle when applicable.
Prefer the existing direction and retain the start of a line where possible.
The linear residual limit is 1e-8 mm. Reject inconsistent, redundant, unstable
and degenerate combinations before document publication. Each sketch supports
at most 4,096 records and each target at most 16 driving relationships.

The status counts free parameters under this directional model across the
sketch. A circle fixed at its center with a driven radius has no free parameters.
Compound angles, arc start and sweep remain independent inputs, so a compound
may remain under-constrained. The solver does not infer a missing radius,
rotation, width or sweep from multiple point anchors. It rejects such redundant
or inconsistent position equations. Edit the named size or angle directly and
use independent placement rules. Editing an individual curve in a closed path
must still yield valid geometry. Snaps never add implicit endpoint constraints.
