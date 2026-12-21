# Sketch foundations and operator acceptance

PR #58 builds on PR #57 at `8c7fab8c06a01a6e3cee7c92fd9dc9301ab4bf91`.
Use an existing locked Python 3.12 Linux checkout with local work saved.

```bash
cd ~/Desktop/hero-cad
git fetch origin
git switch feature/sketch-foundations-path-slot
git pull --ff-only origin feature/sketch-foundations-path-slot
source .venv/bin/activate
python -m pip install --no-deps -e .
hero-cad
```

The original locked environment already supplies NumPy and Open CASCADE.
No extra packages, services or network access are needed while modeling.

## Workstation check in 10–15 minutes

1. **Selection, 3 minutes.** Open the [stress housing](../artifacts/sketch-foundations/selection-housing.hcad).
   Use Top view and Edges Only. Double-click the rightmost top arc. Verify 48
   edges and no bore rims. Cycle to the adjacent wall and back. Shift-click
   individual segments, clear and repeat. Watch for delayed highlights and
   long pauses. Check Diagnose cancellation and inspect any proposed tangent
   expansion before accepting it. Try the same operation on a copy of your
   detailed model. The original failing model was unavailable here.
2. **Dimensions, 4 minutes.** Open the [inspection cover](../artifacts/sketch-foundations/inspection-cover.hcad).
   In its first sketch, double-click the left 10 mm bore offset and set 12.
   Both centers should shift 2 mm and the plate should stay put. Change cover
   width from 112 to 116 and confirm the recesses survive. Undo and Redo.
   In a new sketch draw a rectangle and a circle. Choose Dimension, click
   the center, then one rectangle edge, then empty space. Type the signed
   normal distance and press Enter. Repeat on a perpendicular edge. Check
   High Vis, REF measurements, a conflicting Fix and staged cancellation.
3. **Path Slot, 4 minutes.** Follow the [four three-point arcs](../artifacts/sketch-foundations/README.md#reconstruct-the-spiral-by-hand).
   In Select, double-click one arc, then choose Path Slot. Move to preview,
   try Escape, restart, press Tab and enter 3 mm full width. Confirm the
   centerline becomes construction geometry. Extrude the enclosed region.
   In the cover's recess sketch, select a retained arc, choose Path Slot and
   change width to 4. Check the blind cut and Undo.
4. **Round trip, 2 minutes.** Save As a new .hcad, reopen, edit a label,
   and export only the cover. Check that the mounting plate stays excluded.
   Verify the popup, Tool Island and normal orbit/pan controls on the laptop.

## Decisions and limits

- [Dimensions](DIMENSION_TOOL.md) explicitly drive local sketch parameters.
  [The bounded solver](SKETCH_RELATIONSHIPS.md) moves the first pick relative
  to the second. A fixed construction snapshot provides a local solid-edge datum.
  No automatic link to a picked solid edge is created. A free point remains free
  until explicitly anchored. Snap inference alone changes initial placement.
- [Path Slot](PATH_SLOT.md) keeps line and arc sources editable. Full width and
  cap edits rebuild exact boundaries. Remove the slot before deleting a source.
  Missing anchors, incomplete copies, cycles and impossible offsets are rejected.
- Native version 22 is emitted for relationship or Path Slot records. Existing
  files without these records follow the previous version selection rules.
  Complete copies remap entity, slot and relationship identifiers together.
  Failed solves and invalid chains never replace the current sketch.
- [Selection measurements](SELECTION_RESPONSIVENESS.md) cover real event
  dispatch on generic fixtures. Cancellation takes effect between native
  diagnosis trials. A running kernel call must return first.
- Physical Ubuntu/NVIDIA response, visual readability and operator acceptance
  remain open. See [validation](../VALIDATION.md) and [integration](STACK_INTEGRATION.md).

## Backlog retained

Hole and pattern tools, mirror, general sketch Offset, spline paths, projection,
broader constraint solving, partial-length edge treatment, complex corners and
per-edge overrides remain future work. Also deferred are compound-angle planes,
face push/pull, independent body duplication, grouped movement, additional direct
manipulation, advanced surfacing, lofts and sculpting. Scanning remains parked.
