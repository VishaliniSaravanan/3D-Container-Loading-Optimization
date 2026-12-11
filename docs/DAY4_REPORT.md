# Day 4 Report — Experiments, Attribution, Sensitivity & Support Cost

**Module:** [src/day4_experiments.py](../src/day4_experiments.py)  
**Tests:** [tests/test_day4_experiments.py](../tests/test_day4_experiments.py)  
**Detailed Chronological Log:** [DAY4_LOG.md](../logs/DAY4_LOG.md)

## 1. Goal
Run controlled, repeatable experiments comparing FFD, 5-seed equal-time greedy restarts, hybrid QUBO, candidate-pool CP-SAT, and full 3D CP-SAT across identical datasets and wall-clock budgets, and isolate whether solution quality is limited by candidate generation, penalty weights, the annealer backend, or vertical support assumptions.

## 2. Experimental Protocol & Fairness Rules
- **Datasets:** All 4 synthetic tiers (`small` 10 pkgs / `7,752 kg`, `medium` 12 pkgs / `8,600 kg`, `large` 20 pkgs / `9,009 kg`, `large_weight_stress` 20 pkgs / `3,417 kg`) inside the `590 × 235 × 239 cm` (`33,137,350 cm³`) container.
- **Repeatability & Variance Scope:** Stochastic solvers run `5` fixed seeds (`1–5`, avoiding `seed=0` after deterministic positive-energy anomalies on Windows); `comparison_table.csv` reports mean, best, and std alongside `results_runs.csv`. All `5` hybrid runs share candidate-generation `seed=42`, so hybrid `std` measures solver variance rather than end-to-end variance across candidate pools.
- **Equal wall-clock budget:** Each greedy restart seed receives the mean time of **one** hybrid run (`candidates + qubo_build + 1 anneal + repair + referee`), measured at `8.33 s` (`small`), `8.17 s` (`medium`), `6.64 s` (`large`), and `5.77 s` (`large_weight_stress`). Note that `samplers.csv` (`5.0 s`/rep) budgets QUBO solver execution only on pre-built candidate pools (excluding candidate-generation wall time).
- **Ceiling discipline:** Candidate-pool CP-SAT is labeled a proven ceiling only when `status == OPTIMAL`.

## 3. Main Comparison Results (`outputs/day4/comparison_table.csv`)

| Dataset | FFD (`1` run) | Greedy Restarts (`5` seeds, equal time) | Hybrid QUBO `sa` (`5` seeds) | Pool CP-SAT | Full 3D CP-SAT |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`small`** | `50.63%` (`3/10`) | `56.55% ± 0.00` (`24,844` iters) | `57.71% ± 0.94` / **`58.48%`** (`5/10`) | `58.48% OPTIMAL` (`1.58 s`) | **`58.48% OPTIMAL`** (`0.29 s`) |
| **`medium`** | `57.41%` (`6/12`) | `63.45% ± 0.00` (`15,742` iters) | `64.58% ± 1.34` / **`65.65%`** (`8/12`) | `65.65% OPTIMAL` (`2.40 s`) | **`68.15% OPTIMAL`** (`0.16 s`) |
| **`large`** | `62.72%` (`9/20`) | `69.12% ± 1.51` / **`72.00%`** (`5,088` iters) | `69.31% ± 0.71` / `70.27%` (`14/20`) | `72.19% FEASIBLE` (`81.30%` bd) | **`81.35% FEASIBLE`** (`91.54%` bd) |
| **`large_weight_stress`** | `40.96%` (`4/20`) | `62.54% ± 0.81` / **`63.50%`** (`12,065` iters) | `62.04% ± 0.85` / `63.05%` (`10/20`) | `65.66% FEASIBLE` (`71.39%` bd) | **`68.68% OPTIMAL`** (`1.78 s`) |

All `4` datasets achieved `0` final referee violations (`validate() == []`) across every run, and all `20` hybrid `sa` runs (`seeds 1–5`) recorded `100.0%` raw validity (`raw_violations = 0`) and strictly negative QUBO energies (`-2.5116` to `-5.0223`). Comparing hybrid `sa` against equal-time greedy honestly: `small` leads by `+1.16` points (`std=0.94`), `medium` (`64.58% ± 1.34` vs `63.45%`) overlaps within `1` standard deviation, and `large` (`69.31% ± 0.71` vs `69.12% ± 1.51`) and `large_weight_stress` (`62.04% ± 0.85` vs `62.54% ± 0.81`) are statistical ties. In wall-clock terms, hybrid `sa` takes `5.77–8.33 s` per run, whereas `2,000` greedy restarts reach similar density in `0.71–4.37 s` and OR-Tools CP-SAT solves `small`, `medium`, and `large_weight_stress` to `OPTIMAL` in `0.16–1.78 s`.

![Comparison bar chart across methods and datasets](../outputs/day4/comparison_bar.png)

## 4. Attribution & Tuning Findings

