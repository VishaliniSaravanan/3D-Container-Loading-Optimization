# Day 3 Report — Sparse Hybrid QUBO Design, Solver & Attribution

**Module:** [src/day3_hybrid.py](../src/day3_hybrid.py)  
**Tests:** [test_day3_hybrid.py](../tests/test_day3_hybrid.py)  
**Detailed Chronological Log:** [DAY3_LOG.md](../logs/DAY3_LOG.md)

## 1. Goal
Build a reduced classical candidate-placement pool, formulate a QUBO selection model with assignment and overlap penalties, run simulated annealing / quantum-inspired backends across `≥ 5` seeds, repair raw outputs into Day 1 referee-valid layouts, and measure whether the hybrid method improves solution quality or runtime over fair classical baselines.

## 2. What Needed to Be Done
- Generate a bounded discrete candidate pool (`--cap 600`) carrying package ID, orientation, and `(x, y, z)` coordinates.
- Document QUBO decision variables, objective terms, penalty weights, and feasibility repair logic.
- Keep the solver interface modular so simulated annealing (`sa`) and alternative samplers (`pimc`, `tabu`, `steepest`, `random`, or any `dimod.Sampler`) can be swapped cleanly.
- Report raw solver constraint violations, pre-/post-repair utilisation across 5 seeds, stage timings, exact candidate-pool optimum (`exact_over_candidates`), and equal-time greedy restarts (`greedy_equal_time`).

## 3. What Was Recommended vs. What I Used & Why

| Component | Project Brief Recommendation | What I Implemented & Why |
| :--- | :--- | :--- |
| **QUBO & Solver Stack** | `dimod` + `neal` (SA) or quantum simulator; **modular solver interface** | Used `dimod` + `dwave-samplers` (`SimulatedAnnealingSampler` default) wrapped in `make_sampler()` / `solve_qubo()` supporting `sa`, `pimc` (`PathIntegralAnnealingSampler`), `tabu`, `steepest`, `random`, and arbitrary `dimod.Sampler` objects via `inspect.signature`. |
| **Candidate Pool** | Reduced feasible candidate-placement set | Combined the top `15` distinct greedy layouts + their **3 axis-mirror reflections** (`mirror_variants`) + round-robin corner fill (`cap=600`) so QUBO can mix origin- and far-wall-packed boxes. |
| **Weight Handling** | Brief QUBO focuses on reward + assignment + overlap penalties | Replaced my failed quadratic slack-bit weight constraint with an **adaptive linear weight price** `mu * (w_k / payload)` switched on only when `weight_is_binding()` holds, plus exact payload trim in `repair()`. |
| **Fair Attribution** | Compare hybrid vs classical baseline on quality, runtime & violations | Compared hybrid QUBO directly against (a) `exact_over_candidates` (exact CP-SAT ceiling on the same 600 candidates), (b) `greedy_equal_time` (same wall-clock budget), and (c) full 3D CP-SAT. |

## 4. QUBO Mathematical Design (Variables, Objective & Penalties)

### Decision Variables
One binary variable $x_k \in \{0, 1\}$ per candidate placement $k = (\text{pid}, l, w, h, x, y, z)$, where $x_k = 1$ selects placing that package in that orientation at corner $(x, y, z)$. There are no binary slack variables.

### Candidate Set Construction
1. Run `12` deterministic greedy configurations (`4` orderings × `3` placement rules) plus `2,000` random permutations (`seed=42`).
2. Keep the best `15` distinct layouts together with their reflections (`L - x - l`, `W - y - w`, and both axes). Reflecting a legal layout preserves container bounds and non-overlap, letting the QUBO splice far-wall and origin sub-layouts that a single greedy pass cannot discover.
3. Fill any remaining capacity below `--cap 600` using candidate corner points round-robin across packages.

### Objective Function (Normalized by Largest Candidate Volume $V_{\max}$)
$$E(x) = -\sum_k \frac{\text{vol}_k}{V_{\max}} x_k + \mu \sum_k \frac{w_k}{\text{payload}} x_k + \lambda \sum_{(k, l) \in \mathcal{C}} x_k x_l$$

- **Conflict graph $\mathcal{C}$:** Computed via vectorised NumPy intervals (`conflict_pairs`); `(k, l)` is penalized if both belong to the same `pid` (**assignment uniqueness**) or overlap strictly in 3D space (**overlap conflict**).
- **Penalty choice ($\lambda = 1.1$):** Because normalized rewards satisfy $r_k \le 1$, any $\lambda > 1$ guarantees that dropping one variable from an active conflicting pair lowers energy by at least $\lambda - r_k \ge 0.1 > 0$. Thus, the QUBO ground state is guaranteed conflict-free without oversized energy cliffs (verified across `12` exhaustive `ExactSolver` ground-state proofs and an explicit `lam = 0.5` breakdown test).
- **Adaptive weight price ($\mu$):** `weight_is_binding()` evaluates exact DFS `volume_upper_bound()` with and without the payload cap. On geometry-limited tiers (`small`, `medium`, `large`), `mu = 0.0`; on `large_weight_stress` (`72.42% < 95%`), `mu = 1.0` steers SA toward high volume-per-kg boxes.

