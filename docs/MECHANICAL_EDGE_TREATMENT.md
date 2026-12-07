# Chamfers and fillets

Choose **Model → Chamfer** or **Fillet** with one or more edges selected on the
same current solid. Straight segments, full circles and circular arcs have exact
persistent edge witnesses. Chamfer and Fillet are also available from an edge's
context menu and the customizable HERO Tool Island.

| Mode | Numerical input | Orientation |
| --- | --- | --- |
| Equal distance | One setback in mm | Equal setbacks on the adjacent faces |
| Two distances | Distance A and Distance B in mm | A is measured on the chosen face. Flip assigns B to that face. |
| Distance and angle | A setback in mm and an angle strictly between 0° and 90° | The setback lies on the reference face. The angle is between that face and the bevel in a cross-section normal to the edge. Flip exchanges the faces. |
| Fillet | A constant radius in mm | The intersecting surfaces determine the convex or concave rounding. |

At a right angle, a 3 mm setback and a 30° angle produce a 1.73205 mm setback
on the other face. The angle convention also applies on an eligible curved
edge in its local normal section.

Choose a common adjacent face for a perimeter. The face outline and label
identify its role in the viewport. **Assign a face to each edge** allows
individual orientation on a multi-edge selection, including faces without one
common side. A native tangent contour must support consistent side assignment.
Both dimensions and face ancestry travel with the feature through native
reopen. Missing or ambiguous references produce an unresolved feature.
Native format 21 stores fillets and oriented chamfers. Older supported documents
can still be read. Use this version or later to reopen files that use the new
records.

## Acquiring and inspecting edges

- Shift-click individual edges to add or remove them. **Select Tangent Chain**
  follows smoothly connected eligible segments up to an unambiguous end.
- **Select Connected Chain** presents the next eligible neighbours, including
  sharp corners. Hover over a choice to inspect it and click to add it. Repeat
  to extend through the next junction.
- Right-click a face and open **Select Face Perimeter**. Choose **Entire
  perimeter**, **Exterior boundary only**, or **Interior boundaries only**.
  A planar face with a slot and a separate hole can contribute multiple inner
  wires. A seam on a cylindrical face is a parameterization detail and is
  excluded. **Select All Eligible Body Edges** operates on the chosen body.
  Inspect and change the resulting set before starting the treatment.
- Changing a dimension or mode schedules an operation-only exact preview.
  Orbit to inspect its mechanical boundaries. Apply validates and publishes
  the feature through the ordinary document transaction. Cancel dismisses the
  preview. Open **Edit Operation** on the history feature to adjust its dimensions.
- **Diagnose selection** checks for a required expanded native contour. Review
  the highlighted additional edges and choose **Accept highlighted contour**
  to include them. Diagnosis reports the combined selection, individual edges and native contours.
  Select a row to highlight it. HERO evaluates up to 12 additional coherent
  groups and identifies unevaluated rows. **Test smaller dimensions** checks half
  and one tenth of the requested linear dimensions where supported. The angle
  and selected sides stay fixed. Only the original panel inputs can be applied.
  See the [reliability audit and workstation checklist](EDGE_TREATMENT_AUDIT.md).

## Selecting boundaries and termination faces in the viewport

| Gesture or command | Result |
| --- | --- |
| Single-click an edge | Select that edge. Shift-click toggles individual edges. |
| Double-click an edge | Select the mechanical loop containing it on an adjacent face. The face facing the camera has priority. Double-click the same edge again to cycle through distinct adjacent loops. |
| Right-click an edge → Select Coplanar Loop | Choose a world-parallel plane passing through the edge or an adjacent planar face's orientation. A closed, unbranched component of straight segments and circular arcs is selected. An open path, ambiguous branch or unsupported continuation leaves the selection intact. |
| Model → Diagnose Selected Edges… | Inspect the body, native curve, adjacent face count, persistent reference and required tangent expansion before activating a treatment. Select a row to highlight that edge. |
| Right-click a face → Select Face Perimeter | Select the requested complete exterior, interior or combined boundary. A mixed selection opens diagnostics. **Select eligible edges only** explicitly removes rejected edges. |

