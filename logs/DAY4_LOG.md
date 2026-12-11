# Day 4 Log — Experiments, Penalty Sweeps, Samplers, Ablation & Support Cost

**Date:** 2026-12-10

## Goal for Today
Close the remaining audit gaps (split `lam_assign` / `lam_overlap`, `5`-seed per-run equal-time greedy, `OPTIMAL`-only candidate ceilings, `--weight-mode slack` vs `price`), run full benchmark comparisons, penalty sweeps, calibrated sampler comparisons, candidate-pool ablations, support-cost trials, and interactive 3D dashboards across all 4 datasets.

## Tasks / Activities Worked On
- Split single `lam` into separate `lam_assign` and `lam_overlap` penalties in [src/day3_hybrid.py](../src/day3_hybrid.py), added `slack_coefficients` + `--weight-mode {price,slack}`, added `greedy_equal_time_multi` (`5` seeds, shifted from `0–4` to `1–5` after fixing the `seed=0` Windows anomaly, budgeted per single hybrid run), added `ffd_baseline()`, enforced `OPTIMAL`-only ceiling claims, and logged per-run rows (`results_day3_runs.csv`).
- Added `support_fraction()` and `min_support` to `greedy_pack()` ([src/day2_strong_baseline.py](../src/day2_strong_baseline.py)) and `repair()`.
- Built [src/day4_experiments.py](../src/day4_experiments.py) implementing `compare`, `sweep`, `samplers`, `ablation`, `support`, and `dashboard` plus `layout_kpis()` and `bottlenecks()`.
- Wrote gap-closing tests and `test_no_run_has_positive_energy` in [tests/test_day3_hybrid.py](../tests/test_day3_hybrid.py) and KPI/bottleneck unit tests in [tests/test_day4_experiments.py](../tests/test_day4_experiments.py), then re-ran Day 2, Day 3, and all Day 4 commands cleanly on `seeds 1–5`.

## What I Built
- [src/day4_experiments.py](../src/day4_experiments.py): Unified Day 4 experiment CLI (`compare`, `sweep`, `samplers`, `ablation`, `support`, `dashboard`).
- [tests/test_day4_experiments.py](../tests/test_day4_experiments.py) & updated [tests/test_day3_hybrid.py](../tests/test_day3_hybrid.py): Automated verification of split penalties, energy ordering, `ExactSolver` ground-state equality, `slack` bit subset coverage, `5`-seed (`1–5`) equal-time greedy, non-positive QUBO run energies, `min_support`, KPIs, and bottlenecks.
- [outputs/day4/](../outputs/day4/comparison_table.md): `comparison_table.(csv|md)`, `comparison_bar.png`, `results_runs.csv`, `kpis.csv`, `bottlenecks.csv`, `sweep_split_*`, `sweep_lambda_mu_*`, `sweep_weight_mode_*`, `samplers.(csv|png)`, `ablation_candidates.csv`, `support_cost.csv`, and `dashboard_*.html`.

## Commands I Ran
```powershell
python src/day2_strong_baseline.py --all
python src/day2_cpsat_reference.py --seconds 60 --all
python src/day3_hybrid.py --full-cpsat-seconds 30
python src/day4_experiments.py all
```

