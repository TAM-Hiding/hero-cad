# Architecture

## Persistent sketch relationships and Path Slot

SketchParameters holds immutable entity, constraint and path-slot tuples.
The [directional solver](docs/SKETCH_RELATIONSHIPS.md) computes a complete
candidate in local U/V before normal history regeneration. Loading checks the
stored solution and rejects disagreement. The [offset evaluator](docs/PATH_SLOT.md)
derives exact temporary line/arc boundaries from construction sources. A slot
UUID identifies its outline in both the legacy region reader and arrangement.
The same document transaction publishes parameter and geometry changes, with
one history entry. The clipboard remaps wholly internal records on placement.

[Selection indexes](docs/SELECTION_RESPONSIVENESS.md) are disposable and scoped
to evaluated solid and face lineage identities. A cached native edge index cannot
serve as a persistent driving datum. Sketch-local fixed snapshots are explicit.

## Core interaction consolidation

`ui/snapping.py` resolves precise points, exact straight-edge/grid intersections
and bounded local angular inference in one path. Transient `AngularInference`
records an anchor, direction and optional source; exact finite-line/circle
intersections preserve compatible conditions. Modifiers and numeric overrides
do not become constraints. `SketchView.acquire` is shared with clipboard placement,
and immutable entity/frame/display-edge identities invalidate analytical caches.
Coplanar solid references are eligible on all active sketch planes; no off-plane
projection or camera-derived placement is introduced.

`ui/smart_selection.py` shares existing surface/edge maps and analytic ProfileView
regions for hover and click. Explicit filters, occlusion, narrow-face access and
overlapping-face disambiguation remain. Gesture cancellation lives in the viewport;
operation cancellation also handles numerical-only modeless forms. No history is
evaluated merely to preselect a candidate.

`sketch_copy.py` translates immutable parameters with fresh IDs; application-local
clipboard placement is one ordinary document/display transaction. Preview geometry
and exact numerical deltas remain transient. Independent body duplication is
deferred instead of introducing serialized B-rep snapshots or associative copies.

`ui/preview_edges.py` caches actual B-rep outlines beside shaded tessellation;
rigid preview matrices transport the retained outline buffer without kernel calls.
Grid/axis buffers are reused, with bounded near-axis pixel-phase correction that
does not alter their mathematical lattice. Separate High Vis context brightness
and categorized X-ray preferences retain existing keys and explicit choices.

See [the interaction guide](docs/CORE_INTERACTION.md) and
[constraint architecture findings](docs/CONSTRAINT_FOUNDATIONS.md). Native format,
features, solid kernels and atomic persistence are unchanged by this sprint.

Production body identity, schema 19, incremental evaluation and exact face
candidate selection are described in [the production sprint](docs/PRODUCTION_USABILITY.md).

## Responsibilities

- `features.py`: immutable feature definitions, box parameters, stable UUIDs and regeneration status/errors.
- `sketch.py`: immutable line/rectangle/circle/slot/sketch parameters and canonical local-to-world plane frames.
- `document.py`: ordered regeneration, transactional edits, saved state and undo/redo snapshots.
- `persistence.py`: native document identity and strict versioned JSON serialization.
- `geometry.py`: OCCT solids and analytic sketch lines, circular edges, rectangle wires and tangent slot wires; kernel validity checks.
- `tools.py`: UI-independent construction state machines, latched Shift mode, preview/completion/cancellation.
- `ui/main_window.py`: browser, contextual actions, numeric properties and file lifecycle.
- `ui/viewport.py`: camera/navigation routing, transient mixed solid selection and display orchestration.
- `ui/sketch_view.py`: plane camera, ray/plane mouse conversion, sketch actors and tool adapter.
- `ui/display_geometry.py`: disposable double-precision VTK meshes with OCCT face/edge mappings.
- `ui/picking.py`: screen-space distance to projected segments, independent of display width.
- `ui/snapping.py`: local origin/grid target selection using projected screen distance.
- `ui/model_references.py`: transient analytic model-edge acquisition in a face sketch's local frame.
- `ui/guides.py`: session grid preferences and disposable major/minor/axis meshes.
- `app.py`: QApplication lifecycle.

## Feature history and regeneration

A document stores an ordered tuple of immutable `Feature` values. Each has a UUID, type, typed parameters and optional references. Canonical `plane:XY`, `plane:XZ`, `plane:YZ` references are immutable origin nodes. References must resolve to origin nodes or earlier features: missing, self, cyclic and forward references are rejected. This is ordered history validation, not a general graph scheduler. New documents have zero features and no solids. Zero or more intentional boxes, sketches and dependent solid operations are supported. Explicit `Document(BoxParameters(...))` retains the legacy seeded construction API.

Candidate features validate in sequence before the document changes. Valid unchanged features reuse their prior evaluated B-reps and mappings only when every dependency is unchanged; dirty dependencies propagate downstream. Box generation produces a valid OCCT solid; sketches produce compounds of analytic straight edges and closed rectangle wires transformed into their plane. A successful candidate replaces shapes, feature definitions and per-feature valid statuses together and appends one undo snapshot. Failure leaves the previous features, shapes and undo stacks intact, and exposes `last_failure` with the failing feature ID and invalid/error status. UI displays the error; invalid candidate features are not silently persisted or inserted into history. Extrusion features consume an earlier sketch by UUID.

No-op edits add no history. Undo/Redo validates before moving the snapshot between stacks, reusing unchanged evaluated results. Metadata-only changes preserve evaluated geometry. Dirty state compares the current immutable features with the saved snapshot. Stable feature/entity IDs survive edits, undo and persistence; they are not OCCT subshape identities. Persistent topological naming is out of scope.

## Sketch geometry and input

Local XY coordinates map through an explicit orthonormal plane frame. XY uses +X/+Y, XZ +X/+Z, YZ +Y/+Z. Rectangle parameters are one position, positive width/height and angle; both construction paths use this single representation. Edge-first depth is the signed perpendicular projection of the third point. For negative depth the corner shifts, preserving positive dimensions and the requested footprint. JSON preserves Python double values; no decimal rounding is applied during serialization. OCCT tolerances still apply.

The viewport distinguishes button presses, moves/drags, releases and modifiers. It routes navigation separately from construction; Shift-right is latched and translated to a middle-button pan. Shift-left selection never becomes VTK's Shift-left pan. `ToolController` forwards construction events to one state machine; the viewport does not contain per-tool stages. Rectangle stages are start, diagonal drag, first edge, depth. Shift is sampled at initiation only. Line uses start/end clicks. Invalid zero-length geometry remains uncommitted with inline feedback. Escape drops the preview and returns to selection; completing a valid entity starts the next placement with the same tool. Browser changes, Undo/Redo and regeneration clear unfinished previews.

The Circle tool uses the same handle/hint/preview interface: normal press/drag/release commits a circle; Shift at initiation latches slot mode, release locks radius, and a second-center click commits the slot. Slot parameters are first center, radius, center-to-center distance and angle. The kernel wire consists of two tangent straight edges and two exact semicircular arcs. Circles use an exact gp_Circ edge. Viewport curve sampling uses the screen-error policy described below; the legacy `entity.points` fallback remains available to non-viewport callers. Neither path is used for analytic curved kernel geometry. No constraint solver or speculative plugin registry is introduced.

Sketch mode hides the solid and other sketches, saves the model camera, and shows the active sketch axes/origin. Finish restores the camera and all completed geometry. Select allows orbit; mouse coordinates always intersect the actual plane rather than assuming screen coordinates equal model coordinates. Reentering restores a perpendicular view. Numeric changes use the document transaction path and preserve unchanged values beyond displayed precision.

## Rendering and selection

