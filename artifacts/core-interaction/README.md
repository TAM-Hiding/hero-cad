# Cooperative machine slide

Illustrative software acceptance geometry, not a qualified machine design.

- [Native model](cooperative-machine-slide.hcad)
- [Combined exact STEP](cooperative-machine-slide.step)
- Individual validated Fine STL: [base](<Slide Base.stl>), [angled rail](<Angled Reference Rail.stl>),
  [left support](<Left Bearing Support.stl>), [copied support](<Copied Bearing Support.stl>),
  [carriage](<Sliding Carriage.stl>)
- [Dimensions, source identities, geometric checks](validation.json)
- [Normal view](machine-slide.png), [High Vis](machine-slide-high-vis.png),
  [combined edge/angular feedback](combined-inference.png)
- [Before/after timing summary](performance/summary.json), raw
  [before](performance/before.json)/[after](performance/after.json),
  [60 pointer-event samples](performance/feedback.json), [environment](performance/environment.json)

The base is 100×50×4 mm with a local corner at (−50,10.3), providing an off-grid
straight edge. A separate 30×10×4 mm rail is rotated 30 degrees. Face-attached
sketches contain exact edge/grid and perpendicular construction witnesses, a
radius-4/radius-2 bearing annulus, and its independent copy translated +50 mm U.
Both supports extrude 8 mm above the base in one disconnected multi-profile
operation. A 20×12×8 mm carriage sits on an offset plane at Z=4.

Five bodies are independently named/visible/exportable. The carriage has Installed,
Travel End (+Y10) and Service (+Z25, +30° Z) saved poses. Copied geometry has fresh
IDs, retains construction status and does not follow later source edits.

The builder verifies analytic volumes, kernel validity, exact initial acquisition,
profile exclusion, native reopen, upstream base-thickness regeneration/Undo/Redo,
STEP readback and individual STL manufacturing checks. Real Qt tests separately
exercise Smart Select → Extrude, clipboard placement and command behavior.
Screenshots are actual Qt/VTK software-rendered readbacks; they are not physical
NVIDIA desktop verification. Appearance and selections are not serialized in `.hcad`.

Reproduce from the repository's locked environment:

```bash
.venv/bin/python tools/build_core_interaction_acceptance.py artifacts/core-interaction
LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb xvfb-run -a .venv/bin/python tools/benchmark_core_interaction_feedback.py artifacts/core-interaction
```

Three-sample before→after synchronous medians on the unchanged 47-sketch fixture
were activation 43.92→35.20 ms, explicit exact preview 153.23→172.95 ms, commit
99.96→91.16 ms, Undo 158.23→99.68 ms and Redo 163.31→122.40 ms. Extra true CAD
outline extraction adds preview work. Shared software-GL measurements do not
establish a universal speedup. Neutral activation still performs no unsolicited
Boolean. The 60 event samples measured 52.31 ms median with no kernel/history
regeneration phases and unchanged solid/grid buffers; physical latency remains
operator acceptance work. Raw inclusive timings must not be added together.