### Classical Feasibility Repair & Backfill (`repair`)
1. Decode binary variables and record raw violations (`raw_duplicates`, `raw_overlap_pairs`, `raw_overweight_runs`, `raw_valid_pct`).
2. Greedily keep highest-volume non-conflicting placements.
3. Remove lowest `volume / weight_kg` placements until total weight fits within `payload`.
4. Backfill any unplaced packages using `greedy_pack(..., preplaced=...)` and validate via `day1_referee.score()`.

## 5. What Went Wrong in My First QUBO (`day3_qubo.py`) & How I Fixed It
- **What went wrong:** My initial prototype (`day3_qubo.py`) encoded $\sum w'_k x_k + \sum 2^b s_b = P'$ quadratically with binary slack bits. Squaring kilogram weights produced quadratic coefficients (`~10^5`) that crushed `[0, 1]` volume rewards and made the BQM dense (`all-to-all` couplings). Simulated annealing froze into invalid states across all 4 datasets: **`0%` raw feasibility**, **`96.31 s` (`medium`) / `204.05 s` (`large`) / `212.92 s` (`large_weight_stress`)** wall times, and post-fill results worse than equal-time greedy everywhere (`46.75%`–`56.27%`).
- **How I fixed it:** Replaced slack-bit constraints with the sparse conflict-only formulation (`day3_hybrid.py`), linear `mu` weight pricing, and mirror candidates. Raw feasibility jumped from **`0% -> 80%`** across all 4 datasets, runtime on `large_weight_stress` dropped **`15.5×`** (`212.92 s -> 13.74 s`), and `small` / `medium` matched candidate CP-SAT optimality while beating equal-time greedy restarts.

## 6. Limitations Found & How I Addressed Them
1. **Discrete candidate ceiling vs. continuous 3D CP-SAT:** Restricting `600` pre-built candidate placements caps `medium` at `65.65%` vs full CP-SAT's `68.15%`, and `large` at `66.79%` vs `75.13%` (`84.84%` bound). Documented via `exact_over_candidates` so candidate generation limits are cleanly separated from SA solver limits.
2. **Annealing gap & graph density scaling:** On `small` (`10` pkgs), `600` candidates share tighter front/back overlaps (`122,937` conflict edges vs `47,300` on `large`), explaining why `small` took `58.88 s` while `large` took `13.63 s`. On `large` (`20` pkgs), `reads=50, sweeps=1000` still lost `3.34` points inside its candidate pool (`63.45%` vs `66.79%`) and trailed `19,687` equal-time greedy restarts (`66.57%`) — recorded honestly for Day 4 tuning (`sweeps`, `cap`, `pimc` vs `sa` comparison).
3. **20% raw infeasibility on 1 of 5 seeds:** Recorded raw duplicate/overlap/overweight counts explicitly before `repair()` guarantees `valid=True`.

## 7. Output & Verified Results ([results_day3_hybrid.csv](../outputs/day3/results_day3_hybrid.csv))

- **Tests:** **`29 passed in 15.31s`** ([test_day3_hybrid.py](../tests/test_day3_hybrid.py)) and **`98 passed in 13.04s`** across the full suite.

| Dataset | Cands / Conflicts | `mu` | Raw Valid (dup / ov / wt) | QUBO Final (Best / Mean) | Cand CP-SAT (`20 s`) | Equal-Time Greedy | Full CP-SAT (`30 s`) | Wall (`s`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`small`** (`10` pkgs) | `600` / `122,937` | `0.0` | `80%` (`3 / 2 / 0`) | **`58.48%`** / `56.63%` (`5/10`, `0` float) | **`58.48% OPTIMAL`** | `56.55%` (`340,168`) | `58.48% OPTIMAL` (`0.2 s`) | `58.88` |
| **`medium`** (`12` pkgs) | `600` / `93,857` | `0.0` | `80%` (`7 / 2 / 1`) | **`65.65%`** / `63.88%` (`8/12`, `3` float) | **`65.65% OPTIMAL`** | `63.45%` (`103,665`) | `68.15% OPTIMAL` (`0.1 s`) | `27.38` |
| **`large`** (`20` pkgs) | `600` / `47,300` | `0.0` | `80%` (`8 / 4 / 0`) | **`63.45%`** / `58.58%` (`14/20`, `6` float) | **`66.79% FEASIBLE`** | `66.57%` (`19,687`) | `75.13% FEASIBLE` (`84.84%` ceil, `30.0 s`) | `13.63` |
| **`large_weight_stress`** (`20` pkgs) | `600` / `58,672` | `1.0` | `80%` (`8 / 0 / 1`) | **`60.61%`** / `55.33%` (`13/20`, `4` float) | **`60.31% FEASIBLE`** | `60.65%` (`55,550`) | `67.50% OPTIMAL` (`0.3 s`) | `13.74` |

![Day 3 hybrid QUBO on medium dataset](../outputs/day3/medium/hybrid_medium.png)