On a cylinder, double-clicking one rim selects that end. The explicit full-wall
perimeter includes both ends. On a plate with holes, double-clicking a hole rim
does not include the outer boundary. The loop follows the model when it rotates.

For a **To Face** extrusion, select the profile(s), open Extrude, choose
the operation and set the extent to **To Face**. Hover highlights an eligible
surface. Click it to set the termination and inspect the preview. **Faces behind…**
or Alt-click lists intersections along the cursor ray so you can choose an
interior face. **Change target**, **Clear** and the dropdown operate on the same
reference. Escape or a plain right-click ends picking. The next cancellation
closes the operation. When editing an earlier extrusion, picking displays
the inputs available at that feature. The confirmed face remains highlighted
during preview. The profile plane and chosen extrusion direction are preserved.

Planar, cylindrical and spherical termination surfaces still require a unique
supported reference and valid coverage in the chosen direction. An ambiguous
or unsupported face may be visible and pickable for other operations.
A smaller treated edge can also become unresolved if an upstream change alters
the trim that identifies it. Diagnose the current selection before reselecting.

## Desktop checks for the supplemental corrections

1. **Save and Save As.** Start with an empty document. Extrude two disjoint
   circular profiles as separate bodies, name them and hide one. Save twice,
   Save As, and reopen. Compare body names, count, volume and visibility.
   On a copy with an independent legacy box, delete the box, save and reopen.
   A stored intentional box remains part of the document until you delete it.
2. **Complex edges.** On the affected model, select the edge that previously
   disabled Chamfer. Inspect **Diagnose Selected Edges…**. Try an equal
   chamfer, a two-distance preview and a fillet. On a mixed perimeter, inspect
   the rejected segments before deciding which to remove.
3. **Boundary gestures.** Face a box from the front and double-click a front
   edge twice. Inspect each highlighted loop. Repeat on a rotated body, a
   cylindrical rim and the obround pocket. Try Shift-click and right-click
   after the gesture.
4. **Floating panels.** Narrow a panel with a long named target, then trigger
   a long error. Scroll the parameters through the last line and use the fixed
   footer. Repeat on Extrude, Chamfer, Fillet, Revolve, Shell, Split by Sketch
   and Move/Rotate.
5. **Viewport termination.** Try a planar Cut and a Join to an inner spherical
   surface. Use **Faces behind…** to choose the far face. Change it, orbit,
   cancel picking, and inspect the retained target. Apply and reopen the feature
   to check its historical inputs.

The original save defect was in desktop property handling. Save applied hidden
default box dimensions and created a 40 × 30 × 20 mm box before serialization.
A seed-free 507.18 mm³ fixture now retains its volume through Save, Save As,
native reopen and manufacturing export. The correction preserves existing
boxes, including any already saved in older files.

A separate Boolean-cut, chamfered fixture had a real two-face manifold edge
next to an unnamed triangular corner patch. A unique body-scoped reference
to the analytically trimmed face now supports treatment at that corner. The
operator's original complex model was unavailable for this reproduction.

## Observed geometry and failure boundaries

On baseline PR #56 at `e6eec6e`, 113 existing chamfer, circular, multi-edge
and semantic-reference tests passed. An independent raw OCCT test used a
40 × 30 × 5 mm base with a joined, 10 mm tall obround fin. Its 1 mm end radii
meet straight flanks. On its *complete* four-edge upper rim, distances of 0.5,
0.9, 0.99 and 0.999 mm produced valid solids. At 1.0, 1.001 and 1.2 mm the
native builder reported completion and one solid, but exact topology validation
failed. The 1.0 mm result even had a larger volume than the 0.999 mm result.
These cases establish the result-validation stage for this fixture. They do
not establish the failure cause of an operator's separate bayonet model.
See the [raw probe](../artifacts/mechanical-edge-treatment/baseline-slot-probe.json).