OCCT B-rep is authoritative; VTK display data is disposable. Faces tessellate at 0.02 mm linear/0.08 rad angular tolerance (updated in PR #20), respecting placements and winding. Unique B-rep edges are sampled separately and drawn one pixel wide; triangle edges are disabled. The existing surface colors, background and lighting remain.

Face picking maps VTK cells to whole OCCT faces. Edge picking measures projected segment distance using a 2–10 logical-pixel radius (default 6), converts for device pixels, and rejects candidates behind the front surface. Shift toggles `(kind, index)` members, permitting mixed face/edge selections; switching the filter retains the set. Highlights are combined display meshes, excluded from picking and camera-fit bounds. Geometry regeneration clears the transient set. Sketch picking maps a displayed polyline to its persistent entity UUID, with a set of selected UUIDs and one current entity for Properties.

Camera parallel scale is clamped relative to the bounding diagonal; increasing its lower bound by 1.25 reduces maximum magnification to 80% of the previous limit. All wheel/dolly interactions reset clipping. Display/pick tolerances do not constrain stored model dimensions.

## Persistence

V3 stores format, version, units, ordered features with IDs/types/references, and parameters. Sketch parameters include canonical plane ID, origin/U/V frame and typed entities with UUIDs. Explicit stored frames must match the canonical origin plane; arbitrary frames are not supported. V1 box files migrate to one box feature with a new UUID, retained on the next save. Files store no B-reps, meshes, selections, camera, tool previews or undo stacks.

Schema validation rejects unknown fields and versions, duplicate keys, invalid dimensions/IDs/frames and dependency errors. The loader builds a replacement document before swapping it into the window. After an unsaved-change Save prompt it rereads the selected file, since Save may have updated it. V2/v3/v4 are limited to 4 MiB; save enforces the same limit before touching a destination. Legacy v1 retains 64 KiB. Feature/entity count limits bound synchronous work but are not performance guarantees.

Saving uses a same-directory temporary file, flush/fsync and os.replace; cleanup occurs on failure, and the path/savepoint update only after replacement. This prevents partial target files, not all power-loss scenarios or concurrent writes. Pending numeric property edits participate in Save/Discard/Cancel. Browser selection changes commit valid pending edits; invalid edits retain the previous selection. Untouched displayed decimals preserve the stored value.

## Scope and future work

One box, origin-plane sketches and synchronous full regeneration keep this foundation small. Feature reordering, constraints, boolean operations and persistent solid-subshape references require their own designs/tests. No extrusion before physical acceptance of v0.0.4. No network, AI, accounts, telemetry, database, background workers or new dependencies.

## View guides

Direct face-attached sketch tools acquire supported coplanar edges from the
viewport's evaluated OCCT edge mapping. `model_references` extracts exact line
endpoints/midpoints and circular centers/arc endpoints with a 1e-7 mm plane
tolerance. Straight-edge locations interpolate analytic endpoints using their
orthographic screen projection. The shared snap resolver ranks precise points,
midpoints, edge locations and the existing grid, with bounded point retention.
The cache keys the retained exact edge list and immutable sketch frame, so a
new evaluated scene/frame invalidates it while hover and zoom reuse it. Only
display feedback uses the existing tessellated edge mesh. Transient indices and
snap caches do not enter features or persistence. Exact coordinates commit
through the ordinary tool/entity transaction. The existing face attachment
retains its semantics, and edge associativity is deferred. See
[the supported references and limits](docs/GEOMETRY_REFERENCES.md).

`ui/snap_indicators.py` draws temporary VTK 2D vector strokes in display pixels,
using the acquired exact coordinate and frame solely for screen projection.
Optional midpoint guides project the edge's perpendicular in sketch-local
coordinates. Circle/slot center guides use local U/V. Symbol and guide buffers
are disposable, unpickable and excluded from Fit. Settings use the existing
typed Preferences catalogue and an optional `snap_indicators` palette-v1 field.
Four optional snap color roles inherit `snap.center`; original color snapshots
remain readable. These presentation settings never change acquisition coordinates or model parameters.

The numeric popup and tool island are native Qt siblings under VTK's native
paint-on-screen viewport. Popup move/resize/hide can leave copied pixels in the
island's backing store without invalidating its controls. The island observes
only popup geometry/visibility events and updates the intersecting old/new
region. This restores ordinary Qt painting locally. The popup's opacity effect,
ownership, focus routing and placement remain in their existing paths. The
filter retains the popup reference so parent teardown cannot substitute a
generic QWidget lacking viewport attributes. It adds no polling, CAD evaluation
or full-viewport repaint loop.

`ui/guides.py` owns session-only grid/axis visibility. Grid lines lie in the active sketch frame and follow the camera focal point; automatic major spacing uses 1/2/5 steps targeting about 100 logical pixels, with ten minor intervals per major and bounded display line counts. Camera modifications update the disposable guide meshes. Origin axes pass through world zero in red X/yellow Y/blue Z. All guides are unlit, unpickable and excluded from camera-fit bounds. Grid lines receive a depth offset behind sketch entities. Guides never enter document history or persistence. Axes remain available outside sketch mode; grid visibility is restricted to an active sketch.

The loader accepts v1/v2 files; v2 permits only its original line and rectangle types. V3 extends the entity set with circles and slots and retains all prior validation and atomic saving.

## v0.0.6 — visibility and precision input

Confirmed failure mechanism: finishing a large sketch restored the pre-sketch orthographic eye position, which could be inside the enlarged scene. Parallel zoom changes scale without moving that eye. `ResetCameraClippingRange` alone retains a positive near plane and cannot include geometry behind the camera. A reproduced radius-150 circle plus slot, with solid and axes hidden, had 25/247 sampled curve points clipped after Finish at the restored 104.033 mm camera distance; their normalized depths reached −0.020457. The same camera clipping state changed with orbit angle. Fit recovered the geometry by moving the eye back. This establishes a clipping defect independently of solid occlusion, grid/axis depth, and curve sampling.

`Viewport.update_clipping` computes bounds of visible model geometry (and any live preview), finds the nearest bound-corner depth, and backs the orthographic eye along its viewing direction only when needed to leave a small positive margin. Focal point, orientation and parallel scale do not change; projected XY positions are invariant. It then resets near/far to those bounds. Regeneration, sketch transitions, camera interaction, wheel and Fit refresh clipping. Guides/highlights/snap markers remain excluded from model bounds. Depth testing, solid visibility/depth writes and ordinary sketch line offsets are unchanged. Grid lines retain their existing modest guide-only offset.

`ui/guides.py` now uses major/minor meshes with a 10:1 interval ratio. Automatic major spacing targets roughly 100 logical pixels using 1/2/5 model-space steps; manual spacing defines the minor interval. Spacing is computed even while grid lines are hidden. Dense manual grids cap display line counts using integer interval strides; snap spacing is not changed.

`ui/snapping.py` accepts local UV, cursor XY and a local-to-screen projection callback. It first considers local (0,0), independently of grid snapping, then nearby lattice intersections and accepts a target only within eight logical pixels (converted once to device pixels by the Qt adapter). Clipped projection targets are rejected. Origin priority and local-frame semantics allow future attached/offset origins without world-zero special cases. Every construction phase uses this one input path before the existing tool state machine. It never creates constraints or modifies existing entities. Circle/slot radius comes from two snapped points; rectangle depth remains perpendicular to its first edge.

Gold/magenta unpickable point actors and status text report snap state; cancellation, regeneration, tool/settings changes and leaving the viewport clear transient feedback. All grid/snap controls are session preferences; v3 persistence is unchanged. No new dependencies or modeling operations.

## v0.0.7 — adaptive curve display and center targets

`ui/curve_display.py` chooses curve segment counts from analytic radius and orthographic physical pixels/mm (`render_height / (2 * parallel_scale)`). It uses the stable sagitta relation `step = 4 asin(sqrt(error / (2 radius_pixels)))` with a 0.25-pixel target. Counts round upward into power-of-two bands (minimum 32/full circle, maximum 32768). Each slot semicircle uses half the full-circle count. The cap bounds work for extremely large mostly-offscreen curves and can exceed the pixel target at that limit. Projection of an orthonormal plane cannot stretch beyond this bound, so orbit does not require finer samples.

`SketchView.prepare_display` runs before rendering, catching wheel/direct camera scale changes, resize and HiDPI render-size changes. It compares immutable visible feature definitions and quality-band counts before replacing the base mesh. Per-entity paths are cached for their current parameter/frame/count combination, and removed IDs are pruned. Pan/orbit and zoom changes within a band leave the base mesh unchanged. Highlights and picking use the same sampled paths. Circle/slot tools also expose their analytic preview entity so radius/slot previews can resample on zoom without changing the tool stage. No recursive renders occur in the render-start callback.

`center_targets` reads circle X/Y and slot first/second center directly from current parameters in the active sketch. Snapping preserves origin priority, then picks the nearest eligible entity center before considering the grid, within the existing 8-logical-pixel screen tolerance. Center Snap is independently toggleable, session-only and defaults on. Blue feedback and `SNAP: CENTER` distinguish it from grid/origin. Numeric edits and Undo are reflected on the next pointer event without retaining mesh-derived center references. No constraints or persistent feature references are created by snapping.

No kernel, schema, feature-history or extrusion changes.

## v0.0.8 — face-normal camera alignment

`ui/camera_alignment.py` reads an analytic `GeomAbs_Plane` through `BRepAdaptor_Surface`, including the OCCT face location. It reverses the geometric axis for `TopAbs_REVERSED` and projects the picked point back onto that exact plane. Camera direction is the negative oriented normal. Up is the unit projection of world +Z into the face plane, with world +Y used when |normal.Z| >= 0.95. This deterministic rule is independent of prior camera roll. No B-rep or feature is modified.

`Viewport.face_pick_at` uses a pick list containing only the visible solid surface actor and the existing cell-to-OCCT-face map. The selection filter and selection collections are not involved. Alignment preserves orthographic parallel scale and targets the clicked location without Fit. Perspective conversion uses the picked depth times tan(viewAngle/2), with aspect conversion for horizontal view angles. Existing scale/clipping guards apply.

Qt delivers press/release/double-click/release. Shift-right starts a latched middle-button pan, but cursor motion below `QApplication.startDragDistance` is ignored. A completed drag cannot qualify as the first half of alignment. The qualifying double-click consumes its second release rather than forwarding an unmatched VTK button-up; a following pan/click works normally. No delayed timers or global double-click settings are used. Nonqualifying double-clicks retain the normal press path. A hidden solid during sketch construction rejects alignment without altering the construction state.

After successful validation, a `vtkCamera.DeepCopy` snapshot becomes the single Previous View slot. Restore copies it back into the existing active camera (keeping guide observers attached), clears the slot and updates the action state. Rejecting a curved/missed face preserves that slot. Snapshots preserve projection, position, focal point, view-up, scale, view angle and clipping; they store no geometry/selection references and are not serialized or included in document Undo.

Arbitrary compound-angle and located faces are tested using transformed fixtures; no product transformation, import, sketch-on-face or extrusion operation is added.

## v0.0.9 — deletion and construction dimensions

`Document.delete` validates target IDs, rejects the base box and references from surviving features, then regenerates the complete candidate before one history snapshot is appended. Multi-feature/entity deletion, including multiple sketches, is atomic. Deletion does not implicitly cascade dependents. Browser and viewport selections share entity UUIDs; regeneration prunes stale IDs and clears construction previews. Deleting the active sketch restores model mode through the existing sketch lifecycle.

Plain right-button clicks open context menus, with a drag threshold separating existing right-drag camera zoom; Shift-right continues through the existing latched pan/double-click route. Menus list implemented actions only. Delete/Backspace are routed only from viewport/browser widgets, preserving native text editing.

`ui/construction_dimensions.py` provides a reusable cursor readout and focused text field. Tools expose stage-specific live dimensions, validate and retain numeric overrides, and constrain cursor points while retaining direction/sign. Enter submits the current tool stage, Tab cycles dimension fields, Escape cancels. Releasing a held construction drag during typing does not commit prematurely. Exact radius/distance/rectangle dimension overrides are passed directly to immutable parameters; line length is represented by its computed endpoints. Values, previews and input widgets remain transient until the normal entity-created document transaction. The v3 schema and analytic geometry are unchanged.

### v0.0.9 follow-up — accessible live dimension input

The original popup intentionally hid its QLineEdit until the first numeric key and set the whole widget mouse-transparent, so clicking the readout could not start input. Valid typed values were applied only on Tab/Enter. The input is now visible whenever dimensions are available, accepts click focus, and can be activated by Tab or the existing type-first path. Construction presses explicitly focus the viewport. `focusNextPrevChild` handles Tab because Qt normally consumes it before `keyPressEvent`.

Input visibility and active editing are separate states: merely displaying the field does not suppress normal construction releases. The popup anchors once per construction stage rather than following the pointer, and pointer construction updates pause during text entry. Valid `textEdited` values update only transient tool dimensions/previews; document creation still requires Enter. Invalid intermediate text remains uncommitted and Escape cancels. Explicit focus tests send keys to QApplication.focusWidget rather than directly targeting the intended widget.

## v0.0.10 — analytic material regions and parametric extrusion

`profiles.py` builds analytic OCCT wires from the same immutable Rectangle/Circle/Slot parameters used by sketch regeneration. OCCT wire-to-wire minimum distance rejects crossing, touching and coincident boundaries within 1e-7 mm. For disjoint boundaries, exact face classification of a boundary sample determines strict containment. Containment depth defines even/odd material. An even-depth boundary plus its immediate odd-depth children becomes a face with reversed hole wires, validated before use. Islands form separate regions. Ambiguous boundaries invalidate their ancestors and descendants; unrelated isolated regions remain eligible. Line-containing sketches and more than 256 entities are explicitly rejected rather than ignoring potential holes. No display-polyline sampling determines regions.

`ExtrudeParameters` stores sketch UUID, outer entity UUID, sorted hole UUID tuple and nonzero signed normal distance. Regeneration resolves these keys against current analytic regions, requiring the same immediate-hole set, then builds and validates a positive-volume OCCT prism. Source dimensions/positions can change while identity persists; topology changes fail the entire candidate transaction. New holes cannot silently disappear into an old extrusion. Deletion rejects surviving feature dependencies and referenced profile boundaries; deleting the dependent extrusion first permits source deletion. Undo/Redo restores all definitions and regenerates all shapes before committing.

The existing ordered Feature architecture gains one operation type. `Document.solid_shapes` maps feature IDs to individual B-rep bodies; `shape` aggregates them as a compound without union. Future multi-profile or boolean features can consume feature/body references through the same candidate regeneration path; no mesh or transient face index is persisted. This pass deliberately implements only separate New Body prisms, not Join/Cut or a face-subshape naming system.

`ui/profile_view.py` provides explicit Select Profile mode, ray/plane intersection, exact material-face classification, nearest visible-plane picking and an unpickable translucent selected-region actor. Coincident candidate regions from multiple sketches are rejected; users enter one sketch to disambiguate. Solid occlusion is respected outside sketch mode. It caches region analysis only until the next document refresh. Tool changes and sketch transitions clear transient region selection. Extrude uses a signed-distance dialog; resulting features have editable distance properties and source-sketch reentry. Cancel or failed validation leaves geometry/history unchanged. The separate initial box is session-hidden after extrusion/open, with View → Show base box restoring it. The display status labels summed body volume explicitly when needed.

V4 extends strict persistence with extrusion parameters and feature references; v1–v3 still load and sketch-only saves remain v3. Serialized data contains no native shapes, region faces or display caches. Existing file size/count/atomic-save rules remain. No dependencies changed. No PR #14 work is included or started.

## PR #13 rendering follow-up — empty-plane clipping

A tiny extruded part reproduced a stale clipping range of 0.058165–0.177723 mm. Entering a new empty sketch placed the eye 10 mm from its plane, but all geometry/guide bounds were excluded or empty, so `update_clipping` returned without replacing that range. The origin projected to depth 83.155 rather than [0,1]. Choosing Line and clicking still produced no preview bounds, leaving the range stale until subsequent construction/navigation changed bounds.

Active sketch clipping now includes the current plane footprint around the projected camera focal point, matching the grid's viewport coverage even with grid visibility off. This is clipping-only data, excluded from Fit and document state; distant offscreen origins do not expand it. Existing geometry and live preview bounds still contribute. A renderer StartEvent refreshes clipping during active sketch editing after display preparation, covering camera changes that render before InteractionEvent. Orthographic eye backing retains screen projection, focal point, orientation and scale. Outside editing, Previous View and solid occlusion retain their existing behavior; depth testing and guide offsets are unchanged.

## v0.0.11 — semantic planar face attachments

`attachments.py` defines feature-construction naming and analytic frame resolution without UI dependencies. Boxes expose BRepPrimAPI's named Back/Front/Left/Right/Bottom/Top faces as −X/+X/−Y/+Y/−Z/+Z. Extrusions expose FirstShape/LastShape as Start/End caps. Rectangle edges and slot straight tangent segments have identities derived explicitly from entity parameters; their endpoint pairs identify exact source-region edges, then OCCT prism Generated(edge) identifies each side. Ambiguous/nonplanar matches are not published. Hole boundaries retain their own UUIDs and oriented walls. Face picking uses IsSame against these regenerated maps, never persistent mesh cells or global face order.

FaceReference stores parent UUID, semantic face and, for sides, boundary UUID plus named parameter segment. SketchParameters gains FACE with attachment and last resolved PlaneFrame. Origin planes keep their original API. Each successful regeneration replaces the derived frame before analytic sketch construction and downstream extrusion. Box frames use their analytic plane location and deterministic world-up. Caps anchor at the source origin plus signed distance, preserving source U and the initial cap normal sense transported through the source frame (so reversing depth does not mirror the sketch); side anchors follow the named segment start, V follows the source normal and U is V×outward-normal. These are orthonormal, right-handed frames; camera state never enters resolution. Camera presentation uses world-up independently of the stored frame.

Ordered dependency/schema/kernel errors still reject candidates atomically. A semantic face that disappears is a recoverable AttachmentError: the feature remains with its local parameters and last resolved frame, receives an invalid status, and creates no sketch shape. Dependent features receive unresolved dependency statuses and produce no shapes. Unrelated features continue regenerating. Undo/Redo snapshots include these states; restoring the reference recovers the chain. Missing/forward/cyclic feature references remain hard errors. This intentionally extends the earlier all-or-nothing geometry model only for unresolved attachments. No stale B-rep is used for downstream generation.

UI excludes unresolved sketches from display, snapping and profile picking, prevents reentry, and shows parent/face plus unresolved diagnostics in the browser/properties. Parent deletion remains dependency-protected. Cache keys now include the resolved frame, so moving a parent updates curves even when entity parameters and tessellation count are unchanged; origin markers and guides use the new local origin. A plain right-click on a solid face opens New Sketch without disturbing Shift pan/alignment. A selected face preserves a mixed selection batch; an unselected face replaces it.

V5 persists semantic references and last resolved orthonormal frames, not generated face maps, B-reps or display data. Resolved frames are recomputed from parents on load; stored frames retain unresolved parameter context. Origin-only saves remain v3 and ordinary extrusion saves remain v4. V1–v4 loading, strict validation, size/count limits and atomic saving remain. No dependencies, boolean operations, curved-surface sketching, projection, general naming, constraints, reassign-plane or transform/import UI are introduced.

## Sketch visibility usability follow-up

Settings → Show base box is always available, even without extrusions. Until explicitly toggled it retains the prior automatic default; a user choice becomes a session preference that survives New/Open, refresh and history actions. Display filtering now permits an empty compound instead of falling back to the full model, so hiding the only body is effective. Empty display meshes retain the last meaningful zoom span. The toggle rebuilds display solids and redraws without resetting parameter fields, construction dimensions or live previews. No document parameters, dependencies or history change.

Face-attached editing keeps displayed solids at 35% opacity plus boundary edges and shows all resolved sketch curves as placement references; the grid remains visible through the host surface. Origin-plane editing remains isolated. Viewport entity hits/highlights are restricted to the active sketch during editing, and active curves can be selected through translucent reference solids. Profile selection retains its active-sketch filter. Finish restores opaque model solids and ordinary depth-aware model picking. No global depth-test changes, geometric offsets or document-format changes.

## v0.0.12 — Boolean results, extrusion operations and display modes

`BooleanParameters` stores operation, target UUID and ordered tool UUIDs (up to 31). `ExtrudeParameters` adds New Body/Join/Cut/Intersect, explicit target, distance/Through All and signed direction. Existing positional APIs/defaults remain New Body. Dependency tuples must exactly match operation inputs; targets must be earlier solid features and current at that history point. Ordered regeneration retains all feature solids in `solid_shapes`, while `active_body_ids` tracks current results. Successful operations consume input body IDs and publish their own; `shape` and viewport display include only active results. Sketch attachments may still reference historical original parents.

`booleans.py` uses non-destructive OCCT Fuse/Cut/Common, positive overlap checks, kernel validity and exactly-one-solid validation. Touching-only/disconnected/no-effect operations and split/empty results are conservatively rejected. Join visits an overlapping pending tool at each step so a connected chain need not be selected in geometric order. Through All projects target bounding-box corners onto the chosen sketch-normal direction and adds a bounded margin beyond its farthest extent; distance is recomputed on every regeneration. Distance sign never changes operation type.

Existing operation overlap failures retain parameters with an invalid status and no result solid; dependent features are blocked. New invalid operations are rejected atomically. Schema/dependency errors and existing sketch-region topology errors keep their prior atomic rejection. No Boolean face map is published: new output-face attachments are rejected, and changing a previously named prism into an operation explicitly unresolves its dependent face sketches. Historical-parent references are never redirected to a Boolean output. Prism face history is normalized to the actual closed solid's orientation, correcting outward cap normals on negative sweeps while preserving already-stored sketch frames.

`ui/operation_panel.py` is a modeless dock. It builds a separate candidate Document for preview, renders candidate current bodies in orange instead of the old solid model, and commits exactly one validated feature transaction on Apply. Changed fields invalidate preview; Cancel restores the current display without history changes. References are explicit, target/tool names are shown, and a baseline feature snapshot prevents committing a stale candidate. Current/historical body labels, Combine actions and operation editing integrate with browser/properties. Preview regeneration is synchronous; tool membership editing beyond the originally selected Combine set is deferred.

V6 persists Boolean definitions and operation extrusion parameters; ordinary old-style documents continue saving v3/v4/v5 as appropriate. Legacy v1–v5 defaults to New Body. Strict IDs/dependency validation, atomic saves, Undo/Redo and size/count limits remain. Display modes are session state. CAD Wireframe draws genuine edge meshes, Mesh Debug deliberately draws surface triangulation, and face picking temporarily uses the original surface representation without rendering it. Geometry refresh reapplies the selected mode; sketch visibility routes through the same state. W/S/P Qt events cannot invoke inherited VTK representation changes. No fillets, chamfers, direct Push/Pull, export, constraints, topology naming or new primitives.

## Construction geometry

Origin frames are canonical local coordinate systems. A face-attached sketch
uses the semantic face resolver and stores its last resolved frame. An offset
plane is a feature with one earlier dependency. It uses a canonical origin
frame, an evaluated construction-plane frame, or the same semantic face resolver.
Its frame translates the support origin by the signed offset along the normal,
retaining U and V. Construction-plane sketches retain their parent UUID and
evaluate their unchanged local entities in the regenerated frame. An unresolved
face blocks the plane and its dependents through ordinary feature status. The
document rejects forward and cyclic references before evaluation.

New face-referenced offset planes derive the normal from the oriented face in
the evaluated solid. OCCT's generated-face handle can carry a different
orientation from the face in the result. The plane axis can also oppose
the surface's X × Y when OCCT uses an indirect plane. The resolver matches
the exact face with IsSame, computes X × Y, and applies the solid face's
topological reversal. When necessary it reverses V together with the normal
to preserve U, orthonormality, and handedness.

The optional schema 16 `outward` flag records this convention for new
face-referenced planes. Earlier schema 16 planes keep the historical frame
convention when loaded and edited, and direct face-attached sketches keep
their existing coordinate contract. This preserves signed offsets and attached
model geometry saved before the correction.

The display center is evaluated separately. Face-backed indicators use the
trimmed face's area centroid, projected onto the offset plane. Chained planes
project the parent's display center, and origin-backed indicators use their
frame origin. The document's evaluated display cache recomputes these points
on regeneration. The points and preview arrow are excluded from serialization.
Indicator sizing uses the existing base-model scale. Sketch camera targeting
continues to use the established sketch workflow.

Line and Circle carry an optional construction designation. The sketch
evaluator, selection, and snap queries still receive the complete entity list.
The material-region entry point filters the list before either line-cycle or
primitive analysis. Sketch display generates dashed paths from the existing
polylines and retains the continuous paths for picking. Plane surfaces are
translucent viewport decoration selected through the browser. They contribute
no solid geometry and stay outside the solid picker.

Schema 16 stores offset-plane definitions, optional visibility, linked sketch
frames, and designated lines and circles. The writer emits earlier schemas for
documents that use only earlier features. Plane preview state and sketch
construction mode are session-only. Visibility and construction designation
participate in document history.

## Intersection-aware sketch regions

The original profile path resolves legacy outer, hole, and line-member
references through its original even/odd classifier. New selection uses
an analytic arrangement, retaining a legacy reference when an unchanged
cell has the same complete loops. This lets existing documents regenerate
with the exact previous interpretation while exposing nested interior cells
and intersecting boundaries to new selections.

The arrangement expands the existing sketch entities into their OCCT line and
circle edges in local XY. It excludes construction entities before analysis.
OCCT splits a padded planar carrier face with the edges and publishes split-edge
history. The cell incident to the carrier border is the exterior. For each
remaining cell, the evaluator keeps directed boundary wires and discards
internal dangling chains. It verifies analytic endpoint gaps against the
existing 1e-7 mm tolerance, validates positive-area OCCT faces, then locates the
faces in the sketch frame. No viewport tessellation enters classification.

Each split edge traces back to source entity and primitive edge IDs. Segment
order and direction, the source curves meeting at each endpoint, and their
signed crossing directions identify each directed boundary. The evaluator
canonicalizes the cyclic start of each ring and sorts the holes. A UUID digest
of that signature, plus the sorted source entity IDs, is persisted for new
cell references in schema 17. Coincident input edges retain all source IDs.
A duplicate signature, a missing cell, or a changed boundary signature
cannot resolve to a substitute. A change that crosses a periodic seam or
alters the segmentation can require reselection even when a similar region
remains visible. Unaffected cells are retained where the kernel can classify
them independently. Kernel split warnings and complexity limits reject
the arrangement with feedback.

Prisms consume the evaluated faces and reuse the existing Boolean pipeline.
Multi-cell New Body and Intersect first fuse connected tools. Join and Cut
retain the existing multi-tool policy. Legacy side names still refer to whole
primitive edges. Split side faces can be selected with the existing exact
current-face mechanism, while arrangement prisms publish ordinary cap history.

A bounded cache keys arrangements by immutable ordinary entities and frame.
The viewport also reuses the results until document refresh and classifies
hover/click points on the analytic faces. Hover and selection tessellate only
the corresponding cells for display. The evaluator caps candidate edge pairs,
split edges, and cells in addition to the existing ordinary entity limit.

## Native documents and file dialogs

HERO-CAD identifies native documents by the case-insensitive `.hcad` extension
and exact `hero-cad` JSON marker. The feature schemas and their version
numbers are unchanged. Work Order #046 supersedes the filename and marker
conventions described in the historical PR #18 section below.

Open and Save As share a widget-based `QFileDialog`, with a common document
filter and inherited HERO dialog and control styles. The palette controller
applies selection colors to document file views and filename fields. Save As
sets focus and selects the basename in Qt's `fileNameEdit` when the dialog
is shown. The suffix is applied before Qt checks for an existing destination.
Open uses Qt's existing-file mode and its built-in keyboard and mouse navigation.
The last successful document directory is stored in application settings
under `documents/last_directory`.
See the [Qt 6.8 QFileDialog API](https://doc.qt.io/qt-6.8/qfiledialog.html)
for widget mode, default suffixes and overwrite confirmation.

## PR #18 — HERO-CAD identity migration

The import root is hero_cad, distribution/console command hero-cad, and Qt application/display/window name HERO-CAD. Application version metadata uses the existing package version. Python package discovery explicitly includes hero_cad only. There is no old-package alias, modeling change, visual-layout change or dependency upgrade.

The JSON "star-cad" marker and .starcad extension are deliberately retained. No schema/version bump or frame/parameter rewrite is introduced for branding. Pre-rename fixtures cover v1–v6, including face attachments and Boolean/Through All results, with hashes and kernel expectations. Fixture tests verify unchanged source files, regenerated geometry and history, and identical v3–v6 serialized data.

MIGRATION.md distinguishes current and planned repository URLs, documents replacing the old editable distribution, and supplies the owner's post-merge remote/settings checklist. Existing validation commands and CI links remain historical evidence. No repository settings or logo assets are changed.


## PR #19 — sketch context and evaluated planar face identity

Confirmed causes: SketchView.update explicitly set solid visibility false for origin-plane sketches; the same attachment-only gate isolated other sketches and retained an opaque grid. ProfileView applied opaque model occlusion even to the active sketch. Boolean regeneration explicitly replaced face maps with empty dictionaries. identify_face searched all historical maps, so an unchanged surviving face could resolve to a consumed input instead of the displayed output. No persistent face-occupied flag exists. Finished sketch curves also took exclusive precedence over the underlying face context action.

All active sketches now retain the display-filtered current bodies at 35% opacity, reference curves and a 40% grid. Display mode/base-box preferences still filter the same meshes; no document visibility flags are added. Active entity and profile picking bypass solid occlusion; model mode retains normal occlusion. Camera entry/Finish and navigation paths are unchanged. Curve context menus retain their existing actions and additionally offer New Sketch for a supported face beneath the pointer.

face_history.py tracks every named primitive face, including circle/slot curved walls as ancestry-only inputs. Boolean builders retain non-destructive OCCT Modified/Generated/unchanged face history at every sequential operation step. Result faces receive sets of source feature UUID + semantic boundary tokens. The fingerprint combines own ancestry, ancestry split counts, and the sorted multiset of edge-adjacent face ancestry/split counts. Only unique planar fingerprints with complete local ancestry are published. Shared edges are actual OCCT topology; coplanarity alone never equates regions. No persisted face index, mesh cell, centroid, nearest-plane search or ordinal suffix is used. Hashes compact the canonical signature; traversal order is irrelevant.

New picking searches only active evaluated bodies. Each new evaluated reference stores the selected result-feature UUID plus its fingerprint. Regeneration resolves against that feature's output at its position in ordered history, even after later operations consume it. Original box/prism references remain unchanged. Boolean face frames come from the oriented analytic source surface with deterministic world-up, never the camera or click point. Ordinary dimensional changes retaining ancestry/neighborhood regenerate the plane; topology changes, missing history or ambiguous neighborhoods leave the sketch unresolved, retain its local entities/last frame and block downstream geometry. Undo or restoring topology recovers it. This deliberately fails conservatively: split/merge changes elsewhere in the same ancestry group can also invalidate a reference. Symmetric regions with identical ancestry neighborhoods are unsupported; no general naming rewrite or reassignment UI is introduced.

V7 adds evaluated reference identities within the existing attachment fields (face=evaluated, boundary_id=null, segment=64-character lowercase SHA-256). Older versions reject that reference kind; documents without evaluated attachments keep their prior v3–v6 serialization. The .starcad extension, star-cad marker, strict dependency/frame validation, atomic save and historical geometry remain unchanged. B-reps, face maps and lineage graphs are regenerated rather than serialized. No dependencies or modeling operations are added.


## PR #20 — closed line profiles, X-Ray and display refinement

line_profiles.py builds a local endpoint graph using the existing absolute 1e-7 mm kernel/region tolerance. Clustering refuses transitive groups whose diameter exceeds tolerance. Degree-two components with at least three non-overlapping segments produce simple cycles, normalized CCW in the sketch frame. A translated shoelace sum avoids far-origin area cancellation. Non-endpoint intersections, overlapping/duplicate edges, and degree>2 junctions reject profile analysis rather than selecting an arbitrary cycle. Open chains remain unfilled; touching primitive boundaries invalidates the affected material region. No trimming, constraint solving, endpoint movement or stored healing occurs. Exact source edges enter transient OCCT wires with shared kernel-tolerance vertices. The existing 256-entity profile-analysis bound includes lines and open geometry.

A loop key is UUIDv5 over sorted member line UUIDs. Traversal order and line direction do not determine the key. Region.boundary_ids / line_ids identify all actual source members across outer and hole boundaries. Polygon wires use the existing even/odd region classifier, signed prism builder, preview panel, Boolean operations, Through All and face history. Named prism line sides use source line UUID + segment=line; no generated side index is persisted. V8 extrusion parameters retain sorted line_ids as well as the selected outer/hole boundary keys. This protects deletion even while references are unresolved and validates exact member identity on regeneration. Plain line sketches keep the prior sketch serialization; existing v1–v7 files remain supported and primitive-only documents keep their prior version/fields.

An accepted line-based extrusion whose loop becomes open/ambiguous raises recoverable ProfileError, retaining parameters while suppressing its output and downstream geometry. Closing the original members restores it. This permits ordinary vertex edits through the existing one-line-at-a-time properties UI without introducing constraints or silently moving neighboring endpoints. New invalid selections cannot commit. Primitive-only extrusion topology failures retain their prior atomic-rejection behavior; mismatched stored line membership remains a hard validation error. The same document transaction, Undo/Redo, schema and atomic-save paths apply.

Viewport owns an explicit session X-Ray state. A shared apply_solid_style composes it with sketch context and existing display-mode/visibility filtering: Off means opaque model/35% sketch context; Celadon/Orange mean 85% solid opacity in both. Toolbar and View menu synchronize through xrayChanged. The body actor uses the established colors; Orange mode uses a brighter warm selection overlay. Sketch actors, guides and the independent operation-preview actor are excluded from that style update. No preferences enter document geometry/history or persistence, and no slider is introduced.

The original solid display path used 0.1 mm / 0.2 rad meshing and supplied no point normals. PR #20 uses 0.02 mm / 0.08 rad plus BRepLProp analytic UV normals, respecting face orientation and locations. Per-face vertex separation prevents smoothing across CAD corners. Circular boundary samples also satisfy the angular target so outlines do not retain the old coarse sampling. Face/edge cell IDs and B-rep subshape enumeration remain intact. Undefined normals on exotic singular surfaces retain the previous mapper fallback; no such surfaces are added here. Display mesh generation still occurs only on geometry refresh/preview, never ordinary pan/orbit/zoom or X-Ray changes. This is a bounded fixed-quality improvement, not screen-adaptive solid remeshing or a geometric precision change.


## PR #21 — shared commands and viewport tool island

ui/commands.py is a named catalogue of existing QActions with applicable island contexts, descriptions and disabled reasons. The QAction remains the sole callback/shortcut/enabled/check-state object. QToolButton.setDefaultAction presents those same objects in the overlay; registration never reconnects existing callbacks or copies shortcuts. The sketch toolbar dropdown now dispatches the same construction actions as the island; ToolController.name and toolChanged synchronize checks and the dropdown. Shared New Sketch resolves a current supported face or the explicitly selected browser origin plane. Browser plane selection clears old solid selections to keep that choice unambiguous. Existing profile, extrusion, Combine, Finish, view and history actions keep their underlying application methods. Relevant face/browser menus reuse the same actions where practical.

Slot is a UI alias for CircleTool(slot_mode=True), following its existing radius/release/second-center stages and dimension component; no new primitive or geometry pipeline exists. Shift+Circle still samples Shift only at initiation. Command availability is refreshed from the actual sketch, current selection, resolved status and profile. Transient stale browser keys during Undo/refresh are tolerated. Selecting an entity only updates state, never dispatches a construction action. Parameterized curve-context actions retain their explicit picked-reference callbacks into the existing application operation. The catalogue is intentionally static at window construction; not every legacy file/property action is migrated, and no dynamic plugins or configurable scripting are introduced.

ui/tool_island.py is a QWidget/QFrame child of the VTK viewport, not a desktop floating window or full-viewport input sheet. It covers only its rectangular bounds. Header-only left dragging adjusts viewport-local coordinates; island blank-area mouse/wheel/double-click events are consumed so they cannot become navigation. Outside events remain on the viewport. Compact/Medium/Expanded presets use fixed requested dimensions and reflow one/two/three columns; vertical scrolling retains access when necessary. Context swaps retain position, preset and collapse state. A 224×180 logical-pixel viewport minimum and bounded hint height preserve one usable column/header in small windows. Effective dimensions/position clamp on actual viewport resize (including dock/toolbar changes); preferred position/preset remain intact so space recovery restores them. Collapsed expansion can also clamp if the expanded footprint no longer fits. No camera/model state is saved or changed by layout actions.

QSettings('HERO-CAD','HERO-CAD'), under tool_island/v1, stores x/y pixels relative to the viewport, size preset, collapsed and requested visibility. Invalid settings fall back or clamp. Explicit user changes sync immediately; dragging writes on release, not each move. Successful window close syncs again. Defaults are visible, Medium, expanded and upper-right. Preferences are not document parameters and are unaffected by New/Open or Undo/Redo. Existing windows/toolbars/docks are not otherwise rearranged. Tests inject isolated INI settings, including a fresh-process read, so user layout cannot contaminate tests or be overwritten by them. No document schema, feature engine, B-rep precision, X-Ray or rendering architecture changes.

## PR #22 — result-validated Join and temporary input recovery

Join validates each actual Fuse result as one valid positive-volume solid rather
than requiring Common volume, permitting genuine face contact. Cut/Intersect keep
their overlap checks. Accepted builders feed the existing face-history path.
History/cancel synchronizes the profile action and router; Escape cancels active
construction, while history refresh preserves a valid selected tool. Preview
candidates are discarded on completion. Camera/preferences are not reset.
Grid appearance uses application QSettings, bounded projected local-coordinate
labels, existing exact adaptive intervals and the unchanged snap system.
See docs/RELIABILITY_GRID.md for causes, reproduction precision, controls and limits.

## PR #23 — persistent ancestry witnesses

The existing semantic seeds/OCCT Modified/Generated/IsDeleted lineage and evaluated
signature system is extended, not replaced. Eligible new evaluated FaceReferences
persist FaceSupport (construction origins, fixed planar root, source-local point,
normal sense and original sibling count). V9 adds only this optional metadata;
v1–v8 and legacy exact-only references retain their prior interpretation.
New supported frames derive from the construction root and stored sense using
the existing attached_frame as the resolved/last-resolved world frame. Resolution
requires known ancestry and support plane, then a unique exact signature or one
interior descendant containing the transported point. Boundary ambiguity,
missing roots/points and sibling-count reductions produce controlled diagnostics
and suppress dependents, never a cached-plane/index/nearest-face fallback.
Document exposes derived face_lineages/source_faces and a construction-face
face_descendants query. Native caches are not serialized and publish only after
a successful candidate. Viewport indices remain transient; picks now retain the
interior point used by new references. See docs/PERSISTENT_REFERENCES.md for the
architecture inventory, conservative limits, compatibility and desktop checks.

## PR #24 — explicit current-face creation

New selection verifies unique actual current-body ownership independently of the
semantic publication map. Unpublished but source-supported faces can establish
FaceSupport and must immediately resolve to the selected face. Without usable
source support, optional FaceSnapshot stores an interior witness plus a checked,
order-independent planar line/circle geometry digest, scoped to the owner UUID.
Historical resolution never calls the creation factory: snapshots require the
unique checked geometry; PR #23 source/legacy rules remain unchanged. V10 adds
only optional snapshot data; older schemas stay readable and authoritative
geometry/precision are unchanged. Circular prism source-edge association now
checks radius as well as center, fixing concentric-wall identities that caused
both adjacent caps to be excluded after Cut. See docs/CURRENT_FACE_ATTACHMENTS.md
for exact reproduction, safety boundaries and desktop checks.

## PR #25 — quick extrusion and explicit sketch inspection

OperationPanel remains the sole definition/preview/commit implementation. New
Extrude opens its compact nonmodal floating presentation with a strict raw text
field, immediate focus, signed mm parsing and a 180 ms single-shot preview timer.
Enter validates/previews as needed and commits once; Escape/Cancel stops timers
and restores display/input state. Existing dock-based edit/combine controls and
Properties remain; Advanced exposes existing Through All/direction. The raw
quick-input value reaches ExtrudeParameters without spin-box display rounding.
A shared-camera foreground renderer displays active sketch/explicitly scoped
profile inspection using cached existing paths. Body/reference depth, real
frames, hit-testing and model-view occlusion remain. Browser-scoped Select Profile
provides intentional access through bodies; unscoped picking stays conservative.
No parameters, schema, B-rep, reference system or navigation architecture change.
See docs/EXTRUSION_QUICK_INPUT.md for causes, controls, screenshot and desktop QA.

## PR #26 — bounded presentation changes

The existing grid actors precompose guide color/strength to avoid translucent
crossing accumulation. Grid-only vertex raster alignment at exact horizontal/
vertical face normal stabilizes 1/2-pixel minor/major coverage, leaving world mesh,
1–2–5 spacing and snapping untouched. Numeric labels retain local coordinates.
Cached analytic planar normals drive Auto CAD-edge contrast at render time;
ordinary depth, selected actor and sketch foreground pass remain independent.
Feature.sketch_visible is display metadata ignored by feature evaluation.
Visibility-only transactions reuse native caches; new extrusion commits can hide
its source in that same transaction. Optional v11 sketch-visible metadata uses
existing history/atomic persistence, with v1–v10 defaults unchanged. Browser column
input bypasses selection and does not refresh/remesh solids. See
docs/VIEWPORT_CLARITY.md for rendering evidence, file compatibility and limits.

## PR #27 — preferences and local desktop integration

preferences.py owns a bounded typed catalogue over existing QSettings keys,
adding persistent identifiers for established session-only display/input options.
Preferences validates startup values and signals changes. The preferences dialog
and existing quick controls use that same store and existing behavior callbacks;
island layout writes go through it too. Category resets exclude documents and
unrelated settings. Per-sketch visibility remains document state; navigation and
base-box session semantics are unchanged. See docs/PREFERENCES.md for the audit.

The optional hero-cad-install-launcher command generates per-user XDG desktop,
wrapper, icon-copy and ownership-manifest files from the current Python/console
entry point. It requires supplied approved artwork; none is invented/bundled.
The app declares its desktop-file identity and loads the installed icon. No
standalone packaging, system-wide installer or geometry/schema change is added.
See docs/DESKTOP_LAUNCHER.md for startup and maintenance limits.


## Work Order #028 — history foundation audit

For the consolidated current behavior (including features added after the early
milestone sections), see [PARAMETRIC_HISTORY_AUDIT.md](docs/PARAMETRIC_HISTORY_AUDIT.md).
`Document._restore` explicitly evaluates accepted history snapshots, allowing
recoverable failures for features absent from the current document. Ordinary new
operation validation stays unchanged. Final compound construction completes before
publishing active-body/reference caches; failure becomes a document FeatureError
and leaves the previous state and stacks intact. No graph, timeline or persistence
rewrite is introduced.

## PR #35 — one-edge chamfer features

ChamferParameters joins the existing immutable feature parameter catalogue.
Ordered Document evaluation resolves the explicit upstream body's straight edge
using a checked segment/adjacent-ancestry witness, then calls OCCT's native
chamfer builder. Existing face history propagates through that builder and seeds
its generated bevel face. No viewport index becomes a persistent edge identity.
Failed direct edits abort the transaction; unchanged chamfer definitions made
invalid by upstream edits remain unresolved and recover through normal history.
The shared OperationPanel previews candidate Documents and commits through
set_features; browser/Properties/commands remain presentations of those features.
Minimal v12 persistence stores parameters only. See docs/CHAMFERS.md for the
reference boundary, tangent-chain refusal, workflow and validation scope.

## PR #36 — scoped operation presentation

ui/operation_appearance.py owns a small scoped palette and global/logical opening
placement for the existing floating OperationPanel. Native Qt scroll containment
handles constrained screens. Opening focus/placement is one-shot, with no island
follow/docking relationship. ConstructionDimensions imports only matching styles;
its context anchor and event handling are unchanged. Feature evaluation/history,
persistence and all unrelated widget styles are untouched. See
[OPERATION_APPEARANCE.md](docs/OPERATION_APPEARANCE.md) for placement and platform limits.


## PR #38 — circular and arc-edge chamfers

The same EdgeReference/ChamferParameters and native single-edge builder now accept
analytic lines, circles and circular arcs classified by BRepAdaptor_Curve. Full
circles store center/radius/unsigned axis without a seam; arcs add sorted endpoints
and a geometric midpoint to distinguish complementary trims. Both require the
same adjacent construction ancestry and unique match in the explicit target body.
No nearest-edge fallback, new topology naming, caching or scheduling is added.
V13 extends only curved edge records; straight-only chamfers retain v12. Existing
sequential transactions, unresolved recovery, face lineage and operation styling
are preserved. Rounded-slot tangent contours remain rejected; independent partial
arcs can succeed. See docs/CHAMFERS.md for exact scope and tests.


## PR #39 — explicit multi-edge chamfers and tangent selection

ChamferParameters now stores a canonical immutable edge-witness tuple. The existing
single-edge constructor/accessor and v12/v13 records remain compatible. V14 adds
only multi-edge collections and checked witness-derived bevel-root segments.
Resolution scans one explicit body's candidates for all requested witnesses.
One native chamfer builder accepts the complete collection; its contour union
must include every selected edge and no unselected edge before Build. Transactions,
unresolved suppression/recovery and sequential regeneration are unchanged.

The explicit context action walks analytic endpoint tangents within one current
body (1e-7 mm endpoint and 1e-5 rad angular tolerance), rejecting ambiguous branches
and terminating closed loops. It only changes Viewport.selections and the existing
combined highlight; no geometry builder or history mutation runs. Shift selection,
preview, Properties and operation styles/placement reuse their existing paths.
Multiple bevel roots use persistent edge witness digests, never traversal indices.
See docs/CHAMFERS.md for limits, persistence and test coverage.

## Work Order #042 — staged document/display publication

Window editing paths use a staging copy of the existing Document with independent
history lists. Existing evaluation/rejection and leaf-sketch reuse run once on
that candidate. A baseline/owner check precedes adoption into the original
Document object; adoption does not regenerate or replace saved-file metadata.
Viewport solid meshes/maps and changed sketch/support layers are prepared with
detached mappers. Their buffers are referenced, not deep-copied. A synchronous
reference swap retains previous document/display resources for rollback; signals,
selection clearing and rendering follow publication. Prepared resources feed the
normal refresh, avoiding a second mesh build. Operation Apply can adopt a preview
candidate and reuse its matching surface. Preview cancellation restores retained
mappings rather than remeshing. Transient failures extend existing FeatureError/
FeatureStatus diagnostics. No geometry algorithm, schema, dependency scheduler or
renderer framework changes. See [the scope and remaining callback/external-mutation
limits](docs/atomic-document-display-042.md).


## Work Order #043 — multiple material regions, one extrusion

ProfileView retains a same-sketch region tuple and one combined orange highlight;
its existing single-selection accessor serves existing availability/signals.
The classifier, geometry authority and picking/occlusion rules are unchanged.
Immutable ProfileReference records extend ExtrudeParameters with canonical
additional_profiles. Minimal v15 serialization stores exact outer/hole/line IDs;
single-profile records retain their previous schema. Profile-scoped cap ancestry
uses the outer UUID to distinguish prism caps while preserving legacy cap keys.
One feature evaluates all selected prisms and the existing validated multi-tool
Cut/Join. One connected resulting body remains mandatory. Classification is shared
within a multi-profile evaluation; no scheduler/cache framework is added.
Preview/Apply use the existing PR42 candidate/prepared-display publication and
preview-surface reuse. See [limits and evidence](docs/MULTI_PROFILE_EXTRUSION.md).

## Work Order #044 — experimental palette laboratory

palette.py contains a bounded appearance-role registry and strict complete JSON
format. Optional color overrides and the Custom switch use the existing Preferences/
QSettings catalogue; validated batches publish once to the appearance bridge.
ui/palette_controller.py repaints scoped existing styles, actors, guides and browser
icons without document mutation, mesh preparation, profile clearing or history
rebuilding. ui/palette_editor.py is a removable modeless editor. Native/contextual
fallbacks remain unchanged when no override exists; JSON override metadata preserves
them during round-trip. Existing renderer callbacks consult overrides so lighting,
opacity and quality rules stay authoritative. Guide recoloring is independent of
guide mesh generation. No theming framework, renderer/document schema rewrite,
new dependency or body-specific color state. See docs/UI_PALETTE_044.md.

## Work Order #045 — bounded palette refinements

Six optional mode sketch roles inherit original globals in the same existing
palette catalogue/controller. The viewport style callback recolors the same three
sketch actors; profile fill remains separate. Mode changes only recolor existing
guides, preserving meshes/selection. Automatic/Manual foreground policy is a hidden
Preferences choice; focus protection remains independent. Scoped pseudo-state text
rules override existing operation rules at equal specificity, and the editor reports
Automatic substitutions. The original Finish Sketch QAction's toolbar widget gets
an enabled-state style, without completion changes. V1 accepts its 55 original
required roles plus optional extensions and contrast metadata, preserving legacy
override masks; exports contain current effective colors and explicit masks.
No renderer, document, history or theme-system replacement. See docs/SKETCH_APPEARANCE_045.md.


## PR #51 final refinements — unified references and planar loyalty

`sketch_references` expands immutable completed Line/Rectangle/Circle/Slot
parameters into the same transient point/line/arc targets as coplanar OCCT model
edges. Construction status does not remove useful references. Source entity UUID
and segment ordinal identify temporary feedback, never persistent constraints.
The local target cache keys the completed-entity tuple; the combined cache also
keys model-reference identity. Creation, editing, deletion, conversion, Undo and
load replace those immutable inputs. Transient previews are not enumerated.

Line acquisition interpolates analytic endpoints. Circular boundary acquisition
minimizes screen distance on C+A cos(t)+B sin(t) using the stationary quartic in
tan(t/2), checks real roots and trimmed endpoints, and returns an analytic local
point. NumPy is already a locked VTK runtime dependency. Neither topology nor
committed coordinates use display tessellation. Orthographic/oblique projection
is supported; edge-on or nonunique acquisition is rejected. Resolver priorities
are precise points, midpoints, boundaries, grid, free; origin/center bias and
bounded previous-target retention stabilize small/nearby targets. Shared endpoints
remain eligible; no general intersection-point acquisition is introduced.

Planar loyalty separates active sketch frame, reference coordinates and camera.
The existing ray-plane intersection remains the input authority; references
return local UV only, and tools commit through the unchanged frame. A camera
change cannot adopt another reference plane. The existing visible-face alignment
changes camera state only. Future Look at Sketch and projected references remain
separate capabilities. No native document/schema change or associative constraint
is introduced.

ConstructionDimensions keeps a stage-sized footprint and relocates around a
14-logical-pixel cursor guard only in mouse mode. Popup-child mouse moves forward
to the existing viewport handler. Tab/typing pins numeric entry; Ctrl before mouse
approach permits deliberate field access. Numeric mode only clamps on viewport
resize. Readouts share locale-aware trailing-zero formatting at the existing
nine-decimal sketch-editor precision without mutating stored values. Popup moves
continue through the bounded old/new island invalidation, without continuous
repaints or solid regeneration.

## Mobile housing sprint

Open Arc entities feed exact trimmed circles into the existing arrangement;
source sketches remain immutable independent parameters. Housing kernels use
OCCT Revol, ThickSolid/Boolean inward offset, analytic surface half-spaces and
finite closed-profile prisms. Every candidate is validated before publication.
The existing transaction/history machinery now evaluates Revolve, Shell and a
paired Split/second-output feature. Each current body still has one feature UUID
and one solid; no new body graph, kernel or serialized geometry cache is added.
Split outputs are retained atomically, with deterministic inside/outside roles.

To Face extends existing ExtrudeParameters with an explicit SurfaceReference and
extent. Profile selection, prism generation and Boolean application remain separate.
Conservative surface selectors match one analytic class/material orientation in an
explicit body, rejecting ambiguity instead of storing face traversal indices.
Unique new housing faces have semantic source tokens for existing planar sketch/
offset-plane references. Correct parameter handedness is scoped to new housing
frames; legacy attachment conventions remain unchanged. Native schema 18 is used
only for the new capabilities. See docs/MOBILE_HOUSING_SPRINT.md.


## Interactive modeling and temporary presentation

The existing Arc and Rectangle entities encode mouse-driven center/three-point
construction; tool methods are transient and add no schema. The active PlaneFrame
remains authoritative under camera rotation. Look at Sketch projects the current
focal point onto that plane and restores its normal/upright view without picking
supporting solids.

`presentation_options.py` and `ui/presentation.py` layer global, typed settings
and session-only context/High Vis state over existing VTK actors. Context owners
allow nested or out-of-order restoration. Automatic X-Ray choices never become
the stored normal preference. Colors and optional presentation settings use the
existing version-1 palette, separately from native geometry. Island customization
is bounded, validated optional QSettings JSON; actions remain in their existing
controls. Appearance changes do not evaluate document features.

`ui/temporary_preview.py` coalesces exact operation-only Revolve evaluation, copies
display inputs and keeps temporary actors outside Document/history/export. It
reuses unchanged target display cells and checks document/generation identity.
Apply uses ordinary transactions and downstream regeneration. Extrude retains its
existing candidate path and shares presentation policies. Preview teardown and
context restoration respect the document publication boundary.

External spherical/cylindrical To Face extends the existing analytic half-space
method. Only a unique, fully source-connected near component is retained; support
clipping precedes selected-trim coverage checks. No destructive sketch splitting,
new kernel, geometric approximation or penetration offset is introduced.
See docs/INTERACTIVE_MODELING.md and docs/ADAPTIVE_VIEWPORT.md.

## Direct manipulation and mechanical consolidation

`extrusion_geometry.py` shares exact operation evaluation between document
regeneration and temporary previews. Finite extents expose a signed interval:
One Side retains its legacy sign, Symmetric stores total thickness and Two Sides
stores independent positive/negative-normal amounts. Translated analytic tools
retain exact cap/side reference frames. Potentially touching New Body prisms use
native Fuse/Common; conservative exact B-rep AABBs skip clearly disjoint pairs.

The existing paired-output history pattern now represents disconnected extrusion
solids with `extrude_part`. Canonical contributing profile IDs identify outputs;
there is no traversal-index matching. `Document.plan_extrusion` prepares all rows
for one transaction. Names, visibility and logical identities persist independently;
incompatible topology becomes unresolved rather than being reassigned.

`transforms.py` stores absolute rigid body poses and creator-owned Saved Positions.
The initial creator frame is immutable after capture; changes that would fool
metadata-only reuse are rejected before publication. A transform evaluates the
exact delta from its historical input and transports semantic face roots through
OCCT history. Current body identity remains separate from historical feature
identity. Later attached sketches follow transformed local frames; older source
sketches are not rewritten. Unnamed or ambiguous moved faces are refused safely.

Schema 20 is selected only for bilateral extents, disconnected output definitions,
body poses or saved-position metadata. Older records retain their applicable
version/fields. Global entry IDs and all dependency checks cover metadata fast
paths too. Body metadata edits reuse geometry; recall adds one transform feature.

`ui/direct_manipulation.py` provides disposable, screen-sized axis handles and a
world ray/axis drag calculation with an explicit near-parallel rejection. Extrude
starts neutral, draws cached wire extensions during movement and coalesces exact
operation-only previews. Apply retains the existing candidate/prepared-publication
transaction. Move previews transform copied display triangles by a matrix.
Neither interaction evaluates downstream history during dragging.

`ui/input_policy.py` protects unfocused controls from wheel edits. The shortcut
controller edits the existing QAction registry, validates contextual conflicts
and claims shortcut overrides before native window shortcuts can interrupt text
entry. Preferences remain separate from native manufacturing state. See
docs/DIRECT_MANIPULATION.md for numerical conventions and conservative ownership.
