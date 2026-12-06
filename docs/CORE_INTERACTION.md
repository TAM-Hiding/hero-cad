# Core interaction and geometric inference

This sprint extends verified PR #55 head `4eae246a2cfcaccaa7751e21f83599dba5f53d1d`.
It changes interaction and disposable presentation, not the native model format.
The draft stays stacked on `feature/direct-manipulation`; no preceding PR is merged
or rewritten. See [the integration assessment](STACK_INTEGRATION.md).

## Cooperative placement

**Angle Snap** is beside the existing sketch snap controls. Horizontal/vertical
mean the active sketch's local U/V directions. Nearby straight sketch or eligible
coplanar solid edges supply parallel/perpendicular directions, including angled
and construction geometry. Optional 45-degree directions are off by default.

Automatic directions must pass both the angular threshold (default 5 degrees)
and a screen-distance threshold (default 8 logical pixels). This prevents a small
angular deviation on a very long line from producing an unexpectedly large jump.
Bounded retention favors the acquired direction without extending its screen radius.

With Grid Snap, a horizontal edge at local V=10.3 stays exactly at V=10.3 while U
acquires nearby grid increments. Vertical edges behave correspondingly; angled
edges acquire analytic intersections with nearby U/V grid lines. A compatible
inferred direction and target edge are solved together. The result is never
independently rounded off the edge or direction afterward.

Priority is precise endpoints/origin/centers, then midpoints, then compatible
edge/direction/grid combinations, ordinary boundaries, grid and free placement.
Automatic angular suggestions yield to incompatible precise points; an explicitly
locked direction refuses incompatible point acquisition. Numeric dimensions remain
authoritative. Feedback identifies only the relationships the resulting point satisfies.

Hold **Alt** to release angular inference temporarily. Once a direction is acquired,
hold **Shift** to keep that direction while moving elsewhere. The initial Shift for
edge-first Rectangle or Shift+Circle Slot retains its existing meaning; release it
once before using Shift as a direction lock. Preferences → Grid & Snapping controls
thresholds, optional 45 degrees, guides, and alternative modifier choices. Avoid
assigning the same modifier to release and lock; release takes precedence. Ctrl
remains the default route for deliberately approaching the numerical popup.

Directions apply where the tool has a meaningful placement axis: Line, the first
edge of a rotated Rectangle, Slot center distance, and applicable arc stages.
Circle radius and diagonal Rectangle dimensions keep their ordinary interaction.
Committed coordinates are exact analytic results within floating-point/kernel
tolerances. Inference creates **no persistent constraints**.

Solid acquisition uses only actual coplanar OCCT curves. It now also works on
origin/offset sketch planes when geometry lies on that plane; separated off-plane
geometry is not projected. Circular boundaries retain analytical acquisition and
may intersect an inferred direction; circular-boundary/grid intersections are deferred.

## Smart Select and cancellation

Smart Select is the initial general filter. It prefers nearby visible sketch
entities and analytic material regions, then solid edges/faces. Narrow-face center
selection remains available despite the more generous default 10-pixel edge radius.
The radius is independently configurable from snap acquisition in Preferences →
Viewport. Faces Only, Edges Only and Profiles Only remain explicit overrides.
Distinct vertex selection is not added; vertices remain precise sketch snap targets.

Hover shows the candidate before clicking, respecting visible bodies and existing
profile ambiguity rules. Shift-click retains multi-selection. A region selected
in Smart Select can immediately feed Extrude; its persistent region reference is
preserved. Deliberate Select Profile and overlapping-face disambiguation remain
available. Visible construction-plane decorations can be selected when no nearer
sketch/solid candidate wins. Hidden planes never intercept input.

Right-click or Escape during an unfinished sketch entity discards that gesture,
clears dimensions/feedback, and leaves the construction tool ready. A second
cancellation while the tool is idle returns to Select. In Select, right-click opens
the contextual menu. Uncommitted modeling operations cancel. Completed geometry
and history are untouched. Shift-right pan, ordinary camera drags and
Shift-double-right alignment remain navigation, rather than cancellation.

## Independent sketch copies

Select entities and use **Ctrl+C**, **Ctrl+V**, Edit → Duplicate Sketch Geometry,
or Edit → Paste in Place. Text and numeric inputs retain ordinary clipboard behavior.
The application's clipboard supports Lines, Rectangles, Circles, Slots, Arcs and
their construction designation, including batches.

Ordinary Paste shows a temporary group. The insertion anchor is the first selected
entity in sketch history order: a Line's first endpoint, otherwise the entity's
stored center/origin. Place that anchor with the shared grid/reference resolver.
The small placement panel also accepts exact signed local **translation U/V**;
these are deltas from source parameters. Enter/Apply commits once. Numeric placement
remains fixed until **Use Cursor Placement**; Escape, right-click or Cancel discards it.

Paste in Place on another plane preserves local U/V parameters in the destination
frame, not source world elevation. Every committed copy receives a fresh UUID and
remains independently editable. Geometry, relative distances, radii, sweeps and
construction status are preserved. One paste is one Undo transaction, and ordinary
regions, regeneration, save/reopen and exports continue through existing paths.
The clipboard is application-local, with no OS/cross-application geometry format.
Rotation, mirror placement and persistent associative patterns are deferred.

