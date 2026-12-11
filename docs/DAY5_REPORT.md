# Technical Report (D5): Classical vs. Hybrid QUBO 3D Container Loading

**Author:** Vishalini Saravanan  
**Repository:** [Container_Optimization](../README.md)  
**Verification:** **`94 passed in 11.59s`** (`pytest -q`), all datasets validated (`final_violations = 0`, `seeds 1–5`), `DAY5_REPORT.pdf` (`4` pages) and `presentation.pptx` (`10` slides) exported  
**Disclaimer:** Five-day technical proof of concept on synthetic dimensions; not a certified cargo-loading system and makes no claim of quantum hardware advantage.

## 1. Problem & Scope

I evaluate whether a classical-quantum hybrid workflow (classical candidate generation, QUBO combinatorial selection, and classical feasibility repair) improves container packing quality or runtime over classical heuristics and exact constraint programming.

- **Container:** Fixed rectangular internal dimensions `590 × 235 × 239 cm` (`33,137,350 cm³`). All dimensions use integer centimetres to make flush face contact exact.
- **Packages & Rules:** Four oversubscribed synthetic datasets (`small` 10 pkgs / `7,752 kg`, `medium` 12 pkgs / `8,600 kg`, `large` 20 pkgs / `9,009 kg`, `large_weight_stress` 20 pkgs / `3,417 kg`, total volumes `116%–130%` of container). Packages allow flat `90°` (`l ↔ w`) rotations when `rotatable=True` ("this side up"), must fit strictly inside bounds, cannot overlap strictly, and must satisfy `payload_kg`.
- **Scoring Rule:** Any valid layout (`validate() == []`) beats any invalid layout; valid layouts rank by `(packed_volume_cm3, packed_count)`.
- **Out of Scope in Objective:** Vertical support/gravity (`z > 0` overhangs), centre-of-gravity balancing, lashing, hazardous segregation, multi-container dispatch, and stop-order unloading. Support and CoG offsets are tracked post-hoc as KPIs.

## 2. Methods & QUBO Design

1. **Classical Baselines ([src/day2_strong_baseline.py](../src/day2_strong_baseline.py)):**
   - Deterministic **FFD** (decreasing volume, first-feasible candidate point) plus **Random Restarts** over candidate points (`(0, 0, 0)` plus `3` adjacent corners per placed box, sorted `(z, y, x)`).
   - **Exact 3D Reference ([src/day2_cpsat_reference.py](../src/day2_cpsat_reference.py)):** OR-Tools CP-SAT optimizing continuous integer coordinates `(x, y, z)` and rotations (`6`-way pairwise separation).

2. **Hybrid QUBO Pipeline ([src/day3_hybrid.py](../src/day3_hybrid.py)):**
   - **Candidate Pool (`--cap 600`):** Harvests top `15` distinct layouts across `4 × 3` greedy rules + `2,000` restarts, appends `3` axis-mirrored reflections (`L - x - l`, `W - y - w`, both) so QUBO can merge front-door and rear-wall structures, and backfills spare room with corner points.
   - **Decision Variables:** One binary variable $x_k \in \{0, 1\}$ per candidate placement $k = (\text{pid}, l, w, h, x, y, z)$.
   - **Objective & Penalties:** Normalized to $V_{\max} = \max_k \text{vol}_k$:
     $$E(x) = -\sum_k \frac{\text{vol}_k}{V_{\max}} x_k + \lambda_{\text{assign}} \sum_{\text{same pid}} x_k x_l + \lambda_{\text{overlap}} \sum_{\text{3D overlap}} x_k x_l + \text{weight term}$$
     - *Penalty proof ($\lambda > 1$):* Since every reward $r_k \le 1$, setting $\lambda_{\text{assign}}, \lambda_{\text{overlap}} > 1$ (default `1.1`) ensures dropping either variable in any active conflicting pair strictly decreases energy by $\ge \lambda - r_k \ge 0.1 > 0$.
     - *Weight modes:* Default `price` adds $\mu \sum_k (w_k / P) x_k$ with $\mu = 1.0$ only when `weight_is_binding()` holds (`large_weight_stress`) and keeps the coupling graph sparse; optional `slack` encodes exact binary slack bits ($\lambda_{\text{weight}}(\sum w_k x_k / P + \text{slack}/P - 1)^2$) for dense scaling comparisons.
   - **Modular Solver Interface:** `make_sampler()` supports `sa` (simulated annealing, default), `pimc` (path-integral simulated quantum annealing), `tabu`, `steepest`, `random`, and any `dimod.Sampler`.
   - **Repair & Referee:** Greedily retains highest-volume non-conflicting selections, trims lowest `volume/kg` boxes to satisfy `payload_kg`, backfills remaining packages via `greedy_pack(..., preplaced=...)`, and asserts `day1_referee.validate() == []`.

