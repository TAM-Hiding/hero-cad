# HERO-CAD

Formerly STAR-CAD. The application, console command and Python package are now
**HERO-CAD**, **hero-cad** and **hero_cad**. Native documents use **.hcad**.

Repository: [TAM-Hiding/hero-cad](https://github.com/TAM-Hiding/hero-cad).
See [MIGRATION.md](MIGRATION.md) for existing-install upgrades and
[SKETCH_FACE_TESTING.md](SKETCH_FACE_TESTING.md) for PR #19 desktop checks.

Lightweight, Linux-native parametric mechanical CAD for STR-GZR OS. Fusion-inspired workflow, with a small, understandable toolset. No accounts, subscriptions, cloud requirements, or telemetry. AI-assisted modeling is a future capability; ordinary modeling must always work offline.

## v0.0.12 / closed profiles and parametric solid operations

A Qt desktop app with exact Open CASCADE solids, editable sketches, model browser and properties panel. New documents start empty; **Model → Create Box…** creates an intentional primitive. See [production workflow, benchmarks and acceptance checks](docs/PRODUCTION_USABILITY.md). All model coordinates are millimetres; the B-rep and stored parameters are authoritative, not the display mesh. The dark blue-gray background, shaded solids and one-pixel boundary lines are retained.

### Sketch foundations

[Install and test sketch dimensions, Path Slot and perimeter selection](docs/SKETCH_FOUNDATIONS.md).
The [editable inspection cover](artifacts/sketch-foundations/README.md) includes
a four-arc spiral recess, two-edge bore dimensions and independent exports.

### Mechanical edge treatments

Select one or more edges on a current solid and choose **Model → Chamfer** or
**Fillet**. Chamfer supports equal setbacks, two independent setbacks and a
setback with an angle measured to the reference face. Fillet uses a constant
numerical radius. A face context menu selects exterior, interior or all boundary
wires. Both tools show an exact temporary result before Apply. See the
[operator guide, sample housing and acceptance checklist](docs/MECHANICAL_EDGE_TREATMENT.md).

### Interactive modeling and presentation

Mouse-driven Center Arc, Three-Point Arc and Center Rectangle now complement numerical construction. Revolve has an exact live preview and signed angle slider. Look at Sketch recovers the active plane; configurable context X-Ray, High Vis and Custom HERO Tools layouts keep presentation under operator control. Exterior sphere/cylinder To Face is supported for clearly separated, fully covered sources. See [workflow, limits, installation and acceptance checklist](docs/INTERACTIVE_MODELING.md).

### Direct mechanical manipulation

Extrude starts at neutral zero with axial drag handles, precise entry and
operation-only previews. One Side, Symmetric total thickness and independent
Two Sides complement existing To Face. Disconnected selected regions can produce
independent named bodies in one transaction. Move / Rotate supplies exact
world/local body positioning, recovery controls and native Saved Positions.
Settings → Keyboard Shortcuts configures established actions; inactive dropdowns
and numeric fields are protected from accidental wheel changes. See the
[workflow, numerical conventions, limits and acceptance checklist](docs/DIRECT_MANIPULATION.md).

### Sketch workflow

**Core interaction consolidation (draft):** Angle Snap cooperates with exact
edge/grid acquisition; Smart Select reduces filter switching; staged right-click
and Escape restart unfinished gestures; independent sketch Copy/Paste uses local
coordinates and one Undo. Preview CAD outlines, grid raster reliability and
High Vis/X-ray controls are consolidated. See the
[workflow, installation and operator checklist](docs/CORE_INTERACTION.md),
[stack integration plan](docs/STACK_INTEGRATION.md), and
[editable machine-slide acceptance artifact](artifacts/core-interaction/README.md).

1. Expand **Origin**, select **XY**, **XZ** or **YZ Plane**, then choose **New Sketch**.
2. The camera faces the plane orthographically; axes and origin appear. By default, sketch editing retains existing evaluated solids at 35% opacity and other shown sketches as placement references, respecting Settings → Show base box and the selected display mode.
3. Choose **Line**, **Rectangle** or **Circle** in the contextual sketch toolbar. Placement previews appear while moving the cursor.
4. Choose **Select**, then click an entity (or its browser entry) to edit numeric parameters in Properties. Click **Apply entity parameters** to commit.
5. Choose **Finish Sketch** to restore the previous model view. Select an existing sketch and choose **Edit Sketch**, or double-click its browser entry, to return.

| Tool/input | Result |
|---|---|
| Line: click, click | Two endpoints; edit X1/Y1/X2/Y2 later |
| Rectangle: left press, diagonal drag, release | Axis-aligned rectangle |
| Rectangle: Shift-click, click, click | First corner, first-edge endpoint, perpendicular depth; arbitrary rotation |
| Circle: press center, drag radius, release | Editable center X/Y and radius |
| Circle with Shift at press: drag radius, release, then click | Slot with editable first-center X/Y, radius, center distance and angle |
| Escape during construction | Cancel preview and return to Select |
| Escape or blank click in Select | Clear selection |

Shift only needs to be held for the **first** edge-first rectangle click. Both rectangle methods create the same editable entity: X/Y position, width, height and angle in degrees. Positive angles rotate from local U toward V. A negative perpendicular depth shifts the stored corner to keep width and height positive. Circle radii and slot radii/center distances must be at least 0.000001 mm. Shift only needs to be held at the initial press for slot mode; releasing the radius gesture locks it, and the next click sets the second end center. Zero center distance is rejected; use a circle for that case. Slot distance is **center-to-center**, so total length is distance + twice the radius.

**Grid** toggles exact model-space major/minor grid lines. Automatic spacing follows zoom in 1/2/5 steps, with **ten minor subdivisions per major interval** (for example 10 mm / 1 mm). Major lines are brighter; minor lines are finer in appearance. Disable **Auto Grid** to set the manual **mm minor** interval; majors remain ten times that interval. The status bar reports the current major/minor spacing. Extremely dense manual grids display a bounded subset of reference lines to keep interaction responsive; the chosen snap interval remains unchanged.

**Snap to Grid** acquires nearby minor-grid intersections within **8 logical screen pixels**, independently of grid visibility. **Origin Snap** targets the local sketch origin. **Center Snap** enables completed sketch rectangle/circle/slot centers. Completed sketch lines, rectangles, circles, slots and construction geometry also provide endpoints, straight-edge midpoints and analytic boundary locations. The same resolver combines these targets with eligible coplanar solid references. Precise points precede midpoints, then boundaries, grid and free placement. Origin/centers have a small preference within the precise-point group; Origin wins coincident ties. A slot center at the origin therefore shows the origin crosshair when Origin Snap is enabled, and the same circular-center symbol as its other center when disabled. Status feedback identifies the acquired type. Invalid/edge-on sketch-plane intersections do not create points. See [reference details](docs/GEOMETRY_REFERENCES.md).

All tools use the same snapped input (including existing circle/slot centers): line endpoints, rectangle corners/first edge/depth point, circle center/radius endpoint, and slot first center/radius endpoint/second center. For rotated rectangles the final depth is the perpendicular projection of the snapped cursor point. A circle's radius is the distance between the snapped center and radius endpoint; it need not be a multiple of the grid interval. Numeric edits preserve their exact entered values and are never snapped. Existing geometry is unchanged when grid settings change.

**Origin Axes** toggles world-coordinate lines through (0,0,0): **X red, Y yellow, Z blue**, in sketch and model views. The sketch origin remains visible independently. Grid, axis and snapping settings last for the application session and are excluded from selection, Fit, document saves and Undo.

The sketch editor displays up to nine decimal places and preserves untouched higher-precision stored values. Coordinates are limited to ±1,000,000 mm; minimum line length and rectangle side are 0.000001 mm. These are input limits, not manufacturing accuracy guarantees. Storage and the CAD kernel use double-precision coordinates.

Circle and slot display polylines adapt to zoom and viewport resolution, targeting **0.25 physical pixels** of deviation. A 0.02 mm-radius circle gains detail as it is magnified. Live previews, highlights and picking use the same display policy. Pan/orbit reuse meshes; zoom/resize only changes detail when crossing a quality band. Stored parameters and analytic OCCT circles/arcs are unchanged. A safety cap of 32768 segments per full circle bounds work at extreme magnification of enormous mostly-offscreen curves; the pixel target can be exceeded when that cap is reached.

Origin frames: XY uses U=+X/V=+Y (normal +Z); XZ uses U=+X/V=+Z (normal −Y); YZ uses U=+Y/V=+Z (normal +X). Face-attached sketches use their own analytic local frame (see below).

### Floating tool island

A compact **HERO Tools** panel starts at the upper-right of the viewport. Drag its header to move it; choose **Compact**, **Medium** or **Expanded** to reflow the shared command buttons into one, two or three columns. Smaller layouts scroll when needed. The header's **− / +** control collapses and expands it without changing the selected size. **View → Floating Tool Island** hides/shows it. Context changes never automatically expand it or reset the active construction tool; viewport shrinkage clamps it into accessible bounds.

Position, size preset, collapse and visibility persist between launches in application settings, separately from `.hcad` documents. Layout changes do not affect geometry, Undo or dirty state. Existing menus, toolbars and shortcuts remain. Disabled command tooltips explain the missing selection/state. Select an origin plane or eligible planar face and use **New Sketch** from the island or toolbar. During editing the island shows the existing construction, profile, grid and snap commands. **Slot** in the island/toolbar is an explicit entry to the existing Shift+Circle construction stages; Shift+Circle continues working as before.

See [the island guide, screenshots and desktop checks](docs/TOOL_ISLAND.md). The lightweight command catalogue reuses existing Qt actions and callbacks; it is not a plugin or user-scripting framework.

### Exact dimensions during placement

After starting a shape, move the cursor to establish direction, then **type a dimension** or press **Tab** to focus the visible input field. During mouse construction the popup starts near the stage anchor and moves only when the pointer approaches it. To use the field with the mouse, **hold Ctrl before approaching it**, then click. Tab or typing enters stationary numeric mode. Resizing clamps the popup back into the viewport. Readouts use the existing sketch editor precision of nine decimal places with trailing zeros removed; typed and committed values retain their original precision. **View → Dimension popup opacity** adjusts the entire popup from 100% to 0% (Off). At 0% the popup and numeric-entry activation are disabled, leaving mouse-only construction available; raise opacity to restore it. This preference lasts for the application session and is not stored in documents. Valid typed values update the preview immediately without changing the document. Pointer movement pauses while editing to preserve the chosen direction. **Tab** locks the current value and moves to the next field; **Enter** locks and completes the current construction stage. **Escape** cancels the entire unfinished shape, including typed values. Positive finite values from 0.000001 to 1000000 mm are accepted, subject to entity coordinate limits. Numeric entry bypasses snapping for the specified dimension and retains the cursor direction; untouched mouse-only gestures and Shift modes work as before.

| Placement stage | Typed fields |
|---|---|
| Line second point | Length |
| Circle radius | Radius / Diameter (Tab switches) |
| Shift-slot radius, then second center | Radius / Diameter (Tab switches), then Center distance |
| Diagonal rectangle | Width and Depth (Tab switches) |
| Shift edge-first rectangle | Width, then perpendicular Depth |

For example, start a circle, drag outward, press Tab, type `0.02`, then Enter. Within the radius stage, Tab switches between Radius and Diameter; Shift+Tab switches back. An empty field can be skipped before typing. Switching a specified value converts it and selects the new value for replacement; Enter accepts either representation. Diameter entry also works for the shared end size of Shift-slots, before their center-distance stage. For drag-based tools, start typing or press Tab before releasing the mouse; releasing while the field is active waits for Enter. For a slot, hold Shift at the initial press, type the radius and Enter, move toward the second center, then type its center-to-center distance and Enter. You can release the mouse while the input is open; placement waits for Enter or Escape. Numeric values are stored as double precision without display rounding. For line length, endpoints encode the length at floating-point precision.

### Selection, context actions and deletion

In Select, **Shift-click** toggles sketch entities. The model browser also supports extended selection with Ctrl/Shift. **Delete / Backspace** removes selected sketch entities or entire unreferenced sketches in one transaction; Undo restores the whole batch. These keys keep their normal text-editing behavior in numeric fields. An independent unused box can be deleted intentionally, including a legacy seed box. Features referenced by surviving features cannot be deleted; the status bar explains the dependency.

Right-click a sketch curve or browser entry for **Edit Parameters**, **Edit Sketch** and **Delete**, as applicable. Right-clicking an unselected entry selects it; right-clicking a selected entry retains the batch. Shift-right remains reserved for pan and face-normal alignment. Only implemented context actions are shown. Slot ends retain their shared radius; independently sized ends are deferred (see ROADMAP.md).

### Material profiles and extrusion

1. Draw rectangles, circles, slots, or lines in a sketch. Ordinary curves can intersect to form bounded cells. Construction entities stay out of the cell boundaries.
2. Choose **Select Profile**, hover to preview a cell, and click inside it. **Shift-click** adds or removes cells from the same sketch. Click away from shared boundaries. Select a sketch in the browser to scope the pick if a solid obscures its plane or multiple sketches coincide.
3. Choose **Extrude…** and select New Body, Join, Cut, or Intersect. Enter a signed distance, preview the result, then apply. Positive follows the sketch normal. Selected adjacent cells can form one connected solid, and material operations use the chosen target.
4. Edit the sketch dimensions to update the extrusion. A cell whose boundary identity disappears or changes ambiguously is marked unresolved. Undo or restoring the original arrangement can recover it.

**Nested profiles.** The annulus and the disk inside it are separate selectable
cells. Select the annulus alone to leave a hole. Older saved extrusions retain
their exact outer boundary, hole set, and line membership.

**Profile limits.** HERO uses the analytic sketch curves and the existing
0.0000001 mm line-connection tolerance. Dangling edges do not create cells.
Coincident segments can share a boundary when OCCT can trace their sources.
Invalid or ambiguous cells are refused. Evaluation limits are 256 ordinary
entities, 8,192 potentially intersecting edge pairs, 4,096 split edges, and
1,024 bounded cells. New Body retains independent disconnected outputs; modifying
operations still require a valid connected target result. The
arrangement leaves source entities editable and unchanged.

Extrusions support **New Body, Join, Cut and Intersect**. The **Bodies** group lists named current bodies; **Model History** retains feature history. Rename, show/hide and temporarily isolate selected bodies from **Model** or the browser context menu. Names survive modifying features and native reopen. New documents contain no seed box. Existing legacy boxes are preserved; **Settings → Show base box** retains its legacy display behavior. Explicit body visibility takes precedence when set. The status bar reports the volume of displayed bodies, explicitly a sum when several are shown.

### Sketch on a planar face

Right-click a visible supported solid face and choose **New Sketch**. This picks the actual analytic OCCT face independently of the face/edge filter, selects it, and enters an orthographic sketch view. Existing tools, Shift gestures, dimensions, grid and local-origin/center snapping work unchanged. While editing any sketch, existing evaluated solids remain visible at the configured sketch opacity (35% by default) with their boundary edges, and other shown sketches remain visible for placement context. Viewport entity selection is restricted to the active sketch. Finish restores model-view opacity. Active sketch entities and material profiles can be selected through reference bodies. Finish Sketch restores model view; select the sketch in the browser and choose Edit Sketch (or double-click it) to reenter and align again. Shift-right drag and Shift-right double-click retain pan and Look At Face.

Supported references:
- Box: **+X, −X, +Y, −Y, +Z, −Z**.
- Extrusion: **Start Face** at the source plane and **End Face** at signed extrusion distance.
- Planar sides of Rectangle boundaries (four named edges) and Slot boundaries (two straight tangent segments), including hole walls. These use the source entity UUID and parameter-defined segment identity; no generated face index is stored.
- Boolean outputs: eligible planar faces of Cut, Join and Intersect, including operation extrusions, split cap regions and cut floors. Independent sketches can share one face. These reference the current result feature and a unique OCCT face-ancestry/adjacency identity.
- Circle walls and rounded Slot ends are curved and cannot host a sketch. Unknown/imported faces with no supported feature identity are rejected. Arbitrary compound orientations are supported mathematically; no transform/import operation is added in this release.

The browser and sketch properties identify the parent and semantic face. Changing box dimensions, extrusion distance or source boundary dimensions regenerates attached planes while retaining local entity coordinates, dimensions and UUIDs. Caps inherit the source U direction and retain their initial normal sense through signed-depth reversal; sides use their boundary anchor and source normal. Frames come from geometry, never the camera. Presentation keeps projected world Z upward with a world Y fallback near Z poles.

A lost semantic side marks the sketch **UNRESOLVED**, preserves its entities and last resolved frame, and suppresses its display and downstream bodies. The browser tooltip/properties explain the failed reference; unresolved sketches cannot be entered. Restoring the supported source boundary (including Undo) resolves it again. Parent deletion is blocked while dependents survive. Reassign Sketch Plane is deferred; no substitute face is chosen automatically.

While drawing in a face-attached sketch, HERO also acquires coplanar edges of
displayed solids. Supported targets are straight/circular-edge endpoints,
straight-edge midpoints and arbitrary points, and analytic circular-edge centers and boundary locations,
including hole boundaries. Configurable geometric symbols and an optional edge
highlight show acquisition, and the status bar identifies its type. Preferences
→ Appearance provides midpoint Triangle/C/L, colors, size, stroke weight and
temporary centerline guides. Exact points precede midpoints, then
analytic boundaries, grid points, and free placement within eight logical pixels.
Placement stores exact local coordinates. The existing sketch attachment follows
its support plane, while acquired points have no persistent edge constraint.
See [supported references, limits, and acceptance checks](docs/GEOMETRY_REFERENCES.md).

### Construction geometry

Select an origin plane, a supported planar face, or an existing construction
plane. Choose **Create Offset Plane** and enter a signed offset in millimetres.
For a new face-referenced plane, a positive offset points out of the material
(including into a cavity) and a negative offset points into it. The preview
arrow shows the positive direction. Zero creates a coincident plane. A face
indicator is centered over its supporting face, while a chained plane inherits
its parent's display center. The display center leaves the sketch origin and
coordinates intact.
Select the resulting plane under **Construction** in the model browser and
choose **New Sketch** to draw on it. Use **Edit Offset…** in the plane's context
menu to move its dependent sketches and regenerate downstream features. The
visibility column hides the plane surface while its dependents continue to
evaluate. Delete dependent features before deleting a plane they reference.

In an active sketch, use **Construction** in the toolbar to draw dashed
reference lines, rectangles, circles, slots and numerical arcs. **X** toggles the mode while drawing or when
there is no compatible selection. In **Select**, **X** converts selected compatible
entities. **Toggle Construction** in the entity context menu also converts
them. The mode starts off each time you enter a sketch. Construction curves
retain their geometry and can be picked, edited, or deleted. **Center Snap**
also snaps to construction line endpoints. Construction curves are excluded
from material profiles, including when they cross ordinary boundaries.

### Combine bodies, cut extrusion and previews

Select two or more **current body** features in the browser (Ctrl/Shift), or select faces/edges on multiple visible bodies, then choose **Combine…** from the context menu or toolbar. The panel lists the target and all selected tool bodies. Choose Join, Cut or Intersect, **Preview result**, then **Apply**. For Cut, the target is the body retained; all other selected bodies are subtracted. Join accepts connected chains in any tool order. Inputs retain their UUIDs and parameters as historical features; only current resulting bodies are displayed. Unrelated bodies remain separate. Historical inputs can still be edited, but cannot be reused as current Boolean targets without removing/undoing their consuming operation.

For an extruded cut, select a closed material profile and choose **Cut**, confirm its target, then choose **Specified distance** or **Through All**. A top-face sketch usually needs a negative distance (for example −5 mm) to enter the solid because its normal points outward. Through All has an explicit +/− direction and recomputes sufficient reach from the target's actual bounds after each edit; it does not store an oversized fixed cutter. It starts at the sketch plane and cuts in the selected direction only. All modes respect the original profile's exact hole set.

The orange shaded preview replaces the normal body rendering, including all current result bodies, so the target is not drawn underneath it. Navigation remains available. Changing a field clears the stale preview; Preview result revalidates it before Apply. Cancel leaves document/history untouched. **Edit Operation…** in a feature context menu or its Properties opens the same panel; combine tool membership is fixed to the selected set, while operation and target can be changed. Recreate a Combine to change that set.

Operations require one valid connected positive-volume solid result. Join accepts genuine planar face contact or volume overlap when Fuse yields one valid solid. Disconnected, edge-only/point-only contact, zero-volume and split results are rejected; Cut/Intersect require positive-volume overlap. Initial invalid operations cannot be applied. If an accepted operation later loses overlap after an upstream edit, its parameters remain with an unresolved error and no stale result body; restoring inputs or Undo recovers it. Missing/forward/cyclic references remain hard errors. Synchronous OCCT preview can take time on complex inputs; no background worker is added.

**Face-reference limits:** Boolean face references use source feature/boundary identities propagated through OCCT history plus neighboring CAD-face identities and split counts. Separate coplanar regions are distinct when this signature is unique. Faces with missing ancestry or indistinguishable signatures are rejected with feedback. Changing upstream topology can invalidate a reference even if a visually similar face remains; its sketch and local geometry are preserved as UNRESOLVED, with no nearest-face fallback. Later operations do not retarget older sketches. Existing primitive cap/side references remain compatible; changing a referenced New Body prism into a Boolean operation still unresolves those old primitive references. This is bounded support for the existing feature types, not general topological naming. Right-clicking a finished sketch curve over an eligible face also offers New Sketch alongside its existing edit/delete actions.

### X-Ray

The compact **X-Ray** toolbar dropdown and **View → X-Ray** menu share **Off**, **Celadon** and **Orange**. Celadon uses grey-cyan shading and Orange warm shading by default; the experimental palette can override RGB colors independently. **Settings → Preferences → Viewport → General X-Ray Opacity (%)** controls Orange/Celadon outside sketch editing (default **85%**, range **0–100%**). In an active sketch, **Enable Sketch X-Ray** selects the separate **Sketch X-Ray Opacity (%)** (default **35%**, range **0–100%**); disabling it makes sketch-context solids opaque. Off is opaque in model view. Entering/finishing a sketch and editing either percentage preserve the selected mode and both saved values. Numeric Enter accepts the preference without invoking category reset. Contrast edges may stay opaque; operation-preview opacity remains separate. See [the opacity precedence, root cause and verification](docs/XRAY_OPACITY_044.md).

### Explicit display modes

Choose **View → Display Mode**: Shaded with CAD Edges (default), Shaded, CAD Wireframe, or Mesh Debug. CAD Wireframe uses real B-rep edges and exposes hidden edges; Mesh Debug intentionally exposes tessellation triangles. Face/edge selection still uses CAD topology in every mode. W/S/P no longer invoke inherited VTK display shortcuts. Display mode is session-only, survives regeneration, and never changes saved geometry. Sketch construction/numeric fields and the existing camera shortcuts remain available.

### Documents and editing

The existing box workflow remains: edit Width (X), Depth (Y), Height (Z), then **Apply dimensions**. Box inputs display up to three decimal places and range from 0.001–100000 mm. Editable dimensions omit trailing zeros. Untouched higher-precision values are retained.

**Ctrl+S** saves, **Ctrl+Shift+S** saves as, **Ctrl+O** opens, **Ctrl+N** starts fresh; **Ctrl+Z / Ctrl+Shift+Z** undo/redo feature and entity edits. Undo first cancels unapplied property edits. Changing browser selection or finishing a sketch commits pending property edits; invalid edits keep the current selection. Save also commits pending fields. In-progress cursor previews are not document geometry and are not saved.

The first save starts in `Documents/HERO-CAD/Models`, using the Linux Documents
location reported by Qt. HERO-CAD creates the folder when needed. If Qt cannot
resolve Documents, HERO-CAD uses `~/HERO-CAD/Models`. If the Models folder
cannot be used, HERO-CAD explains the failure and opens Save As in your home
directory when accessible. Subsequent Open and Save As dialogs prefer the current
document's directory, then the last directory used for a successful save or open.
That preference survives restarts.

Open and Save As share Qt's widget-based file dialog and follow HERO's dialog
and control colors. In Save As, the filename field has keyboard focus and
only the basename is selected. Type a new name over `Untitled` (or the current
basename) and press Enter. Qt adds `.hcad` when you enter a filename without a
suffix and confirms replacement of an existing file. Explicit case variants
such as `.HCAD` are preserved. In Open, double-click a document to load it.

The title's `*` marks unsaved changes. New, Open and Close offer Save, Discard
or Cancel. Canceled dialogs and failed loads retain the active document.
Undo history is session-only. Native `.hcad` files contain versioned JSON in
millimetres with the format identifier `hero-cad`. They store the ordered
feature history, sketch entities, parameters and references. Schema versions
1–20 remain readable under the native identity. The writer selects the schema
version required by the document's features. Numeric parameters round-trip
at their stored precision. Former `.starcad` files and the `star-cad` format
identifier are unsupported.

Saves flush a complete same-directory temporary file before atomic replacement.
Failed writes retain the previous file and saved state. Strict schema validation
rejects unknown fields and versions, duplicate JSON keys, invalid IDs and invalid
dependencies. Files have a 4 MiB size limit (64 KiB for version 1), with limits of
1,000 features and 10,000 entities per sketch. Concurrent saves are not locked.

This milestone supports **empty documents, optional boxes, multiple origin-plane/face-attached sketches and parametric bodies**, ordered regeneration and transactional validity/error reporting. It does not include constraints, general topological naming or feature reordering. Sketch and solid selection support multiple entities; Properties edits one current entity/feature at a time. Extrusions consume their referenced source sketch during regeneration.

## Manufacturing export

Choose **File → Export → STL…** or **STEP…**. Select current bodies in the
model browser, or select faces or edges with unambiguous body ownership in the
viewport. The dialog offers Selected, Visible and All current bodies with names,
counts and candidate highlighting. All includes hidden bodies. Export together
or as separate named files. Export uses committed, evaluated geometry and remembers
its own destination folder. Resolve failed solid operations before exporting
all bodies. A selected scope can still export unrelated current bodies.

**STL** is binary and unitless. HERO-CAD writes the coordinates in millimeters.
Standard quality is the default. Coarse reduces file size and Fine improves
curved surfaces. The presets are absolute OCCT deflections.

| STL quality | Linear deflection (mm) | Angular deflection (radians) |
| --- | ---: | ---: |
| Coarse | 0.25 | 0.50 |
| Standard | 0.08 | 0.25 |
| Fine | 0.02 | 0.12 |

**STEP** writes millimeter B-reps with analytic geometry. Use `.step` or
`.stp`. Both formats retain separate bodies. Overlapping or touching bodies may
be interpreted differently by slicers. Combine them in HERO-CAD if the print
requires one unified solid. STL uses single-precision coordinates, so a small
feature far from the origin can exceed STL precision. Use STEP if the STL
validation reports this.

### OrcaSlicer smoke test

1. Open [manufacturing-mount.hcad](tests/fixtures/manufacturing-mount.hcad) in
   HERO-CAD. It contains a 40 × 30 × 5 mm base, an 18 mm diameter boss, and
   an 8 mm diameter through-hole cut through the base and boss.
2. Export **All current bodies** as Standard STL. Import it in OrcaSlicer.
   Confirm 40 × 30 × 10 mm and check the hole and boss in the model view.
3. Select your printer and filament, slice, and check the layer preview.
   The base should give way to the circular boss at 5 mm. The center hole
   should stay open throughout. Confirm OrcaSlicer reports no geometry repair.
4. Repeat with Fine STL. Both should slice at the same dimensions, with a
   smoother curved outline in the Fine file.
5. For a STEP check, export the same model and open it in a STEP-capable CAD
   application. Confirm one solid and the same outside dimensions.

## Ubuntu setup

Primary automated target: Ubuntu 24.04 x86-64, CPython **>=3.12,<3.13**, X11/XWayland and OpenGL 3.2+. v0.0.2 also passed a user-reported physical laptop test on **Ubuntu 22.04 with Python 3.12**. Ubuntu 22.04's system Python 3.10 does not satisfy this requirement. Keep the system Python unchanged; use a separate Python 3.12 interpreter and a dedicated venv. Other Python versions and ARM are not declared supported.

### Interpreter on Ubuntu 24.04

```bash
sudo apt update
sudo apt install python3.12-venv
```

### Interpreter on Ubuntu 22.04

If Python 3.12 is already installed separately, proceed to the common steps below. One option for installing it alongside system Python is the **third-party [deadsnakes PPA](https://launchpad.net/~deadsnakes/+archive/ubuntu/ppa)**. Review that provider before adding it; this is not an Ubuntu-maintained repository. The exact interpreter-install procedure was not recorded in the laptop report, so these PPA steps are guidance, not a reproduction of that test.

```bash
sudo apt install software-properties-common
sudo add-apt-repository ppa:deadsnakes/ppa
sudo apt update
sudo apt install python3.12 python3.12-venv
```

Do not change `/usr/bin/python3`, replace the system interpreter, or install app packages with sudo pip.

### Common runtime dependencies and application setup

Qt's XCB plugin needs system libraries in addition to the PySide6 wheel. Missing libraries prevented the initial laptop launch; installing them resolved it. See [Qt's X11 requirements](https://doc.qt.io/qt-6.8/linux-requirements.html).

```bash
sudo apt update
sudo apt install libgl1 libegl1 libgl1-mesa-dri libxcb-cursor0 libxkbcommon-x11-0 \
  libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0 \
  libxcb-image0 libxcb-render-util0 libxcb-randr0 libxcb-xfixes0 libxcb-xkb1 \
  libxcb-sync1 libxcb-shm0 libx11-xcb1 libxrender1
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.lock
python -m pip install --no-deps -e .
QT_QPA_PLATFORM=xcb hero-cad
```

Run these commands from a checkout of this repo. Installation needs network access; the application does not. `python -m hero_cad` is an alternative entry point. The lock file records the tested development environment; `pip install -e '.[dev]'` resolves transitive dependencies afresh. Binary dependencies are substantial (Qt, OCCT, VTK); lightweight here describes product scope, not a tiny download.

Controls: left drag orbits when no construction tool is active; middle drag or **Shift-right drag** pans; wheel zooms. **F / Fit all** frames visible geometry. Standard Isometric, Front, Top and Right views are available outside sketch mode. Zoom is bounded relative to model size; maximum magnification is reduced by 20% from v0.0.3. Finishing a larger sketch can move the orthographic camera backward along its viewing direction to keep geometry in front of its near plane; scale and focal point are retained. Real solids still occlude curves behind them. Sketch mode starts perpendicular to its plane; orbiting in Select remains possible, and reentering the sketch restores its plane view.

**Shift + right-double-click** on a visible planar solid face aligns the camera exactly perpendicular to it, centers the clicked face location, and switches to orthographic projection. It works in either face or edge selection mode and preserves selections and document parameters. Ordinary **Shift-right drag** still pans; tiny movement within the desktop drag threshold is ignored to keep double-clicks steady.

Alignment keeps orthographic zoom; from perspective it converts apparent scale at the clicked face to an approximate matching orthographic scale. Camera up follows projected world Z, using world Y near the Z poles, so repeated alignment has deterministic roll. The camera views the oriented face from its outward-normal side. **Previous View** restores the full camera state from before the latest successful alignment, including position, pan, zoom and projection; this is a single session-only restore slot, not document Undo or a full view-history stack. Curved faces, empty space and hidden solids produce brief status feedback and leave the camera/previous-view slot unchanged. Analytic OCCT planes are supported; planar fitting of spline surfaces is not included. This camera operation does not create a sketch or face attachment.

Choose **Select faces** or **Select edges** and click for the existing orange highlight. **Shift-click toggles** entities in a mixed face/edge selection; an ordinary click replaces it. Changing the filter retains the selection. Escape/blank clicks clear it. Dragging does not select. Regeneration clears solid selections; transient topology is never saved. The picking-radius control defaults to **6 logical screen pixels**, adjustable from 2–10, independently of the one-pixel edge display and zoom. Hidden solid edges remain unselectable. The same hit radius is used for sketch selection. The radius preference is session-only.

Solid display meshes use **0.02 mm linear / 0.08 rad angular deflection** and exact oriented surface normals. Circle/arc boundary sampling also respects the angular target. Normals are not averaged across separate CAD faces, preserving sharp mechanical edges. These fixed display meshes rebuild with geometry, not ordinary camera movement; the B-rep and analytic document precision are unchanged. See [PROFILE_TESTING.md](PROFILE_TESTING.md) for PR #20 desktop checks and remaining limitations.

## Tests

```bash
sudo apt install xvfb libgl1-mesa-dri
LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb xvfb-run -a .venv/bin/pytest -q
.venv/bin/pip check
```

Kernel-only checks: `.venv/bin/pytest tests/test_document.py -q`.
Full tests require a working GL context; Qt offscreen alone is not evidence that rendering works. See [VALIDATION.md](VALIDATION.md) for actual results and limits.

## Design and licensing

See [ARCHITECTURE.md](ARCHITECTURE.md), [ROADMAP.md](ROADMAP.md), and [DEPENDENCIES.md](DEPENDENCIES.md). HERO-CAD source is MIT, retaining the repository's original license. HERO-CAD makes use of Open CASCADE Technology. Its libraries and other dependencies retain their own licenses; the app's MIT license does not relicense them.

### Join, recovery and grid appearance (PR #22)

Join accepts valid face-contact protrusions as well as volume overlap, while
rejecting disconnected/invalid solids. Undo and cancellation restore normal
selection routing. In sketch mode, **Grid appearance** offers five colors,
optional local millimetre scale labels and optional fading in X-Ray; these
appearance preferences persist outside the document. See
[reliability and grid notes](docs/RELIABILITY_GRID.md) for reproduction details,
limitations and desktop testing instructions.

### Persistent face references (PR #23)

New eligible sketches on Boolean faces retain construction ancestry and a
source-local attachment point. They can survive face enumeration changes and
recover a uniquely identified descendant after a split. Ambiguous or missing
support remains unresolved with retained parameters and suppressed dependents.
Version 9 stores the optional new
metadata. See [persistent-reference notes](docs/PERSISTENT_REFERENCES.md) for
compatibility, limits and desktop testing instructions.

### Current planar-face attachment reliability (PR #24)

Concentric hollow-cylinder walls retain distinct identities through cuts, keeping
both planar end caps available for repeated sketches. Explicit new current-face
selection can establish a checked reference even when ancestry is incomplete;
existing broken or ambiguous attachments are not guessed onto another face.
Optional current-geometry references use `.hcad` v10; older versions remain
readable. See [current-face attachment notes](docs/CURRENT_FACE_ATTACHMENTS.md)
for reproduction, conservative limits and desktop checks.

### Quick extrusion and hidden sketch access (PR #25)

**Select Profile → Extrude → type signed millimetres → Enter.** A compact floating
panel focuses the distance automatically, previews valid changes, and cancels
with Escape. Advanced retains Through All; operation editing/Properties remain.
Active sketches stay clear through reference bodies at their correct coordinates.
For a hidden finished profile, select its sketch in the browser, then Select
Profile and click inside. Normal model depth/face selection returns when that
inspection mode ends. See [quick-input notes](docs/EXTRUSION_QUICK_INPUT.md).

### Operation windows

Chamfer, Extrude and Combine open in a shared orange/charcoal floating panel
3 logical pixels below the HERO Tools island, with a screen-boundary fallback.
The dialog can move independently; inline dimensions keep their existing
cursor/geometry-relative placement with matching colors. See
[operation appearance notes](docs/OPERATION_APPEARANCE.md).

### Viewport clarity and sketch visibility

**Settings → High-Contrast Geometry** defaults to **Auto** for sketch editing and
face-normal orthographic views; choose Off or Always as preferred.
**Auto-Hide Consumed Sketches** defaults On and hides the source only after a
successful new extrusion. The browser's **Visible** column independently shows
or hides sketches without suppressing geometry. Editing a hidden sketch reveals
it temporarily. Visibility saves with the document and follows Undo/Redo.
Grid majors/minors are two/one physical pixels with numeric-only scale labels;
exact adaptive distances and snapping are unchanged. See
[viewport clarity, compatibility and desktop checks](docs/VIEWPORT_CLARITY.md).

### Preferences and Ubuntu launcher

**Settings → Preferences…** organizes Appearance, Grid & Snapping, Viewport,
Sketching and Interface controls. Values apply immediately, stay synchronized
with existing quick controls and persist between launches. **Restore Category
Defaults** affects only that category; model documents/history are unchanged.
See [preference keys, defaults and review steps](docs/PREFERENCES.md).

After updating the editable installation, install the per-user Applications/dock
launcher with the approved logo:

```bash
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/hero-cad-install-launcher --icon "/path/to/approved-hero-cad.png"
```

No final approved artwork file is bundled yet; supply the owner's square PNG or
SVG. No substitute logo is generated. The launcher uses this virtual environment
without terminal activation or root permissions. Repeat setup after moving or
rebuilding the environment. Remove it using `hero-cad-install-launcher --uninstall`.
See [setup, maintenance and desktop checks](docs/DESKTOP_LAUNCHER.md).


### Parametric history foundation (Work Order #028)

The [history audit](docs/PARAMETRIC_HISTORY_AUDIT.md) inventories ordered features,
dependencies, face references, regeneration, Undo/Redo, persistence and browser
coverage, with a staged roadmap for inspection and repair. Undo now restores
previously accepted unresolved operations after deletion; final model assembly
failures preserve all published state and report a document error. The existing
history architecture and file formats are retained.

### Inspect feature history (Work Order #029)

Select a model-browser feature and open **Properties → History** to inspect its
order, parameters, direct parents/dependents, regeneration status and errors.
The summary is read-only and updates through normal editing, Undo/Redo and Open.
**Properties → Edit** retains the existing editing controls. See
[the inspector guide and limits](docs/HISTORY_INSPECTOR.md).

### Architecture and performance audit (Work Order #041)

See [the audit report](docs/architecture-performance-audit-041.md) for connected-part
benchmarks, chamfer boundary results, reference stability and prioritized follow-ups.
Run `PYTHONPATH=.:src .venv/bin/python tools/benchmark_audit_041.py --output /tmp/audit.json`
for CPU measurements; add `--viewport` under a desktop/Xvfb for actual rendering,
navigation and selection latency. These optional tools impose no CI timing limits.
Chamfer failures expose an evaluation stage in the existing History inspector;
display-mesh failures identify the failed face and mesher status without assuming
that the underlying geometry is invalid. Saved document versions are unchanged.

### Safe document and display updates (Work Order #042)

Properties edits, history steps and file replacement prepare their geometry and
required display data before publishing. If preparation fails, the previous part,
picking references and Undo/Redo history remain available; correct the pending
input or use Undo to discard it. Expected unresolved downstream features remain
supported. See [transaction boundaries, validation and limits](docs/atomic-document-display-042.md).
Saved-document versions and reference matching are unchanged.

### Experimental palette laboratory

**Settings → Experimental → UI Palette** opens a modeless RGB editor with live
panel, control, sketch, viewport, X-Ray and diagnostic colors. Compare HERO Default
and saved Custom, reset individual/category/all colors, and import/export a strict
JSON palette. Colors persist in application preferences, never in part files.
Lighting, opacity preferences, geometry, profile selections and history are
preserved. See [controls, screenshots, format and limits](docs/UI_PALETTE_044.md).

### Context sketch colors and text contrast

The palette Sketch tab offers optional Orange/Celadon overrides for normal,
active and selected sketch curves. Inherit follows the existing globals; material
profile fill stays separate. Text Contrast is Automatic by default, with visible
substitution details, or Manual for exact supported RGB text. The header's original
Finish Sketch action has a configurable orange highlight. Existing v1 palette
exports remain importable. See [roles, inheritance, compatibility and screenshots](docs/SKETCH_APPEARANCE_045.md).

### Mobile housing sprint (draft)

The sprint adds numerical circular arcs/semicircles, Revolve, inward Shell,
curved **Extrude → Advanced → To Face**, and finite **Split by Sketch** using
exact OCCT geometry. Existing signed offset planes are reused. See the
[workflow, supported cases, installation commands and operator checklist](docs/MOBILE_HOUSING_SPRINT.md).
The [sun housing artifact](artifacts/mobile-housing/README.md) includes editable
`.hcad` history, separate STL files and exact STEP exports.
