# Edge selection and diagnosis

## Reproduction

The original operator model was unavailable. The [generic housing](../artifacts/sketch-foundations/selection-housing.hcad)
has 48 sketches, a rounded 48-edge outer wire alternating lines with tangent
arcs, six sequential Boolean through-cuts and 162 native edges. Forty-one
hidden layout sketches exercise history length independently of boundary
complexity. The second fixture is a 12-edge box.

Open the housing in Top view, choose Edges Only and double-click the rightmost
top arc. Check that all 48 top boundary edges are highlighted, without the six
bores. Double-click again to see the adjacent four-edge wall, then return to
the original wire. Shift-click to remove a segment. Check the exact requested
set before accepting any additional tangent contour in Diagnose selection.
Try canceling during diagnosis. No added contour is accepted by default.

The reusable benchmark uses Qt mouse events and actual VTK rendering. From the
sprint checkout with the locked environment installed, run the following commands.
The first command creates a separate baseline checkout. Choose a fresh path.

```bash
git worktree add --detach /tmp/hero-selection-base 8c7fab8c06a01a6e3cee7c92fd9dc9301ab4bf91
export LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb LP_NUM_THREADS=2
fixture=artifacts/sketch-foundations/selection-housing.hcad
PYTHONPATH=/tmp/hero-selection-base/src xvfb-run -a .venv/bin/python tools/benchmark_selection.py "$fixture" /tmp/before.json --samples 5
PYTHONPATH=src xvfb-run -a .venv/bin/python tools/benchmark_selection.py "$fixture" /tmp/after.json --samples 5
```

The driver builds the fixture if given a nonexistent destination. Use the
committed fixture to retain the same feature identities between runs.

## What changed

The first five baseline acquisitions of the large wire took **2,621 ms median,
3,403 ms worst**. Each action-state refresh traversed the complete target,
then rediscovered every edge's adjacent faces by walking every face boundary.
The same membership checks also ran for each selected edge in several body
actions. Native witness queries took 454 ms median in this initial run.

The document now indexes owners using OCCT's orientation-independent shape
map. A single adjacency pass walks each face once. A body-wide exact witness
table retains ambiguity and unsupported-edge reasons. Selecting a reversed
occurrence reuses its witness. A new evaluated shape, lineage or active body
set invalidates the cache on the next lookup, including Undo and Redo.
Historical transport still uses the existing conservative resolver. No index
is saved or used as a persistent identity.

The viewport maps the exact selected edges to current display indices and
extracts one highlight batch per selected kind. It sends a single selection
notification for each batch. On explicit face/edge click release it suppresses
the trackball's redundant pre-selection redraw. Drags keep normal rendering.
Double-click ranking still tests eligibility and camera-facing normals, and
cycling preserves the chosen order. There are no asynchronous selection jobs.

Explicit treatment diagnosis has a modal progress indicator and cooperative
cancellation. It services Qt events between kernel trials and checks the
operation, document revision, parameters and selection before publishing. An
individual native operation can block until it returns. The treatment builder
and its contour rules are unchanged. Ordinary selection performs no trial
builds. Native tangent propagation still requires explicit acceptance before
expansion. Reference failure, unsupported acquisition and kernel failure stay
separate in the existing report.

## Timing method

The instrumented comparison uses five samples per action on Linux x86-64,
CPython 3.12, PySide6 6.8.3, OCCT 7.9.3.1.1 and VTK 9.6.2 under Qt xcb on
1600 × 1100 Xvfb, Mesa software GL, two renderer threads and an 1100 × 800
window. Cold means document witness and lineage caches cleared. The viewport
mesh remains installed. Each double-click includes the initial ordinary click,
double-click and release dispatched back-to-back. The timer measures delay
until a zero-delay Qt event posted before dispatch runs. This conservative
burst includes both selection draws, unlike a human-paced gesture.
Nearest-rank p95 equals the maximum for five samples. Timings include competing
processes on a shared host and vary significantly with render load. They do
not predict physical NVIDIA latency. Inclusive phase times overlap.

| Fixture and action | Before median / p95 / worst ms | After median / p95 / worst ms |
| --- | --- | --- |
| Block cold click | 282.4 / 298.9 / 298.9 | 111.4 / 232.3 / 232.3 |
| Block warm click | 239.2 / 315.2 / 315.2 | 129.8 / 177.1 / 177.1 |
| Block shift click | 141.6 / 150.7 / 150.7 | 94.3 / 105.3 / 105.3 |
| Block double click | 398.0 / 404.4 / 404.4 | 248.1 / 322.5 / 322.5 |
| Block cycle | 381.3 / 445.4 / 445.4 | 234.4 / 247.0 / 247.0 |
| Block cycle back | 385.8 / 589.0 / 589.0 | 222.3 / 261.6 / 261.6 |
| Block clear | 122.2 / 152.9 / 152.9 | 97.9 / 119.3 / 119.3 |
| Housing cold click | 2,074.5 / 2,471.3 / 2,471.3 | 323.3 / 403.3 / 403.3 |
| Housing warm click | 1,983.5 / 2,455.9 / 2,455.9 | 163.5 / 295.5 / 295.5 |
| Housing shift click | 2,178.9 / 2,303.7 / 2,303.7 | 188.6 / 251.9 / 251.9 |
| Housing double click | 11,751.5 / 13,271.0 / 13,271.0 | 374.4 / 588.7 / 588.7 |
| Housing cycle | 6,502.4 / 10,618.4 / 10,618.4 | 396.5 / 535.8 / 535.8 |
| Housing cycle back | 7,979.1 / 11,581.5 / 11,581.5 | 397.1 / 446.6 / 446.6 |
| Housing clear | 162.8 / 177.0 / 177.0 | 152.8 / 172.0 / 172.0 |

