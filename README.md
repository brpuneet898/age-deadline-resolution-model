# D1 M0 Age–Deadline Resolution — gate-repair v1.0.0

**REVISE for final D1 acceptance; CONDITIONAL GO for bounded corrections and verification only. New pilot awaits PI approval; 432 × 500 full study HOLD.** Synthetic/open only; no confidential FedEx data, global Whittle indexability, or joint heuristic optimality claim.

## First checkpoint and active source

Read [D1_GATE_CROSSWALK.md](D1_GATE_CROSSWALK.md) for the factor/comparator crosswalk, missing original charter details, explicit proposals, proof/evidence scope, and pilot/precision plan. The primary grid has the exact email-confirmed counts and slack/cost/capacity levels, but specific hazard formulas, response scales, initial ages, FCFS and comparator conventions are proposed, not frozen. Stress tests are separate proposed designs.

The active code is `d1_gate.py`, `d1_gate_policies.py`, `configs/d1_gate_v1.json`, and `tests/test_gate_repair.py`; the M0 and capacity solvers and independent joint oracle are reused unchanged. The old `scenario_grid.py`, `configs/experiment.json`, `policies.py`, `analysis.py` and historical results preserve the November illustrative run; they are **not** the new design. The old simulation CLI is disabled and its direct function restricted to the original 3-rep unit-test fixture outside the repository. `run_all.ps1` and `run_corrections.py` now execute bounded verification only. The original [proof scope](theory/proof_scope.md) and [historical index](evidence/correction_index.md) are retained unchanged; their claims about former entry points are historical.

## Steps (Python 3.10+, standard library, Windows PowerShell)

1. Submit the crosswalk as the first checkpoint, before expanding implementation. Review/stage the repair source in a branch; commit source before executing the commands below. Changes to design require re-versioning and review, not editing results or bypassing validation.
2. `python d1_gate.py plan` — generates `results/d1_gate_v1/plan.json`; enumerates 432 configurations and seeds, no trajectories. Share plan hash and source commit with PI.
3. `python d1_gate.py verify` — old suite plus new tests, single-job enumeration, old independent joint oracle checks, corrected comparator joint checks, numerical score audit. No new pilot. Generates `evidence/d1_gate_v1/verification_manifest.json` and a timestamped evidence directory. `powershell -ExecutionPolicy Bypass -File .\run_all.ps1` is equivalent to verify. No historical files overwritten.
4. Commit plan and generated verification evidence separately. Obtain explicit PI approval of frozen pilot plan before execution. Only then create an approval JSON containing actual reviewer/date/reference, exact plan SHA-256, exact source commit, decision `APPROVE_BOUNDED_PILOT`, and `full_study_authorized:false`. The local file records approval, it does not grant or authenticate it. `python d1_gate.py pilot --approval <path>` checks plan, source, verification hashes, approval and bounds. No automatic full-study escalation. Do not create a false approval or run the pilot now.
5. After approved pilot, review `results/d1_gate_v1/approved_pilot/manifest.json`, `raw.csv`, `paired_differences.csv`, `paired_report.json` with PI; commit evidence separately. A partial/failed run is not completion; no repeat without authorization. PI decides subsequent release.

## Historical versus new evidence

Existing logs report 25 tests, 576 single-job comparisons and 85 joint-oracle comparisons; PI explicitly did not rerun them. Historical evidence/source commits: `d012445f41b9bfdbb8cb3a6bc187e8a8b872c71c` and `e2b806e4ba49363ad2d39660da0f19839cfceb45`. New manifest records actual local commands, test count, source and output hashes, environment, timestamps, errors and negative examples. No claim of independent PI rerun or final acceptance. The unrestricted negative-charge example and exact 59 vs heuristic 66.5 case remain. Historical schedule dates are not retrospective completion claims. Formal theorem/assumption appendix, subsidy disposition, comparator exclusions, pilot freeze and scientific acceptance remain PI responsibilities.
