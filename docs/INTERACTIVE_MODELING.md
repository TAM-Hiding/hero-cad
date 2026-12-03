# Interactive modeling sprint

The branch `feature/interactive-modeling` is stacked on verified PR #53 head
`3afe371bbd14fd15d55d32177b4cff77d581e7f5`, including PRs #51/#52.
The existing PRs are unchanged. This remains a draft for operator acceptance.
No dependency, kernel, native schema or paid-service changes were required.

## Quick workflow

1. New starts empty. Select an origin/offset plane or supported planar face and
   choose New Sketch. The plane stays authoritative when the camera rotates.
2. Choose a drawing method from the sketch dropdown or HERO Tools:

   | Tool | Input | Precise entry |
   | --- | --- | --- |
   | Center Arc | Click center, radius/start, then endpoint; move around the center to choose direction/sweep | Radius in mm, then signed Sweep in degrees |
   | Three-Point Arc | Click start, end, then an intermediate through-point | Chord length, then signed Through U/V coordinates |
   | Center Rectangle | Press center, drag a corner, release | Full Width and Depth, retaining the acquired center |

   Tab/typing uses the existing adaptive dimension popup. Enter commits the
   current stage; Escape cancels unfinished input. Clockwise sweeps are negative.
   Moving beyond 180° creates major center arcs. Collinear three-point input
   reports an error and remains editable. Use Circle for a full 360° boundary.
3. To create a sphere, draw a center arc with radius 50.8 mm and sweep 180°,
   then an **ordinary** diameter line between its endpoints. The arc and line
   form the closed D profile. A construction line alone does not close it.
4. Finish Sketch, Select Profile and click **inside** that D region, then Revolve.
   Choose its diameter line as axis (or another same-sketch straight/construction
   line). The live preview appears. Drag the signed whole-degree slider, or type
   a fractional angle. Use 360° for the sphere; Apply commits one ordinary feature.
   Cancel discards preview feedback. New Body, Join, Cut and editing are retained.
5. If the view becomes inconvenient, use **Look at Sketch**, or Shift + right
   double-click while editing. It restores the active plane's intended upright
   normal view over empty background as well as solids, retaining useful zoom
   and projected framing. Outside sketching the gesture still aligns picked faces.

All new drawing methods use the existing Arc/Rectangle entities, analytical kernel
curves, snapping, construction flag, editing, profile regions and native storage.
They introduce no associative constraint. A center rectangle's acquired center
is preserved during its creation; subsequent Properties edits retain ordinary
rectangle semantics. Arc radius/end edits may require adjusting closing lines.
The center arc's final point specifies an angle on its fixed circle: off-circle
references are not advertised as acquired endpoints. On-circle endpoints still
acquire their exact supported reference coordinates.

## Appearance, X-ray and island customization

See [adaptive viewport controls and state rules](ADAPTIVE_VIEWPORT.md) for the full
settings/palette description. Highlights default to 120% emphasis, including
opacity/line-weight cues when a color is already bright. Preferences provides
independent body/face/edge/sketch/plane/preview colors, opacity and brightness.
Orange and Celadon remain independently customizable.

Context X-Ray configures modeling, sketch creation, sketch editing, the overlapping
face candidate chooser, previews and isolation with Inherit/Off/Orange/Celadon.
Manual changes within a context are temporary; leaving restores the preceding
state. Normal-model manual choices persist. High Vis is a separate temporary
profile with Ctrl+Shift+H by default and a configurable modified shortcut.
Hidden bodies remain hidden. Settings never modify native history or exports.

Use **View → Customize HERO Tools…**, or the island's **⋯** button. The visual
editor has separate Model and Sketch tabs, visibility checkboxes and Move Up/Down.
The planar-face context shares the Model arrangement. Apply chooses Custom;
Compact/Medium/Expanded remain available. Custom width, height, button height and
spacing are bounded; position remains movable, persistent and clamped on resize.
Reset restores defaults. Hidden tools remain available in existing controls.
Island background opacity and configuration import/export are deferred; the
delivered layout JSON is a readable acceptance example, not an application import.

