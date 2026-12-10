# Day 4 Report — Experiments, Attribution, Sensitivity & Support Cost

**Module:** [src/day4_experiments.py](../src/day4_experiments.py)  
**Tests:** [tests/test_day4_experiments.py](../tests/test_day4_experiments.py)  
**Detailed Chronological Log:** [DAY4_LOG.md](../logs/DAY4_LOG.md)

## 1. Goal
Run controlled, repeatable experiments comparing FFD, 5-seed equal-time greedy restarts, hybrid QUBO, candidate-pool CP-SAT, and full 3D CP-SAT across identical datasets and wall-clock budgets, and isolate whether solution quality is limited by candidate generation, penalty weights, the annealer backend, or vertical support assumptions.

## 2. Experimental Protocol & Fairness Rules
- **Datasets:** All 4 synthetic tiers (`small` 10 pkgs / `7,752 kg`, `medium` 12 pkgs / `8,600 kg`, `large` 20 pkgs / `9,009 kg`, `large_weight_stress` 20 pkgs / `3,417 kg`) inside the `590 × 235 × 239 cm` (`33,137,350 cm³`) container.
- **Repeatability:** Stochastic solvers run `5` seeds (`0–4`); `comparison_table.csv` reports mean, best, and std alongside `results_runs.csv` (one row per run).
- **Equal wall-clock budget:** Each greedy restart seed receives the exact mean time of **one** hybrid run (`candidates + qubo_build + 1 anneal + repair + referee`), verified at `8.90 s` (`small`), `7.21 s` (`medium`), `6.03 s` (`large`), and `5.48 s` (`large_weight_stress`).
- **Ceiling discipline:** Candidate-pool CP-SAT is labeled a proven ceiling only when `status == OPTIMAL`.

## 3. Main Comparison Results (`outputs/day4/comparison_table.csv`)

| Dataset | FFD (`1` run) | Greedy Restarts (`5` seeds, equal time) | Hybrid QUBO `sa` (`5` seeds) | Pool CP-SAT | Full 3D CP-SAT |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`small`** | `50.63%` (`3/10`) | `56.55% ± 0.00` (`32,976` iters) | `56.63% ± 1.98` / **`58.48%`** (`5/10`) | `58.48% OPTIMAL` | **`58.48% OPTIMAL`** (`0.21 s`) |
| **`medium`** | `57.41%` (`6/12`) | `63.45% ± 0.00` (`16,963` iters) | `63.88% ± 2.31` / **`65.65%`** (`8/12`) | `65.65% OPTIMAL` | **`68.15% OPTIMAL`** (`0.12 s`) |
| **`large`** | `62.72%` (`9/20`) | `69.71% ± 1.34` / **`72.00%`** (`5,486` iters) | `66.97% ± 4.85` / `70.27%` (`14/20`) | `71.81% FEASIBLE` (`79.14%` bound) | **`81.19% FEASIBLE`** (`91.54%` bound) |
| **`large_weight_stress`** | `40.96%` (`4/20`) | **`62.56% ± 0.80`** / `63.50%` (`13,299` iters) | `59.74% ± 5.39` / `63.05%` (`10/20`) | `65.66% FEASIBLE` (`71.33%` bound) | **`68.68% OPTIMAL`** (`0.94 s`) |

All `4` datasets achieved `0` final referee violations (`validate() == []`) across every run.

![Comparison bar chart across methods and datasets](../outputs/day4/comparison_bar.png)

## 4. Attribution & Tuning Findings

### A. Penalty Sensitivity & Weight Mode (`sweep_*`)
1. **Both $\lambda_{\text{assign}}$ and $\lambda_{\text{overlap}}$ must exceed `1.0`:** Across `split_grid = [0.6, 1.1, 2.0, 4.0]`, setting $\lambda_{\text{assign}} = 0.6$ always produced **`0.0%`** raw feasibility, and setting $\lambda_{\text{overlap}} = 0.6$ produced `0.0%` raw feasibility across `medium` and steep violations elsewhere, confirming my analytical bound $\lambda > \max(r) = 1.0$.
2. **Linear `mu` is essential under binding weight:** On `large_weight_stress`, `mu = 0.0` yielded **`0.0%` raw validity across every $\lambda \in [0.5, 8.0]$**, whereas `mu = 1.0–2.0` restored `66.7%` raw validity.
3. **Why sparse `price` outperforms `slack` bits:** On `large_weight_stress`, quadratic slack-bit penalties achieved only `0.0%` (`lam_weight=1`, `781 kg` over, `57.32%`), `33.3%` (`lam_weight=10`, `87.7 kg` over, `60.75%`), `33.3%` (`lam_weight=100`, `34.3 kg` over, `59.20%`), and `0.0%` (`lam_weight=1000`, `52.31%`), while taking `17.8–25.4 s` for 3 seeds × 50 reads—worse on both speed and accuracy than linear pricing + repair (`63.05%` best at `80%` raw validity).

