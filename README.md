# D1 M0 Age–Deadline Resolution: synthetic research implementation

**Status: CONDITIONAL GO for debugging and verification only.** No confidential data. This correction package is based on the reviewed commit [`3fba089b`](https://github.com/brpuneet898/age-deadline-resolution-model/commit/3fba089bde852ed123167c30d4b4e40285caed01). It does not certify final D1, Whittle indexability, joint heuristic optimality, or transportation effectiveness.

## Run the bounded verification (Python 3.10+; standard library only)

From the repository root, in Windows PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_all.ps1
```

Or on any OS: `python run_corrections.py`. The runner first archives previous generated evidence to `evidence/superseded/<UTC timestamp>/`, with a `SUPERSEDED.json` marker. It then executes all tests, single-job and independent joint verification, the analytic counterexample, N=2/3/4 benchmarks, the repaired smoke test, the exact prior pilot configuration (5 illustrative cells, 10 reps, N=3), paired analysis and figures. It stops on any nonzero exit. See [the evidence index](evidence/correction_index.md), [run manifest](evidence/run_manifest.json), and [superseded-output policy](evidence/SUPERSEDED.md). Generated links exist after a run.

## P1: critical-cost heuristic

`m0.py::critical_cost` estimates the break-even TOTAL effective activation cost `k=c+lambda`, not a net marginal value. `policies.py::critical_excess` ranks by positive `k_crit-c`. It additionally compares the isolated Bellman Q-values at actual base cost to enforce strict active admission and passive ties, avoiding bisection roundoff at the root. If a strictly active state has a nonpositive estimated excess solely near the numerical boundary, the implementation uses a one-ULP positive fallback. Equal positive scores break by ascending job ID. At most B eligible jobs are selected; leaving slots idle is allowed. This is a **heuristic**, not an optimal index theorem.

## Mathematical scope

See [theorem-status/proof notes](theory/proof_scope.md). Restricted positive-effective-cost passive-set nesting is supported by the finite-horizon argument and numerical checks, with final wording **awaiting PI mathematical validation**. The `k=0` endpoint and unresolved-only passive subsidy are treated separately. The global real-charge counterexample is retained; unrestricted nesting is false in general. Tests are not proofs.

## Study gate

`scenario_grid.py` contains 432 illustrative combinations, not an approved D0 factor table. `simulation.py` permits bounded debugging only (max 12 scenarios and 50 reps), including direct Python calls. **Do not execute the 432 × 500 run.** The original five-cell pilot is regenerated solely for reproducibility; it is not a comprehensive factor pilot. Before the study: reconcile charter factors and exact levels, freeze corrected policy, agree pilot design and replication precision, and obtain PI approval. Change the execution guard only in a separately reviewed commit.

## File map

- `m0.py`, `capacity_dp.py`: single-job Bellman recursion and production joint capacity DP (unchanged).
- `policies.py`: corrected heuristic and comparator rules.
- `joint_oracle.py`: independent joint action/outcome enumeration using unresolved masks and node-based deadline costs.
- `verify.py`: 576 single-job DP/enumeration checks, not a joint oracle.
- `verify_corrections.py`, `tests/test_corrections.py`: P1 regression, restricted-charge numerical boundaries, negative-charge counterexample, joint oracle and feasibility, study gate.
- `benchmark_capacity.py`, `counterexample_search.py`: small-N comparisons and structural diagnostics.
- `experiment.py`: fixed-seed single-job smoke test with current API.
- `scenario_grid.py`, `simulation.py`, `analysis.py`, `figures.py`: synthetic debugging pilot, paired differences and figures.
- `run_corrections.py`, `run_all.ps1`: fail-fast reproducibility workflow.
- `theory/`, `evidence/`: proof-status ledger, audit links, generated logs and historical superseded evidence.

## Reproducibility and release

Commit the correction source first; run the workflow on that commit; then commit generated evidence separately. The run manifest contains the source commit, pre-run git status, Python/OS, actual UTC timestamps, commands, source and output SHA-256 hashes. If run outside a Git working tree, the commit is unavailable and must not be invented. Historical evidence is explicitly superseded, not retrospectively validated. Review all files for confidential information before publishing. Keep checkpoint dates factual; 8, 15, 22, 29 and 30 November are scheduled dates, not evidence of completion.
