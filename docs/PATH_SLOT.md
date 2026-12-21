# Path Slot

A Path Slot turns an open chain of sketch lines and circular arcs into a closed,
centered profile. Its full width is measured perpendicular to the path. A 3 mm
width places the two sides 1.5 mm from the source.

1. Draw a line, Center Arc, Three-Point Arc, or several joined segments in the
   same sketch. Acquire the previous endpoint exactly when starting each segment.
2. Switch to Select and double-click a path segment to collect the connected
   chain. For a branch, Shift-select the intended route explicitly.
3. Choose **Path Slot…** in the sketch toolbar or Model menu. Inspect the live
   outline and the notice that Apply converts the selected path to construction
   geometry. Check any profiles that previously depended on those segments.
4. Move the pointer away from the path and click, or drag and release to set the
   width. Alternatively press Tab, enter the **full width** in mm and press Enter.
   Choose rounded or flat end caps before committing. Escape or right-click
   cancels the preview.
5. Select inside the resulting outline and use the ordinary Extrude workflow.
   For a recess, select Cut and set a depth into the plate.
6. To edit the width or end caps, select any retained centerline segment and
   choose **Path Slot…** again. Remove Slot leaves the construction path in place.
   To use it as an ordinary boundary again, toggle construction explicitly.

For an S curve, use Three-Point Arc to draw from (0, 0) to (10, 0) through
(5, 5), then from (10, 0) to (20, 0) through (15, -5). Try a full width of
2 mm and rounded caps. The two centerline radii are 5 mm, and the sides have
radii of 4 mm and 6 mm. The straight-line distance between the two cap centers
is still 20 mm.

## Geometry and persistence

The native record stores a slot UUID, source UUIDs, full width, cap and corner
policy. Each source remains an editable construction curve in the same sketch.
An edit must leave the chain usable. For example, changing just one radius in a
chain may disconnect its endpoints. Invalid changes are rejected before
publication. Remove the slot before deleting its source or changing the path
membership. Width and cap edits regenerate the profile using the same slot UUID.

The endpoint graph uses the existing absolute 0.0000001 mm connectivity
tolerance. Starting at a deterministic terminal, the evaluator reverses source
traversal as needed and offsets straight lines along their local normal. Circular
arcs retain their centers and signed sweeps with radii adjusted by half the
width. Outer corners receive exact circular joins, and inner corners trim to a
unique intersection of the finite offset segments. Tangent segments meet
directly. The generated curves form a closed OCCT wire, checked as a planar face.
The same wire enters the sketch arrangement for independent and intersected
regions. Display sampling has no effect on the profile.

Path Slot supports one open, unbranched chain of 1–64 segments per slot. A
centerline can belong to only one slot. Closed loops, splines, one-sided offsets,
miter and bevel joins are deferred. Cusps, tight radii, self-intersecting
boundaries, ambiguous inner trims and consumed corner segments require a change
to the width or source path. No automatic gap closure or width reduction occurs.