## Rendering and appearance

Operation preview surfaces keep tessellation for shading but turn triangle-edge
display off. A separate genuine OCCT edge layer supplies mechanical outlines for
Extrude, shared Revolve previews and matrix-only Move/Rotate. Context bodies reuse
their copied edge data. Mesh Debug remains an explicit triangulation view. Neither
the preview surface nor its outlines enter native files or manufacturing exports.

Grid line positions remain model-space lattice coordinates. Unchanged grid/axis
buffers are reused. Pixel tests reproduced unequal *peak* contrast from subpixel
antialias coverage while total coverage was equal; this is not proof of the exact
operator-reported GPU defect. The bounded raster correction balances near-axis
one-pixel line coverage without moving model coordinates. Oblique grids retain
their geometric projection. Physical NVIDIA zoom/pan/rotation checks remain necessary.

High Vis now distinguishes ordinary model brightness (default 100%) from surrounding
body brightness while sketching (default 85%). Active sketch and grid emphasis have
their own controls. Existing explicitly saved dimming choices remain effective.
View → **Reset High Vis Defaults**, also available in Preferences, resets just its
temporary overrides. Visibility, geometry, normal colors and X-ray choices are not
reset by that command.

Preferences separate **X-ray Appearance**, **Automatic X-ray Behavior**,
**Sketch Visibility**, and **High Visibility Mode**. Human-readable labels and
explanations describe context inheritance and restoration. Existing Orange/Celadon
presets, user colors, palette import/export and settings keys remain compatible.

## Performance and supported limits

Analytic reference caches use immutable entity/frame and current displayed-edge
identity. Hover does not regenerate history, perform solid Booleans or remesh
unchanged solids. Smart preselection reuses pick/display maps and cached exact
regions. Grid buffers and paste preview buffers are reused when unchanged; existing
operation-preview coalescing remains. No asynchronous kernel framework is added.

Before/after timings and environment are in the acceptance artifact directory.
These software-GL shared-host samples are not operator-workstation latency claims;
remaining synchronous kernel/render costs are documented rather than hidden.

Independent body duplication is deferred. A frozen exact body would require a new
persisted B-rep snapshot or independent geometric representation; substituting an
associative source feature would violate the requested independence. No body copy
or new native format was introduced. Advanced selection cycling, curved-edge/grid
intersections, driving dimensions and persistent geometric constraints remain future work.

For an independent repeated prismatic component, copy its source sketch into a new
sketch, extrude New Body, then use Move/Rotate. This recreates a parameter-defined
part; it does not claim to freeze or duplicate an arbitrary body's feature history.

## Install/update and operator checklist

From the existing repository, preserving any local work:

```bash
git fetch origin
git switch feature/core-interaction-consolidation
git pull --ff-only origin feature/core-interaction-consolidation
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/hero-cad
```

The existing locked environment is sufficient; no dependencies changed. For a fresh
installation, follow README's Python 3.12/Linux prerequisites and locked install.

1. Open `artifacts/core-interaction/cooperative-machine-slide.hcad`. Inspect five
   named bodies, the off-grid base boundary and 30-degree reference rail.
2. Edit the face sketch; acquire the V=10.3 edge at grid U increments. Toggle Grid
   Snap off and verify continuous placement. Try an offset/origin plane with
   coplanar edges, then confirm off-plane edges are not projected.
3. Draw horizontal/vertical lines, then perpendicular/parallel to the angled rail.
   Check the square right-angle cue, Alt release, Shift lock and optional 45 degrees.
   Type a dimension and confirm its value takes precedence.
4. Begin each Line/Rectangle/Circle/Slot/Arc, right-click to restart, then right-click
   idle to Select. Try numeric cancellation and pan/zoom during construction.
5. Smart-select an edge, face, entity and bounded region; use explicit filters in
   narrow/ambiguous areas. Extrude a region directly and Shift-select multiple cells.
6. Copy ordinary/construction geometry; paste by snapping and exact U/V delta.
   Paste in Place into XZ/YZ; confirm local coordinates, independent IDs and one Undo.
7. Inspect major/minor grid families at multiple zooms and slight camera rolls,
   including face/offset sketches, High Vis and both X-ray presets on the NVIDIA GPU.
8. Preview rectangular/circular extrusion, Revolve and Move. Confirm mechanical
   boundaries remain and triangle diagonals do not; cancel and inspect cleanup.
9. Toggle/reset High Vis and adjust the four preference groups. Verify readable
   surrounding bodies, manual X-ray restoration and retained customized colors.
10. Move the carriage among Installed/Travel End/Service positions; Undo/Redo,
    save/reopen, and export the intended individual bodies. This is illustrative
    software geometry, not a qualified mechanical assembly.

Automated Qt/VTK event/pixel checks are distinguished from physical desktop
acceptance in VALIDATION.md. The operator's detailed local lathe model was not
available and is not represented as tested.
