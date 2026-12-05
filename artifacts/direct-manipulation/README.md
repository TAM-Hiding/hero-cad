# Mechanical positions acceptance model

Software acceptance geometry; not a validated mechanical assembly design.

Open `mechanical-positions.hcad`. Four named, independently selectable bodies:

| Part | Dimensions, mm |
| --- | --- |
| Base Plate | 70×50, Symmetric total thickness 4 (Z −2…2) |
| Left / Right Bearing Support | Centers X=±20, Y=0; radii 7/3; Two Sides +10/−4 from Z=10 |
| Sliding Carriage | 16×8, One Side 10 from Z=4 |

The two supports are outputs of one disconnected-profile New Body extrusion.
Select Sliding Carriage and Move / Rotate to inspect Installed, Disengaged,
Maximum travel and Service position. The latter includes +30 mm axial movement
and +30° Z rotation. Recall acts immediately and is Undoable; pending manual
movement requires Apply. One Add control creates further positions.

`validation.json` contains exact dimensions, body IDs, analytical volumes,
24 repeated recalls, Undo/Redo and measured return-position drift. Combined STEP
and four individual Fine STL files passed the existing manufacturing validation.
The current exported pose is Installed. Recalling another pose before exporting
changes the exported placement.

`performance/` contains three-sample before/after records for a separate
47-sketch, three-simple-body fixture. Read its environment and summary caveats;
these are shared-host software-GL samples, not NVIDIA workstation benchmarks.
Initial neutral activation performs no default Boolean evaluation, while measured
synchronous UI/explicit-preview times increased. Raw inclusive phases are kept.

See [workflow, installation and the operator checklist](../../docs/DIRECT_MANIPULATION.md).
