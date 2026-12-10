# Day 4 Log — Experiments, Penalty Sweeps, Samplers, Ablation & Support Cost

**Date:** 2026-12-10

## Goal for Today
Close the remaining audit gaps (split `lam_assign` / `lam_overlap`, `5`-seed per-run equal-time greedy, `OPTIMAL`-only candidate ceilings, `--weight-mode slack` vs `price`), run full benchmark comparisons, penalty sweeps, calibrated sampler comparisons, candidate-pool ablations, support-cost trials, and interactive 3D dashboards across all 4 datasets.

## Tasks / Activities Worked On
- Split single `lam` into separate `lam_assign` and `lam_overlap` penalties in [src/day3_hybrid.py](../src/day3_hybrid.py), added `slack_coefficients` + `--weight-mode {price,slack}`, added `greedy_equal_time_multi` (`5` seeds matching `0–4`, budgeted per single hybrid run), added `ffd_baseline()`, enforced `OPTIMAL`-only ceiling claims, and logged per-run rows (`results_day3_runs.csv`).
- Added `support_fraction()` and `min_support` to `greedy_pack()` ([src/day2_strong_baseline.py](../src/day2_strong_baseline.py)) and `repair()`.
- Built [src/day4_experiments.py](../src/day4_experiments.py) implementing `compare`, `sweep`, `samplers`, `ablation`, `support`, and `dashboard` plus `layout_kpis()` and `bottlenecks()`.
- Wrote gap-closing unit tests in [tests/test_day3_hybrid.py](../tests/test_day3_hybrid.py) and KPI/bottleneck unit tests in [tests/test_day4_experiments.py](../tests/test_day4_experiments.py), verified smoke execution via `all --quick`, then ran the full non-`--quick` suite and re-verified `pytest -q`.

## What I Built
- [src/day4_experiments.py](../src/day4_experiments.py): Unified Day 4 experiment CLI (`compare`, `sweep`, `samplers`, `ablation`, `support`, `dashboard`).
- [tests/test_day4_experiments.py](../tests/test_day4_experiments.py) & updated [tests/test_day3_hybrid.py](../tests/test_day3_hybrid.py): Automated verification of split penalties, energy ordering, `ExactSolver` ground-state equality, `slack` bit subset coverage, `5`-seed equal-time greedy, `min_support`, KPIs, and bottlenecks.
- [outputs/day4/](../outputs/day4/comparison_table.md): `comparison_table.(csv|md)`, `comparison_bar.png`, `results_runs.csv`, `kpis.csv`, `bottlenecks.csv`, `sweep_split_*`, `sweep_lambda_mu_*`, `sweep_weight_mode_*`, `samplers.(csv|png)`, `ablation_candidates.csv`, `support_cost.csv`, and `dashboard_*.html`.

## Commands I Ran
```powershell
pytest -q
python src/day4_experiments.py all --quick
python src/day3_hybrid.py --full-cpsat-seconds 30
python src/day4_experiments.py compare
python src/day4_experiments.py sweep
python src/day4_experiments.py samplers
python src/day4_experiments.py ablation
python src/day4_experiments.py support
python src/day4_experiments.py dashboard
pytest -q
```

