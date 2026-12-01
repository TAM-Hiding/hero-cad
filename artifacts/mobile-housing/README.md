# Sun housing software acceptance model

Open `sun-housing.hcad` in the mobile-housing sprint build. The native history
contains an exact semicircular sketch, 360° Revolve, enclosed Shell, bounded
Split by Sketch, an offset mounting plane, two To Face mounting posts joined to
the lower interior spherical wall, and a shaft Cut. The mandatory 1 mm seed box lies entirely inside the sphere and is consumed by
the Revolve Join. Only the two intended housing bodies remain current.

| Parameter | Value |
| --- | --- |
| Exterior diameter | 101.6 mm |
| Inward shell thickness | 2.4 mm |
| Equatorial split | Z = 0 mm; both portions retained |
| Internal mounting plane | Z = −12 mm |
| Mounting post centers | X = −15 / +15 mm, Y = 0 mm |
| Mounting post radius | 3 mm |
| Post termination | Interior lower spherical face; direction −Z |
| Shaft opening diameter | 4.7625 mm (3/16 inch) |

The two STL files are separately closed manufacturing meshes at Fine quality.
The individual STEP files preserve exact B-reps; `sun-housing.step` contains both
housing parts. The split introduces no intentional material loss or clearance.
The upper hemisphere is the removable housing portion in this example.

Measured sphere volume is 549135.7853472613 mm³; enclosed shell volume is
74211.15405244014 mm³. Their analytical values agree to floating-point accuracy.
The two split volumes sum to 74211.15405244010 mm³. After posts and shaft Cut,
the lower and upper parts measure 38983.49764332272 and 37105.57702622007 mm³.
Full dimensions, current feature UUIDs and measured bounds are recorded in
`dimensions-and-validation.json`.

The shaft bore removes the south pole. Consequently, the remaining lower body's
minimum Z is −sqrt(50.8² − (4.7625/2)²), approximately −50.74415876 mm, rather
than −50.8 mm. Its material stays within the original spherical envelope.

Run from the repository root to regenerate:

```sh
.venv/bin/python tools/build_sun_housing.py artifacts/mobile-housing
```

Automated `tests/test_sun_housing.py` verifies solid validity, analytical volumes,
split volume conservation, post connectivity, retained cavity, open shaft bore,
no material outside the original sphere, native save/reopen, mounting-plane edit
and Undo/Redo, and individual STL/STEP plus combined STEP export. A +1 mm mounting
plane edit increases the two posts' volume by exactly 2π·3² mm³ within tolerance.

This is a software acceptance artifact, not an approved physical product design.
It does not specify latches, attachment hardware, manufacturing clearances,
bearing support, or the physical housing's loading and retention requirements.
