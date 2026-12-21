# Driving sketch dimensions

In an active sketch, choose **Dimension** on the sketch toolbar or in the Model
menu. The modeless panel stays open while you select geometry. The status above
the controls reports the remaining local parameter freedoms for the whole sketch.
A free datum can still move, even if the dimensions relative to it are satisfied.

1. Click the point or curve to change. Hover identifies the proposed anchor.
   Pick the middle of a line for length or direction, its end for a point, or
   a circle's rim or center for diameter, radius or a center anchor. A rectangle
   side suggests width or height. Slots expose full width and center spacing.
2. For a distance or relationship to another entity, click the datum second.
   Use a line or rectangle side for a normal distance, two points for signed
   U/V distances or coincidence, and two straight lines for parallel or
   perpendicular. A rectangle side can be the direction datum. The first line
   is the one that moves. Single straight lines also offer Horizontal and Vertical.
3. Choose the relationship in the panel. Click empty space to place the label,
   then enter the value in millimetres and press Enter or **Apply**. For a
   relationship without a numeric value, use **Apply**. Each accepted dimension
   is one Undo step. **Reference only** makes a measurement marked REF, which
   follows subsequent edits without driving geometry.
4. Double-click a label in Select or choose the stored entry in Dimension.
   Edit its value, click elsewhere to reposition its label, or use
   **Remove / release**. To fix a point, pick it and choose **Fix point**.
   Remove the fix to release the anchor. Remove dependent dimensions before
   deleting their geometry. To copy constrained items, include all their datums.
5. Right-click or press Escape to discard unfinished picks and entry. Repeat
   while idle to leave Dimension. Switching drawing tools also discards the draft.

## Locating a bore

Draw a rectangle and a circle inside it. Pick the circle center, then click
the middle of the bottom edge. Keep **Signed normal** selected and place the
label. Enter the desired distance. Start Dimension again, pick the same center
and the left edge, and enter the second distance. Pick the circle alone to
set the diameter. Both offsets remain editable independently.

A normal distance is positive on the left of the directed edge, viewed in local
U/V. Rectangle sides follow the perimeter counterclockwise, so inside offsets
are positive. Keep the proposed sign to stay on the current side of a sketch
line. A U or V offset is the first point's coordinate minus the second's.
The panel reports conflicting, redundant and unsupported combinations. Failed
edits leave the prior valid model in place.

The tool uses local sketch entities. A solid edge picked in the viewport has
no guaranteed persistent edge identity in this workflow. For a **fixed local
snapshot**, draw a construction line snapped to the edge endpoints, then use
Fix point on each end separately. The line does not follow later solid-edge
changes. A sketch's support plane still follows its existing attachment rules.
Snap indicators on their own create no constraint.

