# Production usability sprint

This branch is stacked on the verified PR #52 candidate
`4c55361590701e15606c6a8c1736e1f68592d977`, including PR #51.
Both earlier PRs remain unchanged and unmerged. Linux only; no new dependencies,
network services, telemetry or paid services were introduced.

## Operator workflow

- **File → New** starts with Origin and an empty history, without a seed solid.
  Select an origin plane, New Sketch, then Extrude or Revolve → New Body.
  Offset planes also work without any solid. **Model → Create Box…** retains
  numerical box creation as an intentional operation.
- **Bodies** lists current evaluated bodies. **Model History** keeps historical
  operations, sketches and dependencies. Select a body and use **Rename Body…**,
  **Show / Hide Body**, **Isolate Selected Bodies**, or **Restore Body Visibility**
  from Model or its context menu. Ctrl/Shift supports multiple selection.
  Visibility is saved; isolation is temporary and never changes saved visibility.
- Target dropdowns in Extrude, Revolve, Combine, Shell and Split highlight the
  named body. Hover/navigation previews clear when the form closes. An explicit
  body-row click takes priority over a previously selected native face.
- Right-click the intended location and choose **Choose overlapping face…**.
  The depth-ordered exact ray intersections include hidden-behind-front faces of
  currently visible bodies. Hover a candidate to preview it, then **Select this
  face** or **New Sketch here** for supported planar faces. Labels identify the
  owning body and reliable analytic surface/material orientation. Use isolation
  when two nearby housing parts make selection difficult.
- Existing To Face menus now use persistent body names. Its geometric support
  is unchanged: external-source curved termination remains deferred.
- Construction mode and **Toggle Construction** apply to lines, rectangles,
  circles, slots and numerical arcs. With compatible entities selected, X
  converts them; otherwise X toggles the mode during sketch editing. Parameters
  and IDs are preserved. Dashed references remain selectable/snappable and do
  not contribute material regions. Construction starts Off on sketch entry.
- Manufacturing export explicitly offers **Selected**, **Visible**, and **All**
  current bodies, with names, counts and candidate highlighting. Selected supports
  choosing individual rows. All includes hidden current bodies. Visible respects
  isolation and current display choices. Historical features are excluded.
  Combined export creates one file; Separate creates one file per body using
  sanitized names and deterministic suffixes for duplicate filenames. Confirmed
  overwrites refer to the actual output filenames. All exports are validated
  before publication; multi-file failures roll back published outputs.

Legacy documents keep all existing geometry. An unused independent seed box can
be intentionally deleted. Referenced geometry is protected by dependency checks.
Legacy unnamed-box auto-hide behavior remains until its body visibility/name is
explicitly edited; a newly created intentional Box is displayed normally.

## Architecture and compatibility

`bodies.py` derives logical body ownership from the ordered feature graph. A Box,
New Body operation or second Split portion owns an identity. Modifying operations
inherit their target's owner. The first Split portion keeps the target identity;
the additional portion owns the Split Part UUID. Boolean tools are consumed using
the existing evaluated-body rules. Names/visibility live on the logical creator,
not on every later modifier. Changing New Body to Join takes the target identity;
changing back creates an independently named body. This is an intermediate body
layer, not assembly identity or persistent face naming.

Schema 19 stores optional creator names/visibility, construction rectangles/slots,
and zero/multiple-box histories. Old readers reject that schema. Existing records
without these fields retain their former minimum schema when saved. No automatic
body removal or general document migration occurs. Transient caches, isolation,
highlights, timings and export choices are excluded from native serialization.
Atomic native replacement remains unchanged.

The historical-face reproduction identified a concrete decoder defect: Shell and
Split ancestry can contain validated `evaluated` source tokens. The sketch face
origin decoder rejected those tokens, breaking otherwise valid current planar
faces after later Joins/Cuts. It now accepts the same evaluated-token grammar as
the existing face-reference validator. Tests cover all current planar faces on
both supplied housing parts, Revolve/Shell/Split/Join/Cut, native reopen and
historical aliases. Missing or ambiguous references still become unresolved;
there is no nearest-face substitution or new topological naming system.

## Local timings and measured optimization

Set `HERO_PROFILE=/absolute/local/path/hero-timing.jsonl` before launching to record
optional JSONL phase timings. `capture_timings()` provides bounded in-process
measurements for developers. Instrumentation is disabled by default and has no
network output. Timings are inclusive; nested phases must not be summed.

Stages include dependency validation, document regeneration, Boolean evaluation,
profile classification, face/history resolution, display tessellation and edge
meshes, actor preparation/publication, browser/properties refresh, VTK Render,
serialization and document edits. Full callback durations include synchronous
Render; queued Qt repaint is drained afterwards and excluded. These are elapsed
operation measurements, not a guarantee of time to every final physical pixel.

Profiling found unchanged New Sketch was replaying solid Booleans and rebuilding
display geometry. Evaluated features now reuse native results only when their
definitions and all dependencies are unchanged. Changed, removed, unresolved and
transitive dependencies invalidate reuse. Current-body checks run before reuse.
The existing display is retained only for the identical compound and visible body
set. No approximate geometry, asynchronous mutation or serialized cache is used.

Three repeated software-rendered samples compare the frozen PR #52 source with
the sprint source on unchanged fixture structures:

| Fixture / operation | Before median, ms | After median, ms |
| --- | ---: | ---: |
| Simple / New Sketch | 215.008 | 153.959 |
| Supplied sun / New Sketch | 1870.702 | 220.141 |
| Supplied sun / construction line | 205.340 | 40.244 |
| Supplied sun / Undo | 207.316 | 35.017 |
| Supplied sun / Redo | 241.370 | 31.095 |
| Complex / New Sketch | 1188.161 | 259.444 |
| Complex / Undo | 635.731 | 0.880 |
| Complex / parameter edit | 261.815 | 186.605 |
| Complex / cold UI display | 768.415 | 1130.317 |