## 3. Experimental Design & Fairness Rules

- Every stochastic solver runs `5` fixed seeds (`1–5`; `seed=0` is excluded after reproducing deterministic positive-energy SA anomalies on Windows); `comparison_table.csv` and `results_runs.csv` record mean, best, std, raw constraint violations, and per-run wall-clock breakdown (`StageTimer`).
- **Variance boundary:** All `5` hybrid runs share candidate-generation `seed=42`, so hybrid `std` measures solver variance rather than end-to-end variance across candidate regeneration.
- **Equal wall-clock fairness:** Each greedy restart run receives the mean per-run hybrid time (`candidates + qubo_build + 1 anneal + repair + referee`): `8.33 s` (`small`), `8.17 s` (`medium`), `6.64 s` (`large`), and `5.77 s` (`large_weight_stress`). Separately, the `5.0 s` sampler comparison (`samplers.csv`) measures QUBO solver runtime on pre-built candidates (excluding candidate generation).
- Candidate-pool CP-SAT is labeled a ceiling only when `status == OPTIMAL`; `FEASIBLE` timeouts report best found + proven upper bound.

## 4. Results (`outputs/day4/comparison_table.csv`)

| Dataset | FFD (`1` run) | Greedy Restarts (`5` seeds, equal time) | Hybrid QUBO `sa` (`5` seeds) | Pool CP-SAT | Full 3D CP-SAT |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`small`** (`10` pkgs) | `50.63%` (`3/10`) | `56.55%` (`24,844` iters) | `57.71% ± 0.94` / **`58.48%`** (`5/10`) | `58.48% OPTIMAL` (`1.58 s`) | **`58.48% OPTIMAL`** (`0.29 s`) |
| **`medium`** (`12` pkgs) | `57.41%` (`6/12`) | `63.45%` (`15,742` iters) | `64.58% ± 1.34` / **`65.65%`** (`8/12`) | `65.65% OPTIMAL` (`2.40 s`) | **`68.15% OPTIMAL`** (`0.16 s`) |
| **`large`** (`20` pkgs) | `62.72%` (`9/20`) | `69.12% ± 1.51` / **`72.00%`** (`5,088` iters) | `69.31% ± 0.71` / `70.27%` (`14/20`) | `72.19% FEASIBLE` (`81.30%` bd) | **`81.35% FEASIBLE`** (`91.54%` bd) |
| **`large_weight_stress`** (`20` pkgs) | `40.96%` (`4/20`) | `62.54% ± 0.81` / **`63.50%`** (`12,065` iters) | `62.04% ± 0.85` / `63.05%` (`10/20`) | `65.66% FEASIBLE` (`71.39%` bd) | **`68.68% OPTIMAL`** (`1.78 s`) |