### A. Penalty Sensitivity & Weight Mode (`sweep_*`)
1. **Assignment collapse below `1.0` vs. asymmetric overlap tolerance:** Setting $\lambda_{\text{assign}} = 0.6$ always produced **`0.0%`** raw validity across all `4` datasets, confirming $\lambda_{\text{assign}} > 1$ is strictly necessary. By contrast, setting $\lambda_{\text{overlap}} = 0.6$ collapsed `medium` (`0.0%` raw validity) and degraded `small` (`33.3%–100.0%`), yet kept **`100.0%` raw validity on `large`** (`lam_assign >= 1.1`) and **`66.7%–100.0%` on `large_weight_stress`**.
2. **Linear `mu` is essential under binding weight:** On `large_weight_stress`, `mu = 0.0` produced `0.0%–33.3%` raw validity across $\lambda \in [0.5, 8.0]$ (`0.0%` for `1.1 <= lam <= 8.0`, averaging `750.7–2,035 kg` overweight), whereas `mu = 1.0` achieved **`100.0%` raw validity** for $\lambda \in [1.0, 2.0]$.
3. **Why sparse `price` outperforms `slack` bits:** On `large_weight_stress`, quadratic slack-bit penalties achieved only `0.0%` (`lam_weight=1`, `850.3 kg` over, `57.09%`, `7.18 s`), `33.3%` (`lam_weight=10`, `87.7 kg` over, `60.18%`, `6.71 s`), `33.3%` (`lam_weight=100`, `40.7 kg` over, `59.57%`, `8.22 s`), and `33.3%` (`lam_weight=1000`, `52.85%`, `9.11 s`)—slower and worse than default `price` (`mu=1.0`, `100.0%` raw valid, `0 kg` over, `62.22%` mean, `4.84 s`).

### B. Equal Solver-Time Benchmark (`5.0 s`/rep × `5` reps, `samplers.csv`, candidate build excluded)

| Dataset | `sa` (mean / best) | `pimc` (mean / best) | `tabu` (mean / best) | `steepest` (mean / best) | `random + repair` (mean / best) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`small`** | `55.00%` / `55.00%` | `53.22%` / `55.00%` | **`56.94%` / `58.48%`** | `56.55%` / `56.55%` | `50.63%` / `50.63%` (`0%` raw) |
| **`medium`** | `63.36%` / `65.65%` | `60.03%` / `62.51%` | **`65.65%` / `65.65%`** | `62.69%` / `63.40%` | `60.48%` / `60.48%` (`0%` raw) |
| **`large`** | `68.41%` / `69.26%` | `64.50%` / `69.84%` | **`72.65%` / `73.39%`** | `67.78%` / `68.19%` | `66.29%` / `67.38%` (`0%` raw) |
| **`large_weight_stress`** | `61.91%` / `62.27%` | `53.21%` / `55.96%` | **`64.33%` / `64.33%`** | `60.67%` / `61.16%` | `60.09%` / `60.96%` (`0%` raw) |

- **`TabuSampler` outperformed `sa`, `pimc`, `steepest`, and `random` on all 4 datasets** (`100%` raw validity on `small`, `medium`, `large`; `91.1%` on `large_weight_stress`). Note that `samplers.csv` gives each sampler `5.0 s` on an already-generated pool, whereas `greedy_equal_time` includes full runtime.
- **`random + repair` baseline control** reached `50.63%` (`small`), `60.48%` (`medium`), `66.29%` (`large`), and `60.09%` (`stress`) despite `0%` raw validity, quantifying how much conflict resolution + greedy backfill lifts infeasible raw proposals.
- **`pimc`** ran `11.32–27.79 s` for 1 single-read call per rep (`reads_per_call=1, calls_per_rep=1`), trailing `sa` and `tabu`.

![Sampler equal wall-clock comparison](../outputs/day4/samplers.png)

### C. Candidate-Pool Ablation (`ablation_candidates.csv`)
- **Mirror images expand pool capacity:** Dropping mirrors lowers pool CP-SAT optima on `medium` (`65.65% -> 63.45% OPTIMAL`), `large` (`72.45% FEASIBLE -> 70.22% OPTIMAL`), and `large_weight_stress` (`65.66% FEASIBLE -> 63.29% OPTIMAL`).
- **Both pool construction and SA convergence limit `sa` hybrid:** Injecting the Full CP-SAT layout into `cap=600` raised pool `OPTIMAL` ceilings to **`68.15%` (`medium`)**, **`79.02%` (`large`)**, and **`68.68%` (`stress`)**, yet `sa` hybrid averaged **`67.65%`** (`0.50` gap), **`70.90%`** (`8.13` gap), and **`62.18%`** (`6.50` gap)—showing SA does not consistently recover planted optima inside `600` binary variables.

### D. KPIs, Bottlenecks & Support Safety Cost (`kpis.csv`, `bottlenecks.csv`, `support_cost.csv`)
- Full CP-SAT stacks `3` floating boxes on `medium` (`min_support=0.0%`, `mean_support=47.8%`), `5` on `large` (`mean_support=38.3%`), and `6` on `stress` (`mean_support=31.2%`); hybrid stacks `3` (`medium`, `55.0%` min), `5` (`large`, `0.0%` min), and `3` (`stress`, `0.0%` min).
- Enforcing `min_support = 1.0` (`0` floating boxes) lowers hybrid utilisation by `2.10` pts (`small`), `1.13` pts (`medium`), `14.80` pts (`large`), and `6.30` pts (`stress`), and lowers greedy by `0.0` (`small`), `0.0` (`medium`), `5.91` pts (`large`), and `3.68` pts (`stress`).
- Bottleneck classification (`bottlenecks.csv`) shows `100%` of unpacked boxes on `small`/`medium`/`large` fail from `geometry` fragmentation (`0` weight-bound), whereas on `large_weight_stress` `16/16` (FFD), `9/10` (greedy), `7/10` (hybrid), and `9/9` (Full CP-SAT) fail from payload `weight`.

## 5. Issues Fixed & Test Verification
- Migrated all stochastic loops in `src/day3_hybrid.py` and `src/day4_experiments.py` from `range(seeds)` to `range(1, seeds + 1)` (`seeds 1–5`), added `test_no_run_has_positive_energy` in `tests/test_day3_hybrid.py`, and re-ran the full Day 2, Day 3, and Day 4 pipeline cleanly.
- **`94 passed in 11.59s`** across the full `pytest -q` suite after all `seeds 1–5` experiments and deliverable exports completed.
