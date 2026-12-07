# Edge treatment reliability audit

The operator reported a 14-edge perimeter that failed with two distances set to 0.01 mm. The previous diagnostic checked 12 edges individually and reported eight failures. That count does not establish eight native construction failures. A tangent segment can require a larger native contour before the builder can run. The original model was unavailable for this audit.

## From selection to saved geometry

| Stage | Implementation and acceptance boundary |
| --- | --- |
| Viewport and ownership | The viewport returns native topology from the current display. Document.edge_references checks each selected edge against active solid bodies using IsSame. Mixed owners, stale edges and duplicate witnesses cannot start a treatment. |
| Edge references | chamfers.edge_reference records exact supported line, circle or arc geometry and adjacent-face ancestry. resolve_edges requires a unique current match. Existing semantic box-edge matching is limited to eligible primitive references. |
| Adjacent faces | treatment_lineage fills missing face ancestry only for uniquely distinguishable evaluated support and trim. Native seam, pole and unsupported curve checks occur before treatment. An ambiguous reference face can prevent asymmetric treatment even when equal mode is eligible. |
| Numerical intent | ChamferParameters validates mode-specific distances, angle and one reference per asymmetric edge. Canonical ordering reorders edge/face pairs together. Flip exchanges the adjacent faces. FilletParameters validates the radius. |
| Contour and kernel | The native builder determines tangent propagation. Equal setback uses Add(d, edge), two unequal setbacks use Add(a, b, edge, face), distance and angle uses AddDA(a, radians, edge, face), and constant fillet uses Add(r, edge). Each native contour receives its parameters once. |
| Construction and validation | The requested edge set must cover every native contour member before Build. Closed-solid checks run on the native result. Diagnostics can inspect proposed expansion or smaller dimensions without publishing either. |
| History | propagate carries native Modified/Generated ancestry forward. A generated bevel or round face receives a feature reference when the input witness identifies it uniquely. Feature definitions retain the original mode, dimensions and face choices for regeneration. |
| Preview, apply and cancel | OperationPanel.preview builds on a document candidate. Apply checks that its baseline still matches, prepares display data and publishes the candidate. Cancel discards temporary geometry. A rejected build cannot become a committed feature through Apply. |

## Physical workstation acceptance

Use a copy of the original model if available. Record the HERO revision and the exact selected boundary, A/B values, Flip setting and reference face for each result.

1. Reacquire the 14-edge loop and try the original unequal setbacks, followed by 0.01 × 0.01 mm. Open **Diagnose selection**. Inspect the combined outcome, required tangent members, separately evaluated contours and any unchecked members. Select diagnostic entries and verify their highlights on the actual part.
2. On an asymmetric bevel that succeeds, measure both setbacks in a section normal to the edge. Flip and measure again. Repeat on a concave edge and on a mixed straight/arc perimeter. Save, reopen and edit the dimension through history.
3. Where a contour extends beyond the selection, inspect the highlighted additions. Cancel once, then explicitly accept them in a second run. Confirm that only the reviewed geometry changes.
4. On a failing selection, test smaller settings from the diagnostic report. Verify the dimensions in the operation panel, body name, visibility, Saved Positions and history survive cancel. Save and reopen, then compare STEP/STL output with the pre-operation model.
5. Repeat the combined failure and cancellation with Fillet. Inspect highlight visibility and responsiveness on the physical NVIDIA desktop.

## Findings and boundaries

- **Split supporting faces.** Three fused rectangular blocks retain three collinear edge segments. The original asymmetric orientation check required a single native face along one entire side. Both sides can consist of distinct faces after a Boolean operation. The corrected check follows native face adjacency across each joint, rejects inconsistent side assignments and keeps the chosen A/B setbacks across the contour.
- **Equal-valued Two Distances.** Native equal-distance and two-distance overloads returned different transitions on a six-edge contour even at 0.5 × 0.5 mm. HERO now uses the symmetric overload when A and B are exactly equal while retaining the mode, orientation and Flip for future editing. Distinct values continue to use the face-aware two-distance overload.
- **Valid treatments with negligible net volume change.** On an L-shaped prism, one convex and one concave edge of equal length lose and gain equal amounts. Open CASCADE returns one valid solid with 24 edges in place of 18 for both the 1 mm chamfer and the R1 fillet. The previous relative volume threshold also rejected a 0.01 mm rim bevel on a small bore in a large block. When the volume difference is below that threshold, HERO now verifies replacement of each selected edge and a newly generated positive-area face in the result. Single-solid and topology validation still apply.
- **Contour diagnostics.** A single selected edge may belong to a larger tangent contour. The original diagnostic caught the explicit-expansion rejection as an individual failure. See the edge and contour rows in the operation's diagnosis for each tested unit. A proposed expansion still requires explicit acceptance before commitment.
- **Native construction boundary.** A generic 14-edge outline with a 0.012 mm-wide rounded tab reproduces the 0.01 × 0.01 mm combined failure directly in Open CASCADE. Another 14-edge outline succeeds at the same settings. Small absolute dimensions alone do not identify the cause. On a mixed curved outline, reversing the unequal distances also changes which constructions succeed.
- **Native alternative rejected.** Registering an edge first and setting its distance and angle afterward produced a valid solid with exchanged setbacks in a measured right-angle case. HERO retains the direct face-aware AddDA overload. Valid topology alone cannot verify orientation.
- **Unsupported and unresolved cases.** Elliptical and freeform edges, seams without two distinct support faces, collapsed poles and ambiguous references remain outside eligible mechanical edge treatments. A failure to construct a particular contour in the tested kernel leaves other geometric constructions an open question.

See the [400-case native comparison](edge-matrix/README.md) for reproducible fixture definitions and individual outcomes.
