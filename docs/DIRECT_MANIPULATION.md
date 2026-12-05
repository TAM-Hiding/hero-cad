# Direct manipulation and mechanical consolidation

`feature/direct-manipulation` starts at verified PR #54 head
`32b8412cceafc2720655dacf0ff39bb68e2947d8`. Actions run 307 passed both Ubuntu
jobs; the preceding source suite contained 1,437 tests. PRs #51–#54 remain draft
and unchanged. The new sprint PR is stacked on `feature/interactive-modeling`.
The operator's accepted body/export workflows are retained. No additional
physical-workstation acceptance of the preceding interactive sprint is assumed.

## Extrude

Select one or more cells from one sketch, then choose **Extrude** or press **E**.
New operations start at **0 mm**, with selected boundary feedback, axial handles
and numerical input. Opening does not build a default 10 mm solid or Boolean.
Face-attached sketches retain their explicit contextual Join target; the active
operation remains visible and changes only through deliberate selection.

Drag a cyan axis arrow. The wire guide shows profile extension; it is explicitly
**not a Boolean result**. Pointer moves do not evaluate the geometry kernel or
document history. Release, or pause numerical editing, requests a coalesced exact
operation preview after 180 ms. It evaluates only this operation. Later dependent
features regenerate on Apply. Explicit **Preview result** prepares the ordinary
transactional candidate, including downstream features. Apply validates exact
geometry and publishes one transaction; Cancel discards temporary feedback.

Type a distance or use Tab for precise input. Dragging and entry share the same
parameters. Near-view-parallel axes (within about 5.7 degrees of the eye ray) are
marked **enter** and use numerical input; rotate the view for a useful drag axis.
The camera never defines the sketch plane or extrusion direction. Extreme
projection does not amplify a small pointer movement into uncontrolled travel.

| Extent | Numerical convention | Handles |
| --- | --- | --- |
| One Side | Signed mm from the sketch plane | One signed normal handle |
| Symmetric | Positive **total thickness**; each side extends half | Opposing linked handles |
| Two Sides | Independent nonnegative +normal and −normal amounts; at least one nonzero | Two independent handles |
| To Face | Existing selected analytic termination surface and direction | Existing surface controls |
| Through All | Existing Cut-only target-dependent extent | Existing direction controls |

**Advanced…** exposes the target, direction, termination face and explicit
preview controls. New Body, Join, Cut and Intersect retain their meanings; distance
sign does not choose the operation. To Face keeps its existing exact planar and
supported spherical/cylindrical behavior. Symmetric and Two Sides are finite
distance modes, not bilateral To Face. Properties also labels total thickness
and both independent distances explicitly.

### Disconnected material

One New Body extrusion can produce multiple independently named/current bodies.
Their identities follow the contributing persistent profile IDs, not traversal
indices. Connected adjacent cells still fuse to one body. All outputs commit and
Undo together, and retain independent names, visibility, positions and export.
Clearly disjoint exact bounding boxes avoid unnecessary pairwise Boolean work;
potential contacts still receive exact OCCT evaluation.

Multiple Join profiles may each connect to the same target without connecting to
each other. The final target must remain one valid solid. Cut supports multiple
tools but still rejects separation into disconnected target pieces. Intersect
retains its connected-tool/result restriction. Component merges, losses or
ambiguous identity changes fail conservatively rather than reassigning bodies.
An individual extrusion output cannot be deleted independently: delete the
originating extrusion, subject to ordinary dependency guards. Hiding or moving
one output remains independent.

## Move / Rotate Body

Select one current body in Bodies and choose **Model → Move / Rotate Body…**, the
body context action, or **M**. The dialog provides XYZ axial drag controls, exact
relative displacement and absolute positioning. Free screen dragging is not the
default. Camera rotation does not redefine any movement axis.

The defined body origin is the creator's sketch frame, or the canonical box frame.
It is frozen on first spatial use and does not follow a changing bounding box.
Disconnected outputs initially share the defining sketch frame. Absolute XYZ
positions refer to that defined origin in world millimetres, not the centroid.

Relative displacement can use World or Body-local axes. Absolute coordinates are
always World. Rotation uses a selected X/Y/Z axis, a signed slider and precise
numeric angle. Positive follows the right-hand rule. Each operation translates
first, then rotates about the chosen defined origin, world origin or current
volume centroid. These pivots calculate the resulting pose; they are not
persistent geometric constraints. World rotations pre-multiply; local rotations
follow the moving body axes. Successive commands compose in history order.

