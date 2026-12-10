# Day 3 Documentation — Sparse Hybrid Classical + QUBO Prototype

**Status:** Complete ([day3_hybrid.py](../day3_hybrid.py), [DAY3_QUBO_DESIGN.md](../notebook/DAY3_QUBO_DESIGN.md))  
**Builds on:** [day1_referee.py](../day1_referee.py) (referee, scoring rule, and `draw()`), [day2_strong_baseline.py](../day2_strong_baseline.py) (orderings, rules, candidate points, `greedy_pack` with `preplaced`, DFS bound, `unsupported()`), and [day2_cpsat_reference.py](../day2_cpsat_reference.py) (full 3D reference).

## 1. What Changed from the Initial Dense QUBO (`day3_qubo.py`) to `day3_hybrid.py`

| Aspect | Initial `day3_qubo.py` (Replaced) | Final `day3_hybrid.py` |
| :--- | :--- | :--- |
| **Candidate Pool** | Single greedy pool + candidate points (`cap=600`) | Top `15` distinct layouts + **3 mirror reflections** (`L-x-l`, `W-y-w`, both) + round-robin corner fill (`cap=600`) |
| **Payload Constraint** | Quadratic slack-bit equality $(\sum w'_k x_k + \sum 2^b s_b - P')^2$ | **Sparse linear price** `mu * (w_k / payload)` auto-enabled via `weight_is_binding()`, exact enforcement in `repair()` |
| **Graph Structure** | Nearly dense all-to-all couplings (`~188k`+ edges with slack bits) | **Sparse conflict-only** couplings (same `pid` or 3D box overlap) |
| **Penalty Scale** | `lambda = 1.5 * max(r)` plus huge quadratic weight scale (`~10^5`) | **`lam = 1.1`** against $r_k \le 1$, proving conflict-free ground states with shallow barriers |
| **Raw Feasibility** | **`0%`** across all 4 datasets | **`80%`** across all 4 datasets |
| **Wall Time (`large` / `stress`)** | `204.05 s` / `212.92 s` | **`21.03 s` / `16.90 s`** (`9.7×`–`12.6×` faster) |

## 2. How My Hybrid Pipeline Works

1. **Candidate Generation (`generate_candidates`):** Generates layouts from `4` orderings × `3` placement rules + `2,000` random restarts (`seed=42`), keeps the top `15` distinct layouts and their `4` mirror variants (`mirror_variants`), ranks candidates by best layout volume, and tops up any spare room below `--cap 600` with corner placements round-robin by package.
2. **Vectorised Conflict Detection (`conflict_pairs`):** Uses NumPy broadcasting over `Candidate` coordinates to find every `same_package_pairs` and `overlap_pairs` index tuple in milliseconds.
3. **Sparse QUBO Construction (`build_qubo`):** Assigns one binary variable $x_k$ per candidate with objective:
   $$E(x) = -\sum_k \frac{\text{vol}_k}{V_{\max}} x_k + \mu \sum_k \frac{w_k}{\text{payload}} x_k + \lambda \sum_{(k,l) \in \mathcal{C}} x_k x_l$$
   With $r_k = \text{vol}_k / V_{\max} \le 1$ and $\lambda = 1.1$, flipping either conflicting variable $x_b: 1 \to 0$ lowers energy by at least `0.1`. `weight_is_binding()` sets `mu = 1.0` when payload reduces the 1D upper bound below `95%` (`large_weight_stress`), and `0.0` otherwise.
4. **Modular QUBO Samplers (`make_sampler`, `solve_qubo`):** Satisfying Section 8 of the project brief, `solve_qubo()` inspects `sampler.sample` parameters dynamically so any `dimod.Sampler` or `--sampler` flag (`sa`, `pimc` path-integral simulated quantum annealing, `tabu`, `steepest`, `random`) runs without code changes.
5. **Feasibility Repair & Backfill (`repair`):** Logs exact raw solver breakdown (`raw_duplicates`, `raw_overlap_pairs`, `raw_overweight_runs`, `raw_ok`), greedily retains non-conflicting candidates by decreasing volume, trims lowest `volume / weight_kg` items if overweight, backfills unplaced packages via `greedy_pack(..., preplaced=...)`, and validates via `score()`.
6. **Fair Attribution:** Every dataset run compares QUBO post-fill utilization against the exact CP-SAT optimum over the identical candidate set (`exact_over_candidates`), an equal wall-clock greedy restart budget (`greedy_equal_time`), and optional full 3D CP-SAT (`day2_cpsat_reference`, logging `t_full_cpsat`).

