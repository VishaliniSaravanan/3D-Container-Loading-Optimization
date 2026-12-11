# Brief Traceability: Requirements, Verification, and Audited Gap Fixes

Status legend: **DONE** = implemented, executed, and verified in CSVs / **`94 passed in 11.59s`** (`pytest -q`).

## Section 2 Objectives
| # | Requirement | Where | Status |
| :--- | :--- | :--- | :---: |
| 1 | Model container and packages (`L, W, H`, weight) | [src/day1_referee.py](../src/day1_referee.py) (`Package`, `Placement`) | DONE |
| 2 | Feasible placements incl. permitted 90-degree rotations | `Package.orientations()`, `generate_candidates` | DONE |
| 3 | Classical baseline (FFD / BFD) | [src/day2_strong_baseline.py](../src/day2_strong_baseline.py), `ffd_baseline()` in [src/day3_hybrid.py](../src/day3_hybrid.py) | DONE |
| 4 | Hybrid: candidates → QUBO → SA/simulator → classical repair | [src/day3_hybrid.py](../src/day3_hybrid.py) | DONE |
| 5 | Same cases, report utilisation, packed count, runtime, violations | [outputs/day4/comparison_table.md](../outputs/day4/comparison_table.md) | DONE |
| 6 | 3D visualisation + concise report | [src/visualize_3d.py](../src/visualize_3d.py), `outputs/day4/dashboard_*.html`, [DAY5_REPORT.md](DAY5_REPORT.md) | DONE |

## Section 5 Algorithm Design
| Requirement | Where | Status |
| :--- | :--- | :---: |
| Baseline sorts by decreasing volume or longest edge, deterministic placement | `ORDERS`, `RULES`, `ffd_baseline` | DONE |
| Limited set of feasible candidates, one binary variable each | `generate_candidates`, `Candidate` | DONE |
| QUBO with two distinct penalty weights (`lam_assign`, `lam_overlap`) | `build_qubo(lam_assign, lam_overlap)`; `test_two_penalty_weights_are_separate` | DONE |
| Variables and penalties documented | [src/day3_hybrid.py](../src/day3_hybrid.py), [DAY3_REPORT.md](DAY3_REPORT.md), [DAY5_REPORT.md](DAY5_REPORT.md), [DECISIONS.md](../DECISIONS.md) | DONE |
| Solved by SA or simulator, modular backend | `make_sampler()` (`sa`, `pimc`, `tabu`, `steepest`, `random`) | DONE |
| Decode + classical repair; validator is the authority | `repair()`, `validate()` assertion every run | DONE |

## Section 6 Metrics & Acceptance Criteria
| Metric | Where | Status |
| :--- | :--- | :---: |
| Feasibility: zero boundary or overlap violations in final output | `final_violations` column (`0` across all runs), `validate()` | DONE |
| Capacity: packed volume / container volume × 100 | `utilisation_pct` everywhere | DONE |
| Packing result: count and total volume | `packed`, `packed_volume_cm3` | DONE |
| Runtime, solver time separated where possible | `StageTimer` (`candidates`, `qubo_build`, `solver`, `repair`, `validate`) | DONE |
| Repeatability: ≥ 5 runs of every stochastic method, mean/best/seed | `results_day3_runs.csv`, `outputs/day4/results_runs.csv` (seeds `1–5`) | DONE |
| Comparison: explains if hybrid improves quality, runtime, or neither | [DAY4_REPORT.md](DAY4_REPORT.md), [DAY5_REPORT.md](DAY5_REPORT.md) | DONE |

## Final Deliverables
| D | Deliverable | Where | Status |
| :--- | :--- | :--- | :---: |
| D1 | Source code | [src/](../src/) + [tests/](../tests/) | DONE |
| D2 | Test dataset (`≥ 10` pkgs, dims, weight, rotation) | [datasets/](../datasets/README_datasets.json) | DONE |
| D3 | 3D visualisation incl. IDs & unused space | `outputs/day{2,3}/**/*.{html,png}`, `outputs/day4/dashboard_*.html` | DONE |
| D4 | Results comparison table | [outputs/day4/comparison_table.md](../outputs/day4/comparison_table.md), `comparison_bar.png` | DONE |
| D5 | Concise `4–6` page technical report | [DAY5_REPORT.md](DAY5_REPORT.md), [src/export_deliverables.py](../src/export_deliverables.py) (`DAY5_REPORT.pdf`), [src/make_report.py](../src/make_report.py) | DONE |
| D6 | `5–10` minute demo & slides | Script inside [DAY5_REPORT.md](DAY5_REPORT.md), `dashboard_*.html`, [src/export_deliverables.py](../src/export_deliverables.py) (`presentation.pptx`) | DONE |
| D7 | README with setup, dependencies, run commands, limitations | [README.md](../README.md), [requirements.txt](../requirements.txt) | DONE |

## Audit Gaps Closed Across Days 3–4
| Gap Found | How I Fixed It |
| :--- | :--- |
| Brief shows two penalty weights, but initial Day 3 used one shared `lam` | Split into `lam_assign` & `lam_overlap` (`--lam-assign`, `--lam-overlap`), tested & swept |
| Greedy equal-time baseline used a single seed (`seed=42`) | Replaced with `greedy_equal_time_multi` across 5 seeds (`1–5`) matching hybrid |
| Equal-time budget gave greedy `5×` hybrid time instead of `1×` | Budgeted each greedy seed to **mean per-run hybrid time** |
| CP-SAT over candidate pool printed "ceiling" even on `FEASIBLE` timeouts | Ceiling claimed only when `proven == OPTIMAL`; otherwise reports `bound_cm3` |
| Weight constraint had only linear pricing, not slack-bit encoding | Added `slack_coefficients` + `--weight-mode slack`; `day4 sweep` proved sparse `price` outperforms quadratic `slack` |
| Only aggregated CSV rows existed | Added `results_day3_runs.csv` and `outputs/day4/results_runs.csv` (1 row per seed) |
| HTML export exceptions passed silently | Prints an explicit warning if interactive HTML generation fails |
| No physical support measurement for stacked boxes | Added `support_fraction()`, `min_support`, `layout_kpis()`, `day4 support`, `day4 dashboard` |
| Sampler runtime could exceed wall-clock budgets on slow backends (`pimc`) | `cmd_samplers` calibrates reads per call and logs measured `elapsed_s` |