New Sketch records zero Boolean and tessellation calls in the current capture;
four synchronous renders dominate its remaining time. Core geometry opening and
widget display are measured separately. Cold display, cursor and export timings
vary: the complex cold UI display regressed, and no universal loading/render/export
speedup is claimed. Software GL and shared CPU contention limit transferability
to the operator's NVIDIA laptop. A prioritized next performance step is reducing
duplicate synchronous renders, after driver-specific interaction profiling.

Environment: Debian 13.7, Linux 6.18.64, shared Intel Xeon Platinum 8573C virtual
CPU, approximately 9.7 GiB visible RAM, CPython 3.12.16, PySide/Qt 6.8.3,
OCP 7.9.3.1.1, VTK 9.6.2, Xvfb 1600×1100×24, software GL, LP_NUM_THREADS=4.
Raw samples/minima/maxima/phases are in
`artifacts/production-usability/benchmark-before.json` and `benchmark-after.json`.
The simple fixture has 4 features/2 sketches/1 body; sun 12/4/2; complex 32/24/2.
Its twenty added sketches are independent, rather than extra dependent solids.

A separate after-only dependent fixture has 49 features, 32 sketches, 2 named
bodies and eight additional wall Cuts; it is not substituted in the before/after
comparison. Supplemental after-only timings cover sketch exit, body visibility,
face picking and camera rotation in `benchmark-supplement.json`. These are actual
Qt/VTK callbacks under Xvfb, not workstation pointer acceptance.

Reproduce in an installed development checkout:

```bash
xvfb-run -a env LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=4 \
  .venv/bin/python -m tools.benchmark_production --qt --dependent --samples 3 \
  --models /tmp/hero-production-models --output /tmp/hero-production-timing.json
```

## Delivered acceptance model

Open `artifacts/production-usability/production-housing.hcad`. It adapts the
101.6 mm spherical PR #52 fixture into a sketch-first history, removes the seed
only after making the first Revolve a New Body, retains Shell/Split/internal
To Face pillars/shaft Cut, and adds eight 1 mm-radius wall holes. It has two named
bodies and a current planar-face sketch containing a 6×4 mm construction rectangle
rotated 17°. The final artifact has 50 features and 33 sketches. This is software
test geometry, not a qualified fabrication design.

`acceptance.json` records body identities, bounds, volumes and checks. The saved
shell wall is 2.4 mm. Editing it to 2.5 mm regenerates all dependencies and raises
total material volume from 76024.8544 to 78952.1005 mm³ while retaining names and
logical identities; Undo restores it. Construction conversion, Undo/Redo,
visibility and native reopen were verified. Combined STEP and individual STL
files are included, with existing readback/manifold/volume checks preserved.
Regenerate into a fresh directory with:

```bash
.venv/bin/python -m tools.build_production_acceptance /tmp/hero-production-acceptance
```

## Local update and operator checks

Save work and close HERO before updating. In an existing clean checkout:

```bash
git fetch origin
git switch feature/production-usability
git pull --ff-only origin feature/production-usability
.venv/bin/python -m pip install -e .
.venv/bin/hero-cad
```

For a new Linux checkout with Python 3.12 and the README's system libraries:

```bash
git clone --branch feature/production-usability https://github.com/TAM-Hiding/hero-cad.git
cd hero-cad
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.lock
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/hero-cad
```

No dependency change is required by this sprint. On an existing checkout, keep
the current environment unless its Python/dependency verification requires repair.

Automated real Qt/VTK widget/render checks are separate from physical desktop
acceptance. Native desktop APIs were unavailable in this execution, so the
following workstation checks remain for the operator:

1. New → origin-plane sketch → first Extrude/Revolve, and intentional Create Box.
2. Open the delivered native model; inspect Bodies versus Model History. Rename,
   hide, isolate both halves separately, then restore visibility and reopen.
3. Open Shell/Extrude/Combine/Revolve/Split and navigate named body targets; verify
   temporary highlights and cleanup on Cancel/Apply.
4. Right-click through the housing; preview candidates, select an interior sphere,
   and create a sketch on a current planar split rim. Check oblique and X-ray views.
5. Create and convert construction rectangles/slots and existing lines/circles/arcs;
   verify dashed rendering, snapping, exclusions, numeric edits and Undo/Redo.
6. Change Shell 2.4→2.5, inspect downstream geometry, Undo, save/reopen.
7. Compare Selected, Visible and All export scopes, including a hidden body and
   isolated body. Export separate named files, test overwrite/cancel, and inspect
   intended parts in a slicer/STEP viewer.
8. Check adaptive dimension popups, island cleanup, snapping, wireframe and normal
   camera navigation on the physical driver; compare sketch-edit responsiveness.

Interactive arcs, external-source curved To Face, broader topology naming,
constraints and assembly tools remain deferred. Hidden bodies are not candidates
for the viewport face list. Face naming is intentionally conservative; ambiguous
surfaces remain unresolved. A reusable per-body tessellation cache and fewer
renders may improve visibility changes further, but are not implemented here.

Final automated validation: **1,287 passed on Ubuntu 22.04 and 24.04**, 236
upstream/test-only warnings each, in Actions run 294 against source candidate
`453a7e8`. One independent review and one targeted follow-up were completed;
findings and later focused corrections are recorded in VALIDATION.md. The initial
Debian full run's known baseline face-view failure remains separately documented;
no corrected Debian full rerun or native workstation interaction is claimed.