## 3. Observed Benchmark Results (`outputs/day3/results_day3_hybrid.csv`)

| Dataset | Cands / Conflicts | `mu` | Raw Valid (dup / ov / wt) | QUBO Final (Best / Mean) | Cand CP-SAT (`20 s`) | Equal-Time Greedy | Full CP-SAT (`30 s`) | Wall (`s`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`small`** (`10` pkgs) | `600` / `122,937` | `0.0` | `80%` (`3 / 2 / 0`) | **`58.48%`** / `56.63%` (`5/10`, `0` float) | **`58.48% OPTIMAL`** | `56.55%` (`340,168`) | `58.48% OPTIMAL` (`0.2 s`) | `58.88` |
| **`medium`** (`12` pkgs) | `600` / `93,857` | `0.0` | `80%` (`7 / 2 / 1`) | **`65.65%`** / `63.88%` (`8/12`, `3` float) | **`65.65% OPTIMAL`** | `63.45%` (`103,665`) | `68.15% OPTIMAL` (`0.1 s`) | `27.38` |
| **`large`** (`20` pkgs) | `600` / `47,300` | `0.0` | `80%` (`8 / 4 / 0`) | **`63.45%`** / `58.58%` (`14/20`, `6` float) | **`66.79% FEASIBLE`** | `66.57%` (`19,687`) | `75.13% FEASIBLE` (`84.84%` ceil, `30.0 s`) | `13.63` |
| **`large_weight_stress`** (`20` pkgs) | `600` / `58,672` | `1.0` | `80%` (`8 / 0 / 1`) | **`60.61%`** / `55.33%` (`13/20`, `4` float) | **`60.31% FEASIBLE`** | `60.65%` (`55,550`) | `67.50% OPTIMAL` (`0.3 s`) | `13.74` |

## 4. What Worked, What Still Limits Performance, and Test Verification

1. **Hybrid QUBO matched or exceeded candidate-pool performance on `small`, `medium`, and `large_weight_stress`:** On `small` (`58.48%`) and `medium` (`65.65%`), QUBO hit `100%` of the CP-SAT candidate ceiling and outperformed `103k–340k` equal-time greedy restarts by **`+1.93` to `+2.20` points** because mirror recombination mixes origin- and far-wall-packed structures. On `large_weight_stress`, `mu = 1.0` + greedy backfill reached `60.61%` (even slightly exceeding the `20 s` non-optimal candidate CP-SAT solution at `60.31% FEASIBLE`).
2. **Candidate ceiling vs. full 3D space:** On `medium` (`65.65%` vs `68.15%`), `large` (`66.79%` vs `75.13%`), and `large_weight_stress` (`60.31%` vs `67.50%`), restricting variables to `600` pre-generated candidates leaves an unrecoverable gap to full continuous-coordinate CP-SAT (which also places more floating boxes).
3. **Simulated annealing scaling on `large` (`63.45%` vs `66.57%` greedy / `66.79%` cand opt):** With 20 packages under `cap=600` and `reads=50, sweeps=1000`, SA lost `3.34` percentage points inside its own candidate graph, whereas `greedy_equal_time` completed `19,687` fast restarts in the same `13.63 s`.
4. **Tests:** **`29 passed in 15.31s`** in [tests/test_day3_hybrid.py](../tests/test_day3_hybrid.py) (including all `5` modular solver backends `sa`, `pimc`, `tabu`, `steepest`, `random`, custom `dimod.RandomSampler()` injection, `12` exhaustive `ExactSolver` ground-state proofs, and explicit `lam = 0.5` breakdown tests), and **`98 passed in 13.04s`** across the full pytest suite.
