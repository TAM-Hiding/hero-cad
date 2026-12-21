# Integration checkpoint for sketch foundations

The December 20 inspection found PRs #51 through #58 open as drafts, with
GitHub reporting clean mergeability against their respective bases. Main
still points to #50 at `b053d529c8cd32d07c5d37d060372b8bb0d85741`.
The ancestral chain recorded below continues through #56 documentation
head `e6eec6edbdf40f9e00cf2362cf5c64ff04da7f0c`, then
[#57](https://github.com/TAM-Hiding/hero-cad/pull/57) at
`8c7fab8c06a01a6e3cee7c92fd9dc9301ab4bf91`
([successful run 356](https://github.com/TAM-Hiding/hero-cad/actions/runs/47735121373)),
then [#58](https://github.com/TAM-Hiding/hero-cad/pull/58).
See [the latest validation record](../VALIDATION.md#pr-58-sketch-foundations)
for the tested #58 revision and [desktop checklist](SKETCH_FOUNDATIONS.md).
The original failing operator model and physical GPU remain unverified.

After operator approval, extend the merge-commit sequence below through
**#56 → #57 → #58**. Keep each parent branch until its child has been retargeted
and the diff and CI checked again. Require the operator's verification of
selection behavior, aperture locations, path edits and exported geometry
before merging this sprint. No earlier branch was changed.

# Stacked PR integration assessment

Inspected on 2026-12-05 (America/Los_Angeles). No branches were merged, rebased,
rewritten or deleted. `main` remains `b053d529c8cd32d07c5d37d060372b8bb0d85741`
(merged manufacturing export PR #50). The current stacks form a verified linear
ancestor chain; `git merge-base --is-ancestor` passed for each consecutive head.

| PR | Current draft head | Base | Latest head CI |
| --- | --- | --- | --- |
| [51](https://github.com/TAM-Hiding/hero-cad/pull/51) | `41dc9a69d76ed5805a5d1787aa2b771b69164cc9` | main | [281: success](https://github.com/TAM-Hiding/hero-cad/actions/runs/46119766920) |
| [52](https://github.com/TAM-Hiding/hero-cad/pull/52) | `4c55361590701e15606c6a8c1736e1f68592d977` | #51 branch | [285: success](https://github.com/TAM-Hiding/hero-cad/actions/runs/46716525479) |
| [53](https://github.com/TAM-Hiding/hero-cad/pull/53) | `3afe371bbd14fd15d55d32177b4cff77d581e7f5` | #52 branch | [296: success](https://github.com/TAM-Hiding/hero-cad/actions/runs/46842957405) |
| [54](https://github.com/TAM-Hiding/hero-cad/pull/54) | `32b8412cceafc2720655dacf0ff39bb68e2947d8` | #53 branch | [307: success](https://github.com/TAM-Hiding/hero-cad/actions/runs/47008374169) |
| [55](https://github.com/TAM-Hiding/hero-cad/pull/55) | `4eae246a2cfcaccaa7751e21f83599dba5f53d1d` | #54 branch | [314: success](https://github.com/TAM-Hiding/hero-cad/actions/runs/47497676905) |
| [56](https://github.com/TAM-Hiding/hero-cad/pull/56) | `1b80559f535804820c7c5c9ceee4b4f2326e6576` (verified test candidate; completion commit changes docs only) | #55 branch | [322: success, both platforms](https://github.com/TAM-Hiding/hero-cad/actions/runs/47612712662) |

All six inspected PRs remain draft/open, unmerged, and GitHub reports each
mergeable against its current base. The API lists no submitted GitHub reviews;
independent engineering reviews are recorded in the PR descriptions/validation
documents, not misrepresented as formal GitHub approvals. Final head CI statuses
above were fetched, rather than inferred from historical descriptions.

## Verification and acceptance boundaries

Documented source candidates and complete Ubuntu matrix counts are: #51
`f891e0f...` (1,126 each), #52 `fa462bff...` (1,206), #53 `453a7e8...` (1,287),
#54 `875f511...` (1,437), and #55 `8893c24...` (1,599). Later documentation-only
heads also have successful CI, including run 314 at the exact #55 baseline.
The current sprint adds consolidated verification, rather than rerunning every
older branch independently. Earlier warnings and corrected failures remain in
their original reports; they are not erased by this assessment.

PR #56's immutable final test candidate passes **1,702 tests on Ubuntu 22.04 and
1,702 on Ubuntu 24.04**, with 291 upstream deprecation warnings per job, no failures
and no skipped tests. The completion commit only updates documentation; application
source, tests, tools and acceptance artifacts remain identical to that candidate.

Operator-confirmed acceptance includes #51 exact references, configurable symbols
and the ghosting correction; recent interactive extrusion/cutting, custom Tool
Island layouts and multi-body visibility have also been used successfully.
This does not establish exhaustive acceptance of #54/#55. Adaptive popups, full
Move/Rotate/Saved Positions coverage, all context appearance permutations and the
new inference/selection/grid behavior still need the consolidated desktop checklist.
No access to the operator's detailed local lathe file was assumed.

## Recommended integration sequence after operator approval

1. Confirm the operator-tested checkout corresponds to the intended final sprint
   candidate and its green complete CI. Resolve any invalid geometry, data loss,
   wrong manufacturing export or broken primary interaction before integration.
2. Use **merge commits**, preserving existing ancestry, in order #51 → #52 → #53
   → #54 → #55 → core-interaction sprint. Avoid squash/rebase-merging this stack:
   downstream histories already contain the exact earlier commits.
3. After each earlier PR is integrated, retarget only its next PR to `main` and
   inspect the resulting diff. Because the previous head is an ancestor, earlier
   implementations should disappear from the next diff. Retarget/recheck CI on
   the actual merge candidate; do not blindly trust stale `mergeable` metadata.
4. Keep the remaining branches intact through verification. If `main` changes in
   parallel, assess the actual overlap before integrating; the clean linear state
   inspected here does not predict future conflicts.
5. After the final merge, perform one clean locked installation/full regression on
   resulting `main`, reopen a pre-sprint and the new native artifact, and export
   a known body. Publish one documented baseline before beginning constraints.

No known current text conflict follows from this linear ancestry. Shared hotspots
for future work are viewport input, sketch acquisition, presentation/preferences,
and MainWindow action lifecycle. The recommended sequence is a concrete plan,
not authorization or a command that has been executed.

Independent body duplication, advanced cycling, curved-grid acquisition and
performance optimization are documented scope limitations. They need not block
accepted functionality. Any unresolved review defect, failed corrected complete
suite, incorrect commit identity, or operator-observed manufacturing/data-integrity
failure is an integration blocker. Physical grid/High Vis/interaction checks remain
acceptance work, not completed verification.
