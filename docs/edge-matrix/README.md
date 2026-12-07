# Native chamfer stress matrix

The 400 rows cover eleven fixed fixtures. Each selection uses the same original
B-rep for every mode. The matrix calls the production persistent-witness
constructor and exact chamfer evaluator. An independent OCCT builder receives
the native edges and the chosen planar face directly. For Flip, the independent
path locates the other incident face by its native edge membership. The profile
coordinates, native inputs and selection rules are in the
[generator](../../tools/audit_edge_matrix.py).

| Fixture | Definition and challenge |
| --- | --- |
| rectangle / rotated | 90 × 60 × 24 mm extrusion, axis-aligned and rotated 31° in its sketch |
| cylinder | R25 × 24 mm with a closed circular edge |
| obround | R14 ends, 50 mm center spacing, full four-edge tangent perimeter |
| notched_14 | 14-edge extrusion with straight faces, arc, acute and obtuse corners, reentrant notches |
| thin_tab_14 | 14-edge extrusion with tangent R2 housing corners and a 0.012 mm wide tab ending in an R0.006 arc |
| short_land | Twin short sloped edges around a 0.05 mm deep triangular notch |
| sharp_arcs | Non-tangent circular arcs and angular transitions |
| pocket_floor | Blind obround pocket, R8 and 26 mm center spacing, on a body containing another Boolean cut |
| shelled_two_cuts | The pocketed body after an inward 1.25 mm shell |
| previous_bevels_rounds | The saved instrument housing after seven earlier chamfer/fillet features |

The eight input modes are equal 0.5 mm, two distances 0.5 × 0.5, 0.5 × 2,
flipped 0.5 × 2, 2 × 10, 0.01 × 0.01, 100 × 100, and distance-angle 1 mm
at 30°. Each fixture exercises the complete selected outer or inner boundary,
the first edge alone, its whole tangent chain, and, where available, two
independently picked edges. These groups can coincide on simple bodies.
Both 14-edge fixtures also exercise every individual edge at 0.01 × 0.01
and 0.5 × 2. Numerical comparison uses volume, counts of faces and edges, bounds
and every vertex coordinate rounded to six decimals. This is a geometric
signature for these fixtures, rather than a mathematical proof of equality.

## Findings from baseline 664d94e

- All 260 accepted baseline results matched their directly constructed OCCT
  counterpart by the stated signature. The direct builder produced 59 additional
  valid shapes only by expanding the selected edge set. HERO refused these.
  Direct OCCT failed to finish in 75 cases and returned six invalid expanded
  results. An isolated edge that requires propagation has a different failure
  mechanism from an exact full perimeter whose builder fails.
- Every non-excessive mode succeeded on the reentrant 14-edge fixture. On
  the other 14-edge fixture, even 0.01 × 0.01 failed with all edges present
  in the native contour. For the fourteen single seeds at that size, twelve
  required additional edges. Nine of those expanded contours built directly,
  while three failed even after expansion. The two remaining single seeds
  succeeded independently. The thin tip is a defined feature of this independent
  geometry. Nothing in these observations establishes the geometry or cause
  of the operator's original fourteen-edge failure.
- The complete sharp-arc perimeter built at 0.5 × 2 and failed after Flip,
  and at 2 × 10. Both failures also occurred directly in OCCT.
- A six-edge tangent subset on the thin-tab fixture exposed a difference
  between native overloads at 0.5 mm. Both direct outputs passed B-rep checks.
  The equal overload produced 72,046.891246 mm³ and the two-distance overload
  with identical inputs produced 72,047.056406 mm³. Subtracting the solids in
  both directions yielded differences of 0 and 0.164608 mm³. In the other 33
  comparable selections, the equal-valued pair matched the equal-distance result.
  Equal-distance behavior defines the expected geometry when both legs are equal.
- For rectangle, sharp-arc and thin-tab perimeters, the matrix separately
  registers each native contour with Add(edge), then sets its parameters with
  SetDist, SetDists or SetDistAngle. This sequence did not rescue the failing
  full perimeters. In the rectangular angle case it gave a valid solid but
  exchanged the 1 mm reference-face setback and the opposing 0.57735 mm leg.
  AddDA with an explicit reference face gave the intended dimensions.
  The sharp-arc angle signature also changed under the staged sequence.

The [baseline table](baseline.csv) records each input and result. In the
CSV, explicit_set means direct OCCT covered exactly the requested edges.
matching_native compares HERO to the overload corresponding to the mode.
matching_equal compares equal-valued two-distance geometry to the equal mode.
An empty comparison means the shapes were unavailable or the comparison did
not apply. Native builder failures identify the failing stage. They do not
establish a geometric impossibility.

Run from the repository root using the locked Linux environment:

```bash
PYTHONPATH=src .venv/bin/python tools/audit_edge_matrix.py /tmp/edge-matrix.csv
```

## Integrated result at 1a7a399

The [candidate table](integrated.csv) repeats all 400 cases. All 34 comparable
equal-valued two-distance selections now match the equal-distance geometry.
HERO validates the saved sides and uses the symmetric native overload for
exactly equal setbacks. Unequal inputs still use the two-distance overload.
This change accounts for the one deliberate departure from the raw two-distance
overload among 260 accepted results. The six-edge subset's difference solid lies
at the contour termination, within x = 0–0.5, y = 2–6.25, z = 23.5–24 mm.
The seven side-leg vertices on these edges lie at z = 23.5 mm under both
native overloads. The issue is a localized end transition, separate from the
narrow tab that fails on the *full* perimeter.

All other 259 accepted cases match the direct geometry signature. The candidate
retained the same 260 acceptances and 140 rejections as the baseline across
these fixed inputs. A closed contour's validity, an individual seed's ability
to run independently and exact dimensional equivalence are separate checks.
