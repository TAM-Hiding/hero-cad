# Mobile housing sprint

The sprint is based on draft PR #51 at `41dc9a6`, verified by Actions run 281.
PR #51 remains unchanged. The sprint PR is stacked on its branch so its diff
contains only the housing work. Neither PR is authorized for automatic merging.

## Install and update on Linux

Use a separate checkout to preserve an existing installation and local models:

```sh
git clone --single-branch --branch feature/mobile-housing-sprint https://github.com/TAM-Hiding/hero-cad.git hero-cad-mobile
cd hero-cad-mobile
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.lock
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/hero-cad
```

This uses the existing locked Qt/OCCT/VTK dependencies. Existing HERO Linux
system libraries remain required; see the main README. To update this checkout:

```sh
git pull --ff-only
.venv/bin/python -m pip install -r requirements-dev.lock
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/hero-cad
```

## Available workflow

| Capability | Supported scope and interaction |
| --- | --- |
| Offset plane | Existing Create Offset Plane: signed offset from an origin/construction plane or a supported planar face; sketches may be separated from solids |
| Circular Arc | Model → Circular Arc, or the sketch toolbar: numerical center, radius, start angle and signed sweep; optional construction and semicircle diameter closure |
| Revolve | Select one region, Model → Revolve; choose a straight line in that sketch as the axis; signed angles up to 360°, New Body/Join/Cut |
| Shell | Select a current body, Model → Shell; positive inward thickness; leave all opening faces unselected for an enclosed cavity, or select supported opening faces |
| To Face | Existing Extrude → Advanced → Extent → To Face; choose direction and a unique analytic termination surface; New Body/Join/Cut |
| Split by Sketch | Select one closed region, Model → Split by Sketch; choose target, signed-normal direction and positive finite extent; two independent solid outputs retained |

The numerical forms use Apply to build and validate candidate geometry. They do
not add an interactive manipulator or preview system. Extrusion retains its
existing Preview/Apply workflow. Select a resulting feature and use Edit
Operation to change its parameters. The second split output edits its parent
split. Undo/Redo and native save/reopen include all feature definitions.

Arc angles are measured in sketch-local degrees from +U toward +V. A 180° Arc
can add its diameter as a separate ordinary Line in the same transaction. Arc
endpoints, centers and trimmed circumferences use the existing exact acquisition
resolver; construction arcs remain excluded from profiles. Completed entities
remain independently editable. A comprehensive mouse arc tool is deferred.

The sketch frame defines placement; the camera does not define a rotation axis,
offset or cutting direction. Existing origin/construction plane behavior is reused.
New housing faces account for indirect OCCT surface handedness. Legacy saved
sketch and construction-plane frame conventions remain unchanged.

## Sun housing acceptance model

Open `artifacts/mobile-housing/sun-housing.hcad`. The history uses a semicircle
Revolve, enclosed Shell, an equatorial Split, an internal offset plane, two
To Face profiles joined to the lower inner sphere, and an ordinary shaft Cut.
A 1 mm mandatory seed box is consumed inside the sphere by Revolve Join, so only
the intended two housing bodies remain current, including in Export All.

| Dimension | Value |
| --- | --- |
| Exterior diameter | 101.6 mm |
| Inward wall thickness | 2.4 mm |
| Equatorial separation plane | Z = 0 mm |
| Internal sketch plane | Z = −12 mm |
| Pillar centers | X = −15 and +15 mm; Y = 0 mm |
| Pillar radius | 3 mm |
| Pillar direction/termination | −Z to the lower inner spherical face |
| Shaft opening diameter | 4.7625 mm |

The artifact directory contains native history, separate Fine STL and STEP
files, combined STEP, measured bounds/volumes and a detailed README. The upper
hemisphere is the removable portion. No clearance or attachment mechanism is
modeled. These are software acceptance artifacts, not an approved physical design.

Regenerate them with:

```sh
.venv/bin/python tools/build_sun_housing.py artifacts/mobile-housing
```

## Exact termination and conservative references

To Face intersects a forward analytic prism with the selected surface's source
side half-space. It verifies full source coverage, absence of an artificial far
cap and complete containment of the termination patch in the selected trimmed
face. Curvature is preserved. Join uses the existing exact Boolean fuse at face
contact; there is no extra penetration distance. Multiple selected profiles may
join to a common target in the existing multi-profile extrusion transaction.