The preview moves cached display triangles with a rigid matrix. Dragging and
angle changes do not regenerate solid geometry. Apply validates the exact OCCT
rigid transform and records its absolute translation and unit quaternion
`(w, x, y, z)`. Existing transform editing preserves untouched stored precision.
The body retains its logical identity, name and visibility. Supported attached
references use transported exact faces and right-handed frames; ambiguous or
unavailable references remain unresolved.

- **Return to World Origin:** preview moving the defined origin to 0,0,0;
  retain orientation.
- **Reset Orientation:** preview the initial orientation; retain position.
- **Reset Transform:** preview the defined initial pose.
- **Frame Body:** immediately refocus the camera, including far-away bodies.

The first three require Apply. Cancel discards pending movement. Selecting a
different operation, changing history/document or closing clears preview actors.
Explicitly hidden bodies remain hidden. Multi-body/group movement, duplication,
reference-defined custom pivots and viewport rotation rings are deferred; signed
axis slider/numerical rotation is the supported angular interaction.

## Saved Positions

The Move dialog lists existing entries and one **Set Origin / Add** control.
Optional names default to Origin 1, Origin 2, etc.; empty rows are not preallocated.
Each entry has a stable UUID, body owner, name and absolute World pose.

Set/Update capture the **committed** pose and are disabled while movement is
pending. Apply movement before storing it. Rename/Delete preserve pending numeric
input. Return to Origin recalls both position/orientation, position only, or
orientation only. It moves the existing body and commits one Undoable transform.
Saved-definition changes and Recall act immediately; Cancel only discards the
remaining uncommitted preview. Use Undo to reverse a saved-definition change.
Definitions do not regenerate geometry. Up to 1,024 positions per owner are
supported within the existing document-size limits.

Ownership is conservative:

| Modeling change | Saved-position ownership |
| --- | --- |
| Join, Cut, Shell, Chamfer | Target owner retains positions |
| Consumed Boolean tool | Definitions remain historical; recall refused until it is current again |
| Split | First portion retains target positions; second starts independently empty |
| Disconnected New Body outputs | Each output owns its own entries |
| Former New Body converted to Join/Cut | Former creator metadata is cleared; target ownership applies; Undo restores it |
| Creator deletion | Entries disappear with that creator; Undo restores them |
| Duplication | Not implemented in this sprint |

Positions are not assembly joints, collision constraints or simultaneous assembly
configurations. Core `body_pose(feature_id)` reads that exact historical output;
resolve a logical owner with `transforms.current_body()` before querying its
current pose. Geometry, reference frames and camera remain separate.

## Wheel input and keyboard bindings

Closed dropdowns ignore wheel changes, including operation types. Open lists keep
normal navigation. Spin fields and sliders accept wheel edits only when focused.
Otherwise wheel input can scroll an enclosing form; wheel on the viewport keeps
normal zoom. Ordinary keyboard selection and text editing remain available.

**Settings → Keyboard Shortcuts…** searches existing commands and assigns one
key or modifier combination. Context-aware conflict checks allow an otherwise
shared key in disjoint Model/Sketch contexts. Preferences persist locally and
Reset restores defaults. Existing High Vis settings remain authoritative.

| Default | Command |
| --- | --- |
| E | Extrude selected profiles |
| M | Move / Rotate one selected body |
| L / R / C | Sketch Line / Rectangle / Circle |
| X | Existing construction-mode/conversion behavior |

Text fields, numerical entry, combo selection and body naming protect editing
keys from modeling commands. Established file and editing shortcuts remain
protected. Tab, Enter, Escape, deletion, numeric-entry keys and clipboard keys keep
their established roles. Multi-chord sequences and shortcut import/export are
deferred. No command palette or scripting system was introduced.

## Acceptance artifacts and measurements

`artifacts/direct-manipulation/mechanical-positions.hcad` demonstrates an empty
document, a 70×50×4 mm symmetric plate, two annular bearing supports made together
with Two Sides (+10/−4 mm from Z=10), and a 16×8×10 mm carriage on Z=4.
Support centers are X=±20 mm; radii are 7/3 mm. Four named bodies remain.
Installed, Disengaged, Maximum travel and Service position demonstrate exact axial
translation and signed rotation. These are illustrative software acceptance parts,
not a validated mechanical assembly.