1. **Quality comparison:** On `small`, hybrid `sa` averages `57.71% ± 0.94%` (`58.48%` best) vs greedy `56.55%` (`+1.16` pts); on `medium`, `64.58% ± 1.34%` vs `63.45%` (`+1.13` pts, within 1 std); on `large` (`69.31% ± 0.71%` vs `69.12% ± 1.51%`) and `large_weight_stress` (`62.04% ± 0.85%` vs `62.54% ± 0.81%`), hybrid `sa` ties equal-time greedy statistically.
2. **Runtime verdict:** Single-pass FFD runs in `< 1 ms`, `2,000` greedy restarts finish in `0.71–4.37 s`, and OR-Tools CP-SAT proves 3D optimality on `small` (`0.29 s`), `medium` (`0.16 s`), and `large_weight_stress` (`1.78 s`), whereas hybrid `sa` takes `5.77–8.33 s` per run without outperforming CP-SAT or clearly exceeding equal-time greedy on 20-package loads.

![Method utilisation comparison across all 4 tiers](../outputs/day4/comparison_bar.png)

## 5. Attribution: Why the Hybrid Pipeline Behaves This Way

1. **Equal Solver-Time Benchmark (`5.0 s`/rep × `5` reps, `samplers.csv`, candidate build excluded):**
   - **`TabuSampler` (`tabu`) beat every other backend** across equal `5.0 s` solver runs on pre-built candidate pools: `56.94%` (`small`), `65.65%` (`medium`), `72.65%` mean / `73.39%` best (`large`), and `64.33%` (`large_weight_stress`) at `91.1%–100%` raw validity. (Direct comparison against greedy must note greedy's timer includes candidate generation.)
   - **`random + repair` control** achieved `50.63%` (`small`), `60.48%` (`medium`), `66.29%` (`large`), and `60.09%` (`stress`) despite `0%` raw validity, demonstrating that greedy backfill + conflict repair masks weak raw solver proposals.
   - **`pimc`** (`PathIntegralAnnealingSampler`) lagged (`53.21%`–`64.50%`, `11.32–27.79 s` per single-read call) under classical CPU simulation.
2. **Candidate-Pool Ablation (`ablation_candidates.csv`):**
   - Mirror reflections raise pool ceilings on `medium` (`63.45% -> 65.65% OPTIMAL`), `large` (`70.22% OPTIMAL -> 72.45% FEASIBLE`), and `stress` (`63.29% OPTIMAL -> 65.66% FEASIBLE`).
   - Injecting the Full CP-SAT layout lifts `cap=600` pool optima to `68.15%` (`medium`), `79.02%` (`large`), and `68.68%` (`stress`), yet `sa` averages `67.65%`, `70.90%`, and `62.18%`—confirming **both** candidate generation and simulated annealing convergence limit `sa`.
3. **Penalty & Slack Sensitivity (`sweep_*.csv`):**
   - Setting $\lambda_{\text{assign}} = 0.6$ always yields `0.0%` raw validity across every dataset; $\lambda_{\text{overlap}} = 0.6$ collapses `medium` (`0.0%`) and drops `small` (`33.3%–100.0%`), while `large` (`100.0%` for $\lambda_{\text{assign}} \ge 1.1$) and `stress` (`66.7%–100.0%`) show lower overlap sensitivity.
   - On `large_weight_stress`, turning off `mu = 0.0` causes `0.0%` raw feasibility for all $\lambda \ge 1.1$; `slack` bits produce dense graphs yielding `0.0%–33.3%` raw validity (`52.85%–60.18%` final, `6.7–9.1 s`), proving sparse linear weight pricing (`100.0%` raw valid, `62.22%`, `4.84 s`) is cleaner.

![Sampler equal wall-clock comparison](../outputs/day4/samplers.png)

## 6. Operational KPIs, Support Cost & Bottlenecks

- **Floating boxes (`kpis.csv`):** Under brief rules (`min_support=0`), Full CP-SAT places `3` (`medium`, `0%` min support), `5` (`large`, `38.3%` mean support, `0%` min support), and `6` (`stress`, `31.2%` mean support) unsupported boxes.
- **Cost of physical stability (`support_cost.csv`, `min_support = 1.0`):** Eliminating all floating boxes costs greedy `0.0` pts (`small`/`medium`), `5.91` pts (`large`), and `3.68` pts (`stress`), while hybrid `sa` drops `2.10` pts (`small`), `1.13` pts (`medium`), `14.80` pts (`large`), and `6.30` pts (`stress`).
- **Bottlenecks (`bottlenecks.csv`):** `small`, `medium`, and `large` have `0` weight-bound unpacked boxes (`100%` geometry fragmentation); `large_weight_stress` shifts to payload-bound (`9/10` unpacked boxes in greedy, `7/10` in hybrid, `9/9` in Full CP-SAT).

## 7. Recommendations & Next-Stage Roadmap

| Situation | Recommended Approach | Evidence From Measured Experiments |
| :--- | :--- | :--- |
| Instant sub-second dispatch | **Greedy FFD / short restarts** | `< 1 ms` FFD; `~63%` in `< 1 s` restarts with low engineering risk |
| Static `10–20` box manifests, `1–30 s` budget | **OR-Tools CP-SAT** | Optimal in `< 2 s` on `small`, `medium`, `stress`; `81.35%` on `large` |
| Physical stability mandatory today | **Support-aware greedy (`min_support=1.0`)** | Guarantees `0` floating boxes at measured `3.7–5.9` pt trade-off on 20-package sets (`0` pts on `small`/`medium`) |
| QUBO combinatorial search on candidate menus | **`TabuSampler` hybrid** (not `sa`/`pimc`) | Outperformed `sa`, `pimc`, `steepest`, and `random` at equal `5.0 s` solver time (`72.65%` `large`) |
| Quantum hardware deployment | **Not justified currently** | Classical CP-SAT & tabu dominate these instance sizes; brief claims no advantage |

### Phased Port-Industry Roadmap
- **Phase 1 (2–3 weeks):** Encode vertical base support directly inside CP-SAT and QUBO implications, seed QUBO candidate pools with CP-SAT sub-layouts solved via `tabu`, and make centre-of-gravity & axle-load limits hard constraints rather than post-hoc KPIs.
- **Phase 2:** Extend to multi-container assignment, LIFO door-unloading stop sequences, and verified carrier dimensions/payload limits.
- **Phase 3:** Add dynamic gate-arrival repacking, IMDG hazardous-goods segregation, operational pilot testing, and hardware-in-the-loop benchmarking only where Phase 1 exposes intractable classical subproblems.

## Appendix: Live Demo Script (D6, ~8 Minutes)
1. **`0:00` Overview ([README.md](../README.md)):** Show integer-cm referee rules, 4-tier `datasets/`, and explicit scope limits.
2. **`1:00` Live Hybrid Run (`python src/day3_hybrid.py --datasets small --seeds 5`):** Walk through candidate mirrors, sparse QUBO build, raw violations → repair → `0` final violations.
3. **`2:45` Interactive 3D Dashboard (`outputs/day4/dashboard_large_weight_stress.html`):** Rotate Greedy vs Hybrid vs Full CP-SAT side-by-side; highlight red `lam=0.5` raw conflicts repaired cleanly.
4. **`4:15` Quantitative Verdict (`comparison_table.md`, `comparison_bar.png`):** Present exact vs heuristic vs QUBO numbers honestly.
5. **`5:15` Attribution (`samplers.png`, `ablation_candidates.csv`, `sweep_lambda_mu_*.png`):** Show why `tabu` wins over `sa`/`pimc`, `random+repair` control effect, and mirror impact.
6. **`6:45` Physical Stability (`support_cost.csv`, `kpis.csv`):** Contrast unconstrained floating CP-SAT stacks with `min_support=1.0` safety cost.
7. **`7:30` Decision Matrix & Roadmap:** Close with Phase 1–3 operational next steps.