Planar, spherical and cylindrical termination are supported. Curved termination
currently requires the source inside the corresponding analytic sphere/cylinder,
with one forward exit. Outside-source curved termination, multiple intersections,
incomplete coverage and unsupported surfaces are rejected. Interior surfaces can
be chosen by the labeled surface dropdown even when difficult to click. Opening
or splitting a body first makes its interior easier to inspect.

Surface references store the explicit body UUID, analytic surface class,
material-relative inner/outer sense, and a unit outward normal for planes. They
resolve only when exactly one face matches. Several same-class cylinders or
parallel planar faces can be ambiguous and are refused. These bounded selectors
are intended for simple housing bodies, not general topology naming. Missing or
ambiguous upstream references remain unresolved and recover through Undo or a
restored source; they are not replaced by a nearest face.

## Split extent and practical panel workflow

Finite mode sweeps the selected closed region from its sketch plane in the
chosen normal direction by the specified extent. It does not secretly extend
through the body. Both inside and outside portions must be one valid solid;
otherwise the operation is rejected. The first Split feature retains the inside
portion; the dependent second-part feature retains the outside portion. They are
created and undone together. Both are independently selectable/exportable.
Deleting one while its paired feature remains is refused to avoid material loss.

For a near-side spherical panel, use an XY offset plane at Z = 55 mm, a centered
circle of radius 12 mm, direction −Z and a finite extent of 10 mm. On the 101.6 mm
sphere with a 2.4 mm wall this reaches the near wall and cavity without reaching
the opposite wall. Check the result before fabrication. **Through body** is an
explicit separate choice spanning both directions; its label warns that it can
separate the opposite wall. Nonplanar seam tracing and manufacturing clearance
are deferred. The supplied hemisphere model is the simplest printable fallback.

## Shell and revolve fallbacks

Enclosed box, cylinder and sphere shells and selected-face openings on supported
bodies are verified. Removing the only face of a whole sphere is invalid; split
or Cut an opening first. General freeform shelling is provisional and may be
refused by OCCT. The exterior is retained, and impossible thicknesses or invalid
outputs cannot replace the active document.

A shell-independent spherical housing can be revolved from an annular semicircle:
create an outer Arc centered at (0,0), radius 50.8, start −90°, sweep +180°; create
an inner Arc of radius 48.4, start +90°, sweep −180°, both without diameter closure.
Connect their corresponding ends with two ordinary lines. Add a construction
axis from (0,−50.8) to (0,+50.8), select the annular region and Revolve 360°. This
produces the same controlled cavity using exact analytic geometry.

Partial angles, cylinders, cones/frusta and hollow spherical revolutions are
verified. A profile crossing its axis or producing invalid/self-overlapping
geometry is refused. Multiple profiles can be revolved separately and combined.

## Persistence, export and limitations

New arcs, housing features and To Face use native schema 18. Files without these
capabilities retain their existing minimal version on save. Earlier readers do
not support schema 18; keep a copy before opening sprint models in older builds.
No B-rep/display cache is stored. Source sketches, feature UUIDs, region references,
plane relationships and scalar dimensions remain authoritative.

STL output retains strict manifold, winding, precision and positive-volume checks.
OCCT occasionally emits duplicate-vertex, zero-normal pole triangles; only those
exact degeneracies are omitted before validation. A real thin feature collapsing
at float32 precision is still rejected atomically. STEP exports exact millimetre
B-reps and is reopened to verify valid solids/body count.

Deferred: advanced constraints, projected geometry, compound-angle planes, lofts,
complex freeform shells, arbitrary seams, manipulators, broad performance work
and comprehensive cross-hardware interaction testing. Numeric Arc creation and
new simple forms are intentional provisional UI. No hardware acceptance is
claimed by automated Qt tests. See VALIDATION.md for actual verification.

## Operator acceptance checklist

1. Open the supplied model; confirm exactly two current housing parts, cavity,
   posts and shaft opening. Export each part and compare STEP/STL in the slicer.
2. Create/edit an offset plane that misses the body. Sketch and orbit the camera;
   verify its coordinates remain on the selected plane.
3. Create a semicircle with diameter; revolve a sphere, then Shell it. Try a
   signed partial-angle edit and Undo/Redo. Use the hollow-revolve fallback too.
4. On an internal offset plane draw two circles. Extrude → Advanced → To Face,
   pick the inner sphere, set direction toward it and Join. Check exterior bounds.
5. Split with the documented finite near-side panel extent; inspect both retained
   parts and the untouched opposite wall. Try the separate hemisphere workflow.
6. Save/reopen and edit wall thickness or mounting-plane offset. Verify valid
   regenerated geometry, no unresolved features, and individual STL/STEP output.