A separate two-bore enclosure exposed a reproducible reference-acquisition
failure. Two R4 through-bores in a 60 × 32 × 18 mm block were followed by a
1.5 mm inward Shell. The two upper circular edges are native manifold
boundaries. PR #56 could not identify the two adjacent faces because the bore
walls shared a cylindrical support classification. The current version
distinguishes the trimmed faces, resolves both circles, and applies a 0.35 mm
equal-distance chamfer. Measured material removal of 3.168558 mm³ agrees with
two analytical countersinks. The regression also checks native reopen and
body ownership. See the [document-level fixture](../tests/test_shell_bore_edge_treatment.py).

The integrated instrument housing uses both milled openings and exterior corners.
The 0.75 mm bevel on the four top pocket edges traverses two lines and two
arcs. The 2 mm fillet at the pocket floor generates two cylindrical faces and
two toroidal faces. The lower exterior edge adds a convex R1.25 fillet.
The enlarged circular bore measures setbacks of 1.5 and 2.5 mm. Modifying
one upstream exterior bevel, regenerating the pocket features and then undoing
the edit preserved the intended one-body history.
See the [measured housing](../artifacts/mechanical-edge-treatment/validation.json).

Face and wire acquisition, historical reference resolution, native contour
coverage, construction and final topology each have different failure
conditions. Acute corners, tiny intervening faces, opposing bevels and
closely spaced openings can constrain feasible dimensions. Native builder
failure alone does not identify which of these conditions occurred. Use
separate editable operations for different radii or setbacks. Automatic
dimension reduction, alternative corner treatments, per-edge dimensional
overrides, partial-length chamfers and variable-radius fillets are deferred.
Elliptical and freeform edges remain outside the persistent witness set.

## Installation and update on Linux

In an existing checkout with HERO-CAD's locked Python 3.12 environment:

```bash
git fetch origin
git switch feature/mechanical-edge-treatment
git pull --ff-only origin feature/mechanical-edge-treatment
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/hero-cad
```

For a fresh checkout, follow the Linux system dependencies in the [README](../README.md)
and install the environment from the repository root:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.lock
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/hero-cad
```

## Desktop acceptance checklist

Use a copy of the [native instrument housing](../artifacts/mechanical-edge-treatment/instrument-housing.hcad)
and a fresh 100 × 65 × 26 mm box. The following physical-workstation checks
remain for the operator.

1. **Existing workflow.** Equal-chamfer a single straight box edge. On the
   housing, edit the first chamfer and inspect the pocket rim. Shift-click and
   Smart Select should acquire the exact edge you point to.
2. **Wide/shallow bevel.** On the box, select a top edge and the top reference
   face. Set A = 2 mm, B = 10 mm. Inspect the label and narrow top setback.
   Flip and inspect the 10 mm top setback. Switch modes back and forth while
   retaining the edge selection. Apply, save, reopen, edit and undo.
3. **Angular convention.** Apply 3 mm and 30° on a right-angle edge. Check
   which face receives the 3 mm leg. Flip, preview and cancel.
4. **Boundary acquisition.** On a fresh box, cut a through-hole and an
   interior obround pocket. Right-click the top face and switch between
   scopes. Expect four exterior edges, five interior edges and nine in total
   before beveling. Shift-click to remove the circular edge. Treat the four
   mixed edges on the pocket rim together.
5. **Connected choices.** At a box corner inspect each connected candidate
   before choosing one. Use a slot end to check Tangent Chain. Try treating
   only that arc. Diagnose the additional contour, inspect the highlight,
   cancel, then deliberately accept an expanded contour in a second trial.
6. **Convex and concave fillets.** Edit the two fillet features of the sample.
   Inspect the R2 transition at the pocket floor and the R1.25 lower exterior
   edge. Try an excessive radius and run diagnosis. Confirm unchanged history
   and Undo state after dismissal.
7. **Preview and appearance.** Type several partial and complete numerical
   inputs quickly, orbit around the preview and repeat under High Vis and
   X-ray. Check face labels, silhouettes and the response to Escape and
   staged right-click. Verify cancellation restores the original selection,
   visibility and body geometry.
8. **History and export.** Change the sample's first 2 mm top setback to
   2.25 mm, inspect downstream features, undo and redo. Check the named
   housing and its Installed position after reopen. Export STEP and Fine
   STL and compare the model to the recorded readback. The supplied artifacts
   are software examples for inspection.

The [STEP](../artifacts/mechanical-edge-treatment/instrument-housing.step)
and [Fine STL](../artifacts/mechanical-edge-treatment/instrument-housing.stl)
were exported from the reopened document. Native and read-back STEP each
contained one valid solid, with volume 153,938.401926 mm³ to the shown
precision. The manufacturing exporter validated the STL.

## Reproducing the measurements

```bash
PYTHONPATH=src .venv/bin/python tools/build_edge_treatment_acceptance.py /tmp/hero-treatment
LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb xvfb-run -a \
  .venv/bin/python tools/benchmark_edge_treatments.py /tmp/hero-treatment