## Temporary preview architecture

`ui/temporary_preview.py` evaluates a selected profile, axis and exact Revolve
operation directly against existing native inputs. It does not regenerate later
features while the slider moves. A 120 ms single-shot timer coalesces requests;
generation and document checks discard obsolete work. There are no kernel worker
threads or concurrent document mutation. Numeric entry retains fractional angles;
untouched stored angles beyond the editor's nine displayed decimals are preserved.

New geometry uses disposable, nonpickable actors. Join/Cut filter cached target
display cells without replacing authoritative face/edge maps. Editing operation
types removes both old outputs and new targets; released native inputs receive a
cached context actor. Persistent visibility, legacy primitive filtering and
isolation are respected. The result shape remains the exact operation output.
Editing previews show that operation's output; downstream features regenerate on
Apply, not during drag. This limitation is stated in the form.

Existing Extrude keeps its established candidate/preview path and now shares
preview appearance/context settings. Universal live previews are not implemented.
Apply still uses exact document transactions. Cancel, tool/operation changes,
document changes, Undo/Redo, visibility changes and closure dispose of temporary
feedback. Failed publications restore document/context state. Same-document
refresh preserves the active context. Preview failure never becomes native data.

## External curved To Face

The conditional extension is implemented for supported sphere/cylinder surfaces.
Create an outside offset plane, draw an annulus, select To Face, the exterior
surface and the direction toward it, then Join. The complete profile must reach
the selected near-side trimmed face. A closed cavity can use the existing surface
dropdown/candidate chooser; no new hidden-face or section-view system was added.

The exact supporting analytic surface clips a temporary prism. Outside starts
can yield near and far components: only a unique solid connected to the complete
source profile is retained. Full analytic support is used before selected-face
trim validation, preventing a wrong trimmed patch from substituting the far side.
Coverage, cap area, solid validity and Boolean connectivity remain mandatory.
No scalar-distance approximation or penetration offset is used.

Grazing silhouettes, incomplete coverage, missing/away intersections, wrong trimmed
patches and ambiguous connections fail clearly. Source/support tangency is refused
conservatively; use a clearly separated source plane. Inside-source and planar
behavior remain covered. Complex non-spherical/cylindrical termination is not
expanded. Some trimmed-cylinder volume checks require OCCT adaptive integration;
this does not change native geometry or the application's volume implementation.

## Acceptance artifacts and performance

`artifacts/interactive-modeling/interactive-housing.hcad` contains a 101.6 mm
spherical housing, 2.4 mm wall, an outside Z=52 mm annular collar (radii 15/20 mm)
joined to its near exterior, an internal Z=−12 mm layout using construction
three-point arc/center rectangle, and a separate 30×20×6 mm centered mounting
sample. Two named bodies remain. STEP and individual STL files are included.
It illustrates software behavior; it is not a qualified fabrication design.

`validation.json` records dimensions, analytical volumes, body identities, native
reopen/export checks, actual automated Qt callbacks and timing phases. It verifies
that presentation, previews and custom layout do not change document/history.
The appearance snapshot can be imported through the existing palette workflow.
The native file does not store global presentation or island settings.

Software-GL representative synchronous callback samples (not workstation claims):

| Operation | Elapsed, ms |
| --- | ---: |
| High Vis on / off | 53.43 / 40.60 |
| Sketch entry / exit | 179.47 / 158.29 |
| Center Arc / Three-Point / Center Rectangle preview gestures | 206.46 / 195.71 / 112.63 |
| Look at Sketch | 35.96 |
| Face candidate query/popup | 5.29 |
| 90° / 180° / 270° historical sphere preview | 151.34 / 280.13 / 402.30 |
| Preview cancellation | 0.51 |