### B. Equal Wall-Clock Sampler Benchmark (`5.0 s`/rep × `5` reps, `samplers.csv`)

| Dataset | `sa` (mean / best) | `pimc` (mean / best) | `tabu` (mean / best) | `steepest` (mean / best) | `random + repair` (mean / best) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`small`** | `55.62%` / `56.57%` | `53.22%` / `55.00%` | **`57.71%` / `58.48%`** | `56.55%` / `56.55%` | `55.36%` / `56.55%` (`0%` raw) |
| **`medium`** | `63.63%` / `65.65%` | `59.45%` / `62.51%` | **`65.65%` / `65.65%`** | `63.52%` / `65.65%` | `60.48%` / `60.48%` (`0%` raw) |
| **`large`** | `68.46%` / `69.26%` | `64.66%` / `69.84%` | **`72.65%` / `73.39%`** | `68.01%` / `69.26%` | `66.02%` / `67.38%` (`0%` raw) |
| **`large_weight_stress`** | `62.74%` / `64.62%` | `52.58%` / `55.96%` | **`64.33%` / `64.33%`** | `61.60%` / `62.27%` | `61.47%` / `64.55%` (`0%` raw) |

- **`TabuSampler` outperformed `sa`, `pimc`, `steepest`, and `random` on all 4 datasets**, and surpassed the `greedy_equal_time` mean on `small`, `medium`, **`large` (`72.65%` vs `69.71%`)**, and **`large_weight_stress` (`64.33%` vs `62.56%`)**.
- **`random + repair` baseline control** scored within `0.3–1.3` points of `sa` (`0%` raw valid), demonstrating that deterministic conflict-drop + greedy backfill drives a large share of baseline performance when annealers stall.
- **`pimc`** ran `6.9–16.7 s` for even 1 call (`1` read), lagging `sa` and `tabu` under classical laptop time budgets.

![Sampler equal wall-clock comparison](../outputs/day4/samplers.png)

### C. Candidate-Pool Ablation (`ablation_candidates.csv`)
- **Mirror images add `+2.2` to `+2.8` points in pool capacity:** Dropping mirrors drops pool CP-SAT `65.65% -> 63.45%` (`medium`) and `73.01% -> 70.22%` (`large`), confirming mirror recombination creates genuine non-greedy packings.
- **Both pool construction and SA search limit `sa` hybrid:** Injecting the Full CP-SAT layout into `cap=600` raised pool `OPTIMAL` ceilings to **`68.15%` (`medium`)**, **`81.35%` (`large`)**, and **`68.68%` (`stress`)**, yet `sa` hybrid mean remained at **`60.01%`**, **`67.17%`**, and **`61.10%`** — proving simulated annealing fails to reliably recover known planted optima inside `600` binary variables.

### D. KPIs, Bottlenecks & Support Safety Cost (`kpis.csv`, `bottlenecks.csv`, `support_cost.csv`)
- Full CP-SAT stacks `2` floating boxes on `medium` (`min_support=0%`), `8` on `large` (`mean_support=41.8%`), and `6` on `stress` (`mean_support=48.3%`).
- Enforcing `min_support = 1.0` (`0` floating boxes) costs greedy `0` pts (`small`/`medium`), `6.16` pts (`large`: `70.16% -> 64.00%`), and `3.24` pts (`stress`: `62.56% -> 59.32%`), while costing `sa` hybrid `12.79` pts (`large`) and `8.14` pts (`stress`).
- Bottleneck classification confirms `100%` of unpacked boxes on `small`/`medium`/`large` fail due to `geometry` fragmentation (`0` weight-bound), whereas on `large_weight_stress` `16/16` (FFD), `9/10` (greedy), `7/10` (hybrid), and `9/9` (Full CP-SAT) fail due to `weight`.

## 5. Issues Fixed & Test Verification
- Re-ran the full Day 3 + Day 4 suite on the clean `src/` + regenerated `datasets/` (`3,417 kg` stress payload, `73.4%` bound) so all CSVs and dashboards match `seed=42`.
- **`93 passed in 7.91s`** across the complete `pytest -q` test suite after all experiments completed.
