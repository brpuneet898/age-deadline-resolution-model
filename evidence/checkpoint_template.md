# D1 checkpoint template (actual execution dates only)

Scheduled dates per PI: 8, 15, 22, 29, 30 November 2026. These are not asserted to be completed.

- Actual date/time and timezone: **fill from run_manifest.json / local timezone**
- Reviewed base: `3fba089bde852ed123167c30d4b4e40285caed01`
- Source commit and evidence commit: **fill from git**
- Python/OS, git status, commands, hashes: `run_manifest.json`
- Tests / single-job enumeration: `tests.log`, `verification.json`
- P1–P4 correction checks: `corrections_verification.json`, `corrections_stdout.log`
- Benchmarks: `../results/capacity_benchmark.json`, `_n2.json`, `_n4.json`
- Analytic counterexample: `../results/negative_charge_counterexample.json`
- Prior outputs: `SUPERSEDED.md`, `superseded/` (historical, not current verification)
- Debugging pilot: `../results/pilot.csv`, `pilot.manifest.json`, `pilot_analysis.json`
- Theorem scope: `../theory/proof_scope.md`; **awaiting PI mathematical validation**
- Decision: **CONDITIONAL GO for debugging only**; charter design and pilot freeze pending.
- Public-release check: inspect source, data, config and logs; synthetic/open only.