Each gesture includes its preparatory clicks/rendering; numerical Revolve requests
also incur the 120 ms coalescing delay. No document regeneration occurs in these
uncommitted callbacks. Visibility-set changes still tessellate; isolation/restore
measured 486.56/389.88 ms. The separate small-sphere focused measurement was
59.57/124.35/170.25 ms, demonstrating geometry/display dependence. These are single
representative samples, not a before/after benchmark or physical latency guarantee.
Queued Qt repaint occurs outside the capture. Raw phases are inclusive.

Environment: shared Intel Xeon Platinum 8573C, 9 visible logical CPUs, Debian 13,
Linux 6.18.64, Python 3.12.16, Qt/PySide 6.8.3, OCP 7.9.3.1.1, VTK 9.6.2,
1600×1100×24 Xvfb/xcb software GL with four rendering threads. No NVIDIA acceptance
is claimed. Reproduce into a fresh directory:

```bash
xvfb-run -a env LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=4 \
  .venv/bin/python -m tools.build_interactive_acceptance /tmp/hero-interactive --qt
```

## Verification

The complete corrected candidate `875f511dea0a7f1035e575dc4a47f2bac357c8eb`
passed [Actions run 305](https://github.com/TAM-Hiding/hero-cad/actions/runs/47006483821):
**1,437 passed on both Ubuntu 22.04 and 24.04**, including 150 additional cases.
Each job reported 251 Qt/VTK/NumPy deprecation warnings and passed the locked clean
installation and `pip check`. One independent integrated review and one targeted
follow-up are complete; all four findings were corrected. See [the validation
record](../VALIDATION.md) for initial failures, their disposition, focused counts
and the interrupted local run.

Native popup-exposure checks retain exact pixel equality at both 1280×1024 and
1600×1100. Settling already-queued hover paints corrected a premature test
baseline; disabling the application repair still exposes actual amber ghosting.
No product repaint change or continuous repaint loop was needed. Physical
workstation/NVIDIA acceptance remains pending.

## Update and operator checklist

Save work and close HERO before updating a clean checkout:

```bash
git fetch origin
git switch feature/interactive-modeling
git pull --ff-only origin feature/interactive-modeling
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/hero-cad
```

New installation: clone that branch, create `.venv` with Python 3.12, install
`requirements-dev.lock`, then install editable as above. Existing Linux system
libraries in README are unchanged.

1. Draw both arc methods and a 30×20 center rectangle, mix snapping/free placement,
   type exact dimensions, switch construction, cancel, Undo/Redo and reopen.
2. Close a semicircle with a diameter line, select its region, Revolve; inspect
   signed/partial/full previews and New/Join/Cut, Apply/Cancel and feature edits.
3. Rotate away from an origin, face and buried offset sketch; recover using both
   Look at Sketch controls and confirm drawing elevation remains unchanged.
4. Customize Orange/Celadon and emphasis. Try create/edit/preview/isolation/face
   contexts, manual overrides, cancellation and document switching.
5. Toggle High Vis on a buried sketch, modify ordinary colors, disable it, and
   confirm restoration, readable snap symbols and hidden-body safety.
6. Reorder/hide tools independently in both island contexts, resize/collapse,
   restart and reset; repeat Slot input over the island to check ghosting.
7. Open the acceptance model, edit the outside plane 52→55 mm, Undo/Redo and
   export the intended named bodies. Inspect near-side collar contact/cavity in
   a STEP viewer or slicer. Preserve existing PR #53 export/body workflows.

Real Qt/VTK event/render verification is automated under Linux xcb/Xvfb. Physical
workstation testing remains pending. Projected geometry, compound-angle planes,
constraints, push/pull, broader chamfers, lofts and universal previews remain
deferred. Optional extra X-Ray presets, island opacity/import/export and a viewport
angular gizmo are also deferred; the angle slider is the supported alternative.