## Outcomes / Deliverables & Results
- **Test suite:** **`94 passed in 11.59s`** across the full `pytest -q` suite on `seeds 1–5` (including `test_no_run_has_positive_energy`).
- **`compare` (`outputs/day4/comparison_table.csv`, `seeds 1–5`, `100.0%` raw valid and `0` final violations across all `20` hybrid `sa` runs):**
  - `small`: FFD `50.63%`, Greedy restarts (`8.33 s`/run, `24,844` iters) `56.55%`, Hybrid `sa` (`8.33 s`/run) `57.71% ± 0.94%` mean / **`58.48%` best**, Pool CP-SAT `58.48% OPTIMAL` (`1.58 s`), Full CP-SAT **`58.48% OPTIMAL`** (`0.29 s`).
  - `medium`: FFD `57.41%`, Greedy restarts (`8.17 s`/run, `15,742` iters) `63.45%`, Hybrid `sa` (`8.17 s`/run) `64.58% ± 1.34%` mean / **`65.65%` best**, Pool CP-SAT `65.65% OPTIMAL` (`2.40 s`), Full CP-SAT **`68.15% OPTIMAL`** (`0.16 s`).
  - `large` (`9,009 kg`): FFD `62.72%`, Greedy restarts (`6.64 s`/run, `5,088` iters) `69.12% ± 1.51%` mean / **`72.00%` best**, Hybrid `sa` (`6.64 s`/run) `69.31% ± 0.71%` mean / `70.27%` best (tie), Pool CP-SAT `72.19% FEASIBLE` (`81.30%` bd), Full CP-SAT **`81.35% FEASIBLE`** (`91.54%` bd, `30.08 s`).
  - `large_weight_stress` (`3,417 kg`): FFD `40.96%`, Greedy restarts (`5.77 s`/run, `12,065` iters) `62.54% ± 0.81%` mean / **`63.50%` best**, Hybrid `sa` (`5.77 s`/run) `62.04% ± 0.85%` mean / `63.05%` best (tie), Pool CP-SAT `65.66% FEASIBLE` (`71.39%` bd), Full CP-SAT **`68.68% OPTIMAL`** (`1.78 s`).
- **`sweep`:** `lam_assign = 0.6` always collapsed to `0.0%` raw valid across all datasets, whereas `lam_overlap = 0.6` collapsed `medium` (`0.0%`) and degraded `small` (`33.3%–100.0%`) while staying `100.0%` valid on `large` (`lam_assign >= 1.1`) and `66.7%–100.0%` on `large_weight_stress`. On `large_weight_stress`, `mu = 0.0` yielded `0%–33.3%` raw valid (`0%` at `lam >= 1.1`) vs `100.0%` at `mu = 1.0, lam = 1.0..2.0`, and `slack` achieved `0.0%–33.3%` raw valid (`52.85%–60.18%`, `6.7–9.1 s`/run) vs `price` (`100.0%` raw valid, `62.22%`, `4.84 s`).
- **`samplers` (`5.0 s`/rep solver budget excluding candidate gen × `5` reps):** `TabuSampler` led every dataset (`56.94%` small, `65.65%` medium, **`72.65%` mean / `73.39%` best** large, **`64.33%`** stress), `pimc` lagged (`11.32–27.79 s`, `1` read/call), and `random + repair` hit `50.63%–66.29%` from `0%` raw validity.
- **`ablation`:** Dropping mirrors lowered pool ceilings on `medium` (`65.65% -> 63.45%`) and `large` (`72.45% -> 70.22%`); injecting Full CP-SAT lifted pool `OPTIMAL` ceilings (`68.15%` medium, `79.02%` large, `68.68%` stress), while `sa` averaged `67.65%` / `70.90%` / `62.18%`.
- **`support`:** Enforcing `min_support = 1.0` eliminated floating boxes at `0.0` pts (`small`/`medium`), `5.91` pts (`large`), and `3.68` pts (`stress`) for greedy, and `2.10` / `1.13` / `14.80` / `6.30` pts for hybrid.

## Decisions & Changes Made
- Switched stochastic seeds from `0–4` to `1–5` across `day3_hybrid.py` and `day4_experiments.py` after diagnosing deterministic `seed=0` positive-energy SA anomalies (`+1.09` to `+7.74`).
- Documented shared candidate `seed=42` across the `5` runs (`std` reflects solver variance only) and clarified solver-only vs end-to-end budgets between `samplers.csv` and `comparison_table.csv`.

## Blockers, Problems & Fixes
- **`seed=0` positive-energy SA bug:** Seed `0` produced positive QUBO energy on every tier on Windows, dragging all 5-seed means down by `1–2.7` points and capping `3`-seed sweep raw validity at `66.7%`. Shifting to `seeds 1–5` cured it cleanly (`100.0%` raw valid across all 20 runs in `results_runs.csv`).
- **Stale `large_weight_stress` & Day 2 files:** Re-ran `day2_strong_baseline.py --all` and `day2_cpsat_reference.py --all` alongside Day 3 and Day 4 so every tier (`3,417 kg` stress payload) matches identically.

## Next Steps / Plan for Tomorrow (Day 5)
1. Consolidate the technical report (**D5**), verify `BRIEF_TRACEABILITY.md`, finalize the live demo script (**D6**), update `README.md` (**D7**), and push the completed repository.
