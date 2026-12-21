> Historical records below PR #18 retain the original STAR-CAD commands and repository URLs as tested. Current commands are in README.md and MIGRATION.md; the old document-format marker remains intentional.

# Supplemental PR #57 desktop corrections — 2026-12-06

The starting revision was `93c57b1`. Both Ubuntu jobs passed on that
[baseline workflow](https://github.com/TAM-Hiding/hero-cad/actions/runs/47715590758).
The locked Python 3.12 environment passed `python -m pip check`.

## Document integrity and acquisition

Desktop Save previously called Apply Properties with no selected box. Hidden
40 × 30 × 20 mm defaults created and serialized a new solid. File → Save on a
507.18 mm³ fixture reproduced the extra 24,000 mm³ before the fix. The command
now flushes only edits bound to existing displayed features. Regression tests
compare the native payload, feature and solid identity, visibility, names,
Saved Positions, Undo/Redo and measured volumes. Tests exercise repeated Save,
Save As, reopen, legacy-box deletion, an explicitly stored version-one box,
and STEP/STL readback. A separate three-body fixture verifies visible-only and
all-body STEP scopes after reopen. Existing older files retain their stored
geometry.

A slot cut, circular through-cut and three-edge chamfer produced an unnamed
triangular corner face. The edges had two native adjacent faces. Missing
ancestry originally blocked acquisition. An exact, unique body-scoped trimmed
support now identifies that corner and survives native reopen, editing, Flip
and all three chamfer modes plus constant-radius fillet. An independent probe
changed the trim upstream and verified that the stale witness becomes
unresolved and Undo restores it. No original operator model was supplied.

## Desktop interaction and review

Linux Qt/xcb and VTK with Mesa software rendering exercised staged cancellation,
front and rear termination choices, a 15 mm planar Cut, inner-sphere Join,
New Body, historical extrusion editing, rotated perimeters and mixed boundaries.
The independent integrated review passed 60 tests. It found three additional
defects and verified their corrections in a separate 20-case targeted run:

| Finding | Follow-up observation |
| --- | --- |
| Editing a Join could lose its consumed termination input. | A cached historical display allows picking and highlighting earlier inputs. Cancel restores the prior display. Hidden and later bodies are excluded from viewport choices. |
| Long operation feedback could still be capped at 80 px. | A 180 px wrapped error received its full height. The parameter form scrolls above the fixed footer. |
| A periodic cylinder wire could select both rims after removing its seam. | Each seed selects its own connected rim. Explicit full perimeter includes both. A seam alone yields no mechanical loop. |

The initial full regression found one additional rendering issue. Moving the
action buttons below the scrollable form put them outside the selector used by
the operation palette. Qt gave Apply keyboard focus, but painted none of the
configured foreground color. All 1,750 other tests then collected passed. The
new common control container restores the existing normal, hover and focus
rules for both the fields and footer. The original pixel assertion passed
without changes, and all 33 focused operation-appearance and sketch-palette
tests passed. The additional three-body save/export check passed separately.

On the corrected implementation at `12056b4`, the complete suite passed
**1,752 tests** across four disjoint file groups (469, 422, 352 and 509) on
Linux with real Qt/xcb, Xorg and software GL. The command was
`python -m pytest -q --tb=short` with explicit test files, isolated X displays
and per-group JUnit output. All 1,752 recorded test identities were distinct.
There were zero failures, errors or skips. [Ubuntu matrix for the implementation](https://github.com/TAM-Hiding/hero-cad/actions/runs/47723307688).

## Measured selection costs

Five local samples on the Boolean-machined 100 × 65 × 26 mm housing, with
a 1000 × 720 Qt window. Medians include synchronous UI work and software
rendering where performed. Confirming the target schedules a later preview.
The hover probe found zero extrusion evaluation, document regeneration or
tessellation spans. An independent widget test also counted zero extrusion
evaluations during pointer movement.

| Action | Median ms |
| --- | ---: |
| Open Extrude | 51.5 |
| Explicit exterior perimeter | 61.4 |
| Double-click boundary handling and selection | 95.6 |
| First termination hit and hover highlight | 55.8 |
| Confirm target before coalesced preview | 101.7 |

Placement of long names and operation errors on the operator's physical NVIDIA
desktop remains a workstation check. The figures describe this fixture and
runner. [Raw measurements](artifacts/mechanical-edge-treatment/selection-corrections-benchmark.json)
and [operator acceptance checklist](docs/MECHANICAL_EDGE_TREATMENT.md).

# Mechanical edge treatments — 2026-12-06

PR #57 starts at PR #56 head `e6eec6e`. Its three documentation updates
are the entire difference from tested candidate `1b80559`. The locked
Python 3.12 environment passed `python -m pip check`.

## Mechanical and desktop acceptance

The 100 × 65 × 26 mm instrument housing exercises exterior and interior
perimeters, flipped 2 × 10 mm bevels, a distance-angle chamfer, a circular
asymmetric chamfer and concave and convex fillets after Boolean machining.
The native file and STEP readback each produce one valid solid. Their measured
volumes differ by less than 3 × 10⁻¹⁰ mm³. The Fine STL contains 7,562 facets
and 11,343 distinct edges. Each edge occurs twice with opposite orientation.

On an inward-shelled two-bore fixture, missing face identities prevented
PR #56 from acquiring both rims. The new reference path acquired and chamfered
both. On a separate narrow fin, OCCT returned a completed build with invalid
topology at a limiting setback. The candidate rejected the result and preserved
the document. The original operator models were unavailable.

See the [operator guide and performance table](docs/MECHANICAL_EDGE_TREATMENT.md)
and [native model, STEP, STL and raw measurements](artifacts/mechanical-edge-treatment/).

## Integrated review and regression verification

Independent review exercised the native history and geometry, Qt/VTK controls,
and all three delivered models. The integrated review group passed 29 tests.
It reproduced a preview-object leak during repeated edits and a missing edit
path for individually oriented edges without a common face. After correction,
two independent probes passed. Eight successive edits reused one preview
object, and refining one edge's orientation preserved its neighbour through
Apply, save, reopen and Edit Operation.

Desktop regression testing used the pinned dependencies, Qt xcb, Xorg's
dummy display driver and Mesa software rendering. The initial face-menu tests
expected the old three-entry menu. The implementation preserves the original
order and appends perimeter and body-edge acquisition. All 23 focused
face-menu and edge-treatment widget tests then passed. A full-suite run also
exposed a file-dialog test comparing the paint of two Cancel buttons with
different interaction states. Its isolated rerun and all 26 file tests passed.
The unchanged baseline passed the same preceding legacy files (151 tests).
Running the new edge interactions before the file dialogs reproduced a stale
button hover. Moving the pointer synthetically did not always clear it. The
corrected test activates each dialog, focuses the filename field and sends
the Cancel button a leave event before sampling its normal paint. The five
edge interactions and all 26 file tests then passed together. Both rendered
buttons measured `#4c3d64` with the custom palette and `#f4f4f4` with
defaults. The application palette and pixel equality assertions are unchanged.

The complete local suite passed **1,723 tests** in four disjoint file groups
(349, 403, 448 and 523). The group containing the corrected paint assertion
was rerun in full. The other groups used identical source and test files.
JUnit records contain 1,723 unique test identities, zero skips, failures or
errors. The commands used `python -m pytest -q` with explicit test file lists,
separate X displays and the locked Linux environment. The preceding complete
run recorded 1,722 passes and one file-dialog pixel comparison failure.

Physical NVIDIA desktop interaction and the operator's own files remain
workstation acceptance items.

# Core interaction consolidation — 2026-12-05

### Initial complete CI and fixture corrections

Complete candidate `600c9377217ade6ad43f37e82becfb130de9d7cb` reached all tests.
Push run 317: Ubuntu 24.04 **1,680 passed, 22 failed, 279 warnings**, 916.97 s;
PR run 318: **1,680 passed, 22 failed, 279 warnings**, 998.79 s. Both canceled
Ubuntu 22.04 through the existing fail-fast matrix. No geometry/export failure
was ignored. The 22 failures were investigated as these explicit test contracts:

- Nine origin/grid-only cases now also acquire real box endpoints on origin planes.
  Their fixture is intentionally empty; existing model-reference tests retain the
  endpoint coverage. The old multi-tool fixture also retains a visible camera span
  formerly supplied by its box.
- Five invalid-input cases still expected one Escape to leave Circle. They now
  assert cleared transient state/history with Circle ready, then second Escape to Select.
- Two XZ face-access cases left visible/coincident source profiles. Their deliberate
  face workflow uses Faces Only, with separate Smart region coverage unchanged.
- One reset case assumed the former combined Viewport category. It resets Sketch
  Visibility and X-ray Appearance independently, asserting unrelated settings/history remain.
- Four new raster negative controls and one legacy translucent control allowed live
  observers to restore the very uniforms/opacity they deliberately invalidated.
  Settled fixed physical viewport dimensions plus frozen updates/recoloring during
  negative capture retain the same positive/negative thresholds and exact coordinates.

These corrections change **tests only**; application source, model and exports
remain identical to the reviewed candidate. Focused semantic/persistence groups:
**50 passed**, 14 upstream warnings, 142.09 s. The same 13 rendering/reset cases
pass at **1280×1024** (32 warnings, 43.88 s) and **1600×1100** (32 warnings,
23.18 s), without summing the repeated cases. A transient test-edit indentation
error caused collection to stop and was corrected before these runs. An interrupted
focused run and stale local Xvfb lock are not claimed as completed verification.
The corrected complete candidate and final verification are recorded below.

The initial local consolidated run finished **1,682 passed, 20 failed, 291 warnings**,
2714.98 s. It retained the old in-memory test definitions while fixtures were being
corrected: one face-cap default, one category reset, two face access, nine origin
endpoint cases, five Escape cases and one legacy raster negative control. Its
filesystem-scanning rebranding test also saw the transient test-edit indentation
error; corrected AST/installed identity coverage passes **1 test**, 2.33 s.
This mixed-time diagnostic is not represented as a passing/final Debian run.

A provisional progress-to-test mapping used a different collection count and
misidentified an Expanded placement assertion. The final report shows no such
failure (nor a palette/scope failure). The isolated placement case and all **13
operation-appearance cases pass**, 13.27 s. Only final pytest reports determine
the failure list. The corrected full CI uses immutable checkouts and is the
authoritative complete-candidate verification.

### Corrected complete CI

The fixture-corrected candidate `f2fe172c42131a1a5474f864e2227ee5edd29ae8`
completed run 319 on Ubuntu 22.04 with **1,701 passed, one failed, 291 warnings**,
1025.63 s. Run 320 independently reached the same single failure on 22.04
(1444.21 s), while 24.04 passed **all 1,702 tests**, 291 warnings, 1026.13 s.
The remaining failure compared selection click order against the existing canonical
UUID ordering. Complete persistent profile identities matched. The test now checks
exact membership and cardinality, with fixed UUIDs deliberately opposing click order;
application behavior was not changed. The complete Smart Select group then passed
**24 tests**, two upstream warnings, 206.97 s.

Final test candidate: `1b80559f535804820c7c5c9ceee4b4f2326e6576`.
[Actions 322](https://github.com/TAM-Hiding/hero-cad/actions/runs/47612712662)
uses clean immutable checkouts, Python 3.12, Qt xcb/Xvfb and Mesa software OpenGL.

| Platform | Result | Elapsed |
| --- | --- | --- |
| Ubuntu 22.04 | 1,702 passed, 291 warnings | 1670.20 s |
| Ubuntu 24.04 | 1,702 passed, 291 warnings | 1027.23 s |

Both jobs are successful; clean installations and dependency consistency checks
pass. Neither final job fails or skips any tests. Warnings are upstream VTK/NumPy
2.5 shape-assignment deprecations
and the existing Qt `setActiveWindow` deprecation; Actions' Node 20 migration notices
are separate runner notices. Later documentation-only completion changes do not
change source, tests, tools, models or manufacturing exports from this candidate.

Baseline PR #55 head `4eae246a2cfcaccaa7751e21f83599dba5f53d1d` remains
draft/unmerged. Its exact-head Actions run 314 passed both Ubuntu jobs (24.04:
1,599 passed, 256 warnings, 1265.31 s). The five stacked head runs/ancestry and
empty GitHub review/thread lists were freshly checked; prior independent reviews
remain recorded in their descriptions. Main remains merged #50. See
docs/STACK_INTEGRATION.md for the concrete merge-commit sequence and operator gates.

Local environment: Debian 13, CPython 3.12.16, PySide6 6.8.3,
cadquery-ocp 7.9.3.1.1, VTK 9.6.2. Existing locked packages reused; no dependency
change. Official Debian Xvfb packages were unpacked for testing; xcb uses TCP
loopback because sandbox Unix sockets are unavailable. Software GL, LP_NUM_THREADS=2.
Physical native-desktop/NVIDIA automation and the private detailed lathe model
are unavailable. Actual Qt events/VTK readbacks are not physical acceptance.

Local baseline before implementation: `tests/test_document.py` **23 passed**, 1.35 s;
`test_dimension_focus.py test_model_references_ui.py` **23 passed**, 63.42 s. The
verified Ubuntu full baseline was reused. A first grouped command named nonexistent
`test_preferences.py` and collected none; the correct file is `test_preferences_ui.py`.

Focused results (overlap; do not sum):

- Inference/reference/indicator group **87 passed**, no warnings, 16.42 s, including
  ten real Qt cases covering all local planes, off-grid/angle combinations, modifiers,
  precise numeric entry, origin/offset coplanarity, camera changes and Undo/Redo.
- Smart Select/staged cancellation **24 new UI passed**, two warnings, 47.85 s;
  existing viewport/sketch/extrusion/multi-profile/chamfer group **38 passed**,
  12 warnings, 153.06 s; final hover cleanup **2 passed**.
- Clipboard pure/Qt **15 passed**, two warnings, 11.06 s; reviewed invalid-placement
  corrections expand this to **18 passed**, two warnings, 13.82 s.
- Existing rendering/preferences/Move **56 passed**, 32 warnings, 74.32 s; grid/new
  rendering **13 passed**, 55 warnings, 20.76 s. Broader group **71 passed/one failed**,
  37 warnings, 84.66 s: old one-Escape expectation corrected to two stages while
  preserving geometry assertions. Corrected legacy case **1 passed**, 4.76 s.
- Phase-sensitive background check now hides the separately tested grid before its
  unchanged >60% blank-background threshold. A three-pixel viewport-height difference
  crossed the prior raster threshold even with the original shader phase. All
  green/orange/cyan curve checks remain, and new grid tests retain both-family
  coverage and exact-lattice checks. Corrected case **1 passed**, four warnings, 3.65 s.
- Main preferences/clipboard/adaptive group **55 passed**, three warnings, 55.40 s.
  Integrated actual Ctrl+C/V, settings restart, numerical cancellation, Smart Select
  → neutral Extrude, native/export artifact builder **5 passed**, 7.95 s.
- Review-correction clipboard/integration group **22 passed**, two warnings, 24.65 s;
  cached Move outline recovery **1 passed**, 3.12 s.

One independent integrated review reproduced three P2 defects: invalid ray-plane
paste could commit an old location; non-preview Shell/Split/numerical Arc forms
evaded viewport cancellation; and correcting invalid Move input lost its outlines.
All were fixed with negative real-widget coverage. Reviewer initial focused group
**51 passed**, 30 warnings, 21.76 s. The single targeted follow-up reran all three
original reproductions: **11 passed**, no warnings, 12.73 s; no residual findings.
No third independent review was performed.

The initial local consolidated result and corrected immutable candidate CI results
are recorded above.
All failures are investigated rather than dismissed as baseline.

Compilation/scoped source/docs whitespace checks pass. `python -m pip check` cannot
run because this reused uv environment has no pip module; `uv pip check --python
.venv/bin/python` checks all **23 packages compatible**. OCCT-generated STEP trailing
whitespace is retained and excluded from source whitespace claims.

The acceptance builder creates five named valid bodies, exact analytic acquisition
witnesses, independent copied annuli/construction geometry, and carriage Saved
Positions. Analytical volumes, native reopen, upstream thickness regeneration,
Undo/Redo, independent STEP readback and five validated Fine STL files pass. Software
Qt/VTK screenshots were captured and inspected for nonblank geometry; no private
operator model or physical fabrication qualification is claimed.

Matching three-sample 47-sketch/three-body fixture medians before→after (ms):
activation43.92→35.20; exact preview153.23→172.95; commit99.96→91.16;
Undo158.23→99.68; Redo163.31→122.40. True B-rep outlines add preview work; no general
speedup is claimed. These samples preceded review-only cancellation/outline-recovery
fixes; benchmarked operation semantics did not change. Shared software GL and
overlapping host/test load limit comparisons. Sixty actual Qt pointer events measured
52.31 ms median, with no captured kernel/regeneration phases or history mutation
and identical solid/grid buffers. Raw inclusive timings/environment are committed.

The grid correction addresses reproduced near-axis subpixel antialias coverage
imbalance (equal integrated coverage, unequal peak contrast); it does not prove
the exact cause of the operator's hardware screenshot. Physical grid/High Vis and
interaction checks remain in docs/CORE_INTERACTION.md. Body duplication, curved-edge
grid intersections, advanced cycling, paste rotation/mirror and persistent constraints
remain deferred. Native schema, solid kernels and atomic persistence are unchanged.

# M0 validation

Environment: Ubuntu 24.04.3 x86-64, CPython 3.12.14. Versions are recorded in requirements-dev.lock.

- Clean venv installation of pinned PySide6/OCP/VTK and editable application: succeeded.
- `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q -k 'not camera_controls'`: **10 passed, 1 deselected**. Checks real OCCT solid validity, volume and bounds after editing, invalid parameters, atomic rebuild failure, tessellation bounds, Qt property Apply, model browser and Fit method invocation.
- `.venv/bin/pip check`: passed.
- `python -m compileall -q src` and `git diff --check`: passed.

## Ubuntu CI — passed

[Verified run](https://github.com/TAM-Hiding/star-cad/actions/runs/39523303345), code commit `7ffe326d6a883a68e50845b98096c39a9aa129c7`: Ubuntu 24.04.5 x86-64, CPython 3.12.15, Xvfb with Mesa software OpenGL.

- Fresh installation from requirements-dev.lock and editable app: passed.
- `pip check`: passed.
- `LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb xvfb-run -a python -m pytest -q`: **11 passed**, one upstream VTK/NumPy deprecation warning.
- Qt mouse events changed the camera for orbit and pan; wheel changed orthographic zoom.
- Render readback contained the expected background and a substantial shaded model surface. This stronger assertion rejects the corrupt framebuffer seen locally.

This verifies the automated desktop smoke test on that runner, not every Linux graphics stack.

## Local display limitation

The local container cannot open X server listening sockets: Xvfb reports `Cannot establish any listening sockets`. Qt offscreen can instantiate the window and process a property edit, but VTK's EGL fallback reports failure to initialize OpenGL/shaders. Thus **visible 3D rendering and orbit/pan/zoom are not locally verified**. Passing the offscreen widget test must not be interpreted as render success. No screenshot from that environment is accepted as evidence.

The full Xvfb test suite includes mouse-driven orbit, middle-button pan, wheel zoom and a nonblank rendered-pixel assertion. It is configured in GitHub Actions for a normal Ubuntu runner. Native Wayland, a physical GPU, manual UX and STR-GZR OS integration remain untested.

No boolean, sketch, export or save/load operations exist or are claimed. M0 passes the automated Ubuntu desktop smoke test. Manual usability remains to be checked on a real desktop.

## v0.0.2 — local documents and Undo/Redo

Local command: `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q -k 'not camera_controls'`.
**34 passed, 1 deselected**. New checks cover parameter-file round trips with real OCCT volume/validity, strict format rejection, saved-state Undo/Redo, branching/no-op history, rebuild failure, failed flush/replacement preserving the original file, Save As, pending editor text, and Save/Discard/Cancel flows. Opening the current file after a Save prompt reloads the saved changes. Untouched higher-precision values survive the three-decimal editor.

`pip check`, compileall and diff whitespace checks pass. No dependencies changed. File-dialog choices and prompt answers are controlled in automated UI tests; native file-dialog interaction and manual desktop usability still require a laptop. The local GL/socket restriction documented above remains; [Full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39525104228) passed for code commit `d64fde5086919ec36eb2292b6e84844f7fe42d0b`: **35 passed, 1 upstream VTK/NumPy deprecation warning**, CPython 3.12.15, Xvfb and Mesa software OpenGL. This includes the original rendered-pixel and orbit/pan/zoom regression checks. Fresh package installation and pip check also passed.

## Physical v0.0.2 acceptance and v0.0.3 follow-up

The [supplied physical laptop report](docs/DESKTOP_TEST_0.0.2.md) records Ubuntu 22.04 / Python 3.12 startup, geometry editing, navigation and save/reload success after installing missing XCB dependencies. Two nonblocking viewport issues were reported: triangle diagonals and extreme zoom. This is user-reported manual evidence, separate from CI.

v0.0.3 adds separate OCCT edge display, transient face/edge selection, highlighting, bounded zoom and orientation presets. Local tests use Qt offscreen; the render checks still require working GL in CI. New tests check unique CAD boundary lines, located curved display geometry, whole-face mapping, edge picking and occlusion, clearing on regeneration/Escape, click versus drag, orientation, model-relative camera limits, zoom stress and highlight pixels. [Full CI run](https://github.com/TAM-Hiding/star-cad/actions/runs/39553028345), code commit `be9ff36cafd33c8b1299ce9bf20c90d99fbb8b67`: **44 tests passed on Ubuntu 22.04 and 44 on Ubuntu 24.04**, Python 3.12.15, Xvfb/Mesa software OpenGL. Both fresh installations and pip check passed. Render tests verify a planar-face center has no diagonal line, face and edge highlights produce orange pixels, clearing restores the original face, and repeated wheel zoom stays bounded and Fit recovers. Local offscreen checks: 42 passed, 2 render checks deselected. Compileall and whitespace checks passed. No dependencies changed. Native HiDPI behavior, subjective highlight appearance and the fixes on the user's physical laptop are not yet verified.

## v0.0.4 — sketch foundation

User reports v0.0.3 physically accepted on Ubuntu 22.04/Python 3.12: clean faces, successful face selection, desired orange highlight. Requested follow-ups are tighter zoom and generous invisible edge picking.

New checks cover ordered feature IDs/dependencies, transactional errors, each plane transform, analytic OCCT sketch lengths/bounds/validity, both rectangle modes and rotated perpendicular geometry, tool previews/Shift latching/cancellation, numeric UI edits, sketch reentry, mixed selection, pixel-based hit radius at three zooms, legacy migration, exact parameter persistence, undo/redo and file size failure safety. Render tests also require green preview, orange selected entity, cyan completed line and the expected background.

Local rendering remains unavailable: Qt offscreen reports EGL/OpenGL shader initialization failure. Native hover cursor motion is not delivered by Qt offscreen; the hover test explicitly sends a Qt MouseMove event, while press/release/drag tests use QTest. Neither substitutes for physical mouse testing. Full Xvfb/Mesa tests remain required in CI on Ubuntu 22.04 and 24.04 with Python 3.12.

Manual acceptance outstanding: physical GPU/HiDPI, picking feel, sketch tool gestures and camera transitions, native dialogs, very large sketch responsiveness. Limits: one box; independent sketches; no deletion/reordering, snapping, solver, circles/slots, sketch-on-face or extrusion. No dependencies changed.

### Verified v0.0.4 results

- Local: `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q -k 'not camera_controls and not sketch_render'`: **70 passed, 3 deselected**. Kernel-only `tests/test_document.py`: **23 passed**. `pip check`, compileall and `git diff --check` passed.
- [Full Ubuntu CI run](https://github.com/TAM-Hiding/star-cad/actions/runs/39559608045), code commit `f27dc6bf5b68a08592c25e4ef1833cb9666c4601`: **73 passed on Ubuntu 22.04 and 73 passed on Ubuntu 24.04**, CPython 3.12.15, Xvfb/Mesa software OpenGL. Fresh installation and dependency checks passed. Eight upstream VTK/NumPy deprecation warnings per job.
- The first CI run caught an overly strict preview pixel threshold: a one-pixel antialiased line blends with the background. The corrected test requires the preview's green chroma, completed line's cyan chroma, selected entity's orange chroma, sufficient colored pixels, and expected background; the white origin cannot satisfy it. No render checks were skipped in CI.

v0.0.4 is ready for physical acceptance, not yet physically accepted. On the laptop, try all three planes, both rectangle gestures (release Shift after initiation), live line previews, numeric edits, sketch reentry, Save/Open and Undo/Redo. Check Shift-right/middle pan, mixed face/edge Shift-selection, 2/6/10-pixel picking and zoom recovery. **Extrusion remains blocked until that acceptance.**

## v0.0.5 — circles, slots and guides

Physical v0.0.4 feedback: user reports easy edge picking, mixed Shift selections across face/edge filters, successful sketches/rectangle Shift method and angle editing, and smooth interaction without observed lag. Save/reopen and sketch Undo/Redo were not explicitly confirmed in that report.

This pass adds Circle/Shift-slot tools, editable radius/center-distance/angle, exact OCCT circular edges/tangent slot wires, a visual sketch grid and a world-axis toggle. New tests cover analytic perimeter and enclosed area on XY/XZ/YZ, gesture latching/cancellation and invalid inputs, exact persistence and v2 compatibility, numeric edits/undo/reentry/picking, guide toggles and plane transforms, camera-independent guide settings, and rendered curves/grid. Local rendering still requires CI's functioning OpenGL. No dependencies changed.

Outstanding manual checks: Circle drag/release; Shift-slot radius release and second center; angle/radius/distance editing; grid at different zoom/pan levels on all planes; red X/yellow Y/blue Z axis toggle in sketch and model views; save/reload and Undo/Redo. Grid is visual only, guides are session-only, circles have no rotation parameter, zero-length slots are rejected.

### Verified v0.0.5 results

- Local kernel regression and new curved geometry: `tests/test_document.py tests/test_curves.py`: **36 passed**. Full local non-render suite: `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q -k 'not camera_controls and not sketch_render and not curves_and_grid_render'`: **89 passed, 4 deselected**. Compileall, dependency compatibility (`uv pip check`) and whitespace checks passed.
- [Full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39661529529), code commit `05339ac2a95601de6451db8e27c24e4c6cb843fa`: **93 passed on Ubuntu 22.04 and 93 on Ubuntu 24.04**, Python 3.12.15, Xvfb/Mesa software OpenGL. Fresh pinned installation and pip check passed. Twelve upstream VTK/NumPy warnings per job. No render checks were skipped.
- Rendered checks detect cyan curved entities, orange slot selection, visible grid pixels and restored output when the grid is switched off. Existing solid-render/navigation and sketch-preview checks also pass.

Ready for physical testing; v0.0.5 has not yet been accepted on the laptop. No extrusion implemented.

## v0.0.6 — sketch visibility and precision grid

Physical v0.0.5 feedback: user confirms circles/slots work well and reports save/close/reopen success. Reported a partial, angle-dependent loss of outer-circle segments after Finish/orbit/zoom out. The original document and exact dimensions were not supplied.

### Investigation before changing rendering

Reproduced on unmodified v0.0.5 using a radius-150 XY circle and Slot(-30,0,10,60,20), finished back into the pre-sketch camera, then set parallel scale to 210. To isolate clipping, hid the solid/boundary actors and origin axes; no grid is visible outside sketch mode. At the original restored eye distance 104.033395 mm, 25 of 247 sampled curve points lay outside the near plane; normalized projected depth ranged from −0.020457 to 0.466834. Azimuth changes altered the missing set. Fit moved the eye to 819.574524 mm and recovered the scene. This reproduces the reported visual mechanism without any occluding solid, grid or axes.

Actual confirmed cause in this reproduction: the restored orthographic eye can lie inside the enlarged scene. Resetting a positive near/far range cannot show curve segments behind that eye; parallel zoom alone does not move it. Curve points and display bounds remain present. Ordinary solid occlusion after Finish is separately expected behavior, not the reproduced defect.

Fix: move the orthographic eye backward only enough to contain visible scene bounds plus a positive depth margin, retaining focal point, orientation and scale, then recompute near/far. The same reproduction has zero clipped points at the tested angles (first recovered distance 184.583247 mm, scale still 210). No global depth-disable or new sketch depth offset. Hidden solids and real visible-solid occlusion have separate rendered regressions.

### Automated and manual coverage

New checks reproduce the legacy clipping state before applying the fix and verify unchanged screen XY coordinates afterward. They cover large circles/slots on all three planes after orbit/pan/zoom/Fit, major/minor model-space distances and bounded density, snapping within/outside the screen tolerance at three zooms on every plane, hidden-grid snapping, origin priority and independent origin toggle, local offset-frame semantics, snapped line/rectangle/both circle-slot gestures, numeric precision, save/load and undo/redo. Rendered tests sample points around the full outer circle; check visible solids occlude and hidden solids do not; distinguish minor grid pixels and gold/magenta feedback.

Local OpenGL remains unavailable; numeric projection and Qt event checks run offscreen. Full pixel verification requires Ubuntu Xvfb/Mesa CI.

Manual retest: draw an outer circle larger than the initial box view with slots inside it; Finish, orbit through shallow/steep angles, zoom out/in, pan and Fit. Confirm the full unobstructed outer circumference remains visible. Repeat on XY/XZ/YZ and with grid/axes toggled. A curve genuinely behind the visible box must still be obscured. Then try both snapping toggles, hidden-grid snaps, origin priority, automatic/manual intervals and all construction gestures, plus Save/close/reopen and Undo/Redo. If missing segments persist, supply the .starcad file and camera/view steps; the exact original scene has not been available.

### Verified v0.0.6 results

- Local: `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q -k 'not render and not visible_solids'`: **109 passed, 9 deselected**. `tests/test_document.py`: **23 passed**. Compileall, `uv pip check` and whitespace checks passed.
- [Full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39668415360), code commit `14ac13582d39966a6f86a54208501653a79f76c2`: **118 passed on Ubuntu 22.04 and 118 on Ubuntu 24.04**, Python 3.12.15, Xvfb/Mesa software OpenGL. Fresh pinned installation and pip check passed. Thirty-three upstream VTK/NumPy deprecation warnings per job. No render checks skipped.
- Render verification passes for unobstructed outer-circle sample patches on every origin plane at multiple viewing angles, slots in the same scene, zoom/Fit recovery, real opaque solid occlusion, hidden-solid non-occlusion, major/minor grid pixels and distinct grid/origin snap markers. Existing thin-line selection, gestures, documents and undo/redo checks pass.

PR #6 is ready for the targeted physical retest above. The reproduced clipping mechanism is fixed; the original user scene still needs laptop confirmation. No extrusion implemented.

## v0.0.7 — adaptive curves and exact centers

Physical v0.0.6 feedback: user reports improved behavior after merging. Additional feedback described polygonal 0.02 mm-radius circles under magnification and requested exact circle/slot-end center snaps; grid snapping was positively accepted.

The prior UI used the fixed 0.02 mm sampling fallback, leaving small full circles at 16 segments. New display-only sampling targets 0.25 physical pixels of sag, with upward power-of-two quality bands and a 32768/full-circle safety cap. The analytic OCCT circle/slot arcs and v3 document precision are unchanged. Cap-limited extreme offscreen cases may exceed the target.

New tests measure actual chord-midpoint deviation for 0.02 mm circles and rotated slot arcs at four pixel densities; verify zoom/resize resampling, mesh reuse on pan/orbit, consistent highlight/pick paths, preview refinement without losing Shift-slot stage, and exact document round trips. Center tests verify stored local target coordinates, both rotated slot centers, entity-before-grid and origin priority, independent toggles, current edited/Undo centers, screen tolerance at two zooms and mouse placement on all three planes. Pixel tests sample analytic locations between the former tiny-circle facets on every plane and detect the blue CENTER marker.

Local OpenGL remains unavailable; rendered tests require Ubuntu Xvfb/Mesa CI. Manual retest: magnify a radius-0.02 mm circle and slot, zoom in/out, pan/orbit and select curves. With grid snapping off, start a line near the center of an existing circle and each slot end; check blue CENTER feedback and exact numeric endpoints. Repeat XY/XZ/YZ and the Shift-slot gesture; Save/reopen and Undo/Redo.

### Verified v0.0.7 results

- Local non-render suite: `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q -k 'not render and not visible_solids'`: **129 passed, 13 deselected**. Kernel/document/curve regression suite: **36 passed**. Compileall, dependency compatibility and whitespace checks passed.
- [Full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39685266109), code/test commit `3cda0f16ac9b0d96bbdf38ba10155f63562750c3`: **142 passed on Ubuntu 22.04 and 142 on Ubuntu 24.04**, Python 3.12.15, Xvfb/Mesa software OpenGL. Fresh pinned installation and pip check passed. Thirty-seven upstream VTK/NumPy warnings per job. No render checks skipped.
- Pixel checks pass at exact analytic positions between the former 16-sided tiny-circle facets on XY/XZ/YZ, and detect the blue center marker. Existing visibility/occlusion, grid/origin snaps, Shift gestures, precision files and Undo/Redo regressions pass. The outer-circle visibility test now samples fixed analytic positions independently of quality-band sample counts.

Ready for physical small-curve and center-snap acceptance. HiDPI behavior was checked by simulated render-size changes, not a physical HiDPI display. No extrusion or stored geometry/history changes.

## v0.0.8 — contextual face-normal camera alignment

User reports v0.0.7 merged/pulled and working well. This pass is camera-only: exact analytic planar-face alignment under the cursor with Shift-right-double-click, deterministic up, clicked-point focus, orthographic scale preservation/perspective conversion, and full Previous View snapshot restore. Face/edge filter and selections are untouched.

New tests cover located compound-angle OCCT planes and reversed orientation, projection back to the exact plane, deterministic unit up including pole cases, face picking while the edge filter is active, mixed selection/highlight retention, document/solid immutability, orthographic scale and full prior-state restoration, perspective vertical/horizontal angle conversion, curved/missed/hidden face rejection preserving prior state, drag-threshold/jitter conflicts, non-Shift right-double-click, subsequent pan/alignment/restore, and preserving an active Shift-slot construction when the solid is hidden. A rendered regression checks the compound-angle face surface, orthogonal/equal tangent projection and restored image.

Arbitrary-angle shapes are automated test fixtures only; the application still has no rotation/import modeling command. Source data remains unchanged. Local offscreen checks cannot validate OpenGL output; full Ubuntu Xvfb/Mesa CI remains required. No dependencies changed.

Manual retest: in either selection filter, Shift-right-double-click different box faces at off-center points. Check perpendicular orthographic view, unchanged zoom and selection, then Previous View restoring the panned/orbited view. Pan with Shift-right-drag immediately before/after alignment; try minor pointer jitter and releasing Shift during a pan. Curved faces require a future imported/created curved-solid workflow for physical testing (cylinders are tested in fixtures). During sketch mode, the hidden solid should produce a brief no-visible-face message and leave placement intact. Previous View is one level and session-only; spline-surface plane fitting and sketch-on-face are outside this pass.

### Verified v0.0.8 results

- Local non-render suite: `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q -k 'not render and not visible_solids'`: **142 passed, 14 deselected**. Document regression suite: **23 passed**. Final face-specific non-render checks: **13 passed, 1 deselected**. Compileall, dependency compatibility and whitespace checks passed.
- [Full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39689912673), code/test commit `a5ee7a821ca2b6fed4e09eaccfc34a5019ba00a8`: **156 passed on Ubuntu 22.04 and 156 on Ubuntu 24.04**, with Xvfb/Mesa software OpenGL. Fresh pinned installation and pip check passed. No render checks skipped.
- Rendered compound-angle alignment and Previous View image restoration pass alongside existing sketch visibility, selection, snapping, gesture, save/reopen and Undo/Redo regressions.

Ready for the physical gesture checks above. No geometry, feature parameters, history or extrusion changes.

## v0.0.9 — sketch editing, deletion and interactive dimensions

User physically accepted v0.0.8 face-normal alignment. This pass adds transactional sketch/entity deletion, multi-selection, context actions and transient cursor dimension entry. No dependencies, schema changes or extrusion. Unequal slot radii were evaluated and deferred with geometry/schema validation requirements in ROADMAP.md.

Targeted tests cover atomic deletion across sketches, dependency rejection, deleting the active sketch, browser and viewport selection/context behavior, native text-field Backspace, numeric circle/slot placement on XY/XZ/YZ, exact radius/distance/rectangle parameters, directed line/edge-first rectangle dimensions, invalid values, cancellation, typed input during mouse release, navigation conflicts, persistence and Undo/Redo. Local Qt offscreen can verify event/document behavior but cannot verify OpenGL pixels; full Xvfb/Mesa CI is required.

Manual acceptance: start circle placement, type radius and Enter; Shift-start a slot, type radius/Enter then center distance/Enter. Try releasing the mouse during typing. Test rectangle Width/Tab/Depth/Enter, rotated edge-first Width then Depth, and line Length. Check invalid/zero/negative/nonfinite values and Escape without document changes. With Select, Shift-click several curves, right-click a selected curve and Delete; Undo/Redo the batch. Repeat through browser selection and Delete/Backspace, delete an active sketch, save/reopen, and verify Shift-right pan/double-click plus snapping still work. Verify cursor readout legibility/position on the physical display.

### Verified v0.0.9 results

- Local full non-render suite before the last right-drag regression: **166 passed, 15 deselected**. Final sketch-editing and face-view gesture checks: **29 passed, 2 deselected**. Document regression suite: **23 passed**. Compileall and whitespace checks passed. The cursor readout was visually inspected and given explicit contrasting text/input colors.
- Initial pixel regression exposed variable viewport dimensions when property forms resized the docks. The test now fixes viewport dimensions so pixel comparisons measure geometry changes. It detects both selected circles, nonblank remaining geometry after deletion, and baseline restoration after Undo.
- [Full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39694622555), code/test commit `e45541b15da34f2627979b9ce6fda5f4f6f6016f`: **182 passed on Ubuntu 22.04 and 182 on Ubuntu 24.04**, Python 3.12.15 with Xvfb/Mesa software OpenGL. Fresh pinned installation and pip check passed. Forty-four upstream VTK/NumPy deprecation warnings per job; no render checks skipped.
- Existing adaptive curves, snapping, visibility/solid occlusion, camera alignment/Previous View, mouse gestures, numeric precision, files and Undo/Redo regressions pass. New rendered checks verify both orange-selected circles, their removal with a visible remaining line, and restored baseline pixels after Undo.

Ready for physical cursor-entry, context-menu and deletion acceptance. Separate End A/End B radii remain deferred. No extrusion implemented.

## v0.0.9 follow-up — accessible live dimensions

Physical feedback: PR #9 works except the dimension popup did not present a discoverable way to enter values. Code inspection confirms that the field was hidden until a numeric viewport key and the popup ignored all mouse input; it also only refreshed numeric previews on Tab/Enter. A keyboard-focus check on the original code passed locally after activating the window, so focus loss is not claimed as the reproduced root cause.

The follow-up exposes a clickable field, Tab activation and live valid-value previews, with explicit construction focus, stage-anchored popup position and direction preservation during editing. Active editing is independent of field visibility so mouse-only releases still work. New tests use actual QApplication focus routing after selecting a toolbar tool, click-hit testing, Qt Tab traversal, live circle/rectangle previews before any document commit, release while typing and Escape cancellation.

Manual retest: choose Circle, press/drag outward, press Tab before releasing, and type a radius. Confirm the preview updates as each valid number is entered; release the mouse and press Enter to commit. Repeat by typing directly without Tab. Start a Line, click the visible dimension field, type a length and Escape; no line should be committed. Test rectangle Width/Tab/Depth and Shift-slot radius/distance, mouse-only placement and camera gestures. Local OpenGL remains unavailable; full rendered validation requires Xvfb/Mesa CI.

### Verified follow-up results

- Local non-render suite: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -k 'not render and not visible_solids'`: **171 passed, 15 deselected**. Final focus-specific rerun after first-key preview refinement: **4 passed**. Compileall and whitespace checks passed. The visible editor was visually inspected with contrasting text and a clear input border.
- [Full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39696438576), code/test commit `36416e003748c16a4478b9201a29147e78f2f6c9`: **186 passed on Ubuntu 22.04 and 186 on Ubuntu 24.04**, Python 3.12.15 with Xvfb/Mesa software OpenGL. Fresh pinned installation and pip check passed. Forty-four upstream VTK/NumPy deprecation warnings per job; no render checks skipped.
- New actual-focus, Tab, click access and live preview tests pass alongside mouse-only construction, Shift gestures, snapping, rendering/occlusion, camera alignment, deletion/history and persistence regressions.

Ready for physical input acceptance using the steps above. No document format or modeling-operation changes.

## Dimension popup offset and opacity

Move the stage-anchored popup an additional 80 logical pixels right and 50 down (total 98/68 from the anchor), retaining viewport clamping. View → Dimension popup opacity provides a session-only 0–100% slider for the whole widget through QGraphicsOpacityEffect. Zero hides the popup and disables activation of its hidden input; turning it off while editing releases keyboard focus and restores mouse placement. Geometry, file format and construction state remain unchanged by the preference.

Local targeted checks: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/test_dimension_focus.py -q`: **6 passed**. New coverage checks offset, viewport clamping, 50% effect opacity, zero visibility across pointer updates and new placements, restored visibility, unchanged document state while adjusting opacity, and hiding during active input without blocking mouse release. Existing actual-focus/click/Tab/live-preview tests also pass. Local OpenGL is unavailable; full Xvfb/Mesa CI remains required.

Manual retest: start a sketch shape and open View → Dimension popup opacity. Try 100%, 50% and Off over the CAD viewport, then restore. Confirm the box is farther out of the way, translucent at intermediate values, and absent/click-through at zero; try mouse placement while off and numeric input after restoration. Check near all viewport edges and on the physical display's scaling setting.

Verified [full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39701080911), code/test commit `7c0a9a31e1c33386e8323e44e701007a22ef0102`: **188 passed on Ubuntu 22.04 and 188 on Ubuntu 24.04**, including all existing rendered checks, using Xvfb/Mesa software OpenGL. Fresh pinned installation and pip check passed. Forty-four upstream VTK/NumPy warnings per job; no render checks skipped. Compileall and whitespace checks pass. Physical popup translucency and display scaling remain the manual checks above.

## Radius/diameter construction entry

Add paired Radius and Diameter inputs to circle and Shift-slot radius stages. Tab/Shift+Tab switches representations, including before any value is entered; entered sizes convert exactly through the existing radius parameter, with the converted input selected for replacement. Both sizes appear in the live readout and share one lock. Slots retain their separate center-distance stage. Stored geometry, numeric precision and file schema are unchanged.

Targeted focus tests cover circle and slot diameter placement on XY/XZ/YZ, live preview before document commit, empty-field Tab switching, bidirectional conversion, exact stored half-diameter, and unchanged slot center-distance entry. Manual check: drag a circle, Tab to focus Radius, Tab again for Diameter, enter a size, toggle back/forward and Enter. Repeat with Shift-slot; check invalid/zero/negative input and Escape, then opacity Off/restore. Local OpenGL is unavailable; full Xvfb/Mesa CI is required.

Verified results: local `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/test_dimension_focus.py -q`: **12 passed**. Compileall and whitespace checks passed. [Full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39702642746), code/test commit `eddd67c66365255a9f7df44640fd54cc2530e40f`: **194 passed on Ubuntu 22.04 and 194 on Ubuntu 24.04**, including all rendered checks with Xvfb/Mesa. Fresh pinned installation and pip check passed. Forty-four upstream VTK/NumPy warnings per job; no render checks skipped. Ready for physical Tab/diameter acceptance using the steps above.

## PR #13 — v0.0.10 profile regions and extrusion

User accepted the sketch usability passes and requested reliable first extrusion with click-inside material selection, holes where safe, stable references and no automatic PR #14. The uploaded screenshot was unavailable at its supplied path; implementation and validation use the written requirements and generated mechanical fixtures.

The implementation supports analytic Rectangle/Circle/Slot boundaries, strict nesting and immediate holes, with islands as separate regions. Touching/crossing/coincident boundaries invalidate affected regions and ancestors/descendants; isolated regions elsewhere remain eligible. Any sketch containing Lines is explicitly rejected for extrusion because arbitrary line-chain closure/splitting is deferred. Analysis is capped at 256 closed entities. No Join/Cut, taper, face-attached sketch, arbitrary overlapping-region construction or drag-depth preview is implemented. New bodies remain independent of the initial box, which is session-hidden after creation/open and can be restored from View.

Local checks so far: full non-render suite **217 passed, 16 deselected** before the final rotated multi-hole and model-view/Open regressions. Final kernel/extrusion/document checks **57 passed**. Final extrusion UI checks **6 passed, 1 deselected**. Compileall and whitespace checks passed. Local OpenGL is unavailable, so rendered tests require Ubuntu Xvfb/Mesa CI.

Coverage includes exact analytic volume, kernel validity and normal-axis bounds for rectangle/circle/slot prisms in both directions on XY/XZ/YZ; circle/slot/rectangle holes and rotated outer boundaries; even/odd islands; overlapping/touching/duplicate rejection; isolated-region survival; stable source IDs under dimensional edits and entity reordering; atomic failure if holes/nesting change; reference-protected deletion; distance edits, Undo/Redo, save/load and malformed v4 rejection. UI checks exercise interior and hole clicks independently of edge selection, context Extrude, cancelled/zero distance, source-edit regeneration, model-view picking, hidden base box on reopen, active-mode clearing, Shift-right pan conflicts and extrusion deletion. New rendered checks require visible selected material, nonblank shaded plate pixels, background visible through the hole and solid material beside it.

Manual acceptance: draw an isolated rectangle, choose Select Profile, click inside it and Extrude…; enter +5 then edit the feature to −5. Repeat circles and Shift-slots on XY/XZ/YZ. Draw a rectangular plate with an interior circle/slot, click the plate material and extrude; orbit and look through each hole. Click inside a hole and confirm no parent region is selected. Edit outer width and hole radius in the source sketch; check regenerated part dimensions and depth, Save/close/reopen and Undo/Redo. Try overlapping/tangent loops and a Line-containing sketch: they must produce feedback and no unintended solid. Delete a referenced boundary/sketch and check dependency feedback; delete the extrusion first to allow source changes. Restore the demo box via View and confirm separate-body behavior. Verify opacity/Tab dimensions and existing camera gestures still work physically.

### Verified PR #13 results

- [Final full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39712089326), code/test commit `fd4c1865cdc54fc7eeb954a63453eccca962a293`: **235 passed on Ubuntu 22.04 and 235 on Ubuntu 24.04**, Python 3.12.15 with Xvfb/Mesa software OpenGL. Fresh pinned installation and pip check passed. Forty-six upstream VTK/NumPy deprecation warnings per job; no render checks skipped.
- Render verification detects the selected material fill, a nonblank shaded plate and viewport background through its circular hole, with material visible beside it. All prior rendering, curve precision, snapping, deletion, dimension entry and camera regressions pass. Undo of last-extrusion deletion restores a visible part by hiding the demo box again.
- Local kernel/document checks: **57 passed**; successful final extrusion UI run: **6 passed, 1 deselected**. Two other local Qt-offscreen reruns aborted in `GetRenderWindow().Render()` while selecting the translucent region; this environment lacks working OpenGL. Those aborts are recorded rather than treated as render validation. Both final proper-GL Ubuntu jobs pass, including the affected event paths and Undo visibility fix. Compileall and whitespace checks passed.

Ready for physical extrusion/profile acceptance using the instructions above. PR #14 has not been started. Separate-body/line-chain/overlap limits remain as documented; no boolean operations were added.

## PR #13 rendering follow-up — empty sketch obstruction

Reported: occasional grey/obstructed sketch view, recovered by navigation; choosing a tool and clicking could restore grid dominance. The original scene has not been supplied. Reproduced a concrete clipping defect with a radius-0.02 mm circle extruded 0.01 mm, Fit, then entering an empty YZ sketch. The old range was 0.0581649475–0.1777228839 mm; the new eye was 10 mm from its plane. With no visible model/preview bounds, clipping returned early and projected the origin to depth 83.1549569. Choosing Line and pressing at the origin retained the stale range. This confirms one consistent failure path, not every possible reported visual artifact.

Fix: active-plane viewport footprint contributes only clipping bounds, including with grid hidden. Active-edit rendering refreshes clipping before drawing so first clicks, previews and direct camera movement cannot retain a stale range. No new depth offsets, globally disabled depth tests, geometry changes or next-feature work.

Local targeted command: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/test_sketch_clipping_followup.py -q -k 'not render'`: **6 passed, 2 deselected** before restricting the pre-render callback to active editing. New tests cover all planes with grid visible/hidden, empty-plane depth before/after tool selection and first click, hidden solids, preview/cancel, stale-range repair on render, preserved camera projection/scale, visible grid pixels and a visible completed curve over the grid. Full proper-GL CI is required; local OpenGL is unavailable.

Manual retest: Fit a small extrusion, start an empty sketch on each origin plane, select Line/Circle and click, hover, release and Escape. Try grid on/off, orbit/pan, zoom/Fit and reenter. Existing curves should remain visible while editing; real solids should still occlude source geometry after Finish. If the original grey region persists, record its screenshot and .starcad document/steps so the remaining failure can be isolated.

Verified [branch push CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39714267018), code/test commit `237b450abfbd861e9a2ffd5c6ae808f1b7de1405`: **243 passed on Ubuntu 22.04 and 243 on Ubuntu 24.04**, Python 3.12.15 with Xvfb/Mesa software OpenGL. Fresh pinned installation and pip check passed. Forty-nine upstream VTK/NumPy deprecation warnings per job; no rendered checks skipped. New pixel checks confirm an empty grid is visible immediately and a completed curve remains visible over it. Existing real-solid occlusion, Previous View snapshots, sketch tools, snapping, dimensions and extrusion regressions pass. Compileall and whitespace checks passed.

## PR #14 — sketch rendering fixes

The user explicitly authorized a regular PR limited to the clipping follow-up above and immediate deletion redraw. Refresh previously rendered the solid before replacing sketch meshes, then left the previous frame onscreen until another event. Refresh now renders after all scene changes (Fit already renders at that point). The existing multi-selection deletion pixel test now disables capture-triggered rendering and checks immediate deletion, Undo and Redo frames.

Manual deletion check: delete one entity, several entities, the last entity and an entire unreferenced sketch from viewport/browser. Each should disappear immediately without clicking or moving the camera; Undo/Redo should immediately restore/remove it. Check preview/selection clearing and save/reopen. No feature or document-format changes.

Verified PR #14 [full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39715245562), code/test commit `228250b98d7dbf967781a494587459ea2cc02696`: **243 passed on Ubuntu 22.04 and 243 on Ubuntu 24.04**, Xvfb/Mesa software OpenGL. Fresh pinned installation and pip check passed; 50 upstream VTK/NumPy warnings per job. Immediate deletion/Undo/Redo frame capture disables implicit rerendering. Local clipping checks: 6 passed, 2 deselected; compileall and whitespace checks passed. Initial CI collection failed because a transferred test file was truncated; the corrected remote tree was verified byte-for-byte against the local checkout before this successful run.

## PR #15 — v0.0.11 planar face sketches

Scope: supported analytic solid faces, semantic references, parametric local frames, UI workflow and v5 persistence. No booleans/cuts, projection, curved sketches or new primitives.

Local `.venv/bin/python -m pytest tests/test_document.py tests/test_sketch.py tests/test_extrusion.py tests/test_face_attachments.py -q`: **104 passed**. Initial Qt-offscreen UI run `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/test_face_attachment_ui.py -q -k 'not render'`: **10 passed, 1 deselected** before the final world-up presentation adjustment. Qt-offscreen reports unavailable OpenGL shaders; this is event/document validation only, not rendered acceptance. Compileall and whitespace checks pass. Full Ubuntu 22.04/24.04 Xvfb/Mesa suite is pending.

New kernel checks cover six box faces, signed Start/End caps in XY/XZ/YZ, all Rectangle/Slot planar sides, hole-wall identity under entity reordering, local/world transforms and plane coincidence, box/source/distance edits, compound-angle located fixtures, downstream extrusion validity/volume, Undo/Redo, v5 save/reopen, malformed frames/cyclic dependencies, nonplanar/unknown rejection and unresolved reference preservation/suppression/recovery. UI checks cover right-click picking in edge-filter mode, exact circle and Shift-slot entry, browser/properties, camera normals/projection, reentry, Undo/Redo, unresolved feedback and moved-frame display cache/pixels.

Physical acceptance:
1. Right-click the box top → New Sketch; draw a circle with exact radius, Finish, change box height. Reenter and confirm circle remains on top with unchanged radius/local center; Save/Open and Undo/Redo.
2. Rectangle → Extrude 10; New Sketch on End Face → Shift-slot; Finish, change depth to 20. Slot must follow the cap with identical local radius/center distance. Repeat Start Face and negative depth on XY/XZ/YZ.
3. Create a sketch on each rectangle planar side and a slot's straight side, including a rectangular hole wall. Edit source angle/width/radius and check consistent attachment. Curved walls must report rejection.
4. Confirm grid/origin/center snapping, exact dimensions and Shift construction, pan and Look At Face remain functional. Right-clicking an already-selected face retains its batch.
5. Automated compound-angle fixture checks exact analytic coincidence and perpendicular orthographic camera, with no product transform/import operation.
6. Lost-side fixture (primitive replaced with same UUID) must show UNRESOLVED, retain local geometry, suppress dependent extrusion and recover on Undo or restoring the boundary. No substitute face or silently stale solid.

Limits: named sides cover Rectangle parameter edges and Slot straight tangents only. Reassign Sketch Plane is deferred; restore the supported parent or remove dependent features explicitly. Legacy topology-change rejection for existing material-region holes remains unchanged. No PR #16 work.

### Verified PR #15 results

[Final full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39717778223), code/test commit `ff5a91cb87854c67b2620751995777db4c894ba5`: **285 passed on Ubuntu 22.04 and 285 on Ubuntu 24.04**, Python 3.12 with Xvfb/Mesa software OpenGL. Fresh pinned installation and pip check pass. Fifty-four upstream VTK/NumPy warnings per job; no render checks skipped. Local final kernel/document command above: **105 passed** after adding the signed-depth reversal regression. Compileall, whitespace checks and remote/local source comparison pass.

New rendered checks confirm a finished attached curve is visible on its host face, a bottom-face curve remains hidden behind the solid, and moving a parent updates cached display coordinates and visible pixels. The initial full run exposed two existing model-selection tests reaching a stale ('sketch', None) browser key; the new properties display made that invalid key observable. Deselecting in model view now returns to a valid box browser entry. Both existing tests and the full final suite pass. Cap frames retain their initial normal sense through signed-depth reversal, preventing local-coordinate mirroring; v5 roundtrip covers that state.

Ready for the physical Box/Extrusion acceptance steps above. Compound-angle behavior is verified with located OCCT fixtures; the product still adds no transform/import operation. Reassign-plane and unsupported curved/unknown faces remain explicitly deferred. PR #16 has not been started.

## Sketch visibility usability follow-up — Settings and reference geometry

User's supplied plate/cylinder screenshot illustrates placing a new cylinder off the plate after the plate disappeared during face-sketch editing. The screenshot was available locally and inspected. This pass is limited to always-available base-box visibility and visible placement context for face sketches.

Local event/document checks: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/test_sketch_reference_visibility.py -q -k 'not render'`: **4 passed, 2 deselected**, before adding active-sketch identity to the highlight cache key. Compileall and whitespace checks pass. Local Qt-offscreen has shader errors and does not validate rendering; full Ubuntu 22.04/24.04 Xvfb/Mesa tests are pending.

New regressions cover hiding the only box, empty display/picking, session preference across refresh/history/New, unchanged document/history and file geometry, preservation of pending numeric fields and in-progress circle placement, translucent solid/reference-sketch visibility, active-sketch-only viewport picking, reentry/Finish opacity and isolated origin sketches. Pixel checks require visible plate context, grid and curves during face sketching, plus empty/restore frames for the base-box toggle.

Manual acceptance: Settings → Show base box off/on before any extrusion; repeat while drawing and with pending numeric edits. Enter a new sketch on an extrusion End Face and verify plate outline, hole outlines, other sketch curves and grid remain visible. Position a circle inside the plate, Finish and extrude. Reenter, Undo/Redo and reopen; reference context should stay available. Try clicking source curves while editing: viewport picks only active entities. Finish restores opaque solids. Hidden base geometry and all attachments remain in the saved document. Visibility preferences are session-only. No new modeling operation.

### Verified PR #16 results

[Final full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39719969443), code/test commit `927575e7449105e6861762809efd2716e7ab823a`: **291 passed on Ubuntu 22.04 and 291 on Ubuntu 24.04**, Python 3.12 with Xvfb/Mesa software OpenGL. Fresh pinned installation and pip check pass. Sixty-two upstream VTK/NumPy warnings per job; no render checks skipped. Compileall, whitespace and remote/local source comparisons pass.

The first rendered run found no untinted cyan pixels from the source rectangle: opaque foreground edges/grid can cover coincident curves on deeper source planes, while translucent layers also change the apparent curve color. Face-edit solid edges now share 35% opacity and its grid uses 40% opacity; Finish/origin editing restores ordinary opacity. The regression compares rendered frames with/without source curves to require an actual visible contribution rather than a particular untinted color. It also verifies grid contribution, visible plate context, active curves, empty hidden-box output and restored nonblank geometry. Full final render and existing model-occlusion tests pass.

Ready for physical retest using the supplied plate/cylinder workflow above. This PR contains only the requested Settings/base-box control and face-sketch placement visibility; no new geometry operation or document-format change.

## PR #17 — v0.0.12 Boolean operations, cut extrusion and display modes

Authorized by the attached PR #17 specification; stop after this PR. No PR #18 work.

Local kernel/document command: `.venv/bin/python -m pytest tests/test_booleans.py tests/test_document.py tests/test_extrusion.py tests/test_face_attachments.py -q`: **109 passed**. Covers exact box/box and box/cylinder mass/bounds/validity, connected-chain Join order, disjoint/touching rejection, atomic invalid creation, retained failed operation/recovery, signed New Body, blind and Through All cuts on all origin planes/both extrusion signs, target thickness/source edits, unrelated bodies, dependencies, invalidated prism-face references, history and v6/legacy persistence. Compileall and whitespace pass.

A local Qt-offscreen legacy extrusion UI run aborted in VTK rendering; this environment lacks working OpenGL, so no UI/render acceptance is claimed from that run. Full Ubuntu 22.04/24.04 Xvfb/Mesa suite pending. New UI tests cover explicit Combine target/tool context, preview Cancel/Apply, cut mode/extent editing, four display modes, W/S/P suppression, topology selection and nonblank result previews. Existing extrusion tests now exercise explicit Preview/Apply rather than the retired immediate distance dialog.

Manual desktop acceptance:
1. Select intersecting current plate/cylinder features → Combine → Join → Preview → Apply. Join the result with a third intersecting cylinder; edit an upstream radius/depth and verify regeneration. Source definitions must remain historical, while only current results display.
2. New Sketch on box/ordinary extrusion top → circle → Extrude → Cut. Select the intended target. Use signed depth −5 mm for an outward top normal; Preview, inspect, Apply; Edit Operation and change to −8 mm. Positive depth points outward and must not silently become a cut.
3. Change extent to Through All, choose the direction entering the target, Preview and Apply. Change target thickness; the hole must remain through. Repeat opposite sweep signs and XY/XZ/YZ. A negative New Body must remain a separate prism.
4. Preview invalid/disjoint/touching or fully removing/splitting cuts: explanatory error, Apply disabled, Cancel leaves document/history untouched. Pan/orbit/zoom during valid preview. Multiple bodies require an explicit target; unrelated bodies remain unchanged.
5. Edit a source to remove overlap: existing operation retains parameters, reports unresolved, generates no stale body and recovers on Undo/restoring overlap. Save/Open and Undo/Redo the full operation chain.
6. View → Display Mode: all four modes; real CAD edges in CAD Wireframe versus triangulation in Mesh Debug. Test face/edge mixed selection, hitbox, navigation, Look At Face, Previous View and W/S/P. Numeric-entry focus must retain typing behavior. Regeneration must retain selected mode.
7. New sketches on Boolean results are explicitly unavailable (no semantic output-face naming). Existing sketches keep their named historical parent; changing a prism feature to a Boolean operation must mark old cap/side attachments unresolved without replacing geometry.

Conservative limits: one connected solid per result; positive-volume overlap required (touching-only Join rejected); at most 31 Combine tools; synchronous preview; original Combine membership retained when editing (recreate to change membership). Through All is one-directional from the sketch plane and obeys extrusion coordinate/depth limits. No fillets/chamfers, direct face Push/Pull, STEP export, patterns, projection or constraints.

### Verified PR #17 results

[Final full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/39723886693), code/test commit `bd43be4fdceb4293639b1632dc2a9f4718707040`: **320 passed on Ubuntu 22.04 and 320 on Ubuntu 24.04**, Python 3.12 with Xvfb/Mesa software OpenGL. Fresh pinned installation and pip check pass. Sixty-seven upstream warnings per job; no render checks skipped. Local kernel/document suite: **109 passed**. Compileall, whitespace and remote/local source comparisons pass.

The initial full run exposed a redundant direction=-1 state in signed-distance New Body extrusions that v4 files correctly defaulted to +1. Signed-distance mode now canonicalizes that unused field, retaining exact geometry and legacy feature equality on reopen; Through All retains its explicit direction. UI regressions were corrected to reproject pick coordinates rather than reuse VTK renderer scratch state, inspect the operation panel's validation message after Cancel, and recognize the new current-body browser label. The final full suite passes all existing extrusion/save-reopen checks and all new operation/mode tests.

New rendered checks require nonblank output in every display mode, a visible difference between genuine CAD wireframe and mesh triangulation, and visible orange candidate geometry. Context/preview tests confirm target/tool selection, no document mutation before Apply, Cancel restoration, one committed operation, historical input labels, Undo/Redo, blind-to-Through-All editing and changed target thickness. Existing camera, face attachment, curve precision, snapping, live dimensions, deletion, grid and reference visibility regressions pass.

Ready for physical bracket-Join, through-hole and blind-pocket acceptance using the steps above; no user .starcad bracket file was supplied, so its exact geometry is a manual check. Boolean-result face attachments, touching-only/split-result operations, Combine membership editing and asynchronous preview remain limited as documented. PR #18 has not been started.

## PR #18 — HERO-CAD rebrand and repository migration preparation

Merged PR #17 was cloned after workspace maintenance removed the prior transient checkout. Rename targets the application/UI strings, Python distribution, console command, import package, current documentation, metadata and workflow install label. No repository settings or logo assets are changed; version remains 0.0.12 and .starcad format/schema stay unchanged.

A fresh Python 3.12 venv installed the pinned requirements, then the new editable distribution via .venv/bin/python -m pip install --no-deps -e .; installation succeeded as hero-cad-0.0.12. .venv/bin/python -m pip check: no broken requirements.

Before renaming, six document fixtures were written/validated with the unchanged star_cad package at commit 7b39cdf23731ed63f9a929b3674d56b43140b5e0. They cover v1 box, v2 line/rectangle, v3 curves, v4 holed extrusion, v5 face-attached slot/prism and v6 Boolean/Through All cuts. File hashes and kernel volume/body counts are committed with their provenance.

Local targeted command: .venv/bin/python -m pytest tests/test_rebranding.py -q -k 'pre_rename or installed_package': **7 passed, 3 deselected**. The tests verify installed entry-point metadata, unchanged source fixture bytes, all schema versions, regeneration, Undo/Redo, save/reopen and identical v3–v6 JSON. New GUI tests check HERO-CAD titles/file filters and run both the actual hero-cad executable and python -m hero_cad from outside the checkout, using test-only event-loop inspection/automatic exit. No production smoke-test hook was added.

Full Ubuntu 22.04/24.04 Xvfb/Mesa suite and real GUI launcher checks are pending. Local Qt offscreen is not render acceptance. Compileall, whitespace and stale-import audit are required before review.

Manual acceptance: use MIGRATION.md to replace the old editable distribution; run hero-cad and python -m hero_cad, confirm HERO-CAD title/name, open an existing sketch/face-attachment/extrusion/Boolean .starcad file, edit and regenerate, Undo/Redo and Save/reopen. Verify installation scripts/desktop shortcuts use the new command; there is no bundled desktop entry. The repository remains TAM-Hiding/star-cad for this PR; owner rename and final logo integration are explicitly separate post-merge actions. No subsequent feature work.

### Verified PR #18 results

[Full Ubuntu CI](https://github.com/TAM-Hiding/star-cad/actions/runs/40130793626), code/test commit 926429f859672ac29061ad99723d28f71cd5b4e0: **330 passed on Ubuntu 22.04 and 330 on Ubuntu 24.04**, Python 3.12 with Xvfb/Mesa software OpenGL. Clean editable installation and pip check pass. Sixty-seven upstream warnings per job; no render checks skipped.

The actual installed hero-cad command and python -m hero_cad both launch successfully from outside the checkout. Test-only event-loop inspection confirms the visible HERO-CAD main window, Qt application/display names and existing version; each process exits normally. No production test hook or CLI flag was added. File dialogs retain .starcad filters under the new brand.

The immutable pre-rename v1–v6 fixtures load, regenerate, preserve source bytes, survive Undo/Redo and save/reopen, and retain identical v3–v6 JSON content. All existing sketch, extrusion, face attachment, Boolean, precision, camera, keyboard/display-mode, file and rendered regressions pass with hero_cad imports. An AST audit rejects stale old-package imports in source/tests; the serialized star-cad marker, migration examples and historical validation commands/URLs are intentional exceptions.

Local clean install: hero-cad-0.0.12; pip check reports no broken requirements. Local core/kernel suite: **140 passed**; targeted installed-package/legacy-fixture checks: **7 passed, 3 deselected**. Compileall, whitespace and remote/local source comparisons pass.

MIGRATION.md contains the existing-install upgrade instructions and owner-only post-merge repository rename checklist. The remote remains https://github.com/TAM-Hiding/star-cad.git. No repository rename/settings change, logo asset, visual-layout change, dependency upgrade or subsequent feature work was performed. The owner still needs to carry out the post-merge GitHub rename and check Actions in the renamed repository.


## PR #19 — sketch visibility and evaluated planar faces

Baseline: merged PR #18, main 27705f4f7ab330bc9a65bba4d8a6a713ca9e7979.
Dedicated branch: sketch-face-reliability in TAM-Hiding/hero-cad.

Root causes confirmed in source and reproduced by regression models:

- Origin sketches explicitly hid solids; attachment-only display gates also hid other sketch references and kept the grid opaque.
- Profile picking treated reference solids as opaque occluders even while editing the active sketch.
- Boolean regeneration deliberately discarded face maps. Global face lookup also searched consumed historical bodies rather than only displayed current results.
- No permanent face-occupied state exists. Unsupported Boolean faces prevented sequential face sketches after cuts; finished curves could additionally hide the underlying face's New Sketch action.

Fixes unify translucent sketch context (35% bodies, 40% grid), preserve active entity/profile picking through bodies, strengthen active profile highlighting, propagate OCCT Boolean face ancestry, publish unique planar ancestry/adjacency identities and scope new selections to active evaluated results. Historical attachment resolution stays at the referenced feature's ordered output. Ambiguous/lost identities remain unresolved with parameters retained and downstream geometry suppressed. See ARCHITECTURE.md for the naming algorithm/limits and SKETCH_FACE_TESTING.md for physical desktop instructions.

Environment: Ubuntu 24.04.3 x86-64, CPython 3.12.14, unchanged requirements-dev.lock pins, clean .venv-pr19 editable installation. The runner could not install apt packages into its system cache, so apt-downloaded Xvfb/X11 libraries were extracted under /tmp/hero-pr19-x11 and used without changing project dependencies. Xvfb ran in the same shell over local TCP because the runner's UNIX socket setup was unavailable:

```bash
LD_LIBRARY_PATH=/tmp/hero-pr19-x11/usr/lib/x86_64-linux-gnu /tmp/hero-pr19-x11/usr/bin/Xvfb :110 -screen 0 1600x1000x24 -ac -nolisten unix -listen tcp
# In the same test shell after Xvfb is ready:
DISPLAY=localhost:110 LD_LIBRARY_PATH=/tmp/hero-pr19-x11/usr/lib/x86_64-linux-gnu LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb .venv-pr19/bin/python -m pytest -q
```

Final complete suite: **358 passed, 79 upstream VTK/NumPy deprecation warnings in 84.47 seconds**, with no skips. This includes real Qt/VTK render checks (body/curve/profile/grid/snap pixel contributions and nonblank output), actual console/module subprocess launches, existing gesture conflicts, v1–v6 fixture hashes/unchanged serialization, all existing modeling operations, persistence and Undo/Redo.

Additional checks:

- `.venv-pr19/bin/python -m pytest tests/test_document.py -q`: **23 passed**.
- `.venv-pr19/bin/python -m pytest tests/test_evaluated_faces.py -q`: **22 passed**.
- `.venv-pr19/bin/python -m pip check`: **No broken requirements found**.
- `.venv-pr19/bin/python -m compileall -q src tests` and `git diff --check`: passed.

The 28 new kernel/UI cases cover XY/XZ/YZ body context, rectangle/Slot screwdriver cuts, separate Combine Cut and operation extrusion, both split coplanar top regions plus the floor, repeated same-face sketches, successive plate-hole cuts, every planar face in representative Cut/Join/Intersect models, ordinary dimension/depth changes, arbitrary compound-angle Boolean faces, history-order binding, face-order independence, ambiguity refusal, unresolved downstream suppression/recovery, v7 save/reload and sketch reentry. Existing render/visibility expectations were updated for the deliberately visible translucent context. The complete suite caught active-profile occlusion and weak orange highlighting; both were corrected before the final clean run.

Ubuntu 22.04 is not locally tested for this PR; the unchanged GitHub Actions matrix will run on Ubuntu 22.04 and 24.04 after publication. No physical desktop testing is claimed. Owner desktop checks remain in SKETCH_FACE_TESTING.md. The .starcad suffix and star-cad marker remain unchanged; only documents with evaluated-face references require v7. No geometry operations, new tools, document extension or major UI layout changes are introduced. Stop after opening PR #19; do not merge automatically.


## PR #20 — closed line profiles, dual-color X-Ray and display refinement

Baseline: PR #19 merged at main 65c6ff6a6a549dee2e90813da78a3893078a3807,
with the user's successful laptop test reported. Branch: closed-profiles-xray.
No changes to dependencies, major UI layout, exact modeling precision or file extension.

Implementation findings/results:

- The prior profile classifier explicitly rejected any source sketch containing a Line. It now builds simple endpoint-graph cycles, with UUIDv5 keys derived from sorted line membership, and passes their exact wires into the existing hole classifier/prism/preview/Boolean path.
- The documented endpoint tolerance is absolute 1e-7 mm, matching existing kernel/region tolerance and independent of zoom. Stored endpoints/source edge curves are not moved. Chained tolerance clusters with excessive diameter, crossings, overlaps, duplicates and branch networks reject profile analysis. Open chains stay unfilled; independent remote open chains no longer disable valid closed profiles. The existing 256-entity bound includes lines.
- V8 stores referenced line_ids for exact membership validation and deletion protection. Existing v1–v7 files and primitive-only serialization remain supported. A line vertex can be edited one endpoint at a time: accepted line extrusions become unresolved without stale output until original members close again. Save/reload and Undo/Redo retain this state and recovery. Existing primitive-only topology rejection stays unchanged.
- X-Ray Off/Celadon/Orange synchronizes toolbar and View menu. Explicit 85% opacity overrides automatic 35% sketch context, with Off restoring prior behavior. Separate preview/sketch/guide actors retain their styles; a brighter warm selection distinguishes Orange bodies. Modes are session state, not geometry or serialized data. No opacity slider.
- Solid rendering previously used 0.1 mm / 0.2 rad meshing with no point normals. Implemented 0.02 mm / 0.08 rad, circular CAD-edge sampling respecting the angular target, and oriented/located analytic UV normals. Separate per-face vertices preserve sharp corners. Exact B-reps/volume and selection IDs remain unchanged, and ordinary camera/X-Ray changes reuse meshes. Undefined normals on unsupported exotic singular surfaces retain mapper fallback. No screen-adaptive solid remeshing or geometry operations are added.

Automated environment: Ubuntu 24.04.3 x86-64, CPython 3.12.14, existing editable .venv-pr19 with unchanged requirements-dev.lock. Same extracted Xvfb/X11 libraries as PR #19; the actual test run used Qt XCB and Mesa software OpenGL. Xvfb and tests ran in one shell over local TCP (UNIX socket setup is unavailable in this runner):

```bash
LD_LIBRARY_PATH=/tmp/hero-pr19-x11/usr/lib/x86_64-linux-gnu /tmp/hero-pr19-x11/usr/bin/Xvfb :122 -screen 0 1600x1000x24 -ac -nolisten unix -listen tcp
# In the same shell, after Xvfb becomes ready:
DISPLAY=localhost:122 LD_LIBRARY_PATH=/tmp/hero-pr19-x11/usr/lib/x86_64-linux-gnu LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb .venv-pr19/bin/python -m pytest -q
```

**Full suite: 415 passed, no skips, 85 upstream VTK/NumPy deprecation warnings in 94.15 seconds.**

Targeted new tests: tests/test_line_profiles.py + tests/test_surface_display.py: **48 passed**. tests/test_profiles_xray_ui.py under Xvfb/Mesa: **9 passed**. The 57 new cases cover triangles/trapezoids/concave polygons/dovetails, XY/XZ/YZ and signed distances, independent loops/open chains, endpoint tolerance without source mutation, rejected arrangements, primitive/line holes, New Body/Join/Cut/Intersect and directional Through All, exact kernel volume/validity, stable membership/order/direction, v8 persistence, temporary open-loop recovery/downstream suppression, line-side attachments and deletion protection. UI tests draw the principal dovetail with normal Line clicks and grid snapping, Finish, click its interior, Preview/Apply New Body or a Cut through the block, Undo/Redo and reopen. Further tests exercise numeric vertex editing, X-Ray/menu synchronization, selection/preview pixel differences, style isolation and zero remeshing during camera/X-Ray changes. Small-radius normals, refined triangle counts, located curves and sharp corner normals are checked directly. Existing tests cover all prior workflows, v1–v6 fixture hashes/serialization and v7 face attachments, launcher subprocesses and mouse gestures.

Final targeted document + line-profile + surface-display run: **71 passed**. Invalid/missing extrusion sources retain their existing FeatureError transaction contract, with an additional regression case. Pip check: **No broken requirements found**. Compileall and git diff --check pass. Standard desktop commands remain in README.md; detailed physical checks and remaining profile limits are in PROFILE_TESTING.md. Ubuntu 22.04 is not locally tested in this PR; the unchanged Actions matrix runs Ubuntu 22.04/24.04 after publication. No physical laptop/GPU results are claimed for PR #20. Stop after opening PR #20; do not merge automatically or begin subsequent features.


## PR #21 — floating tool island and shared Qt command catalogue

Baseline: merged PR #20 at main 57390818139da48afc2b36b2aed31c5d399f40df;
user reported the program/laptop test looked good. Branch: floating-tool-island.
No new modeling operations, document/schema changes or dependencies.

Implemented a viewport-owned dark QFrame overlay with header dragging,
Compact/Medium/Expanded sizes, one/two/three-column reflow, scrolling when
necessary, collapse/expand and View-menu visibility. Effective placement/size
clamp on viewport resize while requested placement/preset remain; a small
224×180 viewport minimum keeps a header/column usable. QSettings stores
layout in tool_island/v1, separately from document geometry and Undo.
Context updates preserve layout, collapse state and the active tool.

ui/commands.py catalogues stable IDs/context/disabled reasons around existing
QAction objects. Island QToolButtons use setDefaultAction on those same actions;
registration does not reconnect callbacks or copy shortcuts. The sketch toolbar
dropdown dispatches the same tool actions, with checks synchronized from the
existing ToolController. Slot is an explicit CircleTool slot-mode alias, using
its existing Shift-circle stages and dimensions. Existing menus/toolbars/keys
remain; relevant face/browser actions reuse the shared actions. Parameterized
curve-context callbacks and some file/property actions remain intentionally
outside the static catalogue. No plugin/scripting system or feature-engine
rewrite. A stale browser key during Undo/refresh was caught in the first UI
run and fixed with tolerant status lookup before the accepted full runs.

Environment: Ubuntu 24.04.3 x86-64, CPython 3.12.14, a new .venv-pr21 installed
from unchanged requirements-dev.lock followed by --no-deps -e . . Test windows
use isolated INI preferences; a fresh Python interpreter also verifies saved
layout values, avoiding dependence on Qt's in-process settings cache.

The runner lacks system-installed Xvfb/X11 dependencies and UNIX socket setup.
Apt-downloaded libraries/Xvfb were extracted under /tmp/hero-pr21-x11; Qt XCB
and Mesa software OpenGL supplied real rendering. Server and tests run in the
same shell, with the test command starting only after the server is reachable:

```bash
LD_LIBRARY_PATH=/tmp/hero-pr21-x11/usr/lib/x86_64-linux-gnu /tmp/hero-pr21-x11/usr/bin/Xvfb :134 -screen 0 1600x1000x24 -ac -nolisten unix -listen tcp
# Same shell, after Xvfb is ready:
DISPLAY=localhost:134 LD_LIBRARY_PATH=/tmp/hero-pr21-x11/usr/lib/x86_64-linux-gnu LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb .venv-pr21/bin/python -m pytest -q
```

**Final full suite: 434 passed, no skips, 85 upstream VTK/NumPy deprecation
warnings in 104.15 seconds.** The earlier full run before the small-window
safeguard also passed all 433 then-existing tests.

19 new island cases cover initial placement/visibility, preset reflow and
readable button dimensions, header dragging and bounds, unchanged camera/model
state, collapse/expand across contexts, real settings restoration (including a
fresh-process read), View-menu show/hide, viewport resize and smallest ordinary
window handling, malformed preferences, shared enabled/action/check state,
origin/planar-face sketch creation, curved-face rejection, Slot via existing
construction, active-tool stability, grid synchronization, one history step per
activation, profile/extrusion preview+commit and Combine dispatch, shortcut
activation counts, mouse/wheel consumption over the panel, actual outside-widget
face/edge picking and zoom, and layout/X-Ray retention across New/history.
Existing tests cover all geometry/persistence/undo/gesture/render workflows,
including PR #20's line-profile and X-Ray behavior and real launcher subprocesses.

Additional checks: sketch/construction/editing kernel tests **27 passed**;
compileall and git diff --check pass; pip check reports **No broken requirements
found**. Captured and visually inspected real Qt/VTK screenshots of Expanded,
Compact and Collapsed states; files are committed under docs/screenshots, with
screenshots, command-architecture limits and physical laptop instructions in
[docs/TOOL_ISLAND.md](docs/TOOL_ISLAND.md).

Ubuntu 22.04 is not locally tested for this PR; the unchanged Actions matrix
runs Ubuntu 22.04 and 24.04 after publication. No physical laptop/GPU testing
is claimed for PR #21. Stop after opening PR #21; do not merge automatically.

## PR #22 — Join, Undo recovery and grid appearance

Environment: Ubuntu 24.04.3 x86-64, Python 3.12.14, PySide6 6.8.3,
cadquery-ocp 7.9.3.1.1, VTK 9.6.2. Clean copied-interpreter `.venv-pr22`
installed from requirements-dev.lock followed by `pip install --no-deps -e .`.
No dependency/configuration/schema changes. Qt xcb with actual Xvfb TCP display,
1600×1000×24, Mesa software OpenGL. Local Ubuntu 22.04 and physical laptop
checks were not run; the existing GitHub Actions 22.04/24.04 matrix is retained.

Commands (Xvfb and pytest ran in the same shell; this environment requires a TCP
DISPLAY rather than UNIX sockets):

```
export LD_LIBRARY_PATH=/tmp/hero-pr22-x11/usr/lib/x86_64-linux-gnu
export DISPLAY=localhost:151 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb
/tmp/hero-pr22-x11/usr/bin/Xvfb :151 -screen 0 1600x1000x24 -ac -nolisten unix -listen tcp &
.venv-pr22/bin/python -m pytest -q
.venv-pr22/bin/python -m pytest tests/test_booleans.py tests/test_document.py -q
.venv-pr22/bin/pip check
.venv-pr22/bin/python -m compileall -q src tests
git diff --check
```

Full suite: **449 passed**, 87 upstream VTK/NumPy deprecation warnings. A full
run before the final label contrast adjustment passed in 169.29 seconds; final
verification includes that adjustment. Kernel/document checks: **51 passed**.
`pip check`: no broken requirements; compileall and diff checks passed.
No skips. Render checks compare real pixels, including new local-coordinate
labels on a face-attached sketch and resizing. Actual running-app capture was
visually inspected; brighter labels with a subtle backing remain readable over
translucent bodies. Screenshots were review intermediates, not app assets.

New coverage: outward face-contact Join on extruded and multiply-cut targets,
positive-volume overlap, edge/point/disconnected rejection, valid B-rep/volume,
order-independent face-contact chains, upstream edits and save/reload; New Body
→ Undo → face picking → Cut, repeated history and construction cancellation;
preview cancellation and command state; all five grid colors, exact major/minor
intervals, nonoverlapping local labels, adaptive spacing, X-Ray fading, persisted
appearance, unchanged snapping on XY/XZ/YZ, face labels and resize.

A separate baseline extraction of merged main (7f357f5) confirmed:

```
clean New Body commit then Undo: profiles.active=False, action.checked=False
Select Profile then Undo:       profiles.active=True,  action.checked=True
Escape afterward:               profiles.active=True,  action.checked=True
```

Thus retained temporary profile routing is established; the clean accidental
New Body sequence alone was not a universal reproduction of the reported issue.
Earlier regression runs caught an overbroad tool reset during Undo (corrected to
retain a valid selected tool) and an old test expecting canceled profile routing
to stay active (updated to explicitly reselect for the next operation). Final
runs retain existing snapping/gesture/precision tests.

See docs/RELIABILITY_GRID.md for root causes, limits and desktop acceptance
instructions. Existing conservative topology-reference limitations remain;
substantial topology changes may unresolve attachments. Preview remains
synchronous. No Ubuntu 22.04 or physical laptop result is claimed here. Open
PR #22 for review and stop without merging or starting later feature work.

## PR #23 — persistent geometry references / ancestry foundation

Local environment: Ubuntu 24.04.3 x86-64, Python 3.12.14, PySide6 6.8.3,
cadquery-ocp 7.9.3.1.1, VTK 9.6.2. Fresh `.venv` created with copied Python
interpreter; requirements-dev.lock installed, then `pip install --no-deps -e .`.
Qt xcb, real Xvfb TCP display 1600×1000×24 and Mesa software OpenGL. Local
Ubuntu 22.04 and physical laptop acceptance were not run. Existing CI matrix
for Ubuntu 22.04/24.04 remains unchanged; no CI success is claimed here.

Commands (Xvfb and pytest in the same shell; TCP is required in this workspace):

```
export LD_LIBRARY_PATH=/tmp/hero-pr23-x11/usr/lib/x86_64-linux-gnu
export DISPLAY=localhost:166 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb
/tmp/hero-pr23-x11/usr/bin/Xvfb :166 -screen 0 1600x1000x24 -ac -nolisten unix -listen tcp &
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest tests/test_document.py tests/test_persistent_references.py -q
.venv/bin/python -m compileall -q src tests
.venv/bin/pip check
git diff --check
```

Results:

- **470 passed**, 87 upstream VTK/NumPy deprecation warnings, **123.13 seconds**,
  no skips. Final full run includes the contextual multi-selection witness test.
- Required document/new reference checks: **41 passed**, 2.71 seconds.
- Earlier full run: 469 passed / 125.06 seconds before the final context-batch
  refinement; focused final viewport tests: 3 passed / 3.58 seconds.
- `pip check`: no broken requirements; compileall and diff checks passed.
- No dependency, authoritative B-rep precision, new geometry tool or extension
  changes. V9 adds optional support metadata while legacy data stays readable.

Coverage includes stable semantic roots and ordinary size edits; source-local
frame transport; real one-to-two top-face splits with recorded common ancestry;
unique interior descendant recovery; ambiguous boundary / removed witness / lost
root / deleted supporting face; conservative merge refusal; shuffled OCCT
subshape traversal; New Body, Join/Cut/Intersect operation extrusions and Combine;
legacy exact-only v7 behavior plus existing v1–v8 regressions; metadata/UUID/frame
persistence; malformed metadata; Undo/Redo, blocked downstream features and
unrelated editing; atomic rejection without replacing reference caches; actual
left/right picks, sketch reentry, diagnostics and correct context target while
preserving a selected batch. Existing render checks use real OpenGL pixels and
continue passing; there is no new visual layout to approve.

Initial regression runs exposed expected schema-number changes (new enriched
references save v9), and old tests equating two entire references created by
separate pixel-rounded clicks. Tests now distinguish the stable current face
identity from the per-attachment witness while still requiring exact stored
metadata/feature equality across save/reload. Existing legacy serialization
fixtures remain unchanged. No existing geometry/gesture tests were removed.

See docs/PERSISTENT_REFERENCES.md for the prior architecture inventory, collection
through OCCT Modified/Generated/IsDeleted, source-local resolution rules, schema
compatibility, explicit limits and the desktop acceptance checklist. Persistent
edge naming, arbitrary ambiguous initial faces, unknown ancestry, sibling merges
and aggressive repair remain out of scope. A cached historical plane never
permits evaluation after support is missing. Open PR #23 for review, do not merge
automatically, and do not begin later feature work.

## PR #24 — current-face attachment reliability

Local environment: Ubuntu 24.04.3 x86-64, Python 3.12.14, PySide6 6.8.3,
cadquery-ocp 7.9.3.1.1 and VTK 9.6.2 in the existing pinned `.venv`.
Real Qt xcb/Xvfb (1600×1000×24, TCP display) and Mesa software OpenGL.
No dependencies changed. Local Ubuntu 22.04 and physical laptop tests were not
run; the existing Ubuntu 22.04/24.04 CI matrix is retained. CI is not claimed
passed at publication.

Commands (Xvfb and pytest run in the same shell):

```
export LD_LIBRARY_PATH=/tmp/hero-pr24-x11/usr/lib/x86_64-linux-gnu
export DISPLAY=localhost:176 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb
/tmp/hero-pr24-x11/usr/bin/Xvfb :176 -screen 0 1600x1000x24 -ac -nolisten unix -listen tcp &
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest tests/test_current_face_references.py tests/test_document.py -q
.venv/bin/python -m compileall -q src tests
.venv/bin/pip check
git diff --check
```

Final results: **487 passed**, 87 upstream VTK/NumPy deprecation warnings,
**176.84 seconds**, no skips. Document/current-reference checks: **38 passed**,
12.99 seconds. Earlier full run: 486 passed / 180.63 seconds before the final arc
boundary traversal test and canonical snapshot-frame refinement. Targeted actual
viewport/toolbar/island/preview tests passed. `pip check` reports no broken
requirements; compileall and diff checks passed. Existing render/gesture tests
remain in the complete real-OpenGL suite.

Baseline reproduction on merged main b9e5191: solid-cylinder/separate central
hole/two slots passed; 45 cutter-depth/position/angle combinations did not expose
the error. An annular profile with concentric circles (radius 15/2 mm), extruded
10 mm, immediately lost both cap references after the first offset slot Cut.
Before Cut, its seed map published only the two caps; curved wall identities
were absent. After Cut, two unnamed neighbors caused both end caps to be
excluded with the exact reported semantic-reference message. The second slot
retained the failure. Regeneration/load cannot change this deterministic baseline
failure. The user's exact project was not supplied, so this is a confirmed
matching reproduction, not a claim to have examined their actual feature data.

Fixes: match circular seed edges by center AND radius; verify selected faces
against current evaluated bodies; allow new references independently of semantic
publication using strict existing source support or an optional uniquely checked
current-face geometry digest. Historical recovery never invokes the new-reference
factory. Incomplete-history fixtures test both usable roots and completely
absent tags. Tests retain all existing missing/ambiguous/split/deleted-reference
protections; new geometry-only references deliberately fail when their checked
geometry changes rather than guessing a replacement.

New tests cover original/modified caps, repeated front/back sketches through
sequential cuts on XY/XZ/YZ, annular and separately drilled cylinders, source
depth/hole radius/slot edits, persistence and Undo/Redo, untagged current geometry,
legacy recovery separation, sorted boundary/face traversal, circular slot arcs,
strict v10 snapshot validation, current ownership/selection diagnostics, real
preview/Apply, toolbar/island availability and a new explicit selection after an
old snapshot becomes unresolved. Older missing-current-face tests now expect the
specific evaluated-geometry diagnostic rather than the obsolete generic message.
API test loops re-pick actual regenerated faces rather than reusing stale native
handles after a document transaction.

No authoritative geometry or precision change, new tool, general naming rewrite,
UI redesign, extension rename or reference-repair interface. Optional snapshots
use v10; v1–v9 remain readable and unchanged reference forms keep prior schemas.
Snapshot recovery is intentionally limited to uniquely checked current geometry;
unknown ancestry does not justify recovering arbitrary dimensional/topology edits.
See docs/CURRENT_FACE_ATTACHMENTS.md for root causes, data/safety details,
remaining limitations and manual desktop checks. Stop after opening PR #24 for
review; do not merge or begin later feature work.

## PR #25 — extrusion quick input / origin-plane sketch access

Local environment: Ubuntu 24.04.3 x86-64, Python 3.12.14, pinned PySide6 6.8.3,
cadquery-ocp 7.9.3.1.1, VTK 9.6.2 in the existing `.venv`. Real Qt xcb/Xvfb
TCP display (1600×1000×24) with Mesa software OpenGL. No dependencies changed.
Ubuntu 22.04 and physical laptop checks were not run locally; existing Ubuntu
22.04/24.04 CI matrix is unchanged and CI results are not claimed at publication.

Commands (Xvfb and pytest in the same shell):

```
export LD_LIBRARY_PATH=/tmp/hero-pr24-x11/usr/lib/x86_64-linux-gnu
export DISPLAY=localhost:189 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb
/tmp/hero-pr24-x11/usr/bin/Xvfb :189 -screen 0 1600x1000x24 -ac -nolisten unix -listen tcp &
.venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q src tests
.venv/bin/pip check
git diff --check
```

Final full suite: **520 passed**, 96 upstream VTK/NumPy deprecation warnings,
**202.92 seconds**, no skips. Earlier full run: 520 passed / 201.06 seconds;
final targeted quick-input/origin tests after feedback-size clamping: **33 passed**,
9 warnings / 30.09 seconds. Full suite includes all document/kernel, Boolean,
reference/persistence and existing gesture/render regressions. `pip check`: no
broken requirements; compileall and diff checks passed.

The actual floating panel was screen-captured and visually inspected for compact
layout, dark palette, unit labels, focused raw input, operation, preview feedback,
Apply/Cancel and viewport context. Screenshot is committed under
`docs/screenshots/extrusion-quick-input.png`; the capture uses the normal window
close path and exits cleanly. It is a real Qt/VTK application view, not generated
art or a mockup.

Confirmed interaction/display causes: origin frames were already mathematically
correct. Model-view ProfileView explicitly rejected solid-occluded regions and
lacked a selected-sketch inspection scope. Active sketch event priority already
preceded solid picking, but active curves shared depth/compositing with obstructing
bodies. Tests compare that original pass with the new foreground pass: obstructed
XY/YZ cyan contrast improves under Orange X-Ray; the front-facing XZ case was
already readable and does not regress. Normal finished-sketch occlusion remains
covered by existing rendered tests. No geometric offset or global depth-test
change is used.

Coverage: actual focused keyboard input/selection replacement, positive/negative/
higher-precision decimal values, Enter and Apply, Escape, invalid/incomplete/zero/
nonfinite/range rejection without candidate construction, debounced preview and
no preview history, New Body/Join/Cut/Intersect, target preservation/missing-target
feedback, Through All under Advanced, available-screen clamping, later Properties
and Edit Operation, undo/redo, save/reload; XY/XZ/YZ with and without displayed
bodies, all existing entity types, active entity/profile priority, new construction,
body opacity preferences, frame/entity preservation, hidden finished-profile
access through explicit browser scope, coincident unscoped rejection, origin
New Body/Cut/Join workflows, normal model face selection and sketch reentry.

Initial tests correctly exposed a disabled-state update missing on extent changes;
controls now update/clamp for every input change. Property checks after Undo/Redo
explicitly reselect the result feature, consistent with existing selection reset
semantics. No-solid checks inspect the empty display mesh rather than assuming
an empty actor's visibility flag must be false. These do not weaken geometry or
interaction acceptance checks.

No B-rep/feature-history/precision/schema/reference changes, offset planes or new
modeling tools. Quick input uses the original definition/candidate/preview/commit
pipeline; parsing preserves the typed float without spin-box display rounding.
Preview evaluation remains synchronous after the 180 ms debounce, so complex
models may still pause. Foreground inspection is limited to active/explicitly
scoped sketches; ordinary model depth and unscoped ambiguous selection stay intact.
See docs/EXTRUSION_QUICK_INPUT.md for the controls, screenshot, root causes,
limitations and manual desktop checklist. Stop after opening PR #25 for review;
do not merge automatically or start later feature work.

## PR #26 — viewport clarity, grid rendering and sketch display

Baseline: merged PR #25, main `213b865cf774de89c962b8c536ef8551cc66047c`.
Branch: `viewport-clarity`. Local environment: Ubuntu 24.04.3 x86-64,
Python 3.12.14, PySide6 6.8.3, OCCT/OCP 7.9.3.1.1, VTK 9.6.2,
Qt XCB with TCP Xvfb/Mesa software OpenGL. No dependency changes.

Final checks:

- Full suite: `HERO_DISPLAY=205 bash /tmp/hero-pr26-test.sh -m pytest -q`
  → **541 passed, 147 upstream VTK/NumPy deprecation warnings, no skips**, 184.57 s.
  The wrapper sets LD_LIBRARY_PATH to extracted X11 libraries, starts Xvfb
  (1600×1000×24, TCP localhost display), and runs `.venv/bin/python` with
  QT_QPA_PLATFORM=xcb and LIBGL_ALWAYS_SOFTWARE=1. This is the README full-suite
  workflow with TCP rather than Unix sockets for this execution environment.
- Focused visibility/face reliability/rendering regressions after correcting
  inactive-curve brightness and adapting old opacity expectations to Auto:
  **37 passed**, 91 upstream warnings, 23.34 s. The final full run includes the
  additional compound-angle Auto test.
- Original translucent-grid crossing reproduction: **1 passed**, two upstream
  warnings. Restoring original actor styles produces brighter crossings;
  corrected crossings match uninterrupted minor lines.
- Grid raster checks: XY/XZ/YZ × two viewport sizes × three fractional zooms,
  exact source mesh coordinates, one/two physical-pixel widths, minor brightness
  variation ≤2 intensity levels; tilted views render nonblank. Existing tests
  continue checking exact spacing, origin/center/grid snapping and fade settings.
- New tests cover successful commit/Undo/Redo for all four extrusion operations
  with auto-hide both on/off; invalid/failed/canceled operations; native-cache
  reuse on display-only changes; v11 persistence and invalid metadata; legacy
  visible defaults; independent browser toggles without changing selection;
  temporary hidden-sketch editing; saved preferences; Auto/Off/Always in principal,
  compound-angle and isometric views; holes, slots and Boolean blind pockets;
  each X-Ray mode; unchanged selection colors; real hidden-edge occlusion.
- `.venv/bin/python -m compileall -q src/hero_cad`,
  `.venv/bin/python -m pip check` and `git diff --check` passed.
- Actual Qt/VTK captures visually inspected at docs/screenshots/viewport-clarity.png
  and docs/screenshots/sketch-grid-clarity.png. Native OpenGL color-buffer pixels
  are composited into Qt's widget capture; plain QWidget.grab cannot capture VTK.

The initial full run exposed an overly subdued inactive-curve palette on
antialiased oblique curves; the final palette retains thin-curve readability.
Existing opacity tests now expect the intentionally stronger Auto edges; an Off
render test retains the original translucent-edge source-curve check. Strong CAD
boundaries intentionally outrank coincident inactive curves. No geometry tests
were removed. The isolated initial development run also terminated in VTK cleanup
after failing UI tests; the final focused and complete runs exit successfully.

The existing 1–2–5 spacing and nonoverlapping major/minor classification were
already correct. Confirmed rendering mechanisms are per-crossing alpha
accumulation and fractional-pixel MSAA coverage (a naive opaque rendering
comparison varied by 19 mean intensity levels). The fix is confined to the
existing grid actors and raster shader; mesh/snap coordinates remain exact.
Full causes, design, v11 forward-compatibility note and desktop checklist:
[docs/VIEWPORT_CLARITY.md](docs/VIEWPORT_CLARITY.md).

Ubuntu 22.04 and the physical Nvidia laptop were not available for this run.
The exact original laptop screenshots were not included with the text attachment;
its larger-scale pattern still needs desktop confirmation. Hardware/HiDPI driver
rasterization is not certified by the Mesa checks. CI results are not claimed here.
No new modeling operations, persistent-reference changes or launcher work.

## PR #27 — centralized preferences and per-user launcher

Baseline: merged PR #26 main `8300144522e6b6334e492ae9bd20019569b25099`.
Branch: `centralized-preferences`. Local Ubuntu 24.04.3 x86-64, Python 3.12.14,
PySide6 6.8.3, OCP 7.9.3.1.1 and VTK 9.6.2; Qt XCB / TCP Xvfb / Mesa software
OpenGL. Runtime dependencies and document/modeling schemas are unchanged.

Final validation:

- Full suite:
  `HERO_DISPLAY=220 HERO_DESKTOP_VALIDATOR=/tmp/hero-pr27-tools/usr/bin/desktop-file-validate bash /tmp/hero-pr26-test.sh -m pytest -q`
  → **563 passed, 147 upstream VTK/NumPy deprecation warnings, no skips**, 201.82 s.
  The wrapper uses extracted X11 libraries and starts a 1600×1000×24 TCP Xvfb,
  then invokes `.venv/bin/python` with QT_QPA_PLATFORM=xcb and
  LIBGL_ALWAYS_SOFTWARE=1, matching the README workflow except socket transport.
- Final focused preference + launcher checks: **22 passed**, 4.53 s.
  The launcher smoke's solid-pixel assertion was subsequently narrowed to the
  center viewport to exclude blue browser highlights; the resulting final
  launcher subset passed **5 tests**, 1.67 s. The production code is identical.
- Typed catalogue/defaults, constraints and corrupted saved values; fresh-process
  persistence; preservation of old QSettings keys; actual dialog initialization;
  toolbar/menu/island ↔ dialog synchronization; immediate rendering/input updates;
  category-only reset including island position; restart restoration; unchanged
  document/history/camera state while changing preferences.
- Actual GIO desktop-entry parsing/launch with an inactive PATH and no VIRTUAL_ENV,
  in paths containing spaces, percent, dollar, backtick, double quote and backslash.
  The stub confirms the exact environment and icon path, not just file contents.
- The real generated wrapper launches the installed HERO-CAD console entry point
  under Xvfb without terminal activation. X11 UTF-8 window title and WM_CLASS are
  inspected; the instance matches StartupWMClass=hero-cad. Native window capture
  checks nonblank blue solid pixels in the viewport before terminating the smoke.
- Standard desktop-file-validate 0.27 accepted the generated entry. Repeat setup,
  copied PNG/SVG references, explicit Qt/library environment preservation, safe
  removal, legacy icon-size cleanup, missing/nonsquare artwork and unmanaged
  desktop-entry refusal are covered. All setup uses isolated user/XDG directories.
- Editable reinstall:
  `.venv/bin/python -m pip install --no-build-isolation --no-deps -e .` passed with
  an installed setuptools build backend. Both console entry points are present.
  `.venv/bin/python -m pip check`, compileall and `git diff --check` passed.
- Actual Qt dialog captures inspected at docs/screenshots/preferences-grid.png and
  docs/screenshots/preferences-interface.png. No placeholder/logo art is added.
- CI retains Ubuntu 22.04/24.04 jobs and adds desktop-file-utils for validation.
  CI results after publishing are not claimed by this local report.

The initial full run's only failure was the old packaging assertion that exactly
one console command existed. It now explicitly checks both the original hero-cad
command and the new hero-cad-install-launcher command; the final full suite passes.

The approved final logo asset is not present in the repository. Launcher setup
requires the owner's approved square PNG/SVG via --icon, copies it into the XDG
icon tree, and provides a reserved/documented assets/branding location. It never
invents or substitutes artwork. GNOME Applications discovery, dock pinning,
Wayland/XWayland integration and the Ubuntu 22.04 Nvidia laptop were not available
for local testing and require the documented manual review. No launcher was
installed into the user's real desktop directories during these checks.

Preference audit/defaults and settings review: [docs/PREFERENCES.md](docs/PREFERENCES.md).
Launcher setup, diagnostics, updates/rebuilds/moves/removal and Ubuntu checklist:
[docs/DESKTOP_LAUNCHER.md](docs/DESKTOP_LAUNCHER.md).


## Work Order #028 — parametric history audit and foundation

Baseline: merged PR #27, `e9b13ff9f0dcd24d9f94e49b8b265a293ed87c16`.
See [the current architecture/capability audit and roadmap](docs/PARAMETRIC_HISTORY_AUDIT.md).
Production changes are limited to history-restoration semantics and final-compound
atomicity/error wrapping in `Document`; no UI, kernel algorithm, schema or
repository dependency changes.

Environment: Ubuntu 24.04.3 x86-64, Python 3.12.14, PySide6 6.8.3,
cadquery-ocp 7.9.3.1.1, VTK 9.6.2, pytest 8.3.5. The final virtual environment
excludes system site packages and uses the existing `requirements-dev.lock`.
Editable installation with `--no-deps` succeeded.

Final focused command:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/pytest \
  tests/test_history_foundation.py tests/test_document.py tests/test_sketch.py \
  tests/test_sketch_editing.py tests/test_extrusion.py tests/test_booleans.py \
  tests/test_line_profiles.py tests/test_face_attachments.py \
  tests/test_evaluated_faces.py tests/test_persistent_references.py \
  tests/test_current_face_references.py -q
```

**247 passed in 21.26 s, no skips or warnings.** These are model/kernel tests;
Qt is imported by the shared test fixtures, but no desktop rendering is claimed.
The required `tests/test_document.py` checks are included.

- New regression file: seven cases. Against the unmodified baseline document
  implementation, **5 failed, 2 passed**. The failures reproduce deleted failed
  Boolean/line-extrusion restoration and final-compound errors during edit,
  Undo and Redo. All seven pass with the corrections.
- Tests assert retained feature definitions/statuses, missing invalid output,
  exact cache identity and stack preservation after failed publication, recovery,
  valid OCCT solids and volume, attachment motion, batch deletion and reopening.
- Existing suites cover upstream edits, signed caps/side attachments, Boolean
  chains, missing/forward references, invalid schema data, legacy persistence,
  ancestry split/merge ambiguity and enumeration-order independence.
- `.venv/bin/python -m pip check`: **No broken requirements found**.
- `.venv/bin/python -m compileall -q src tests/test_history_foundation.py` and
  `git diff --check`: passed.

An earlier exploratory invocation also included `tests/test_sketch_visibility.py`:
**247 passed, 5 failed**, with all five pixel-render tests producing blank output.
VTK reported no X server and failed OpenGL initialization under Qt offscreen.
Xvfb is absent; installing it with apt was blocked by this container's UID/group
restrictions. No rendering tests were weakened or production graphics code changed.
The final focused command excludes that unrelated rendering file. A full Xvfb
suite and physical Ubuntu/Nvidia acceptance have **not** been run locally for
this PR. The existing Ubuntu 22.04/24.04 CI workflow remains unchanged.

The initial environment inherited an unrelated system CadQuery package with an
incompatible OCP pin. Disabling system-site inheritance and installing the existing
lock file resolved that environment-only conflict; the final pip check is clean.


## Work Order #029 — read-only feature history inspector

Baseline: merged PR #28, `c07a95c845ed0d4139e05c21d95f52897faebea6`.
Branch: `feature-history-inspector`. See [supported fields and limits](docs/HISTORY_INSPECTOR.md).

- Full suite: `bash /tmp/hero29-run.sh .venv/bin/pytest -q` → **579 passed,
  147 upstream VTK/NumPy deprecation warnings, no skips**, 330.69 s.
- Final affected checks after making Edit Parameters reveal the Edit tab:
  `bash /tmp/hero29-run.sh .venv/bin/pytest tests/test_history_inspection.py tests/test_history_inspector_ui.py tests/test_sketch_editing_ui.py -q`
  → **26 passed**, five upstream VTK/NumPy warnings, 71.36 s. This includes all
  nine new inspection tests. The full run preceded that one-line tab-selection
  addition; these final checks cover it and the existing sketch editing flows.
- `.venv/bin/python -m pip check`: **No broken requirements found**.
- Compileall for src and the two new test modules; `git diff --check`: passed.

Local environment: Ubuntu 24.04.3 x86-64 / Python 3.12.14 / PySide6 6.8.3 /
cadquery-ocp 7.9.3.1.1 / VTK 9.6.2 / pytest 8.3.5, using the existing lockfile.
Unlike #028, a working XCB/Xvfb/Mesa rendering environment was established.
The temporary wrapper starts a 1600×1000×24 Xvfb and the tests in the same process
namespace, waits for its TCP listener, sets DISPLAY=127.0.0.1:221,
QT_QPA_PLATFORM=xcb and LIBGL_ALWAYS_SOFTWARE=1, and cleans up the server on exit.
X11 tools/libraries were extracted from Ubuntu packages under /tmp/hero29-tools;
LD_LIBRARY_PATH and HERO_DESKTOP_VALIDATOR point there. Xkbcomp is available via
a container-only symlink. No repository dependencies or user's desktop files
were changed. An initial separate-process X server attempt could not connect;
running server and tests together resolved it. This is the README full-suite
workflow with TCP transport in place of unavailable local Unix sockets.

Coverage includes ordered labels and direct relationships; origin and face
parents; box/sketch/extrusion/Combine parameters; signed precision and Through All
depth labeling; valid/current versus valid/historical, unresolved and blocked
states; full error text and last-resolved frames; 1000-feature summaries; actual
browser selection, existing editing and focus behavior; create/delete/New/Open,
Undo/Redo, real Save/Open actions and the sketch-visibility fast path. Tests
forbid Document regeneration during inspection and assert definitions, caches,
Undo/Redo stacks, dirty/savepoint state remain unchanged. Identical-summary
refresh preserves scroll. The focus regression explicitly activates its test
window before asserting desktop keyboard focus.

Inspected a real 1200×780 X11 window capture: the History tab is readable in the
existing Properties dock, long IDs wrap, Edit remains available, and the solid
viewport renders normally. Full-suite pixel tests and launcher smoke pass;
blank output is not counted as a successful render. Ubuntu 22.04/Nvidia and
Wayland user-machine acceptance remain untested locally. No CI outcome is claimed
by these local results. No schema, history/evaluation, geometry or viewport
implementation changes.

### Work order #029 — dependency inspector revisions (2026-10-27)

Added explicit supporting-face, source-profile, Boolean target/tool and sketch-plane
roles in both parent and dependent lists. UUIDs/profile IDs now occupy a secondary
Technical identifiers section. No geometry engine or document-schema changes.

- `.venv/bin/pytest tests/test_history_inspection.py -q`: **8 passed**.
- `/tmp/hero29-run.sh .venv/bin/pytest -q`: **582 passed, 147 upstream
  VTK/NumPy deprecation warnings, no skips**, 192.91 s. Uses the same XCB/Xvfb/Mesa
  wrapper/environment described above, rebuilt from the existing dependency lock.
- `.venv/bin/pip check`, compileall of src and inspector tests, and
  `git diff --check`: passed.

New coverage checks target/tool roles in both directions and a New Body extrusion
with a downstream cap sketch/cut converted to Join. The joined feature remains
valid; the original cap reference is retained and unresolved; the cut is blocked.
Full diagnostics, ordered relationships, Undo/Redo recovery, save/reopen and actual
History-tab synchronization are asserted. Automatic reference repair is neither
required nor performed. Existing read-only, editing, selection, rendering and
launcher regressions pass in the full run. Physical Nvidia/Wayland acceptance
remains untested; no new visual screenshot review is claimed for this revision.

## Work Order #030 — context-aware extrusion defaults

Baseline: `037d181` (merged PR #29). Only new-operation initialization changes:
a resolved face sketch suggests its eligible current attachment owner as Join.
Origin planes, unavailable/consumed owners, and unresolved attachments keep New
Body. Existing preview/Boolean validation, feature editing and history are reused.
An older recovery test now explicitly chooses New Body for its New Body scenario.

Environment: CPython 3.12, project-pinned PySide6/OCP/VTK and pytest/pytest-qt in
`.venv`, with shared runtime packages. Xvfb and its X11 helpers were extracted
locally because system package installation is unavailable. Each GUI test run
starts Xvfb in the same command, with a 1280x1024x24 screen, TCP localhost display
(`-ac -nolisten unix -listen tcp`), `QT_QPA_PLATFORM=xcb`,
`LIBGL_ALWAYS_SOFTWARE=1`, and the extracted X11 library directory on
`LD_LIBRARY_PATH`. This is the README's software-rendered XCB/Xvfb test setup
with a local executable/display transport adaptation.

- `.venv/bin/pytest tests/test_extrusion_defaults_ui.py -q` under Xvfb:
  **11 passed**. Covers both panel presentations, actual valid joined volume,
  origin/ambiguous targets, a non-first explicit owner, manual New/Join/Cut,
  stored feature edits, failed Join without commit, hidden/consumed owners,
  unresolved attachments, Undo/Redo, and accepted operation/target persistence.
- `.venv/bin/pytest tests/test_document.py -q`: **23 passed**.
- `pip check` reports the runtime's unrelated preinstalled `cadquery 2.7.0`
  requires OCP <7.9; HERO-CAD uses direct OCP 7.9.3.1.1 and does not import the
  CadQuery framework. No project dependency or lockfile was changed.

No physical desktop/Nvidia/Wayland acceptance or new screenshot review is claimed.
No successor-body inference, geometric target search, or reference repair is added.

- Full `.venv/bin/pytest -q` under the Xvfb setup above: **592 passed,
  1 skipped in 196.38 s**. The sole skip is the existing desktop-file validator
  check because `desktop-file-validate` is not installed. Existing extrusion,
  Boolean, face attachment, history, UI and nonblank-render regressions passed.
- `git diff --check`: passed.

# Work Order #031 — Color-coded feature history

- Added standard Qt icon decorations: Sketch orange `#E6A04B`, extrusion Join cyan `#42B8D5`, Cut red `#D95C5C`, New Body green `#65B879`. Other types/operations retain neutral presentation.
- A cached 4 × 14 pixel swatch preserves names, hierarchy, selection highlighting, visibility controls, and existing unresolved labels/tooltips. Colors are rebuilt from authoritative feature metadata on every browser refresh. No model or editing code changed.
- `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python -m pytest tests/test_feature_colors_ui.py tests/test_history_inspector_ui.py -q`: **13 passed**. Covers all assignments, unknown fallback, selected icons, actual browser selection/hierarchy/visibility, New Body-to-Join edits, and unresolved/blocked dependency colors; existing history inspection/editing/file-action tests also pass.
- Environment limitation: offscreen VTK reports unavailable OpenGL shaders. An additional run including `tests/test_boolean_ui.py` aborted during its preview test; no claim of viewport rendering validation. Xvfb is not installed in this container. The full suite was intentionally not run per the work order.
- Installed the repository's pinned test/runtime packages without changing dependencies. `python -m pip check` reports an environment-only conflict with preinstalled, unused `cadquery 2.7.0` (requires OCP <7.9); HERO-CAD directly uses its pinned `cadquery-ocp==7.9.3.1.1`.
- Status presentation remains unchanged: browser labels/tooltips retain existing diagnostics, and the History tab retains its existing unresolved/blocked distinction. No additional warning icons or status tracking were introduced.


## Work Order 032 — Sketch commit profiling

See docs/SKETCH_COMMIT_PERFORMANCE.md for reproducible fixtures, measured CPU
latencies, call-path diagnosis, rejected optimization and remaining limitations.
Production code is unchanged. Final focused run: 75 passed using
`QT_QPA_PLATFORM=offscreen .venv/bin/pytest tests/test_line_profiles.py tests/test_sketch_editing.py tests/test_document.py -q`.

## Work Order 033 — Sketch presentation

- Viewport preferences: Enable Sketch X-Ray (on), Sketch X-Ray Opacity (35%, 0–100), Highlight Active Sketch Face (on). Changes apply immediately and persist via existing Preferences. Disabled X-Ray retains its saved opacity and uses normal solid opacity during editing; explicit model-view X-Ray remains unchanged outside editing.
- Support overlay resolves the stored reference and extracts triangles from the existing solid display mesh. It is non-pickable and excluded from bounds. A presentation key includes the document, support reference and immutable definitions through its owner; leaf entity commits reuse the overlay without extra tessellation. No geometry, regeneration, serialization or history changes.
- Limitation: hidden or historical supports without displayed face triangles receive no highlight; no replacement face or reconstructed geometry is invented. Native visual appearance, rendered picking, and grid legibility require desktop validation.
- Native offscreen UI run aborted in this host's unavailable OpenGL backend. CPU/state validation with QVTK Render and paintEvent disabled: 21 passed (`tests/test_sketch_presentation_ui.py tests/test_preferences_ui.py`). Covers defaults, live opacity, explicit model X-Ray restoration, persistence, controls, support switching/removal, unresolved support, frame preservation and mesh reuse. No GPU-rendering claim. Two render-dependent reference-visibility checks failed with drawing disabled as expected; that is not visual validation. Full suite not run.

### PR 33 opacity contract follow-up

Inspected Actions run 40766160181/job 123090742102: exactly five legacy
assertions expected .85 while editing under explicit Celadon/Orange; 601 other
tests passed. Before PR 33 explicit X-Ray overrode the fixed sketch .35. With
PR 33 the Viewport sketch preference owns opacity during editing regardless of
selected model X-Ray mode; disabling it uses 1.0. Finish restores Off=1.0 or
Celadon/Orange=.85. Toolbar/menu mode and its persisted value never change.
Updated the five obsolete expectations and extended the existing transition
test across Off/Celadon/Orange with configured 0/23/100%, disable/re-enable,
retained values and mode synchronization assertions. No opacity logic changed;
added a precedence comment at the existing single decision point.


## Work Order #034 — coherent leaf-sketch entity commits

Baseline `37f3404` (merged PR #33). A single resolved, unused sketch's entity-only
edit now evaluates just that sketch and retains the entire evaluated solid state.
Entity commits/property application reuse display meshes and picking maps only
when document/solid compound identity and base visibility still match. Changed
solid definitions, consumed sketches, unresolved histories and Undo/Redo retain
full regeneration. No schema/dependency/rendering architecture change.

Environment: Ubuntu 24.04 host, Python 3.12.14, PySide6 6.8.3, OCCT 7.9.3.1.1,
VTK 9.6.2; isolated .venv. `pip check`: no broken requirements.

Commands/results:

- `.venv/bin/pytest tests/test_leaf_sketch_commit.py tests/test_document.py -q`:
  27 passed initially; final expanded leaf-only run: 5 passed.
- Full suite: `DISPLAY=127.0.0.1:93 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb
  .venv/bin/pytest -q`: **612 passed, 1 skipped**, 199.01 s. The skip is the
  unavailable desktop-file-utils launcher validator, unrelated to modeling.
- After the final selection-clearing parity change and additional Boolean
  persistence/picking assertions, ran `tests/test_leaf_sketch_commit.py`,
  `tests/test_leaf_sketch_commit_ui.py`, `tests/test_sketch_presentation_ui.py`
  and `tests/test_viewport.py`: **21 passed**, 10.13 s.
- This host disallows Unix display sockets; the literal README `xvfb-run` could
  not connect. Tests used the same software-OpenGL/XCB setup with Xvfb listening
  on local TCP in the test process's namespace:
  `Xvfb :93 -listen tcp -nolisten unix -nolisten local -ac -screen 0 1280x1024x24`.
  Real rendering and native face/edge picks ran; Render was not stubbed in tests.
- Sequential baseline/current five-sample CPU benchmarks:
  `QT_QPA_PLATFORM=offscreen PYTHONPATH=<baseline>/src:. .venv/bin/python
  tools/benchmark_leaf_sketch_commit.py`, then the same with `PYTHONPATH=.:src`.
  GPU Render disabled only for these measurements. Detailed stage medians and
  reproduction are in `docs/LEAF_SKETCH_COMMIT_PERFORMANCE.md`.
  75 features/10 entities: 335.501 -> 5.443 ms;
  100/10: 431.066 -> 5.778 ms; eight Cuts: 270.442 -> 3.250 ms.
- `git diff --check`: clean.

Full-suite warnings are existing VTK/NumPy 2.5 array-shape deprecations. No
strict timing assertions. User test8.starcad was unavailable. Desktop feel on
that stress model remains a manual check; consumed sketches/history retain
expensive full regeneration. No private model files were added.

## Work Order #035 — native parametric edge chamfers

Baseline `674f1b6` (main after merged PR #34). Added one-edge equal-distance
ChamferParameters/Feature evaluation using OCCT BRepFilletAPI_MakeChamfer,
conservative target-scoped segment/adjacent-ancestry references, existing face
lineage propagation plus native bevel origin, and minimal v12 serialization.
Toolbar/tool-island action, shared OperationPanel explicit preview, browser,
Properties distance editing, History, dependent operations and Undo/Redo use the
existing document infrastructure. No dependencies or viewport renderer changed.

Environment: Ubuntu 24.04 host, Python 3.12.14, pinned requirements-dev.lock,
PySide6 6.8.3, OCCT/OCP 7.9.3.1.1, VTK 9.6.2. No Render stubs in UI tests.

- Focused geometry/history/document checks: **56 passed** initially.
- New real UI path checks (including later curved-edge availability assertion):
  **8 passed**, 5.14 s. These exercise selection, preview/cancel, exact raw entry,
  commit, browser/Properties/history, edit failures, Undo/Redo, save/reopen,
  subsequent face/edge picks, and a nonblank shaded framebuffer.
- Final kernel/document checks, including the explicit bounding-box assertion:
  `.venv/bin/pytest tests/test_chamfers.py tests/test_document.py -q`:
  **44 passed**, 3.87 s. Includes positive/excessive values, exact volume/bevel
  normal, native validity, atomic kernel failure, upstream preservation/loss,
  recovery, Join/Cut, eight-bore solid, bevel sketch transport, chained separate
  chamfer features, native tangent-chain refusal and strict schema parsing.
- Final complete suite:
  `DISPLAY=127.0.0.1:99 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb
  .venv/bin/pytest -q`: **643 passed**, 195.72 s, no skips. 148 existing-style
  VTK/NumPy 2.5 array-shape deprecation warnings (one new framebuffer caller).
- The host blocks Unix display sockets. As in PR34, the README's software OpenGL
  XCB suite ran against Xvfb on local TCP within the same command namespace:
  `Xvfb :99 -listen tcp -nolisten unix -nolisten local -ac -screen 0 1280x1024x24`.
- `pip check`: no broken requirements. `git diff --check`: clean.

The first full run exposed a test fixture choosing nondeterministically between
an independent cylinder and box, and a legacy tool-island assertion forbidding
all chamfer actions. The fixture now explicitly names its owner; the island test
checks the implemented shared Chamfer action and continued absence of fillets.
The subsequent full run above passed.

Conservative limits: one straight, manifold, identified edge only; tangent chains
are rejected rather than expanded. Changed segment geometry or adjacent ancestry
may become unresolved; no index/nearest-edge repair. Explicit preview and commit
retain full sequential evaluation, so complex models can remain slow. The user's
large torture-test file was not supplied; eight native cylindrical Cuts and
subsequent chamfer/face-sketch/operation histories provided the complex fixture.
No private models were added. No local Ubuntu 22.04/platform claim; CI covers the
repository's Ubuntu 22.04/24.04 matrix. See docs/CHAMFERS.md for workflow and limits.

## Work Order #036 — operation styling and opening placement

Baseline `51109ef` (main after merged PR #35). Shared scoped orange/cyan-gray
operation styles and one opening-placement helper cover Chamfer, new/edited
Extrude and Combine. Advanced forms now float in the existing native dock
window too. Global/logical placement uses the actual island rect with a 3 px
gap and above/clamped fallback; small-screen native scroll containment keeps
controls accessible. Opening focus selects the primary numeric value; Combine
focuses Operation. No follow connection is installed. Inline dimensions import
only the matching style; their event/anchor code is unchanged.

Local environment: Ubuntu 24.04, pinned requirements-dev.lock / Python 3.12.14,
PySide6 6.8.3, OCP 7.9.3.1.1, VTK 9.6.2. Real XCB/software OpenGL, no Render stubs.

- Initial existing Chamfer/quick-extrusion/Boolean/dimension-focus checks:
  **47 passed**, 34.15 s.
- New appearance/placement checks: **13 passed**, including Compact/Medium/
  Expanded, collapsed/moved islands, left alignment/gap, above/right fallback,
  negative origins, constrained-screen scroll access, initial focus, actual
  palette properties, unchanged unrelated/island styles, native Qt flags,
  advanced confirmation and Slot center-distance precision/Tab/Escape.
- Full suite: `DISPLAY=127.0.0.1:96 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb
  .venv/bin/pytest -q`: **656 passed**, 344.39 s, no skips; 148 known VTK/NumPy
  array-shape deprecation warnings. Focused checks ran concurrently for part of
  this run; the duration is not a performance benchmark.
- After the final refinement preserving manual width/size across unchanged form
  hints, reran appearance + quick-extrusion + Chamfer + Boolean + dimension-focus
  tests: **60 passed**, 77.18 s. Final appearance-only checks, also covering
  invalid/valid feedback recovery and manually resized dimensions: **13 passed**,
  9.07 s. The last run includes the QSize value-copy refinement.
- Xvfb runs in the same test namespace with local TCP because Unix display sockets
  are blocked on this host:
  `Xvfb :96 -listen tcp -nolisten unix -nolisten local -ac -screen 0 1280x1024x24`.
- `pip check`: no broken requirements. `git diff --check`: clean.
- Captured and inspected the real native operation and inline editor on XCB.
  Medium island rect `(626,66,292,352)` opened Chamfer at `(626,421,350,154)`,
  confirming the 3 logical pixel gap and left alignment. Both surfaces use the
  shared orange/cyan-gray style; existing tool island and surrounding UI retain
  their earlier appearance. QA captures are temporary and not user model files.

Test refinements: replaced the legacy 'advanced editing stays docked' assertion
with the requested floating presentation. New tests compare Qt's native dock
flags rather than incorrectly assuming QDockWidget never uses FramelessWindowHint;
no application code sets that flag. Inline focus checks explicitly activate the
window on the window-manager-free test server, as existing focus tests do.

No document, schema, geometry, history, preferences or dependency code changed.
Outer corners/native chrome and programmatic placement remain window-manager/
compositor dependent (including Wayland restrictions); internal corners are
styled without custom window management. The largest existing island preset is
named Expanded, not Large; its controls and styles are unchanged. See
`docs/OPERATION_APPEARANCE.md` for current behavior and limits.

## Operation palette follow-up after PR #36

Kept the exact orange surface/title colors (`#B87743`, `#874923`) and replaced
teal controls with warm charcoal inputs/buttons, ivory text, tonal borders and
a soft sand focus/selection accent. Disabled controls use the same warm-neutral
family. Only palette values and current documentation changed; native dropdown/
spin arrows, CSS structure, positioning, sizing, focus and modeling logic remain.
The shared palette updates operation forms and inline dimensions together; the
HERO Tools island is untouched.

Verified a real rendered Extrude/Join form, including its selected distance,
operation/target dropdown arrows, Advanced, Cancel and Apply controls. No new
tests for the palette-only correction. Existing appearance checks passed (13);
the final full XCB/software-OpenGL run after retaining native subcontrols passed:
**655 passed, 1 skipped**, 199.32 s. Skip: unavailable desktop-file-utils launcher
validator. Existing 148 VTK/NumPy warnings remain. Test command:
`DISPLAY=127.0.0.1:92 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb .venv/bin/pytest -q`
with local TCP Xvfb as documented above. `pip check` and `git diff --check` clean.

## PR #38 — circular and arc-edge chamfers

Based on main after merged #37 (`0b8f462`). The existing Chamfer feature now
recognizes analytic circles and partial circular arcs alongside lines. Full-circle
witnesses omit seam/parameter origins; arc witnesses add sorted endpoints and a
trim midpoint. Canonical center/radius/unsigned axis and adjacent construction
ancestry resolve uniquely in the explicit target body. Straight-only documents
retain v12; only curved edge records require v13. No dependency, regeneration,
preview scheduling or operation-appearance changes.

Validation on pinned Python 3.12/OCP 7.9.3/Qt 6.8.3 with real native OCCT and
VTK/Qt rendering (XCB, TCP Xvfb, software OpenGL):

- Focused geometry/document/chamfer UI/appearance/tool-island run: **121 passed**,
  1 existing warning, 22.01 s. Additional tilted native reference cases then
  passed in the geometry suite (**38 passed**, 3.38 s).
- Final full suite, including the final topological-closure check for full circles:
  **697 passed**, 148 existing VTK/NumPy deprecation warnings, **203.31 s**.
  Command: `DISPLAY=127.0.0.1:94 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb .venv/bin/pytest -q`,
  using `Xvfb :94 -listen tcp -nolisten unix -nolisten local -ac -screen 0 1280x1024x24`
  in the same command environment. desktop-file-utils was available; no skips.
- `pip check`: no broken requirements. `git diff --check`: clean.

New native cases check both hole rims, a joined boss rim, and an independent
semicircular boss rim against exact removed volumes, bounds, kernel validity and
conical bevel surfaces. Tests cover stable UUID/edit/history, Undo/Redo, save/load,
unchanged upstream geometry, changed radius/center/arc endpoints and recovery,
minor/major arc and full-circle orientation/axis/parameterization invariance in
axis-aligned and tilted planes, complementary semicircles, similar rims, explicit
body/ancestry scoping, ambiguous/missing references, malformed schema data,
unsupported ellipses/B-splines and atomic native failures. Face ancestry and
planar-face sketch/downstream Cut remain valid. UI tests exercise actual curved
edge picks, action enablement, Preview/Cancel/Apply, Properties edits, Undo/Redo,
save/reopen and conical-face picking; palette and below-island positioning checks
continue passing. Existing straight-edge and legacy persistence cases remain.

Known limitation: the standard obround slot opening requires tangent-neighbor
participation in OCCT. Its arc is recognized, but the operation refuses the chain
before Build and preserves document/native state and history. Independent partial
arcs can succeed; no multi-edge fallback is introduced. Curved faces remain
selectable but cannot host sketches. Other arc endpoint configurations or large
distances can fail native construction. No physical desktop/Wayland claim is made.

## PR #39 — multi-edge chamfers and explicit tangent-chain selection

Based on main after merged #38 (`4ac3340`). ChamferParameters stores a canonical
immutable collection of 1–256 distinct checked edge witnesses. Existing single
references and v12/v13 documents remain compatible; multi-edge records use v14.
All references resolve within the explicit target body, with one classification
pass per collection. One native OCCT builder handles all selected edges; contour
coverage is checked before Build to reject extra or missing edges. No intermediate
chamfer stacking, partial publication, hidden selection expansion or new cache.
Unique generated bevel roots use input-witness digests, preserving single-edge
roots and the existing face-lineage/attachment paths.

Select Tangent Chain is an explicit edge context action. It reads analytic
endpoint tangents (1e-7 mm endpoint, 1e-5 rad angular tolerance), rejects ambiguous
branches, stops at unsupported/non-tangent/disconnected geometry, and terminates
closed loops. Only the existing selection/highlight changes; no document or Undo
entry is created. Shift toggling, preview, shared distance editing, colors, focus,
rounded corners and operation placement are retained. The dialog/Properties/
History now summarize the selected count; technical edge details remain in History.

Validation with pinned Python 3.12/OCP 7.9.3/Qt 6.8.3 and real Qt/VTK/native solids:

- Geometry/document/chamfer regression run after collection-resolution changes:
  **114 passed**, 8.53 s. The expanded new multi-edge geometry suite subsequently
  passed **36 tests**, 3.25 s.
- New real UI workflow tests: **3 passed**, 4.56 s. Exercises actual right-click
  menu activation, four-edge highlights, orbit, Shift add/remove, batch retention,
  manual mixed selection, incomplete-contour diagnostic, preview/cancel/apply,
  Properties, failed edit atomicity, Undo/Redo, save/reopen, bevel/outer-face picks,
  regenerated edge ownership, cross-body refusal and original style/position/focus.
- Final complete suite on the final implementation: **736 passed**, no skips,
  **148 existing VTK/NumPy deprecation warnings**, **225.12 s**.
  Command: `DISPLAY=127.0.0.1:98 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb .venv/bin/pytest -q`,
  with `Xvfb :98 -listen tcp -nolisten unix -nolisten local -ac -screen 0 1280x1024x24`
  in the same execution environment (Unix display sockets are blocked here).
- `pip check`: no broken requirements. `git diff --check`: clean.

Native geometry cases include block edges, mixed line/circle and opposite hole
rims, complete obround through-slot and blind-pocket openings, exact removed
volumes/bounds, kernel validity, one-builder evaluation, canonical ordering,
editable stable UUIDs, all-or-nothing upstream recovery, v14 malformed collections,
legacy single-edge persistence, unique planar bevel attachments and downstream
Cut. Traversal tests cover open/closed chains, sharp corners, reversed orientation,
endpoint/angular tolerance boundaries, unsupported curves, disconnected geometry
and ambiguous branches. The ambiguity fixture is a real native open edge/face
graph used only for traversal; no nonmanifold solid is published. Native builder
exceptions, invalid solids, excessive distances, duplicate resolved edges and
omitted requested contours leave state/history intact.

Limits: only lines/circles/arcs and one shared equal distance. Some edge sets or
distances still fail OCCT. Incomplete required contours are refused with explicit
selection guidance. Chain selection starts from one eligible edge, is body-scoped,
and refuses ambiguous continuations or more than 256 edges. Curved faces remain
selectable but cannot host sketches. No per-edge distances, edge reassignment UI,
fillets, asynchronous evaluation or broader topology naming. No physical desktop
or Wayland validation is claimed.


## Work Order #040 — semantic Base Model edges and regeneration diagnostics (2026-10-28)

Root cause confirmed in `resolve_edges`: exact `EdgeReference` equality included
endpoints. A box dimension edit moved exterior endpoints even when the two
principal construction-face ancestries and explicit target body remained valid.
The fallback now requires two unmixed principal faces of the same box, compatible
intersection direction, and exactly one candidate in that target. Strict geometry
matching remains first; ambiguity, foreign/mixed ancestry, unsupported curve
classes and duplicate resolved edges remain explicit failures. Native OCCT
construction and transactional result validation are unchanged.

Coverage added: a +Z-attached slot pocket, both four-edge rim chamfers, then all
twelve exterior edges; X=39/41 and Y=29/31 with validity, bounds, mass properties,
UUID/reference preservation, Undo/Redo and save/reopen. Separate box tests cover
Z=19/21. Real split-edge ambiguity preserves feature definitions and blocks a
dependent cut. Additional tests cover 1/4/12 selections, changed curve class,
incomplete/contradictory/foreign ancestry, disappearing edges, orientation,
duplicate resolution, independent failed and valid branches, browser status,
History text, first-failure navigation and status updates through Undo/Redo.
Existing straight/circular/arc, tangent-chain, invalid-distance, injected kernel
failure, reference, persistence and UI suites were exercised.

Environment and commands:

- The preinstalled runtime had OCCT binding 7.8.1.1.post1 and VTK 9.3.1. Its
  focused geometry/reference/history selection passed 179 tests. An exploratory
  full run with those older versions later segfaulted in existing grid UI code;
  this is not treated as a supported-version full-suite result.
- A separate `.venv-pinned` used the project pins: cadquery-ocp and its proxy
  7.9.3.1.1, VTK 9.6.2, PySide6 6.8.3, pytest 8.3.5 and pytest-qt 4.4.0. No
  project dependency or lockfile was changed.
- Xvfb was started with `-screen 0 1280x1024x24 -ac -nolisten unix -listen tcp`
  on an available local display because this host restricts Unix display sockets.
  `LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb PYTHONPATH=src
  .venv-pinned/bin/python -m pytest -q` completed with **748 passed, 7 failed,
  1 skipped**. All seven failures were local source/environment setup issues:
  the new environment lacked the console entry point before editable install,
  and source retrieval added a trailing newline to six checksum-protected legacy
  fixtures. The fixtures in the remote repository were never modified.
- After `.venv-pinned/bin/python -m pip install --no-deps -e .`, the actual
  launcher test passed (`tests/test_desktop_launcher.py::
  test_real_launcher_opens_installed_app_without_activation`: **1 passed**).
  After restoring the six original fixture byte streams and verifying their
  manifest checksums, `tests/test_rebranding.py::
  test_pre_rename_documents_regenerate_save_and_history` passed (**6 passed**).
  Thus **755 distinct tests passed across the full run and corrected-setup
  reruns**, with one standard desktop-file validator check skipped because
  desktop-file-utils is unavailable locally. No product changes or weakened
  fixture checks were needed for these reruns.
- Real Qt diagnostics/navigation tests and preserved feature-color checks passed
  in the pinned full run. A native window capture was also inspected for compact
  warning/blocked symbols, original feature stripes and History diagnostics.
- `git diff --check` passed. GitHub Actions runs the unchanged full pinned suite
  on Ubuntu 22.04 and 24.04; consult PR #40 checks for the current remote result.

Known scope: only unique straight edges derived from two principal Base Model
faces receive semantic transport. Arbitrary generated edges, circles/arcs, bevel
faces and moved slot rims retain strict matching. In particular, changing Z in
the slot-pocket fixture moves its rim edges and deliberately leaves that earlier
rim chamfer unresolved, while its downstream exterior chamfer is blocked.
Successful reference resolution still cannot make an oversized native chamfer
geometrically valid. No schema migration or automatic witness rewriting occurs.

## Work Order #041 — architecture, performance and geometry reliability audit

2026-10-31. Baseline: `b38c144d7a5f9b3103b35ccd9a05b753c7e5ce17`
(merged PR #40). Python 3.12.14; installed project pins PySide6 6.8.3,
cadquery-ocp 7.9.3.1.1 and VTK 9.6.2. No repository dependency or lock changes.

Full baseline and final suites used a real X server, software GL, and native Qt
xcb. The hosted sandbox does not permit the normal X11 Unix-socket connection;
its isolated test Xvfb used TCP instead. Equivalent final command:

```sh
Xvfb :181 -screen 0 1280x1024x24 -listen tcp -nolisten unix -ac > /tmp/hero-xserver181.log 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null' EXIT
sleep 1
DISPLAY=127.0.0.1:181 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb .venv/bin/pytest -q
```

Use the ordinary README `xvfb-run` command outside this hosted restriction.

- Unchanged baseline full suite in a detached checkout, with baseline `src` first
  in `PYTHONPATH`: **755 passed, 1 skipped, 148 warnings**, 472.13 s.
- Final full suite: **776 passed, 1 skipped, 149 warnings**, 455.38 s.
  **No baseline or new failures in the supported Xvfb environment.** Suite durations
  overlap other investigative work; they are not performance comparisons.
- The same skip in each run: `tests/test_desktop_launcher.py:110`, missing
  `desktop-file-utils` / `desktop-file-validate`. The real installed-launcher
  window/framebuffer test passed in both full X11 runs.
- Warnings are upstream VTK `numpy_support` NumPy 2.5 array-shape deprecations;
  the new real-framebuffer test adds one occurrence. No tests were weakened.
- Focused existing geometry/reference/diagnostic suites: **152 passed** in 23.91 s.
- `QT_QPA_PLATFORM=offscreen .venv/bin/pytest tests/test_document.py -q`:
  **23 passed** in 1.22 s.
- New audit kernel + real X11 viewport tests: **21 passed**, 1 upstream warning,
  9.71 s; also included in the full suite.
- After the test helper's import was made compatible with console-script pytest,
  `QT_QPA_PLATFORM=offscreen .venv/bin/pytest tests/test_audit_041.py -q`:
  **15 passed**, 5.53 s. No root `PYTHONPATH` override required for these tests.
- `.venv/bin/pip check`: **No broken requirements found**.
- `.venv/bin/python -m compileall -q tools/benchmark_audit_041.py tools/probe_chamfer_041.py`
  and `git diff --check`: passed.

Environment probes are not counted as valid rendering verification: an initial
Qt offscreen full run returned **673 passed, 82 failed, 1 skipped** with absent
X11/blank EGL-shader rendering; ordinary Unix-socket Xvfb probes aborted at Qt
initialization. An offscreen launcher-only probe also lacked `DISPLAY`. Both
complete TCP-X11 runs above establish that these were environment-dependent
failures, not an excuse to remove tests or classify source defects as passing.

The diagnostic-only `probe_chamfer_041.py --mesh-invalid --alternative` reproduced
invalid native chamfer results at 1.0/1.001/1.2 mm, accepted valid 0.5–0.999 mm
results, and validated an explicit experimental ridge reconstruction for those
three larger distances. It never invokes an application fallback. Exact raw
results, performance commands, source fingerprints and limitations are in
[the audit report](docs/architecture-performance-audit-041.md) and its linked JSON.
The original user's missing-mesh failure was not reproduced; this fixture's
observed rejection happens at post-builder solid validation. No laptop manual
signoff, hardware frame-rate guarantee or general alternative chamfer algorithm
is claimed. The report also records the uncorrected broader Properties/display
transaction gap and prioritizes follow-up work.

Final performance runs executed sequentially after both full suites completed,
using the same harness with baseline and diagnostics sources selected by
`PYTHONPATH`. Each completed all 5/20/50/100-feature cases, three CPU samples and
at least five viewport samples. Source/harness digests, deterministic feature
IDs, identical triangle/edge-point counts, nonblank framebuffers and zero
viewport-only regeneration/remesh counters were verified across both runs.
The diagnostics build contains no accepted optimization; run-to-run timing
variation is not reported as a speedup. Raw data is committed under
`docs/benchmarks/audit-041-{baseline,diagnostics}.json`.

## Work Order #042 — atomic document and display updates

2026-10-31. Baseline: merged PR #41,
`d2d556f8edc2e88a1a7b4b987eef4abe1d31cb26`.
The existing pinned Python 3.12 environment is retained. No repository dependencies,
lock files, geometry algorithms or document schema versions changed.

Final full validation used actual Qt xcb / software OpenGL under Xvfb. As in #41,
this sandbox requires TCP-X11 instead of its default Unix-socket transport:

```sh
Xvfb :341 -screen 0 1280x1024x24 -listen tcp -nolisten unix -ac > /tmp/hero-xserver341.log 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null' EXIT
sleep 1
DISPLAY=127.0.0.1:341 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb .venv/bin/pytest -q
```

- **Final full suite: 802 passed, 149 upstream warnings, 236.52 s. No failures or
  skips.** This includes 25 new transaction tests and existing real framebuffer,
  native geometry/reference, saved-document and launcher checks.
- `desktop-file-utils` was installed in this test environment, so #41's previously
  skipped standard desktop validator also passed. Runtime test prerequisites were
  restored after this hosted environment reset; no app dependency was added.
- Latest focused transaction/preview/sketch-reuse suite: **52 passed**, 26.27 s.
- Geometry/document requirement: `QT_QPA_PLATFORM=offscreen .venv/bin/pytest
  tests/test_document.py -q`: **23 passed**, 0.78 s.
- `.venv/bin/pip check`: **No broken requirements found**.
- `git diff --check` and compilation of changed modules, tests and benchmark tools:
  passed.
- Existing leaf-sketch CPU benchmark, after adapting its instrumentation to follow
  candidate instances: `QT_QPA_PLATFORM=offscreen PYTHONPATH=.:src .venv/bin/python
  tools/benchmark_leaf_sketch_commit.py --samples 1`: completed all six cases;
  **zero solid regeneration and zero solid-display reconstruction** on each leaf
  insertion. Render is deliberately disabled in that tool; its startup EGL
  warnings are not treated as rendering verification.

Investigation/iteration results are not hidden: the first operation-focused pass
found a constructor-count assertion that needed to follow actual regeneration on
candidate copies (retaining its zero/one evaluation assertions). An intermediate
full suite returned **795 passed / 1 failed** because the existing `world_path`
query had been removed; it was restored. A subsequent full suite returned
**800 passed / 1 failed** because unconditional support-overlay reconstruction
broke existing mesh reuse; preparation now respects unchanged native geometry.
Both regressions are fixed, and neither existing assertion was removed or weakened.
The final 802-test run above includes those tests and the additional cached-preview
Properties regression. The warnings are VTK NumPy array-shape deprecations.

Properties failures injected at tessellation, edge conversion, picking-map,
mapper creation, sketch/highlight/support preparation and post-mapper installation
preserve the committed Document object, evaluated state, history lists, selection
and picking data. Exact file bytes remain unchanged after saving a rejected edit.
Successful edits and expected unresolved descendants retain normal Undo/Redo and
save/reopen behavior. Operation Apply is tested with regeneration and matching
surface tessellation disabled: it adopts its evaluated preview after final display
preparation. Cancel restores retained meshes while meshing is unavailable.

Sequential baseline/revised Properties and Undo/Redo measurements, source/harness
fingerprints, real shaded-body framebuffer checks and process memory observations
are recorded in [the implementation report](docs/atomic-document-display-042.md)
and `docs/benchmarks/atomic-042-{baseline,revised}.json`. No timing thresholds enter
CI. The guarantees exclude native crashes, graphics-driver failure and arbitrary
external mutation of the live Document without the window staging boundary;
see the report for callback, preference and long-history limits.

Final sequential comparison (three samples, 5/20/50 features) verified exactly one
regeneration/surface build/edge build per Properties edit and per Undo/Redo in both
versions. Revised adoption medians were below 0.03 ms. Properties totals were
80.9→87.2, 395.7→402.3 and 1588.6→1511.9 ms; small-model Undo/Redo increased about
27/28 ms. These real UI/software-GL samples include fixed mapper/publication and
refresh costs and ordinary shared-host variation; no speedup or universal latency
guarantee is claimed. Full breakdowns and the fixed-overhead follow-up are in the
report. Matching shaded-body pixel counts and current source/harness SHA-256
fingerprints were checked before committing the raw data.

### PR #42 pre-merge follow-up — hidden stereo and circle input

2026-10-31. Existing branch baseline:
`a267f7ede52a31ac949043ba62aee7364e32b074`; main comparison:
`d2d556f8edc2e88a1a7b4b987eef4abe1d31cb26`.

A controlled Qt key **3** on both sources toggled native VTK `StereoRender`
from 0 to 1, with type RedBlue. The background framebuffer pixel changed from
(23,31,41) to (31,0,31), and every framebuffer green component became zero.
Native actor count stayed constant. A second 3 restored normal rendering.
Seven-sample software-GL render medians were 7.53→19.84→6.89 ms on old #42 and
8.02→20.74→7.56 ms on main. This is a confirmed pre-existing shortcut hazard,
not proof of a shader or geometry failure. The user's exact Join/focus/keypress
sequence was not available.

The narrow change consumes unclaimed viewport key 3 after construction numeric
routing and on release. The corrected probe stayed stereo-off with identical
normal background through both presses (6.62 / 6.68 / 6.99 ms). Native scene,
renderer framework, actor styling and all transaction mechanisms are retained.
No circle conversion or label change was justified: both input modes and actual
OCCT geometry matched all tested values, including Radius 4.99999 and Diameter
9.99998. See [full findings and raw probe data](docs/viewport-circle-followup-042.md).

Focused command under TCP-Xvfb:

```sh
DISPLAY=127.0.0.1:75 QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1 .venv/bin/pytest tests/test_viewport_circle_followup_042.py tests/test_dimension_focus.py tests/test_precision.py tests/test_atomic_updates_042.py -q
```

**84 passed**, 16 upstream warnings, 39.99 s. This exercises the real Qt key route,
actual framebuffer, three/four-body Join/cancel/rejection/recovery, interrupted
previews, layer/actor identities, picking maps, subsequent navigation, circle
preview/native radius/extruded bounds/volume/Properties/save/reopen, numeric 3,
mode reset and typed/Tab/click entry. Existing snapping tests remain enabled.

Full command on the same real X11/software-GL display:

```sh
DISPLAY=127.0.0.1:75 QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1 .venv/bin/pytest -q
```

**829 passed, 0 failed, 0 skipped**, 165 upstream warnings, **252.67 s**.
All original 802 tests remain, with 27 follow-up cases. `pip check`, compilation
and whitespace checks pass. No dependencies were changed. Runtime prerequisites
were restored in the re-created workspace; the previous branch was re-cloned.

Before the fix, the initial follow-up matrix returned 19 passed / 1 failed because
the key-3 regression enabled stereo. During test development, its new framebuffer
brightness check was adjusted to detect the existing dim blue/green isometric
solid palette while excluding background/axes; stereo-state and exact framebuffer
invariance assertions were retained. No existing test was removed or weakened.
The controlled multi-body Join flows did not reproduce purple by themselves.
No actor/resource leak was established, so no speculative cleanup/refactor was
introduced. Remaining limits are the user's uncaptured original event sequence,
unreproduced circle mismatch and unavailable original model/NVIDIA desktop.

## Work Order #043 — multi-profile selection and extrusion

Baseline: latest main `789270069d353003dbb5e3038707ef28a5687491` after
merged #42. Branch: `multi-profile-extrusion-043`. The scope/body/selection/schema
limitations were recorded in docs/MULTI_PROFILE_EXTRUSION.md before implementation.
No dependency, classifier, renderer or body architecture replacement.

The existing ProfileView now holds a same-sketch set; Shift toggles and one orange
actor contains every selected region. The existing extrusion feature accepts exact
immutable additional region references and evaluates all tools through the existing
validated Cut/Join path. V15 stores only the necessary additional records; legacy
single-profile writes and loaders retain their previous formats. Region-scoped
cap ancestry preserves distinct boss/pocket supports. Candidate preview and Apply
use #42 unchanged, including no second regeneration at Apply and restoration of
retained display buffers on cancellation/failure. New Body and Intersect reject
multiple regions clearly. No profiles are consumed.

New tests: tests/test_multi_profile_extrusion.py (15 cases) and
tests/test_multi_profile_ui.py (8 cases). They cover the work order A–L matrix,
including real mouse modifiers, all-six framebuffer highlights before/after zoom,
coincident/cross-sketch refusal, exact native volume/bounds/validity, nested holes,
mixed primitives and line loops, signed Join caps/attachments, Through All,
all-or-nothing invalid operations and injected display preparation failure,
one-step history, v15 malformed-record rejection/save/reopen, dimension/reorder
regeneration, deletion protection, unresolved line recovery, source sketch reuse,
preview cancellation and reuse without another evaluation, and invalid direct
Properties distance edits preserving the last accepted multi-profile result. All original tests are
retained unchanged, including legacy documents and single-profile operations.

Initial focused testing caught a real recovery issue: moving shared classification
outside extrude_region initially bypassed ProfileError when a line network opened.
The multi-profile branch now translates that failure through the same established
recoverable diagnostic path. Test development also accounted for existing Cancel/
Undo mode-clearing conventions and regeneration replacing transient OCCT face
objects; persistent references, not old native object handles, are checked.
Final review also identified the existing extrusion direct-edit unresolved path;
for multi-profile features, failed direct edits now reject atomically (as chamfers
already do), while unchanged features invalidated upstream retain recovery and
single-profile behavior is unchanged. Separate backend and UI regressions cover it.

Commands/results:

- `QT_QPA_PLATFORM=offscreen .venv/bin/pytest tests/test_document.py -q`:
  **23 passed**.
- `.venv/bin/python -m compileall -q src tests/test_multi_profile_extrusion.py tests/test_multi_profile_ui.py tools/benchmark_multi_profile_043.py`: pass.
- `.venv/bin/pip check`: **No broken requirements found**. No dependency changes.
- `git diff --check`: pass.
- Final focused run: `DISPLAY=127.0.0.1:84 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb .venv/bin/pytest tests/test_multi_profile_extrusion.py tests/test_multi_profile_ui.py tests/test_document.py -q`: **46 passed**, 3 upstream warnings, **20.39 s**.
- Initial full run before the final direct-edit guard: **850 passed**, 168 upstream warnings, **507.88 s**.
- Final full suite including both direct-edit regressions: **852 passed, 0 failed, 0 skipped**, 168 upstream warnings, **439.65 s**.

The full suite uses an isolated TCP-listening Xvfb because this hosted workspace
blocks X11 Unix sockets. Final invocation: `Xvfb :85 -screen 0 1280x1024x24 -listen tcp
-nolisten unix -ac`, then `DISPLAY=127.0.0.1:85 LIBGL_ALWAYS_SOFTWARE=1
QT_QPA_PLATFORM=xcb .venv/bin/pytest -q`; the server is terminated after the run.
This exercises real software OpenGL rather than Qt offscreen's blank GL fallback.
Manual Linux desktop/GPU/high-DPI validation is not claimed.

Performance: `.venv/bin/python tools/benchmark_multi_profile_043.py --output
docs/benchmarks/multi-profile-043.json`, five samples per case, no thresholds.
Six separate 3 mm circular-pocket Cuts: median operation 480.50 ms, regeneration
143.42 ms, final display preparation 95.58 ms; 6 extrusion/8 total feature entries.
One six-profile Cut: 120.77 / 118.03 / 91.58 ms respectively; 1 extrusion/3 total
entries. Both kernel-valid, volume **23773.80532894155 mm³**. The major reduction
is avoiding repeated upstream evaluation over six separate commits. This is not
a promise of a native Boolean speedup. Final display preparation includes the
actual surface/edge/picking/normal/mapper preparation once per final result;
intermediate previews, frame presentation and interaction are excluded. Raw
samples, environment and harness hash are in the report. No performance assertion
is added to CI. Follow-up options and unsupported operations are in the scope doc.

## Work Order #044 — experimental UI palette laboratory

Baseline: latest main `6d5fd0fab4114aac6294dff7cc14c324496c37bb`, merged #43.
Branch: `experimental-palette-044`. No CAD/document/schema/dependency changes.

Inspected the existing Preferences/QSettings catalogue and bindings, platform Qt
palette, ToolIsland stylesheet, operation_appearance operation/inline styles,
MainWindow browser/Properties construction and status icons, VTK constructor/style
callbacks, foreground sketch/profile actors, snap/grid precomposition, X-Ray
opacity/highlights, and operation candidate/display reuse. The small registry and
appearance bridge extend those paths; no theme framework or renderer replacement.

The Settings → Experimental → UI Palette editor is modeless, with 55 RGB properties
in five tabs. It provides swatches/native picker, live hex input, individual/category/
whole reset, HERO Default/remembered Custom, validated complete JSON import and
atomic QSaveFile export. Hidden palette entries use the existing centralized
Preferences. Validated batches publish once; unknown/missing/malformed/duplicate
records reject before mutation. Override metadata preserves contextual/native
fallbacks, so default export/import does not flatten the original styles. Custom
main background flows into ordinary dialogs unless independently overridden.

21 focused new regressions exercise default/live/reset behavior, real hex controls,
independent panels, unchanged sketch/grid/model buffers/profile selections/tools,
shading/lighting/X-Ray opacity and real framebuffers, restart/fresh-process storage,
full JSON round-trip/fallback inheritance, invalid imports with unchanged complete
state, corrupt stored preferences, native-picker live/accept/cancel behavior,
readable dialog labels/inputs, in-place history indicators/diagnostics, multi-profile
Cut preview Apply/edit/cancel, and single-profile New Body/Join/Cut with a custom
palette. Test hooks reject geometry evaluation, refresh or solid-display preparation
during recolor. All original tests remain unchanged.

Commands and results:

- Initial existing preference/X-Ray/operation-style matrix: **39 passed**.
- Focused matrix including the first 20 new cases: **59 passed**, 10 upstream
  warnings, **30.29 s**.
- Final palette-only matrix including the dialog-contrast regression:
  **21 passed**, 4 upstream warnings, **14.50 s** (before the final inherited
  swatch-value assertion; the final full run includes that assertion).
- Complete run before picker disposal: **873 passed**, 172 upstream warnings, **534.40 s**.
- Final full suite including picker disposal assertions: **873 passed, 0 failed, 0 skipped**, 172 upstream warnings, **514.72 s**.
- `.venv/bin/pip check`: **No broken requirements found**; no dependency changes.
- `.venv/bin/python -m compileall -q src tests/test_palette_ui.py tools/preview_palette_044.py`: pass.
- `git diff --check`: pass.

The final full suite uses `Xvfb :100 -screen 0 1600x1100x24 -listen tcp -nolisten
unix -ac` followed by `DISPLAY=127.0.0.1:100 LIBGL_ALWAYS_SOFTWARE=1
QT_QPA_PLATFORM=xcb .venv/bin/pytest -q`. TCP X11 is necessary in this hosted
workspace because Unix sockets are blocked. Servers are terminated after each
run. Real software OpenGL is exercised; no desktop NVIDIA/high-DPI claim is made.

During test development, a no-op edit preview correctly reused evaluation rather
than calling the test's forbidden evaluator; the regression was corrected to test
actual candidate reuse/cancellation. A test-only manual monkeypatch.undo also
removed the shared teardown discard fixture, blocking cleanup on the unsaved-file
prompt; scoped patch contexts fixed that test. Screenshot QA caught light text on
native dialog surfaces in a custom dark main palette; the scoped dialog/menu/input
styles now preserve readable foregrounds and focus indicators, with a new explicit
regression. Final resource review added deferred deletion of dismissed native
color-picker instances, with accept/cancel assertions that no picker children
accumulate. Full-suite attempts before those final appearance fixes were stopped;
only the final result above is the acceptance run. No existing test was weakened.

Performance/screenshot command (same TCP-Xvfb/software GL environment):
`.venv/bin/python tools/preview_palette_044.py`. Ten live changes per property on a
base box and three-circle face sketch (2 features), including modeling-window
redraw/styling before opening the editor for its screenshot, yielded
medians **40.28 ms** viewport background, **47.44 ms** active sketch color,
**75.82 ms** Properties background. Recorded **0 geometry evaluations** and
**0 solid-display preparations**; feature definitions, history, serialization,
solid meshes and profile selection identities remained unchanged. No timing gates
or new caching framework. Software rendering/widget polishing contribute to these
numbers; editor/picker event overhead and larger desktop models remain future
profiling cases.

Actual editor/modeling PNGs and raw measurements are committed under docs/images/
and docs/benchmarks/palette-044.json. Final screenshots were visually inspected for
readable controls, visible geometry and unclipped editor content. Reproduce them
with tools/preview_palette_044.py; its settings use a temporary directory rather
than user preferences. See docs/UI_PALETTE_044.md for the schema, supported knobs,
contrast adjustment, precedence, platform/native/mixed-selection limits and
recommended consolidation of exported experiments into later permanent defaults.

## PR #44 follow-up — sketch/general X-Ray opacity

Existing PR/branch: #44 / experimental-palette-044. Follow-up baseline:
`29a9e3edf6a4d9ec0e87f12a2a806770b1eaddfe`. No new PR or automatic merge.

Root cause was isolated before modifying production code. Direct numeric entry
without a dialog default action correctly stored/applied 10%. With Qt's Restore
Category Defaults default-button state established, Return/keypad Enter accepted
10%, then emitted the Reset button's clicked signal: sketch_opacity 10 → 35 and
xray Orange → Off. This exact trace also reproduced with pre-44 merged-main code
`6d5fd0fab4114aac6294dff7cc14c324496c37bb` loaded from a detached worktree.
PreferencesDialog was unchanged in original #44; the defect predates the palette
lab. The test explicitly establishes default assignment when a button opts in,
since the initial default state depends on platform/focus rather than always
occurring in a fresh dialog.

The four new keyboard regressions failed before the fix on both original #44
(**4 failed**, 2.51 s) and the pre-44 baseline (**4 failed**, 2.98 s), with 10
other new cases deselected. No mocked renderer/default reset was used: these
are actual Qt key events, preference signals and actor values. Captured accepted
input/reset events identify category reset, rather than storage/type validation,
X-Ray synchronization or palette callbacks, as the cause of the paired symptom.

Correction: Preferences action buttons opt out of automatic/default Enter actions.
Return accepts a numeric value without implicit Reset/Close; explicit mouse/Space
buttons remain. Added only General X-Ray Opacity (%) under Viewport, integer
0–100, default 85, using viewport/v1/xray_opacity and the existing Preferences
binding path. The cached viewport percentage replaces the old .85 literal.
Sketch opacity remains separate (default 35); sketch editing owns opacity when
enabled and is opaque when disabled. Off is opaque outside sketch; Orange/Celadon
outside sketch use General. Transitions/percentage changes do not write the mode
or overwrite the other percentage. RGB palette registry/format/import/export and
font styling are unchanged. Font-color inconsistencies are documented separately
in docs/UI_PALETTE_044.md and docs/XRAY_OPACITY_044.md, not fixed here.

14 focused new cases cover Return/keypad Enter and both colors, typed sketch and
general values 0/10/35/90/100, real framebuffer differences, checkbox toggle,
mode/percentage preservation across enter/finish/reenter, restart in a separate
process and actual window, RGB palette Default/Custom independence, native shape/
mesh/history/selection/tool/serialization isolation, explicit reset and invalid/
missing stored values. Spies reject regeneration and solid-display preparation.
All existing tests remain unchanged. The new general opacity initializes through
the same bidirectional binding used for immediate subsequent updates.

Validation commands/results:

- `DISPLAY=127.0.0.1:108 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb .venv/bin/pytest tests/test_opacity_preferences_ui.py tests/test_preferences_ui.py tests/test_palette_ui.py tests/test_profiles_xray_ui.py -q`:
  **61 passed**, 20 upstream warnings, **21.82 s**.
- Final full suite: **887 passed, 0 failed, 0 skipped**, 182 upstream warnings, **285.90 s**.
- `.venv/bin/python -m compileall -q src tests/test_opacity_preferences_ui.py`: pass.
- `.venv/bin/pip check`: No broken requirements found. No dependency changes.
- `git diff --check`: pass.

The full suite uses isolated `Xvfb :109 -screen 0 1440x1000x24 -listen tcp
-nolisten unix -ac`, then `DISPLAY=127.0.0.1:109 LIBGL_ALWAYS_SOFTWARE=1
QT_QPA_PLATFORM=xcb .venv/bin/pytest -q`. Test servers are stopped afterward.
Runtime prerequisites were restored after workspace maintenance removed the old
venv/system packages; authoritative repository work remained intact. Rendering
is real software OpenGL, not a blank offscreen fallback. Existing high-contrast
edge outlines/operation-preview opacity remain separate from shaded-body opacity.
The user's exact desktop event history and NVIDIA GPU were not captured; the
reproduction verifies the matching conditional Qt default-button mechanism on
both code revisions. No other hypothetical opacity or font fix was introduced.

## Work Order #045 — sketch contexts, text contrast and Finish Sketch

Baseline: merged #44 main `e7c644691f753f9654c31ad260c28a27b2150fd9`.
Branch: sketch-appearance-045. Scope is appearance only; no changes to geometry,
references, document schema, modeling tools, opacity preferences or tool-island
configuration. Existing registry/controller/editor and header QAction are reused.

Before implementation, docs/SKETCH_APPEARANCE_045.md recorded the existing actor/
stylesheet/default/import boundaries. The complete supplied hero-palette.json was
read once and copied as a 2534-byte representative fixture preserving its 55 RGB
values and original override metadata; it is not a default palette. Its explicit
ui.text black on a dark main background demonstrates Automatic substitution to
white. Separately, an original-main real-widget probe reported the requested green
button text through QPalette, while captured focused Apply glyphs painted legacy
#241C16 on #D9B590. This confirmed a pseudo-state stylesheet precedence problem
that palette() inspection alone missed. General/secondary/header/control/operation
roles intentionally have different scopes, now documented/labeled explicitly.

The six optional Orange/Celadon normal/active/selected keys inherit global sketch
roles; absent overrides preserve exact pre-existing actor colors. Off uses globals.
Mode switches recolor existing actors/guides, not their geometry. Material profile
fill is independent. Editor swatches/disabled fields show effective inherited RGB;
Custom stores an explicit color and Inherit removes it. Automatic/Manual text
contrast persists separately, with visible Automatic adjustment details. Manual
respects supported explicit foregrounds, including actual focused operation glyphs;
focus protection remains. The original Finish QAction's QToolButton has a default
HERO orange fill, configurable highlight, contrasting text, hover fill and focus
border. It disables/hides through the unchanged existing completion path.

V1 remains readable with its original 55 mandatory roles; six context keys,
Finish highlight and text_contrast metadata are optional. Missing new fields inherit/
default, while unknown/invalid/missing-original keys still reject atomically.
Exports include effective colors and explicit masks; legacy metadata is not flattened.
Reset/restore/persistence and PR44 sketch/general opacity behavior remain intact.

Tests and commands:

- Initial existing palette/opacity/preferences matrix: **52 passed**, 14 upstream
  warnings, **32.79 s**.
- Focused new contexts plus existing palette/opacity matrix: **51 passed**,
  26 upstream warnings, **43.03 s** (before the final section-heading assertion).
- New focused cases including that assertion: **16 passed**, 12 upstream warnings,
  **15.47 s**.
- Initial complete suite: **903 passed**, 194 upstream warnings, **777.77 s**.
- Final focused boundary matrix: **18 passed**, 12 upstream warnings, **19.01 s**.
- Final complete suite: 905 passed, 194 warnings in 852.19s (0:14:12).
- `.venv/bin/pip check`: No broken requirements found; no dependency changes.
- `.venv/bin/python -m compileall -q src tests/test_sketch_appearance_045.py tools/preview_sketch_045.py`: pass.
- `git diff --check`: pass.

Test development corrected a focused-button activation setup: a separately active
modeless editor must be hidden and the operation window activated before asserting
focused painting. The pixel assertion was retained and passes. Final review found
that QColor.lighter produces no hover change at RGB extremes. The derived Finish
hover now blends toward the contrasting foreground; black/white regressions check
contrast and real hovered pixels. Moving the X11 cursor off before reentering avoids
successive test windows opening under an unchanged cursor. No existing test was
removed or weakened.

Final full command uses `Xvfb :120 -screen 0 1600x1100x24 -listen tcp -nolisten
unix -ac`, then `DISPLAY=127.0.0.1:120 LIBGL_ALWAYS_SOFTWARE=1
QT_QPA_PLATFORM=xcb .venv/bin/pytest -q`. TCP X11 is required because this hosted
workspace blocks Unix display sockets. Servers are stopped after their runs.
Real software OpenGL is used; desktop NVIDIA/high-DPI testing is not claimed.
Runtime packages/venv were restored after workspace maintenance; no dependencies
or license decisions were changed.

18 new regression cases cover A–L: inheritance, black/white Orange and cyan/orange
Celadon, repeated transitions with face-attached/source entity/profile selection,
deselect/reselect and Finish/reenter, preserved sketch/general opacity, automatic
and exact manual widget text including focused glyphs and role-specific headings,
inputs and secondary labels, original Finish QAction behavior and hover/focus
including black/white extremes, persistence in a fresh process/window, supplied
v1 compatibility/metadata, strict atomic malformed import rejection and active
preview-candidate preservation. Geometry/display spies and native buffer/state
snapshots verify no regeneration, B-rep/solid-display rebuild, history/dirty/selection
mutation or unrelated refresh during appearance changes.

Screenshot/performance harness: `.venv/bin/python tools/preview_sketch_045.py`,
under the same software GL/TCP-Xvfb environment. Actual Normal, Orange, Celadon and
editor screenshots were visually inspected and committed in docs/images. On a box
and two face sketches (4 entities), editor-open medians including event processing/
redraw were **38.31 ms** per mode switch (12 samples) and **33.57 ms** per context
color change (10 samples). **0 geometry evaluations, 0 solid-display preparations**;
feature/history/serialization/mesh/entity/profile selection identities unchanged.
No timing assertions. Raw samples/environment: docs/benchmarks/sketch-045.json.
Limitations, role scope, inheritance, optional v1 additions and future readability
tradeoffs are documented in docs/SKETCH_APPEARANCE_045.md.


## Work Order #046 — Native .hcad documents

Native documents use the `.hcad` extension and the `hero-cad` JSON marker.
The writer retains feature-based schema version selection and the reader still
supports native-identity schemas 1–15. Tests reject the former marker and
extension and verify that the original legacy fixtures retain their hashes.

The stock Qt Save As dialog uses widget mode for filename focus and basename
selection. Real Qt key events cover Ctrl+S, Ctrl+Shift+S, Ctrl+O, typing over
the selected basename, Enter and Escape. The suffixless overwrite test
declines the single prompt for the actual `.hcad` destination. Tests also
cover case variants, invalid and blank filenames, Models folder creation,
the reported fallback, and successful directory persistence across restarts.

A separate application process reopens a schema 15 multi-profile cut from
the remembered directory. The round trip compares serialized feature history,
sketches, parameters and references, then checks the solid's kernel validity,
volume and bounds. Injected fsync and replace failures retain the prior
file bytes, leave the active document dirty, and clean up the temporary file.
The UI replacement-failure test also checks the current path and directory
preference. Failed and canceled Open operations retain the active document.

- Focused UI and document tests, including history, atomic updates, and
  multi-profile extrusion, passed **101 tests** in 38.06 s.
- The evaluated-face, persistent-reference, and line-profile persistence
  matrix passed **83 tests** in 26.86 s.
- The full suite passed **920 tests** with 194 upstream warnings in 455.32 s.
- `.venv/bin/pip check` and `git diff --check` passed.

The full and focused UI runs used Ubuntu 24.04 and CPython 3.12 with the
repository lockfile. The hosted workspace requires TCP X11.

```sh
Xvfb :127 -screen 0 1600x1100x24 -nolisten local -nolisten unix -listen tcp -ac
DISPLAY=127.0.0.1:127 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb .venv/bin/pytest -q
```

The focused UI run selected `test_files_ui.py`, `test_document.py`,
`test_rebranding.py`, `test_multi_profile_extrusion.py`,
`test_atomic_updates_042.py`, and `test_history_inspector_ui.py` under
`tests/`. The persistence matrix selected `test_evaluated_faces.py`,
`test_persistent_references.py`, and `test_line_profiles.py`.

The initial full run exposed 14 old-marker assertions across those three
persistence modules. Their expected marker was updated and the entire suite
was rerun. Desktop coverage uses Qt xcb and software OpenGL. Live GTK/portal
and hardware rendering require separate desktop validation.


### PR #46 follow-up — Shared Open and Save As appearance

Open now uses the same Qt widget-based document chooser as Save As. The
existing HERO dialog and control rules supply dialog background, general
text, input and button colors, and visible focus. The palette controller
also applies the existing selection colors to the file lists and filename
fields. Automatic and Manual contrast use the same foreground rules in
both dialogs. Desktop window decorations and system file icons follow
the active desktop theme.

The real-widget checks navigate by keyboard, filter out a legacy file, and
double-click an `.hcad` row to load the selected model and update the
remembered directory. They also cover basename selection and both Cancel
paths. Palette checks compare actual widget roles, the painted focus
border, selection fill and button appearance. Saving the same document
after palette edits reproduces the original file bytes.

- Focused suite **101 passed** with 18 upstream warnings in 56.63 s.
- Full suite **921 passed** with 194 upstream warnings in 397.85 s.
- `git diff --check` passed.

The focused command used the same Xvfb environment as above and selected
`test_files_ui.py`, `test_extrusion_ui.py`, `test_history_inspector_ui.py`,
`test_atomic_updates_042.py`, `test_palette_ui.py`, and
`test_sketch_appearance_045.py` under `tests/`.


## Work Order #047 — Clean numeric dimension formatting

The shared dimension spin box formats Qt's locale-aware display string by
removing trailing fractional zeros and an empty decimal separator. The
base box uses 3 decimal places, manual grid spacing uses 6, and sketch and
feature properties and operation distances use 9. Qt still controls
typing, validation, step size, and commit behavior for each field.

Real widget tests cover whole and fractional values, signed input, units,
localized decimal separators and digits, partial keyboard input before
commit, and stepping. The existing box round-trip test saves an untouched
higher-precision model byte-for-byte. Extrusion and chamfer tests exercise
the formatted controls during actual modeling operations.

- Focused numeric UI and modeling tests **121 passed** with 8 upstream
  warnings in 114.93 s.
- Full suite **931 passed** with 194 upstream warnings in 619.73 s.
- `pip check` and `git diff --check` passed.

The full run used Ubuntu 24.04, Qt xcb and software OpenGL over TCP Xvfb.

```sh
Xvfb :128 -screen 0 1600x1100x24 -nolisten local -nolisten unix -listen tcp -ac
DISPLAY=127.0.0.1:128 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb .venv/bin/pytest -q
```

The focused run used the same Xvfb configuration and selected
`test_dimension_spinbox.py`, `test_files_ui.py`, `test_extrusion_ui.py`,
`test_chamfer_ui.py`, `test_sketch_editing_ui.py`, `test_preferences_ui.py`,
`test_precision.py`, and `test_operation_appearance.py` under `tests/`.


## Work Order #048 — Construction geometry

The document model evaluates signed offset planes in feature order using
canonical origin frames, resolved construction-plane frames, or the
existing semantic face resolver. Tests cover origin planes, chained planes,
moving face support, a lost planar face, dependency-cycle rejection, and
local sketch parameters and extrusion bounds across edits, Undo, Redo, and
schema 16 save/reopen. Visibility preserves evaluation. Earlier schemas
and ordinary entities keep their existing serialization.

Construction lines and circles remain in the sketch model, snap queries,
and picking mesh. The profile classifier filters them before line-cycle and
primitive analysis. Tests cover crossing a rectangular profile, a reference
circle with separate selectable ordinary circles, conversion and restoration
of a referenced extrusion, and saved construction designations. Real Qt
tests exercise live preview and cancellation, the visibility column, sketch
camera direction, the X shortcut, endpoint and center snaps, dashed drawing
and highlighting in wireframe and X-Ray, context conversion, and deletion.

- Final focused suite **201 passed** with 25 upstream warnings in 114.34 s.
- Final full suite **941 passed** with 194 upstream warnings in 421.47 s.
- `pip check` and `git diff --check` passed.

The first full run reported one failure in the exact sketch context-menu
assertion after the conversion action was added. The assertion now covers
that action along with the existing edit and deletion commands.

Desktop coverage used Ubuntu 24.04, Qt xcb and software OpenGL over TCP Xvfb.

```sh
Xvfb :130 -screen 0 1600x1100x24 -nolisten local -nolisten unix -listen tcp -ac
DISPLAY=127.0.0.1:130 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb .venv/bin/pytest -q
```

The focused run selected both `test_construction_geometry` modules,
`test_document.py`, `test_rebranding.py`, `test_face_attachment_ui.py`,
`test_face_reliability_ui.py`, `test_atomic_updates_042.py`,
`test_line_profiles.py`, `test_multi_profile_extrusion.py`,
`test_precision.py`, `test_sketch_editing_ui.py`, and `test_palette_ui.py`.


### PR #48 follow-up — Outward offset normals and display centers

On a selected vertical bevel at X=0, Y=30, the earlier face resolver returned
(+0.707, −0.707, 0), which the solid classifier found pointed into material.
The correct outward normal is (−0.707, +0.707, 0). A −9 mm offset exposed the
flip. OCCT can use an indirect plane basis, and a builder's generated handle
can also have a different orientation from the matching solid face.

The offset-support resolver uses the exact oriented face in the owning solid,
then derives its normal from the surface X × Y and topological orientation.
It preserves handedness and the legacy behavior of earlier saved planes and
direct face sketches. Evaluated centroids provide independent display centers
and the preview arrow shows the effective positive normal. Base-model sizing
and the existing sketch camera workflow still apply.

Tests use solid classification on both sides of the face, compare equivalent
bevels, and cover rotated faces, extrusion caps, and a Boolean pocket. Model
and Qt checks cover preview and committed centers, projection through a plane
chain, upstream changes, undo/redo, save/reopen, and preservation of legacy
frame and solid placement.

- Focused suite **119 passed** with 12 upstream warnings in 26.42 s.
- Full suite **950 passed** with 194 upstream warnings in 359.37 s.
- `pip check` and `git diff --check` passed.

The full run used Ubuntu 24.04, Qt xcb, and software OpenGL over TCP Xvfb.

```sh
Xvfb :129 -screen 0 1600x1100x24 -nolisten local -nolisten unix -listen tcp -ac
DISPLAY=127.0.0.1:129 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb LP_NUM_THREADS=4 .venv/bin/pytest -q
```

The focused run selected `test_offset_plane_orientation.py`, both
`test_construction_geometry` modules, `test_chamfers.py`,
`test_face_attachments.py`, `test_face_reliability_ui.py`,
`test_persistent_references.py`, and `test_atomic_updates_042.py`.

## Work Order #049 — Intersection-aware sketch regions

The OCCT carrier splitter exposes bounded analytic cells and split-edge
history. Tests verify analytic lens area and circular edge type, overlapping
rectangles, line divisions and dangling edges, mixed slots/circles/rectangles,
nested cells, tangency, coincidence, multiple-curve junctions, construction
exclusion, and bounded evaluation. An initial endpoint-tolerance test found
OCCT closing a 2e-7 mm gap. The final wire validation checks analytic
endpoints and retains HERO's existing 1e-7 mm limit.

The schema 17 cell reference uses directed split-edge provenance, source
incidence and crossing signs. Tests cover dimension changes, disappearing
and reappearing cells, topology changes, source deletion, construction
conversion, Undo/Redo, and save/reopen. Tests for historical hole and line
membership behavior now target the legacy resolver explicitly. Real Qt
tests check hover and selection, a single evaluation across mouse movement,
Shift-click, palette and X-Ray, Cut/Join previews and reselecting after reload
and an edit. Adjacent-cell New Body and Intersect also validate in the kernel.

- Focused suite **266 passed** with 11 upstream warnings in 53.15 s.

- Full suite **968 passed** with 194 upstream warnings in 369.72 s.
- The warnings came from VTK's NumPy shape-setting deprecation. Desktop
  tests used Qt xcb and software OpenGL under Xvfb on Ubuntu 24.04.
- `pip check` and `git diff --check` passed. Supplemental OCCT checks
  verified signed prisms and offset-plane regeneration on XY, XZ, and YZ.

## HERO-050 manufacturing export

The export tests reopen STL with VTK and STEP with OCCT. They verify outward
triangle winding, closed edge incidence, body and shell counts, bounds,
volume, STEP units and analytic surfaces. Standard STL test fixtures use
a 0.08 mm absolute bounds tolerance and 0.5% relative volume tolerance;
actual error depends on feature geometry and tessellation. STEP fixtures use
a 0.0000001 mm bounds tolerance and a 0.000000001 relative volume tolerance.
The Qt tests cover both menu actions, file extension handling, selection and
visibility, separate directory preferences, and pending edits. The failure
tests check unresolved history, invalid geometry, float precision loss,
permissions, and partial writes. The focused geometry and Qt suite passed
148 tests, including 42 manufacturing export tests.

Representative exports from the fixtures in `tests/test_manufacturing_export.py`
were timed using Python 3.12 and OCP 7.9.3.1.1 on Linux. Values are medians of
seven warm runs. They include validation and file replacement and exclude
model regeneration. File sizes are in bytes.

| Fixture | Standard STL | Fine STL | STEP |
| --- | ---: | ---: | ---: |
| Box | 2.0 ms / 684 | 2.2 ms / 684 | 7.4 ms / 15,416 |
| Cylinder | 3.6 ms / 10,084 | 6.2 ms / 20,884 | 4.2 ms / 5,679 |
| Hollow cylinder | 5.7 ms / 20,484 | 12.7 ms / 42,084 | 6.0 ms / 9,245 |
| Box with through-hole | 4.4 ms / 11,084 | 7.0 ms / 21,884 | 10.7 ms / 19,042 |
| Chamfered hole | 5.9 ms / 16,184 | 10.8 ms / 37,684 | 12.1 ms / 21,624 |
| Boolean cut | 3.3 ms / 1,484 | 3.4 ms / 1,484 | 18.3 ms / 29,183 |
| Two disconnected bodies | 6.4 ms / 10,684 | 10.6 ms / 21,484 | 12.7 ms / 20,653 |
| Manufacturing mount | 12.1 ms / 26,384 | 23.7 ms / 53,384 | 13.8 ms / 25,472 |

The independent review flagged a Qt edge case where quoted filenames could
yield multiple destination entries. The dialog now requires one entry. The
review also verified multi-body output and millimeter STEP units with the
kernel's global STEP settings initially configured in inches.

OrcaSlicer 2.5.2 for Linux successfully imported and sliced both fixture
STLs with its CLI in strict mode, using a generic profile at 0.20 mm layer
height. Each reported one manifold part measuring 40 × 30 × 10 mm. The
Standard and Fine results retained all 526 and 1,066 facets respectively.
Each produced 50 layers with zero warnings and no mesh repair or scaling
flags. GUI layer inspection, printer-specific setup, a physical print, and
external CAD interoperability remain manual checks.

```sh
python -m pytest -q tests/test_document.py tests/test_manufacturing_export.py
LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb xvfb-run -a python -m pytest -q
python -m pip check
git diff --check
```

### HERO-050 integration with intersection-aware sketches

The integrated branch retained both validation sections and the production
changes from each work order. The export tests reopen a schema 17 document,
export a selected overlap lens and an all-bodies through-cut from two adjacent
cells, and check independent STL/STEP bounds, volume, topology, and analytic
STEP surfaces. They also verify the source sketch entities, persisted region
references, and native document bytes and history after export.

The launcher tests refresh an existing managed desktop entry to target a
different virtual environment, reuse the installed artwork, and launch it
using GIO with an unactivated environment. The real application startup test
checks its X11 class, a rendered viewport, and the supplied icon in
`_NET_WM_ICON`. The desktop file passes the standard validator. Test artwork
and installations use temporary directories. The user's GNOME menu and
pinned dock icon require a local check after refresh.

The focused integration runs passed 142 kernel tests and 14 Qt/launcher
tests. `pip check` and `git diff --check` passed. The user separately
confirmed that STEP imports into OrcaSlicer and generates printable toolpaths.
OrcaSlicer is optional and does not run in automated tests.

## Existing geometry references and sketch snapping

Baseline main was b053d529c8cd32d07c5d37d060372b8bb0d85741, the merge of
PR #50. The environment used Python 3.12.16 and requirements-dev.lock on Debian
13, Qt xcb and software OpenGL with four llvmpipe threads. Xvfb 21.1.16 was
extracted locally from Debian's official package because system package
installation is unavailable. It used TCP with a separate display per run.

### Automated verification

- Baseline geometry command `.venv/bin/pytest tests/test_document.py -q`
  passed all 23 tests.
- Focused command `python -m pytest -q tests/test_model_references.py
  tests/test_model_references_ui.py tests/test_precision.py
  tests/test_face_attachment_ui.py tests/test_curve_display_centers.py
  tests/test_construction_geometry_ui.py tests/test_atomic_updates_042.py`
  passed all 107 tests with 8 upstream VTK/NumPy deprecation warnings in 101.99 s.
- The new tests cover coplanarity, inner boundaries, artificial seam exclusion,
  rotated frames, screen-space priority and retention, exact coordinates,
  actual Qt drawing gestures, multiple sketches, cache invalidation, zoom,
  palette feedback, native persistence, Undo/Redo, New Body/Join/Cut and STL/STEP
  export. The same xcb/Xvfb environment runs the complete suite below.
- `uv pip check --python .venv/bin/python`, Python compilation and
  `git diff --check` passed.

### Full regression comparison

Clean main command used `PYTHONPATH=/tmp/hero-baseline/src python -m pytest
/tmp/hero-baseline/tests -q` in a detached baseline worktree. The candidate used
`python -m pytest -q`. Both ran under the xcb/Xvfb environment described above.

| Environment and revision | Result | Duration |
| --- | --- | --- |
| Debian 13, clean main b053d52 | 1,014 passed, 1 failed, 230 warnings | 657.98 s |
| Debian 13, snapping implementation | 1,037 passed, 1 failed, 230 warnings | 636.75 s |
| Ubuntu 22.04 CI, f6fbb838 | 1,038 passed, 230 warnings | 366.13 s |
| Ubuntu 24.04 CI, f6fbb838 | 1,038 passed, 230 warnings | 369.54 s |

Both Ubuntu jobs passed the locked installation, dependency consistency check
and complete test suite in [Actions run 269](https://github.com/TAM-Hiding/hero-cad/actions/runs/46084393058).

The sole local failure on both revisions was
`tests/test_face_view.py::test_gesture_rejection_preserves_active_shift_slot`
at line 231. While a Shift-slot is active on an origin-plane sketch, a
Shift-right-double-click at the origin finds a planar face. The assertion expects
No visible face, but the status is View aligned perpendicular to planar face.
The same assertion and actual status reproduced on pristine main, and both Ubuntu
jobs passed it. The new model-reference path is inactive for origin-plane
sketches. This existing local face-view gesture discrepancy is recorded for a
separate investigation. No test expectation or face-view behavior was changed.

All 230 full-suite warnings are VTK's NumPy 2.5 shape-assignment deprecation.
An initial Qt offscreen probe aborted during viewport initialization. Final UI
runs used xcb under Xvfb. An overlapping display lock aborted one focused
attempt before QApplication initialization, after which each run used its own
display. These setup failures are separate from the final results above.

### Independent review

One independent agent reviewed extraction, snapping, cache invalidation, input
routing, palette feedback and atomic publication. It reported no material product
defects and caught one new test using unsupported mode text, Wireframe. The test
now uses CAD Wireframe. The broader independent run had 83 passes and that single
failure loaded before correction, with 8 upstream warnings in 67.55 s. One targeted
follow-up of the corrected test passed in 3.89 s. The final focused 107-test run
also includes the corrected case.

### Actual desktop verification

Using the running HERO-CAD application on the Linux desktop, selected a box's
+Z face, entered New Sketch, fitted the face and dragged a Rectangle between
opposite acquired corners. Properties displayed X=0 mm, Y=0 mm, width=40 mm,
height=30 mm and angle=0 degrees. Hover showed MODEL ENDPOINT at U=40, V=30,
MODEL MIDPOINT at U=20, V=30 and MODEL EDGE at U=10.3836343, V=30. A blue snap
marker and source edge highlight identified each reference. Finish Sketch
restored model mode and cleared the reference feedback. This is separate from
the automated Qt events. Circular-hole and rotated-face desktop checks remain
part of operator acceptance, although automated tests cover both.

Supported geometry and the acceptance checklist are documented in
[GEOMETRY_REFERENCES.md](docs/GEOMETRY_REFERENCES.md). Acquired points store exact
local coordinates. The sketch retains its existing plane attachment and acquires
no persistent edge constraint. Model snapping is limited to supported coplanar
edges of displayed solids during directly face-attached sketch editing.

## PR #51 supplement — snap symbols and numeric-overlay restoration

Baseline was the existing draft at 43ffb127c03aa86b1fb3e691032fb724348f91dd.
The supplemental code is split into d569ab5 (indicators) and f019478 (overlay).
Verification uses the same locked Python 3.12.16 environment on Debian 13 with
Qt xcb, Xvfb and software OpenGL. No dependency changes were needed.

### Indicators and compatibility

VTK 2D vector strokes identify supported endpoints, model midpoints, centers and
straight-edge locations. Midpoints default to Triangle and can use an overlapping
C/L mark. Logical-pixel size and stroke weight are independent of model zoom.
Palette/Red/Green/Blue choices, optional source-edge highlighting and optional
centerline guides use the existing Preferences catalogue. Four optional RGB
roles inherit the original center color. Palette v1 exports include a validated
optional snap_indicators object. Legacy files retain the existing noncolor
options when imported. Native model serialization is unchanged.

The guide at a model midpoint uses the edge's local perpendicular. At supported
circle/slot centers it shows local U/V. Guides provide visual feedback and do
not create snap targets, entities, constraints or feature references.

### Overlay investigation and correction

The operator screenshot showed residual amber numeric editors over island
controls after Slot construction. A live native-window capture reproduced the
same pattern while moving/resizing and hiding the popup over the island.

Three diagnostic approaches were bounded to the reported compositing issue.

1. Disable the graphics opacity effect. With it enabled or removed, the probe
   retained exactly 6,688 changed island pixels after hiding the popup.
2. Inspect native-window ownership and test native/hierarchy alternatives.
   The viewport, popup and island are native windows. Explicit native flags
   retained the same damage. A separate transient-window probe retained 17,026
   changed pixels, so those alternatives were not adopted.
3. Restore the exposed island region through ordinary Qt invalidation. Explicit
   island repaint reduced the same comparison to zero changed pixels. The final
   event filter schedules an update only for the intersection of old/new popup
   bounds and the island. The final probe also returned zero changed pixels,
   without an explicit repaint in the test.

The installed QVTKRenderWindowInteractor sets WA_OpaquePaintEvent and
WA_PaintOnScreen and obtains a native winId. Popup movement/resize/hide fails to
invalidate exposed native-sibling island contents in this composition. The
targeted dirty-region correction restores the island's normal Qt painting.
Existing popup ownership, opacity effect, positioning, keyboard entry and
stacking remain in their original paths. No timer, full-viewport repaint loop
or model regeneration was added.

### Automated results

- Supplemental baseline command covered model references, numeric entry and the
  island. It passed 71 tests with 5 upstream warnings in 71.89 s.
- New indicator coverage passed 21 tests with 3 upstream warnings in 5.35 s.
  It checks vector symbols, rendered fixed size at several zoom levels, palette
  options, guide directions/cleanup and appearance/model isolation.
- The native screenshot regression passed 28 cases in 44.67 s. It covers four
  tools, three layouts, 50%/100% opacity, and completion/cancel cleanup. The
  screenshot reads the live X window, because QWidget.grab can repaint and mask
  the defect.
- After review corrections, the targeted command below passed 78 tests with
  4 upstream VTK/NumPy warnings in 40.26 s.

```sh
python -m pytest -q \
  tests/test_dimension_overlay_ui.py::test_overlay_filter_survives_window_destruction \
  tests/test_snap_indicators.py tests/test_precision.py \
  tests/test_preferences_ui.py tests/test_palette_ui.py
```

- Full command `python -m pytest -q` under the documented xcb/Xvfb setup
  finished locally with 1,088 passed, 1 failed and 233 warnings in 665.85 s.
  The sole failure is the previously reproduced
  `test_gesture_rejection_preserves_active_shift_slot` at test_face_view.py:231.
  It expects No visible face but receives View aligned perpendicular to planar
  face. The same local assertion failed on the original pristine main baseline.
  Both Ubuntu jobs pass it. No face-view behavior or expectation was changed.
- [Actions run 273](https://github.com/TAM-Hiding/hero-cad/actions/runs/46093263415)
  verified code commit f0194786e39546fc5627eaa7f95022c6b5149b85 with all
  1,089 tests passing on Ubuntu 22.04 in 406.17 s and Ubuntu 24.04 in 422.16 s.
  Both jobs also passed locked installation and dependency checks. Each reported
  233 upstream VTK/NumPy shape-assignment deprecation warnings.
- Locked dependency consistency, Python compilation and patch whitespace checks
  passed.

### Independent review and follow-up

One independent review found two product issues. Oversized integer options
could raise OverflowError before range validation. Range checks now precede
isfinite, and a huge integer is included in invalid-option coverage. The island
filter accessed a parent's dimensions attribute during teardown, when PySide
can expose a generic QWidget wrapper. It now retains and compares the popup
reference. The initial review run had 53 passes and six failures sharing that
teardown error.

One follow-up confirmed both source corrections and all six recovered tests.
Its 56 passes, one failure and two errors exposed a flaw in the new destruction
test fixture. The fixture destroyed a pytest-qt registered window with an
existing initialization callback pending. It now waits for island initialization
and registers only the second, surviving window. The final targeted 78-test run
passed. The pre-existing point-sprite size assertion was also updated to verify
actual vector strokes and logical-pixel size after the requested symbol change.

### Actual desktop verification and remaining operator checks

In the running Linux application, entered a sketch on a box's +Z face and
acquired its top-edge midpoint. Observed the default hollow triangle, changed
Preferences to a green C/L symbol at 20 px, enabled a red dash-dot guide and
observed that guide perpendicular to the edge. Status remained U=20, V=30 and
MODEL MIDPOINT.

Created a Slot near the visible Medium island. Its numeric editor overlapped
the island during radius and center-distance stages. Cursor movement updated
the live values. Completion removed the popup and restored the controls.
Finish Sketch cleared temporary symbol/guide feedback and returned to model
view. These were actual desktop inputs, separate from Qt automated tests.

Ubuntu/NVIDIA workstation acceptance remains local to the operator, including
Compact/Expanded overlap, lower opacity and pan/zoom/resize combinations. Very
thin line appearance can depend on the OpenGL driver. The complete checklist is
in [GEOMETRY_REFERENCES.md](docs/GEOMETRY_REFERENCES.md).

## PR #51 final operator refinements — adaptive entry and unified acquisition

The clean baseline was draft head 973dac87050ab91be52917eb8c6e29f7e917832b.
Current main was verified as b053d529c8cd32d07c5d37d060372b8bb0d85741
(merged PR #50). Work remains on feature/sketch-geometry-references and the
existing PR stays draft. No dependency, document-format or camera changes.

### Baseline and automated checks

Using locked Python 3.12.16, Debian 13, Qt xcb, Xvfb and software OpenGL,
the detached clean baseline command was:

```sh
PYTHONPATH=/tmp/hero-51-accept-baseline/src python -m pytest /tmp/hero-51-accept-baseline/tests -q
```

It finished with **1,088 passed, 1 failed, 233 warnings in 633.85 s**.
The failure is the same documented Debian-only face-view assertion at
`test_face_view.py:231`: expected No visible face, actual View aligned
perpendicular to planar face. Previous Ubuntu runs passed all 1,089 tests.
The baseline was rerun rather than inferred from earlier counts.

The new coverage comprises 10 adaptive-popup cases, 19 analytic-reference cases
and eight unified-acquisition UI cases. Tests cover native popup-child movement,
four tools, fixed numeric editing, resize/focus retention, exact high-precision
commit, native island pixels in Compact/Expanded at 50%/100% opacity, ordinary/
construction sources, trimmed slot arcs, oblique circle projection, slot centers
at/away from the origin, cache invalidation, preview exclusion, mixed model/sketch
input, planar loyalty on three face orientations, save/reopen, New Body/Join/Cut
and STL/STEP export.

Before final review, 46 popup/focus/overlay cases passed in 62.35 s and 32
unified-acquisition/curve-center cases passed with four upstream warnings in
23.64 s. The broader 163-test run initially found three grid-fixture failures:
its circle radius endpoint now correctly acquired the nearby completed line,
which intentionally precedes grid intersections. Moving the unrelated line
clear of that radius point preserves the original grid/precision assertions.
All 20 precision cases passed afterward in 22.92 s. The center-off regression
now expects an ordinary line endpoint at a circle center, as required by the
new independent endpoint acquisition; the Center toggle still controls centers.

The final adaptive-popup confirmation passed all **10 tests in 12.56 s**,
including numeric-entry resize with initial and retained focus. It reported one
Qt deprecation warning for the explicit test-only setActiveWindow call.

The recovery retained completed implementation and review. The first local full
run had **1,121 passed, 5 failed, 233 warnings in 632.41 s**. Three failures came
from the old precision fixture loaded before its correction; the corrected 20-test
precision run passed. The known Debian face-view failure was unchanged. The fifth
failure was a real visual regression: a blue source outline overpainted the orange
selection on a newly completed line. Ubuntu 24.04 in Actions run 277 reproduced
that single remaining failure (**1,125 passed, 1 failed, 233 warnings, 450.95 s**);
Ubuntu 22.04 was cancelled by the matrix fail-fast policy.

The correction suppresses the redundant source outline when its entity is already
selected, retaining the orange selection and the independent acquired-point symbol.
The existing live pixel test now asserts both actor states as well as visible
orange pixels. The affected sketch/acquisition/indicator run passed **33 tests,
6 upstream warnings in 35.43 s**. Code correction f891e0f follows implementation
7e793c8. No geometry or acquisition-coordinate behavior changed.

[Actions run 279](https://github.com/TAM-Hiding/hero-cad/actions/runs/46118979795)
verified source commit f891e0f45cfbe27989d99fbc5af3cca697ca342f:

| Environment | Final full-suite result | Duration |
| --- | --- | --- |
| Ubuntu 22.04 | 1,126 passed, 234 warnings | 452.37 s |
| Ubuntu 24.04 | 1,126 passed, 234 warnings | 421.12 s |
| Debian 13 | 1,125 passed, 1 known failure, 234 warnings | 611.57 s |

The sole final Debian failure is the unchanged face-view assertion reproduced on
the clean baseline. No new local failure remains. Both Ubuntu jobs passed locked installation and dependency checks. The 234 pytest
warnings comprise 233 upstream VTK/NumPy shape-assignment deprecations and the one
test-only Qt active-window deprecation. Actions also logs an infrastructure warning
that checkout/setup-python v4/v5 target Node 20 and are forced to Node 24 by the
runner; updating workflows is outside this work order.
The final documentation-only commit records these verified source results.


Dependency consistency (`uv pip check --python .venv/bin/python`), Python
compilation and patch whitespace checks passed. The restored environment has no
pip module; uv checked the same 23 installed packages successfully.

### Independent review and targeted follow-up

One independent source/UI review passed 54 targeted tests and checked the arc
quartic against 500 random oblique queries (maximum positive discrepancy against
dense independent verification about 6e-14). It found one product regression:
numeric mode skipped positioning on resize and could leave the editor outside
a smaller viewport. The correction clamps its current position on resize without
cursor reanchoring or adaptive avoidance while editing.

One targeted follow-up confirmed the source correction. Its 9 passes and one
focus-test failure were investigated: bare Xvfb had no active window even before
resizing. An explicit active-window probe retained input focus, text and editing
state through resize. The final regression activates the window and asserts
initial focus before checking retention. No further findings were reported in
that bounded review. The later full-suite selection-color finding and its
33-test correction run are recorded separately above.

### Actual desktop verification

These observations used the running Linux desktop application with actual pointer
and keyboard input, separately from pytest/Qt events:

- Entered a box +Z face sketch. Dragged a rectangle through the popup's original
  location and completed it. Properties showed X=8, Y=-3, width=32, height=15 mm.
- Moved a Slot radius cursor into its visible popup. The popup relocated while
  the preview continued. Tab entered stationary numeric mode and accepted a
  3.125 mm radius; Enter advanced to center-distance placement. The completed
  slot's Properties retained radius 3.125 mm.
- Held Ctrl before approaching a Circle field, clicked, entered 2.000001 and
  confirmed with Enter. Properties retained radius 2.000001 mm. A bound-window
  synthetic Ctrl-click without holding Ctrl during pointer approach moved the
  popup first; the documented interaction requires Ctrl before approach.
- A completed rectangle midpoint showed the triangle and SKETCH MIDPOINT at
  U=24,V=-3. Started a line there, acquired the solid face midpoint with the same
  triangle and MODEL MIDPOINT at U=0,V=15, then committed the line. Escape cleared
  temporary feedback and retained the completed line.
- Repeated popup relocation and cancellation around Compact and Expanded island
  controls. Screenshots after removal showed clean controls and no amber trails.
  Medium was also exercised during numeric slot and circle construction.

### Semantics, limitations and operator acceptance

Slot-center differences are explained by Origin Snap: a center coincident with
the enabled origin uses ORIGIN. Both centers use the same circular-center class
away from the origin or with Origin Snap disabled. No artificial defining-point
class is introduced; future parametric editing may distinguish defining points.

Planar loyalty is enforced by the existing ray/active-frame input path. Camera
orientation remains separate from sketch placement and coplanar references.
Completed-sketch references work on supported sketch planes; solid acquisition
remains restricted to direct face sketches and displayed coplanar edges. No
projected geometry, persistent associativity, snappable guides or dedicated Look
at Sketch control is added. Arbitrary arrangement intersections are not existing
snap targets; shared entity endpoints remain supported.

There is no global configurable numeric precision setting to apply. Live readouts
use the existing nine-decimal sketch editor precision with locale-aware trailing
zero removal. Typed values and stored doubles retain their original precision.
Analytic curve acquisition supports the current orthographic camera, including
oblique views; nonunique/edge-on cases are rejected. Extremely small viewports
may lack enough room to place a popup away from every cursor position.

Software-rendered desktop checks do not replace Ubuntu/NVIDIA workstation testing.
Operator checks remain for unusual display scaling/window managers, dense snaps,
sloped-face interaction, pan/zoom/resize combinations and hardware compositing.
The updated operator checklist is in
[GEOMETRY_REFERENCES.md](docs/GEOMETRY_REFERENCES.md). PR #51 remains draft.

## Accelerated mobile housing sprint

### Baseline, scope and artifact

The sprint branch is feature/mobile-housing-sprint, based on draft PR #51 head
41dc9a69d76ed5805a5d1787aa2b771b69164cc9. PR #51 was verified open/draft/unmerged;
its Actions run 281 completed successfully. Its previously documented source
verification has 1,126 Ubuntu passes and one unchanged local Debian face-view
failure. The local baseline document command passed 23 tests in 1.14 s.
Neither PR #51 nor main was changed. The new draft PR #52 is stacked on the
PR #51 branch to isolate its changes for review.

Existing offset-plane functionality was reused. New source adds exact Arc,
Revolve, Shell, To Face and paired Split outputs without a replacement document
architecture. The sun generator and artifacts are in artifacts/mobile-housing.
The native file contains exactly two current housing bodies, after consuming
the mandatory 1 mm seed box inside the Revolve Join.

Exterior diameter is 101.6 mm, shell thickness 2.4 mm, equatorial split Z=0,
mounting plane Z=-12 mm, two pillars at X=±15/Y=0 with radius 3 mm, terminating
toward -Z at the interior sphere, and shaft diameter 4.7625 mm. Sphere volume is
549135.7853472613 mm³ and shell volume is 74211.15405244014 mm³; both match their
analytic values. Split volume is conserved. Final lower/upper parts measure
38983.49764332272 and 37105.57702622007 mm³. Exact Boolean checks find no material
outside the original sphere; point classification verifies cavity, post material
and open shaft. A +1 mm mounting-plane edit adds 2π·3² mm³ to the two posts.

### Focused verification

The environment is locked Python 3.12.16 on Debian 13, OCP/OCCT 7.9.3.1.1,
PySide6 6.8.3, VTK 9.6.2, Qt xcb/Xvfb and software OpenGL. The existing Python
runtime was restored without changing dependencies. Xvfb 21.1.16 was extracted
from Debian's official package; system package installation was not needed.
Distinct displays isolate concurrent Qt tests.

- Existing Arc-related document/sketch/arrangement/line-profile/reference tests:
  131 passed in 3.20 s.
- New Arc coverage: 23 passed, including signed sweeps, three origin frames,
  exact radii/areas, semicircle and annular-semicircle solids, construction,
  endpoints/trimmed acquisition, native roundtrip and Undo/Redo.
- Housing kernels: 20 passed in 2.23 s. They cover cylinders/cones/spheres/hollow
  revolutions, signed partial angles, invalid axes, box/cylinder/sphere shells,
  openings, exact spherical/cylindrical To Face, exact-contact Join, coverage and
  direction failure, volume-conserving splits and bounded near-side panels.
- Document integration: 19 passed in 2.33 s, including native roundtrip, Boolean
  operations, atomic invalid-edit rejection, unresolved upstream recovery,
  paired split outputs, individual exports and new indirect-cap plane references.
- New real-widget UI tests: 6 passed in 9.42 s. Numerical Arc creation is atomic;
  forms create/edit sphere Revolve and Shell; To Face New/Join from separated
  planes previews and commits; two Split outputs appear in the browser; negative
  angles survive reopen and editing. Existing extrusion/Boolean/dimension-focus
  plus the first five new widget tests: 31 passed, 7 warnings in 42.41 s.
- Independent correction verification with console pytest: 39 focused tests
  passed in 6.40 s; negative-angle Qt case passed independently as well.
- Native acceptance model tests verify validity, analytic volumes, cavity,
  connectivity, split conservation, envelope, reopen, regeneration and exports.
  Individual Fine STL files and individual/combined STEP files are regenerated
  by tools/build_sun_housing.py; STEP exports are reopened by the normal validator.
- Dependency consistency (23 installed packages), compilation and whitespace
  checks passed. No dependency was added or upgraded.

### Bounded investigations and independent review

Native BRepFeat until-face was tested and rejected because its sphere result
was unbounded/incorrect for this workflow. The second approach, an exact source-
side analytic half-space intersection, passed full-coverage and trim checks.
Curved To Face deliberately supports inside-source unique exits only; unsupported
or ambiguous cases are refused. Pillars fuse at exact face contact with no
arbitrary penetration distance.

The sphere STL investigation used three approaches: existing quality settings,
raw facet inspection, and removing only the exact degenerate pole facets before
strict validation. OCCT emitted two zero-normal, duplicate-vertex triangles at
sphere poles. Standard/Fine quality alone did not remove them. The final filter
omits only finite duplicate-vertex facets whose stored normal is exactly zero.
Strict closed-edge, winding, positive-volume and precision checks still run.

One independent integrated review found and corrected:

1. The initial normal correction altered historical indirect-chamfer frames.
   Legacy defaults are retained; U×V correction is scoped to new housing frames.
   Both original compatibility tests and new revolved-cap offset tests pass.
2. A broad duplicate-vertex filter could hide a real thin boss collapsed by
   float32. The zero-normal restriction preserves rejection of such loss; a
   partial-feature regression checks rejection and atomic destination preservation.
3. Positive-only Revolve UI limits clamped saved negative angles. Signed limits
   now preserve -90° reopen and -180° edit with analytic volume checks.
4. Arc deserialization could mutate the declared version. Only serialization
   selects schema 18; records declaring older versions are rejected strictly.
5. A tools namespace import failed through console pytest. The test loads the
   generator by explicit repository path, so both supported pytest entry points
   work without a package restructure.

The review's initial independent kernel subset passed 68 tests. Its single
requested targeted follow-up confirmed all corrections, with 39 focused passes,
the negative-angle widget case and whitespace checks. No further review findings
remained. Investigations stayed within the work-order bounds.

### Actual desktop verification

These checks used actual Linux application windows and pointer/keyboard input,
separate from automated Qt widgets:

- Opened the delivered sun-housing.hcad through the normal Open dialog. The
  viewport rendered the spherical enclosure and equatorial seam; the browser
  showed complete history and the two current housing bodies. Displayed total
  material volume was 76089.075 mm³.
- Opened the saved two-profile To Face Join. Controls retained To Face, negative
  sketch-normal direction and the saved spherical support. Preview completed,
  reporting two current bodies and 76089.0747 mm³. Cancel preserved the model.
- Opened the historical Shell form, changed 2.4 to 2.5 mm and applied. Dependent
  geometry regenerated with total volume 79019.006 mm³. Undo restored 2.4 mm,
  76089.075 mm³ and a clean saved-document title. The artifact was not overwritten.

These software-rendered desktop checks do not establish NVIDIA workstation
acceptance or exhaustive interaction behavior. Creation of every supported
combination, unusual geometry, display scaling and driver combinations remain
operator checks, as authorized. The practical checklist and hollow-revolve/
hemisphere fallbacks are in docs/MOBILE_HOUSING_SPRINT.md.

### Consolidated regression results

Consolidated full-suite runs and final source verification are recorded below.

The initial local consolidated run began before the independent review
corrections were applied to its already imported modules. It finished with
1,202 passed, 3 failed and 234 warnings in 742.15 s. The failures were the
previously documented Debian face-view assertion and two legacy-plane orientation
regressions caused by the initial global normal correction. The latter were
corrected by scoped opt-in handedness; the combined original/new orientation and
review-correction run passed all 39 tests. A new partial-feature export regression
was added after collection, making the final suite 1,206 tests. The final Ubuntu
matrix verifies the corrected committed source rather than this earlier snapshot.

[Actions run 283](https://github.com/TAM-Hiding/hero-cad/actions/runs/46714396813)
verified final source/artifact commit fa462bff586483bce814e05953d9b77c44a82749:

| Environment | Complete suite | Duration |
| --- | --- | --- |
| Ubuntu 22.04 | 1,206 passed, 234 warnings | 514.35 s |
| Ubuntu 24.04 | 1,206 passed, 234 warnings | 552.58 s |

Both jobs passed locked installation and dependency consistency. All 80 new tests
and the 1,126-test baseline are included. Warnings are the existing VTK/NumPy
shape-assignment deprecations and the test-only Qt active-window deprecation;
Actions also reports its existing Node 20 action-runtime migration notice.
There are no failed tests in either final Ubuntu run. The known Debian face-view
assertion remains separately documented; no final corrected Debian full rerun is
claimed. Review corrections received the targeted follow-up described above.

The final follow-up commit records validation only. No schema, geometry, source
or artifact changes follow the verified source commit. Operator acceptance on
the physical Ubuntu/NVIDIA workstation remains outstanding. Keep PR #52 draft;
PR #51 is still draft/unmerged at its original head.

## Production usability sprint — December 1, 2026 (operator timezone)

Baseline verified at PR #52 commit 4c55361590701e15606c6a8c1736e1f68592d977,
including PR #51. Its last successful workflow is run 285. The baseline reports
1,206 passing tests on Ubuntu 22.04 and 24.04. The known Debian face-view
assertion is kept distinct. Earlier branches/PRs are not modified by this sprint.

Focused checks covered empty documents/first solids, schema compatibility,
logical body identity, persistent names/visibility, current-face attachment,
all five construction primitive families, cached regeneration invalidation,
body controls, face disambiguation, explicit export and rollback. Completed
groups include 194 kernel passes, 75 production core/UI passes, 58 correction
passes, 62 attachment/UI transaction passes, 15 legacy-schema follow-up passes,
and four acceptance/popup-close passes. These groups overlap; counts are not
summed into a unique-suite total. Full-suite results are recorded below when
available. `git diff --check` passes.

The first consolidated attempt exposed a native VTK teardown crash: a face
candidate popup's hide callback rendered after the native context finalized.
Cleanup now removes its temporary actor and schedules Qt repaint; the window
closes the popup before Finalize. Focused actual-widget teardown coverage passes.
Legacy tests now explicitly request their former seed-box fixtures. Tests for
newly named independent bodies expect schema 19; legacy schema-gate tests strip
new optional metadata before exercising their original validation boundaries.
No geometric assertions or kernel export checks were relaxed.

One independent integrated review and one targeted follow-up were completed.
The review found a shadowed regeneration-cache variable, a cached To Face
currentness check bypass, metadata ownership during New/Join conversion, an
export hard-link cleanup/rollback gap and zero-box legacy-header validation.
All were corrected; the follow-up passed 33 targeted tests without further
findings. Later popup teardown, explicit body-row selection and acceptance-model
checks received focused regression coverage; no second independent review is
claimed beyond the authorized review and follow-up.

Actual Qt/VTK widgets, pointer/keyboard events, pixel checks and file dialogs were
tested with Linux xcb/Xvfb and software GL. Native desktop automation is disabled
in this execution, so physical workstation body/face highlighting, isolation,
export selection and NVIDIA behavior remain operator acceptance checks. No
unperformed workstation interaction is represented as completed.

Three-sample controlled benchmarks, raw inclusive timings and environment are
in artifacts/production-usability and docs/PRODUCTION_USABILITY.md. The Sun
New Sketch median fell 1870.702→220.141 ms; complex New Sketch
1188.161→259.444 ms. Cold complex UI display regressed 768.415→1130.317 ms
under shared software rendering, so universal loading speedup is not claimed.
Supplemental after-only tests cover exit, visibility, actual face picking and
rotation. The 50-feature sketch-first acceptance model has 33 sketches, two
named solids, no seed, tested current planar attachment/construction conversion,
native reopen, 2.4→2.5 mm upstream shell regeneration and validated STEP/STL.
Its geometry is illustrative, not a qualified physical design.

### Consolidated run and corrections

The local Debian consolidated run collected 1,287 tests and finished with
1,269 passed, 18 failed and 236 warnings in 727.26 s. It had imported the initial
source/tests before the targeted corrections described here were committed.
Seventeen failures were investigated and corrected: explicit legacy fixture
imports; context actions selected by label after adding the face chooser;
Bodies/Model History and empty-document expectations; preserving the unchanged
legacy v15 multi-profile save fixture; expected native mapping reuse for unused
sketch Undo/Redo; intentional deletion of an unused seed; and preserving the
explicit legacy visibility preference while its action is disabled. The latter
was a product regression and received a source correction. The eighteenth is
the documented baseline Debian test_face_view.py:231 gesture assertion, with
the same “No visible face” versus “View aligned perpendicular” discrepancy.

Correction runs passed 35 focused boundary cases plus the separately repeated
unchanged-display case, three persistent-reference UI cases, and all 21 final
visibility/body/deletion cases. Popup/body-preview close cleanup also passed its
final actual-widget regression. The final Ubuntu matrix verifies the complete
corrected candidate; a second corrected Debian full rerun is not claimed.

After the independent follow-up, full regression testing prompted the popup
lifecycle and legacy visibility corrections. Body feedback is cleared before
native Finalize so later child-dialog cleanup cannot render a stale highlight.
These corrections received targeted tests, not an additional independent review.

### Final corrected Ubuntu matrix

[Actions run 294](https://github.com/TAM-Hiding/hero-cad/actions/runs/46841053000)
verified source/artifact candidate `453a7e8ca87c571fed7a487b4e0a652bd848219d`:

| Environment | Complete suite | Duration |
| --- | --- | --- |
| Ubuntu 22.04 | 1,287 passed, 236 warnings | 458.25 s |
| Ubuntu 24.04 | 1,287 passed, 236 warnings | 552.59 s |

Both jobs passed the locked clean editable installation and `pip check`. This
includes the 1,206-test PR #52 baseline and 81 additional cases. No failed tests
remain in either final Ubuntu job. Warnings are the existing upstream VTK/NumPy
shape-assignment and test-only Qt active-window deprecations; Actions separately
reports its action-runtime migration notice. Compilation and whitespace checks
passed. Later commits record validation only; no source or artifact changes
follow the verified candidate. The new PR remains draft, stacked on PR #52;
neither PR #51 nor #52 was changed or merged.


## Interactive modeling and adaptive viewport sprint — December 2, 2026

Baseline: PR #53 head 3afe371bbd14fd15d55d32177b4cff77d581e7f5, including
PRs #51/#52, verified by successful Actions run 296. The prior source candidate
passed 1,287 tests on each Ubuntu version; no unnecessary baseline rerun was made.
A separate feature/interactive-modeling branch is stacked on that head. Previous
PRs are unchanged. No dependencies, native schema or paid services were added.

Focused implementation groups overlap and are not a unique test total:
- New sketch construction plus existing tools: 54 pure/kernel passes, 34 real Qt
  cases and five strengthened rendered-pixel cases.
- Island customization: 43 custom/existing cases; 65 overlapping custom/adaptive
  dimension/native exposure checks, including Custom Slot overlays at 50/100%.
- Appearance: 67 new/existing palette/preferences/opacity passes, eight shortcut/
  portability checks, 23 legacy body-color/palette checks and one open-candidate
  restoration case.
- Revolve: exact geometry, actual widgets, context display, stale results and
  lifecycle tested; final conversion/review-focused group 41 passed, followed
  by four targeted retarget/isolation cases.
- External curved To Face plus existing housing/document geometry: 80 passed.
- Camera/plane loyalty: five focused passes. Combined camera/Revolve/presentation/
  face-view group: 62 passed, eight upstream warnings.
- The combined native fixture/exact exports and automated presentation acceptance
  were verified. Timings/geometry details are in artifacts/interactive-modeling.

One independent integrated review found four defects: fallible post-publication
context reset; edited Revolve target masking/visibility; face colors overriding
sketch selection; and old preview remaining active when another operation opens.
All were corrected. The single targeted follow-up passed 51 cases and 11
overlapping correction/residual cases. A legacy auto-hidden seed/modifier visibility
mismatch was resolved within that follow-up. No remaining findings were reported.
Root also preserved untouched angle precision beyond the nine displayed decimals,
retained contexts across same-document refresh and suppressed misleading off-circle
center-arc endpoint snap indicators. Those corrections have focused regressions.

The old Debian face-view gesture test is intentionally updated because Shift+
right-double-click inside a sketch now always recovers its plane, independent of
a hovered solid. Outside-sketch face alignment remains tested. Preference tests
use category labels and distinguish permanent normal mode from temporary contexts;
no geometric assertions or export validation were weakened.

Actual Qt/VTK pointer/keyboard input, dialogs and nonblank/pixel rendering checks
ran under Linux xcb/Xvfb, not the operator workstation. Native desktop automation
is unavailable; NVIDIA/physical interaction remains operator acceptance. No
continuous repaint timer or concurrent kernel mutation was introduced.

Controlled fixture timings are single representative synchronous callback samples
including Render, excluding queued Qt repaint: High Vis 53.43/40.60 ms on/off;
center/three-point arc/center-rectangle preview gestures 206.46/195.71/112.63 ms;
Look at Sketch 35.96 ms; face candidates 5.29 ms; historical sphere 90/180/270-degree
previews 151.34/280.13/402.30 ms, plus 120 ms request coalescing; cancel 0.51 ms. No
document.regenerate spans occurred. Visibility changes still tessellate. These
are not before/after or workstation latency claims. Runtime, phases and model
dimensions are committed with the acceptance artifacts.

Optional additional named X-Ray presets, island background opacity/configuration
import/export and a viewport angular gizmo are deferred. Mandatory slider, core
island customization and the conditional exterior collar capability are delivered.
The final consolidated matrix is recorded below.

The local consolidated run was interrupted beyond 80% by an execution-environment
restart. Its retained log showed one failure: the old Celadon preview-cancel test
expected the temporary manual Orange state to persist. The test now requires
restoration of the preceding mode and checks that the normal preference is
unchanged; opacity, rendering and geometry assertions remain intact. Targeted
X-Ray and recovered-remainder verification are recorded with final CI results.
No completed local full-suite result is claimed for that interrupted process.

The recovered remaining 25 test modules completed with 269 passed, two old
color-transition expectation failures and 129 upstream warnings in 179.62 s. Those
two tests now explicitly configure normal X-Ray before checking Finish/reentry
colors and opacity; both pass in 3.97 s. The corrected complete X-Ray file passed
all nine cases, six warnings, 11.61 s. No geometry/rendering assertions were removed.
A targeted startup attempt encountered an occupied Xvfb display and aborted
before test execution; a fresh display completed the two cases. This is recorded
as an environment collision, not an application or geometry failure.

### Consolidated corrections and native-pixel capture

Initial Ubuntu 22.04 Actions run 299 completed with 1,424 passed, 13 failed and
251 warnings in 483.44 s; fail-fast canceled its Ubuntu 24.04 sibling. Three
failures were the old X-Ray state expectations corrected above. The other ten
were Expanded-island native-pixel comparisons at the CI default 1280×1024 screen
size. They were investigated rather than dismissed as rendering variability.

The pixel difference was exactly 3,372 pixels in the Undo button: its hover-blue
background changed to normal blue. The identical difference occurred with no
dimension popup created at all. A pending hover paint had not settled after the
island moved underneath Xvfb's initial pointer. No amber residue, geometry,
action-state, scroll or layout change was involved. The capture helper now drains
already-posted layout/update paint requests before grabbing the live native
window. It keeps exact pixel equality, adds failure-only diagnostics, and does
not force QWidget.grab(), repaint the viewport or change application repaint code.

All 65 actual custom/adaptive/dimension-overlay cases passed at 1280×1024, plus
one temporary diagnostic negative control (66 passes, one existing Qt warning,
55.21 s). All 30 native-pixel cases passed at 1600×1100 in 36.06 s. Disabling the
existing exposure repair still produced 11,074 retained amber pixels across the
sketch hint and first two tool rows, proving that capture settling does not hide
real overlay ghosting. The temporary diagnostic was removed. No additional
independent review or full-suite rerun was claimed for these focused checks.

### Final corrected Ubuntu matrix

[Actions run 305](https://github.com/TAM-Hiding/hero-cad/actions/runs/47006483821)
verified complete candidate `875f511dea0a7f1035e575dc4a47f2bac357c8eb`:

| Environment | Complete suite | Duration |
| --- | --- | --- |
| Ubuntu 22.04 | 1,437 passed, 251 warnings | 653.24 s |
| Ubuntu 24.04 | 1,437 passed, 251 warnings | 489.54 s |

Both jobs passed locked clean editable installation and `pip check`. The unique
suite contains the 1,287-test PR #53 baseline plus 150 additional cases. No failed
tests remain in either corrected Ubuntu job. Test warnings are upstream VTK/NumPy
shape-assignment and test-only Qt active-window deprecations; checkout separately
emits Node/action-runtime deprecation notices. Compilation and whitespace checks
passed. Source and acceptance artifacts are unchanged after this candidate;
the final commit records documentation only. The interrupted local Debian full
run is not represented as passing. Actual operator/NVIDIA workstation testing
remains pending. PR #54 stays draft, stacked on PR #53, with preceding PRs
unchanged and unmerged.

## Direct manipulation and mechanical consolidation — December 4, 2026

Baseline is PR #54 head `32b8412cceafc2720655dacf0ff39bb68e2947d8`, verified by
successful Actions run 307 on Ubuntu 22.04 and 24.04. Prior source contained
1,437 passing cases. Main remains at `b053d529c8cd32d07c5d37d060372b8bb0d85741`;
PRs #51–#54 are still draft/unmerged. A separate feature/direct-manipulation
branch extends the verified stack; no preceding branch was modified.

Focused commands use CPython 3.12.16 and the unchanged locked dependencies.
Kernel checks use `.venv/bin/python -m pytest`; widget checks additionally use
Linux xcb/Xvfb 1600×1100×24, software GL and LP_NUM_THREADS=2. The environment's
standard Debian Xvfb executable was unpacked locally; no product dependency was
added. Required test_document.py passed all 23 cases. The complete suite is
consolidated in the Ubuntu CI matrix rather than repeated after every feature.

Focused groups overlap and must not be added into a unique total:
- Core/housing/inside-exterior To Face/native: 143 passed; attachment/Boolean/
  export boundaries: 106 passed, two upstream warnings.
- New rigid/body-position/bilateral attachment group: 66 passed. The corrected
  legacy current-face snapshot file passed all 15 cases.
- The initial broad legacy attachment group had 181 passes and six fixture
  failures. Its untagged-geometry helper patched only document.primitive_lineage;
  the extracted evaluator now has its own import. The helper now strips both
  hooks, retaining all strict snapshot/reference assertions. This was a fixture
  correction, not permission to attach to missing or ambiguous ancestry.
- Input/wheel/shortcuts and existing keyboard compatibility: 29 passed in
  10.49 s under actual Qt/VTK, not merely mocked commands.
- Direct extrusion: ten original actual-widget cases passed, then the additional
  untouched-bilateral-precision regression passed in 3.19 s. Existing extrusion
  UI: seven passed. A 69-case legacy quick/default/atomic/appearance run had
  68 passes and one stale-transient-state failure; invalidation was corrected
  and that exact case passed in 3.03 s. The old default-10 and automatic-candidate
  expectations now explicitly exercise neutral zero and deliberate distances.
- Move UI: 18 cases passed with two upstream warnings in 21.81 s; three targeted
  Add/metadata/error cases passed after correcting sequential default names.
- Integrated native/export/Properties/visibility/isolation: five passed, one
  upstream warning, 6.91 s. The nonblank rendering check uses spatial pixel
  variation; exact geometry and exported solids are validated independently.

One independent integrated review and one targeted follow-up were completed.
The review independently passed 31 widget cases but reproduced two defects:
P1 cached evaluation could accept incomplete/duplicate extrusion-output rows
that could not reopen; P2 edited, previously rotated bodies transported the
centroid pivot by translation only. Structural output validation now precedes
cache, metadata/leaf fast paths and history restoration. Seven malformed-output
cases verify atomic rejection and retained native round trips. The centroid uses
the complete relative rigid transform; tests check exact Apply, native reopen
and Undo/Redo. Final correction-focused core group: 78 passed, two warnings.
The single independent follow-up passed 11 targeted cases with no warnings in
6.35 s, including both original reproductions, Escape cleanup and sequential
Add. No remaining findings were reported; no extra independent review is claimed.

Consolidation also preserved untouched distance and distance2 precision beyond
nine displayed decimals, froze initial frames before metadata reuse, validated
saved-entry UUIDs on fast paths, added new solid types to manufacturing preflight
and refused unsafe transformed-face ancestry. Exact AABB separation avoids
pairwise Boolean work for clearly disconnected New Body profiles; a 20-profile
case verifies 20 identities, one Undo step and zero Fuse/Common pair calls.

The committed mechanical fixture contains a symmetric 70×50×4 mm plate, two
annular supports (radii 7/3, X=±20, +10/−4 mm from Z=10) created by one extrusion,
and a 16×8×10 mm carriage. Four named solids, four saved poses, analytical volumes,
native reopen and validated STEP/individual Fine STL are included. Twenty-four
recalls plus Undo/Redo measured return-bounds drift of 1.4210854715202004e−14 mm.
This is software acceptance geometry, not a validated mechanical assembly.

Three matched-structure samples compare the frozen baseline against the corrected
implementation on a separate 47-sketch/three-simple-body document. Synchronous
medians in ms: activation 15.73→53.00; explicit exact preview 94.60→157.75;
commit 82.19→119.71; Undo 99.76→119.76; Redo 146.96→138.43. The fixed 260 ms initial
idle interval is recorded separately: baseline created an unsolicited 10 mm Join
candidate in all three samples, with extrusion/Boolean/regeneration phases;
neutral activation created none and ran no such phases. Removing initial work
does not reduce the cost of the requested final Boolean. Setup, explicit preview
and commit regressed in these shared software-GL samples; no general speedup is
claimed. Raw phases, after-only Move/recall/isolation timings and shared-host
limitations are in artifacts/direct-manipulation/performance.

Actual native desktop automation is unavailable. Real Qt/VTK pointer/key events,
nonblank rendering and exact geometry were tested under Xvfb; physical workstation/
NVIDIA acceptance remains pending. Two diagnostic startups hit occupied Xvfb
displays before QApplication; fresh displays passed. Provisional startup-shim
diagnostics are excluded from final verification. Group movement, duplication,
custom reference pivots, rotation rings and shortcut import/export are deferred.
Curved bayonet chamfer and partial-sphere shell limitations remain in the backlog.
Complete corrected Ubuntu results follow after the consolidated matrix finishes.

### Consolidated CI findings and corrections

Initial candidate `445ca1249bbb6c81a0c7e4460aad56f42e6609af`, Actions run 310,
completed Ubuntu 24.04 with 1,590 passed, eight failed and 256 warnings in
1,088.69 s; fail-fast canceled Ubuntu 22.04. Every failure was investigated.
Five were obsolete extrusion expectations: four tests opened a new operation
and expected a valid default 10 mm preview, and one expected disconnected New
Body to fail. Tests now explicitly enter valid distances or exercise invalid
zero distance, retaining geometry, nonblank/color rendering, native display,
history and selection assertions. The seven targeted parameter cases passed
at CI's 1280×1024 size, six upstream warnings, in 12.25 s.

Three were product regressions from registering Move/Construction after island
initialization. Late commands were displayed but missing from the editable
custom order, defeating Hide All; the full Move menu label clipped Medium and
Expanded buttons. Discovery now synchronizes the in-memory order without
rewriting saved settings or prior hidden/order choices. Action iconText provides
short island labels while preserving descriptive menu/shortcut names. Existing
late-future-command behavior remains supported. Correction-specific results are
recorded with the final matrix; no extra independent review was performed.

Island correction checks passed 44 custom/island cases in 18.14 s (one old
extrusion-default case was explicitly deselected and separately corrected above),
31 cases at 1280×1024 including all 30 native exposure cases in 79.92 s, and
28 native cases at 1600×1100 in 71.09 s. The two Custom native cases also passed
in the 44-case group. Exact pixel assertions were unchanged. A new legacy-layout
test verifies settings bytes, hidden/order choices and short/full labels;
the corrected complete suite collects 1,599 cases. These groups overlap.

A local diagnostic run with per-test progress and a 60 s stack-dump threshold
was started when unfinished CI logs were unavailable. It reached the same first
custom-island failure after 378 passes, 20 warnings and 205.77 s, stopping at
the first failure; it is not represented as a completed local full suite.
The CI status connection briefly disconnected and then reconnected to the
original run. Browser fallback confirmed the active run but required separate
sign-in for live logs, so completed archives remained the verification source.
No tests were restarted merely because status/log retrieval was unavailable.

Performance records identify measured candidate 445ca124. Later island label/
configuration corrections were not remeasured; geometry/pose/export algorithms
are unchanged. Timing regressions and shared-host limitations remain explicit.

### Final corrected Ubuntu matrix

[Actions run 312](https://github.com/TAM-Hiding/hero-cad/actions/runs/47495769242)
verified candidate `8893c24eba805a134260039b629f9286cc66bb2b`:

| Environment | Complete suite | Duration |
| --- | --- | --- |
| Ubuntu 22.04 | 1,599 passed, 256 warnings | 873.70 s |
| Ubuntu 24.04 | 1,599 passed, 256 warnings | 1,174.33 s |

Both locked clean editable installations and `pip check` passed. No failed or
skipped cases remain in either corrected job. This is a net increase of 162
cases over the verified 1,437-case baseline; overlapping focused groups are not
summed. Test warnings are the existing Qt active-window and upstream VTK/NumPy
shape-assignment deprecations. Checkout separately emits Node/action-runtime
deprecation notices. Local compilation, scoped source/documentation whitespace
and dependency-compatibility checks passed. Generated STEP retains OCCT formatting.

The final commit records documentation only; source, tests and acceptance
artifacts are unchanged after the verified candidate. No redundant full local
rerun or additional independent review was performed. Physical operator/NVIDIA
testing remains pending. PR #55 remains draft, stacked on PR #54; preceding
branches and main were not changed or merged.

## PR 57 edge-treatment reliability audit

Baseline 664d94e executed 1,752 Linux tests in six disjoint file groups on separate Qt/xcb software Xorg displays. The first pass recorded 1,751 successes and one failure in the rectangle preview visibility assertion immediately after a pointer move (tests/test_sketch_ui.py). The same test passed in isolation and all 11 tests in its module passed on the unchanged baseline. The cause of that intermittent baseline result remains undetermined.

See [pipeline audit, performance and workstation checklist](docs/EDGE_TREATMENT_AUDIT.md) and the [400-case comparison](docs/edge-matrix/README.md). Independent integrated review passed 55 focused tests and targeted follow-up passed 34 overlapping tests, including actual Qt interaction and direct Open CASCADE comparisons. Physical NVIDIA acceptance and the original operator model remain outstanding.

Consolidated integrated run on the tree published as 228aa98 collected and executed 1,789 tests from 141 files on six separate Qt/xcb Xorg displays using Mesa software rendering. All 1,789 passed with zero failures, errors or skips, including the rectangle gesture. Generated comparison records and the later benchmark and review documentation do not change the tested runtime. The additional 37 cases cover native geometry, contour diagnosis, feasibility, hover, failure integrity, history, exports and real widget interactions.

## PR 58 sketch foundations

The baseline matches the requested PR #57 head
`8c7fab8c06a01a6e3cee7c92fd9dc9301ab4bf91`, with green Actions run 356 and
the preceding 1,789-case record above. Its merge base with #56 is the exact
#56 documentation head. No earlier branch was modified. See the
[operator guide](docs/SKETCH_FOUNDATIONS.md), [fixture and measured exports](artifacts/sketch-foundations/README.md)
and [selection measurements](docs/SELECTION_RESPONSIVENESS.md).

Local verification used Debian 13 x86-64, Python 3.12.16, the unchanged
requirements-dev.lock, Qt xcb, TCP Xvfb at 1600 × 1100 and Mesa software GL.
The first editable installation attempt with build isolation disabled lacked
setuptools. Normal isolated installation succeeded and uv pip check reported
23 compatible packages. No new dependencies. No physical NVIDIA, operator
lathe or original failing treatment model was available.

Focused results overlap and must not be summed.

- 35 solver and document checks passed. Other checks covered missing anchors,
  wrong side, conflicting edits, redo preservation, strict v22 decoding and
  independent clipboard records in a seed-free document.
- 88 offset, profile, arc and document regressions passed. One initial S-curve
  fixture inadvertently reversed a line into a cusp. The corrected fixture
  tests tangent continuity. Rejection of cusps remains covered.
- 2 Path Slot Qt cases passed with exact width, invalid width, edit, cancellation,
  chain double-click and persistence. A subsequent combined island run launched
  by a worker had no retrievable result and is excluded from the pass counts.
- 54 selection and treatment checks passed on a focused retry. An earlier
  process terminated with exit 137 after nine passing progress marks and no
  assertion report. Cause unconfirmed. The retry included all new index tests,
  document regression, semantic witnesses and actual Qt selection and diagnosis.
- 91 clipboard, Tool Island, shortcut, input policy and branding tests passed
  with two VTK warnings. 2 acceptance model tests passed, including native
  reopen, edits, Undo/Redo, sampled material, STEP volumes and STL closure.
- Independent integrated review found that a translated slot boundary could
  exceed coordinate limits while its centerline passed validation. Both numeric
  and cursor validation now include the generated outline. A solid edge clicked
  after a center could be interpreted as label placement without explaining
  unsupported associativity. The panel now always describes local sketch datums
  and how to create a fixed snapshot. One targeted independent follow-up passed
  all 7 document and Qt dimension cases in 34.02 s, including rejecting and
  recovering from an out-of-range paste. No outstanding review findings.

The ten-sample sequential comparison kept all 48 edges. Median event delay
for perimeter acquisition changed from 3,061.89 to 155.63 ms. Worst observed
delay was 246.54 ms on that action, with 304.42 ms for cycling. The housing's
cached single-click p95 and cycling exceeded the suggested targets. No
multi-second selection stalls occurred in the corrected fixtures.

### Verified Ubuntu matrix

[Run 360](https://github.com/TAM-Hiding/hero-cad/actions/runs/50746796198)
tested the reviewed PR candidate `97ac6a2cf56ff9a252129b63a5e75e0ae74b6e5a`
against unchanged #57. Both clean installations and pip checks passed.

| Environment | Complete suite | Duration |
| --- | --- | --- |
| Ubuntu 22.04 | 1,842 passed, 303 warnings | 1,234.89 s |
| Ubuntu 24.04 | 1,842 passed, 303 warnings | 1,429.20 s |

No failures, errors or skips in either job. This is 53 additional tests over
the prior 1,789-case record. The earlier pre-review run 358 on Ubuntu 24.04
passed 1,841 tests with 303 warnings in 1,377.37 s. The extra regression in
run 360 covers the outline translation limit. Use run 360 for both platforms.
The completion commit adds only documentation and benchmark evidence.