| Housing phase | Before calls / median ms | After calls / median ms |
| --- | --- | --- |
| ui.render | 75 / 159.006 | 50 / 139.622 |
| bench.edge_hits_at | 45 / 45.079 | 45 / 33.299 |
| bench.selected_mesh | 535 / 0.039 | 45 / 0.161 |
| bench.selected_body_ids | 200 / 3.300 | 200 / 0.090 |
| bench.edge_references | 70 / 2006.332 | 70 / 0.265 |
| bench.update_actions | 50 / 1997.313 | 50 / 1.856 |
| bench.show_selection | 45 / 2232.256 | 45 / 150.105 |
| bench.facing_camera | 10 / 0.314 | 10 / 0.129 |
| bench.loop_dispatch | 15 / 6816.423 | 15 / 164.252 |

[Raw samples and inclusive timings](../artifacts/sketch-foundations/selection-timings.json)
include the initial reproduction. The additional phase-instrumented baseline
and candidate measurements overlapped other test workloads. The baseline
was particularly affected by resource contention, with some individual calls
stalling for over a second. Do not extrapolate the ratio. Even the earlier,
lighter-load baseline had multi-second double-click delays. No multi-second
selection appeared in these updated runs. The loaded comparison exceeded the
100 ms ordinary and 250 ms complex burst targets. Software rendering alone
took about 140 ms median on the updated housing. Target latency under controlled
workstation load remains unverified.

The deterministic tests in `tests/test_selection_topology.py` check all 48
profile witnesses against independent uncached queries, one classification
pass per body revision, exact highlight membership, stale-edge rejection,
Undo/Redo invalidation and cancellation before any trial builder runs.
`tests/test_boundary_selection_ui.py` additionally instruments the builder
constructors with an explicit positive control. No numerical timing thresholds
are imposed on CI runners.

## Sequential comparison with local suites stopped

The same driver ran on the same fixtures with ten samples per action, CPU
affinity 2–4 for both Xvfb and Python, OPENBLAS_NUM_THREADS=1 and the two
renderer threads above. Set that environment variable, prefix each invocation
with `taskset -c 2,3,4` and change `--samples` to 10 to repeat. Baseline was
`8c7fab8`, followed by the implementation in `97ac6a2`. No local tests ran
concurrently. Other host activity remains uncontrolled. Nearest-rank p95 for
ten observations is the maximum. [Raw samples](../artifacts/sketch-foundations/controlled-timings.json)
include phase timings and call counts.

| Fixture and action | Before median / p95 / worst ms | After median / p95 / worst ms |
| --- | --- | --- |
| block cold click | 102.22 / 371.5 / 371.5 | 29.65 / 166.07 / 166.07 |
| block warm click | 100.92 / 136.68 / 136.68 | 28.61 / 43.16 / 43.16 |
| block shift click | 59.28 / 134.76 / 134.76 | 27.01 / 44.2 / 44.2 |
| block double click | 160.28 / 183.48 / 183.48 | 57.56 / 147.76 / 147.76 |
| block cycle | 154.7 / 262.57 / 262.57 | 57.26 / 158.27 / 158.27 |
| block cycle back | 162.27 / 319.3 / 319.3 | 55.65 / 204.18 / 204.18 |
| block clear | 46.62 / 78.33 / 78.33 | 25.93 / 79.24 / 79.24 |
| housing cold click | 556.44 / 764.61 / 764.61 | 113.67 / 285.12 / 285.12 |
| housing warm click | 540.97 / 946.0 / 946.0 | 75.53 / 130.85 / 130.85 |
| housing shift click | 575.78 / 906.64 / 906.64 | 72.64 / 134.74 / 134.74 |
| housing double click | 3061.89 / 3728.28 / 3728.28 | 155.63 / 246.54 / 246.54 |
| housing cycle | 1821.34 / 2903.1 / 2903.1 | 168.14 / 304.42 / 304.42 |
| housing cycle back | 2021.56 / 2252.87 / 2252.87 | 159.85 / 243.37 / 243.37 |
| housing clear | 57.63 / 73.78 / 73.78 | 70.27 / 91.98 / 91.98 |

The ordinary block's cached click and the housing's initial perimeter burst
met their 100 and 250 ms p95 goals in this comparison. Housing warm click,
Shift-click and outward cycling exceeded those respective thresholds. Housing
clear increased by 12.64 ms at the median. This small sample does not establish
a general speedup or a guarantee for every workstation. An intermediate
five-sample run overlapped other tests during baseline acquisition and showed
6,716.01 → 109.33 ms median for the large wire, 9,214.85 → 351.11 ms worst.
The ten-sample comparison above controls local contention more closely.