```

The [raw benchmark](../artifacts/mechanical-edge-treatment/benchmark.json)
records five local samples per operation for a simple block and the pocketed,
drilled housing before its finishing operations. Preview costs include native
evaluation, tessellation and a software-rendered frame, excluding the debounce
interval. Both fixtures used a 1000 × 720 Qt window with OSMesa. Activation
starts at panel invocation with resolved edge references. Boundary enumeration
and witness acquisition are measured separately. The diagnosis sample requests
a 999 mm bevel on four edges. These are desktop-widget measurements. Physical
NVIDIA workstation timings remain outstanding.

| Median elapsed time | Block (ms) | Housing (ms) |
| --- | ---: | ---: |
| Open equal chamfer panel | 21.2 | 33.9 |
| Exterior boundary enumeration | 0.7 | 1.3 |
| Connected choices | 0.8 | 1.7 |
| Edge witness acquisition | 2.1 | 11.6 |
| Equal chamfer preview | 34.9 | 92.6 |
| 2 × 10 mm preview | 31.9 | 113.5 |
| Fillet preview | 38.1 | 90.9 |
| Commit fillet | 110.5 | 192.9 |
| Diagnose four edges | 51.5 | 159.9 |
| Undo | 48.0 | 95.1 |
| Redo | 61.6 | 148.9 |

## Checking failure isolation and history

The regression fixture cuts a 10 mm deep obround pocket into a 40 × 30 × 20 mm
block. Its blind end has two straight edges and two circular arcs in one contour.
An excessive 100 mm request fails for equal chamfer, two-distance chamfer,
distance-angle chamfer and fillet. In each case the tests compare the evaluated
model, feature history, Undo and Redo stacks, body identity, visibility, name and
Saved Position before and after the attempt. Saving again produces identical
native bytes. All-body STEP readback preserves solid count, volume, bounds and
face count. The binary STL is byte-identical and its readback has one closed
component.

A 0.5 mm internal fillet on this pocket adds material. A subsequent 0.25 mm
external fillet removes material. Reopen the model and edit the internal radius
to 0.75 mm. The regenerated solid contains two 0.75 mm cylindrical rounds, two
toroidal corners with 0.75 mm minor radius and the 0.25 mm external round.

Moving the source pocket 2 mm sideways invalidates its stored edge witnesses.
Native reopen retains the original definitions and reports the unresolved
treatment. Returning the pocket to its original location restores the fillet,
flipped two-distance chamfer and flipped distance-angle chamfer in their
respective regression cases.

To repeat these checks and the Qt fillet preview cancellation test on Linux:

```bash
LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb xvfb-run -a \
  .venv/bin/python -m pytest -q tests/test_treatment_audit_integrity.py
```