## Outcomes / Deliverables & Results
- **Test suite:** `93 passed in 11.26s` pre-experiment and **`93 passed in 7.91s`** after all Day 4 runs.
- **`compare` (`outputs/day4/comparison_table.csv`, 5 seeds each for stochastic methods):**
  - `small`: FFD `50.63%`, Greedy restarts (`8.90 s`/run, `32,976` iters) `56.55%`, Hybrid `sa` (`8.90 s`/run) `56.63%` mean / **`58.48%` best**, Pool CP-SAT `58.48% OPTIMAL`, Full CP-SAT **`58.48% OPTIMAL`** (`0.21 s`).
  - `medium`: FFD `57.41%`, Greedy restarts (`7.21 s`/run, `16,963` iters) `63.45%`, Hybrid `sa` (`7.21 s`/run) `63.88%` mean / **`65.65%` best**, Pool CP-SAT `65.65% OPTIMAL`, Full CP-SAT **`68.15% OPTIMAL`** (`0.12 s`).
  - `large`: FFD `62.72%`, Greedy restarts (`6.03 s`/run, `5,486` iters) `69.71%` mean / `72.00%` best, Hybrid `sa` (`6.03 s`/run) `66.97%` mean / `70.27%` best, Pool CP-SAT `71.81% FEASIBLE` (`79.14%` bound), Full CP-SAT **`81.19% FEASIBLE`** (`91.54%` bound, `30.03 s`).
  - `large_weight_stress` (`3,417 kg` payload): FFD `40.96%`, Greedy restarts (`5.48 s`/run, `13,299` iters) `62.56%` mean / `63.50%` best, Hybrid `sa` (`5.48 s`/run) `59.74%` mean / `63.05%` best, Pool CP-SAT `65.66% FEASIBLE` (`71.33%` bound), Full CP-SAT **`68.68% OPTIMAL`** (`0.94 s`).
- **`sweep`:** Any $\lambda \le 0.8$ (or $\lambda_{\text{assign}} = 0.6$) yielded `0%` raw validity; on `large_weight_stress`, `mu = 0.0` yielded `0%` raw valid across all $\lambda \in [0.5, 8.0]$, while `slack` mode achieved at most `33.3%` raw valid (`60.75%` at `lam_weight=10`, dropping to `52.31%` at `1000`).
- **`samplers` (`5.0 s`/rep × `5` reps):** `TabuSampler` outperformed `sa`, `pimc`, `steepest`, and `random` on **every dataset** (`57.71%` small, `65.65%` medium, **`72.65%` mean / `73.39%` best** on `large`, and **`64.33%`** on `large_weight_stress` — beating `sa` AND beating the `greedy_equal_time` mean on all 4 sets!). Meanwhile `random + repair` still scored `55.36%`–`66.02%` despite `0%` raw validity, isolating how much `repair()` + backfill helps weak samples.
- **`ablation`:** Removing mirror variants hurt `medium` (`65.65% -> 63.45%`) and `large` (`73.01% -> 70.22%`); injecting Full CP-SAT layouts lifted pool optima (`68.15%` medium, `81.35%` large, `68.68%` stress), yet `sa` still averaged `60.01%` / `67.17%` / `61.10%` — proving the annealer struggles to recover optimal selections inside 600 variables.
- **`support`:** Enforcing `min_support = 1.0` removed all floating boxes at `0` cost to greedy on `small`/`medium`, `6.16` pts (`large`), and `3.24` pts (`stress`), while costing hybrid `12.79` pts (`large`) and `8.14` pts (`stress`).

## Decisions & Changes Made
- Kept post-hoc KPIs (`kpis.csv`, `bottlenecks.csv`) and `min_support` strictly outside the Day 1 referee and QUBO objective so the agreed brief rules stay unchanged while quantifying real operational trade-offs.

## Blockers, Problems & Fixes
- **`large_weight_stress` rebuild shift:** Regenerating `datasets/` cleanly via `src/build_datasets.py` updated `large` (`9,009 kg`) and `large_weight_stress` (`3,417 kg` payload, `73.4%` bound). Re-ran `src/day3_hybrid.py` and the full `day4_experiments.py` suite on those exact files so every CSV matches.
- **Slow `pimc` per-read timing (`16.7 s` on `small`):** `cmd_samplers` calibrated reads down to `1` per call and recorded actual `elapsed_s` honestly rather than hiding budget overruns.
- **Dashboard standalone safety & empty CP-SAT guards:** Guarded `exact_bound` formatting against `None` and added fallback text in `kpi_table()` if `dashboard` runs before `compare`.

## Next Steps / Plan for Tomorrow (Day 5)
1. Consolidate the technical report (**D5**), verify `BRIEF_TRACEABILITY.md`, finalize the live demo script (**D6**), update `README.md` (**D7**), and push the completed repository.
