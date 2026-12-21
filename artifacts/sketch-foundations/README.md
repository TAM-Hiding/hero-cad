# Inspection cover and mounting plate

Open [inspection-cover.hcad](inspection-cover.hcad) to edit this example. The two named bodies sit 6 mm apart for inspection. Dimensions are in millimetres. This is a software acceptance fixture, with no manufacturing qualification.

![Software-rendered HERO-CAD viewport showing the spiral groove, mixed groove and mounting plate](inspection-cover.png)

The image is a Qt/VTK viewport capture of the reopened document under Xvfb with software OpenGL. Physical workstation appearance remains to be checked.

## Try the model

1. Edit the first XY sketch and activate **Dimension**. The cover is 112 × 78 × 6. Change width to 116, finish and verify that the right edge moves 4 mm and both recesses survive. Undo.
2. The first bore center has two inward 10 mm distances from the left and bottom rectangle edges. Change the left distance to 12. Both centers move right 2 mm because the second center has signed offsets of +92 U and 0 V from the first. The independent mounting plate stays put. Undo and change the first bore diameter from 6 to 7. Only that bore should enlarge. Undo again.
3. Edit the top-face sketch. Select a spiral centerline arc and use **Path Slot** to edit the full width from 3 to 4. The 2 mm blind recess should widen without changing depth. Undo. Change the last arc sweep from 180° to 165° to shorten the spiral at its free end.
4. Inspect the 4 mm wide flat-capped path on the right. Its centerline combines two lines and a tangent 8 mm radius quarter-circle. One source line was drawn backwards. The straight through slot above it is a conventional Slot with radius 2 and center distance 18.
5. Isolate the mounting plate to see its matching bores and three ordinary relief slots. Its independent XY reference plane is at Z = −10 and the extrusion extends to Z = −6.

### Reconstruct the spiral by hand

On a fresh XY sketch, use Three-Point Arc in start, end, through order. These data require no center entry. Each successive semicircle is tangent to its predecessor. Select the four arcs and apply Path Slot with round ends and full width 3.

| Start | End | Through |
| --- | --- | --- |
| (72, 43) | (22, 43) | (47, 68) |
| (22, 43) | (60, 43) | (41, 24) |
| (60, 43) | (34, 43) | (47, 56) |
| (34, 43) | (48, 43) | (41, 36) |

## Verification

[STEP assembly](inspection-cover.step) · [Cover STL](cover.stl) · [Plate STL](mounting-plate.stl) · [Measurements and feature IDs](validation.json)

| Body | Analytic volume (mm³) | Native volume (mm³) | STEP readback (mm³) | Fine STL facets |
| --- | ---: | ---: | ---: | ---: |
| Inspection cover | 50,064.270059 | 50,064.270059 | 50,064.270059 | 3,680 |
| Mounting plate | 31,354.513322 | 31,354.513322 | 31,354.513322 | 2,168 |

The spiral centerline length is 64π. Its area is 3 × 64π + π × 1.5². The mixed path area is 4 × (5 + 4π + 18). Both are removed to depth 2. The generator separately checks kernel validity, expected volumes and bounds after STEP transfer. The tests probe the actual material on either side of the groove at 1.49 and 1.51 mm, check both caps, distinguish blind recesses from through holes, and pair the directed edges of the binary STL triangles.

Rebuild in a fresh directory with the existing locked HERO-CAD environment. Generated feature IDs and STEP metadata vary by run. The screenshot is separate from the geometry generator.

```bash
.venv/bin/python tools/build_sketch_foundations_acceptance.py /tmp/hero-inspection-cover
.venv/bin/python -m pytest -q tests/test_sketch_foundations_acceptance.py
```