Native reopen, kernel validity, analytical volumes, repeated recall/Undo/Redo and
validated combined STEP/individual Fine STL are automated. Raw before/after
47-sketch/three-body interaction samples record synchronous latency separately
from a fixed initial idle interval and its automatic work. They do not claim that
removing initial evaluation reduces final Boolean cost. Shared software-rendering
measurements are not the operator's NVIDIA workstation timings. Final counts,
review findings, corrections and measurement summaries are in VALIDATION.md.

Three-sample synchronous medians under shared software GL:

| Operation | Frozen baseline, ms | Measured implementation, ms |
| --- | ---: | ---: |
| Extrude activation | 15.73 | 53.00 |
| Explicit exact preview | 94.60 | 157.75 |
| Commit | 82.19 | 119.71 |
| Undo | 99.76 | 119.76 |
| Redo | 146.96 | 138.43 |

In all three initial idle samples, baseline automatically built a 10 mm Join;
the new neutral state created no candidate and ran no kernel/regeneration phase.
The fixed idle wait is not activation latency. After-only translation/rotation
matrix previews measured about 32/37 ms, and saved recall 139 ms. Setup, explicit
preview and commit costs increased in these samples. This does not reproduce the
operator's complex-housing latency or establish a general speedup. Candidate
445ca124 was measured; later island label/configuration corrections were not
remeasured. Raw phases and environmental limits remain authoritative.

## Verification

Corrected candidate `8893c24eba805a134260039b629f9286cc66bb2b` passed
[Actions run 312](https://github.com/TAM-Hiding/hero-cad/actions/runs/47495769242):
**1,599 tests on both Ubuntu 22.04 and 24.04**, with no failures and 256
Qt/VTK/NumPy deprecation warnings per job. Both locked installations and dependency
checks passed. One independent integrated review and one targeted follow-up are
complete; both reproduced defects were corrected. Subsequent CI island-layout
and obsolete-expectation corrections received focused native-widget/pixel tests.
See [VALIDATION.md](../VALIDATION.md) for passing groups, initial failures,
corrections and environment limitations. Final source and artifacts remain
unchanged after that verified candidate; physical workstation acceptance is pending.

## Update and operator acceptance

Save work and close HERO before updating a clean checkout:

```bash
git fetch origin
git switch feature/direct-manipulation
git pull --ff-only origin feature/direct-manipulation
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/hero-cad
```

New installations use the unchanged Python 3.12/Linux dependencies and locked
installation procedure in README. No dependency upgrades are needed.

1. Select a profile on a complex model and press E. Confirm neutral 0 mm opening
   and no unsolicited solid evaluation. Drag in both directions and type values.
2. Orbit obliquely and drag again. Aim an axis toward the eye and verify safe
   numerical fallback. Cancel, switch tools, Undo/Redo and reopen.
3. Try 8 mm Symmetric (4 mm each side), then Two Sides +7/−3 mm. Edit both fields
   in Properties and verify the indicated dimensions and extrusion direction.
4. Select disconnected cells: New Body creates separate named bodies; test Join
   against one common target and a multi-tool Cut that leaves it connected.
5. Scroll over operation lists and unfocused fields. Open a dropdown deliberately
   and verify keyboard/wheel navigation; focus a numeric field and wheel-edit.
6. Move one body along XYZ; compare relative/local and absolute/world input.
   Rotate using signed angles. Apply, edit the transform, Undo/Redo and reopen.
7. Move the body far away, Frame Body and test all three recovery controls.
   Capture/rename/update/delete positions and recall full/partial poses repeatedly.
8. Rebind commands, test conflicts and restart/reset. Type names and numbers
   containing shortcut letters; confirm no modeling action interrupts input.
9. Open the acceptance model, inspect all four bodies/positions, hide/isolate and
   export selected bodies. Inspect placement and dimensions in a STEP viewer and
   slicer. Repeat extrusion/transform interaction on the physical workstation.

Actual desktop automation is unavailable in this execution. Real Linux Qt/VTK
events, nonblank rendering and geometric results are checked under xcb/Xvfb;
operator/NVIDIA desktop acceptance remains pending. Curved bayonet chamfers,
partial-sphere shelling, broader fillets, projected snapping and the remaining
development backlog are unchanged. No mesh substitute or geometry repair was
silently added.
