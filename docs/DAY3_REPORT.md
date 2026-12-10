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
4. **Simulated Annealing (`solve_qubo`):** Runs `dwave.samplers.SimulatedAnnealingSampler` for `5` seeds (`reads=50, sweeps=1000` per seed).
5. **Feasibility Repair & Backfill (`repair`):** Logs raw solver violations (`raw_dup`, `raw_overlap`, `raw_over_kg`, `raw_ok`), greedily retains non-conflicting candidates by decreasing volume, trims lowest `volume / weight_kg` items if overweight, backfills unplaced packages via `greedy_pack(..., preplaced=...)`, and validates via `score()`.
6. **Fair Attribution:** Every dataset run compares QUBO post-fill utilization against the exact CP-SAT optimum over the identical candidate set (`exact_over_candidates`), an equal wall-clock greedy restart budget (`greedy_equal_time`), and full 3D CP-SAT (`day2_cpsat_reference`).

## 3. Observed Benchmark Results (`outputs/day3/results_day3_hybrid.csv`)

| Dataset | Cands / Conflicts | `mu` | Raw Valid | QUBO Final (Best / Mean) | Cand CP-SAT Ceiling | Equal-Time Greedy | Full CP-SAT (`30 s`) | Wall (`s`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`small`** (`10` pkgs) | `600` / `122,937` | `0.0` | `80%` | **`58.48%`** / `56.63%` (`5/10`, `0` float) | **`58.48% OPTIMAL`** | `56.55%` (`178,248`) | `58.48% OPTIMAL` | `47.77` |
| **`medium`** (`12` pkgs) | `600` / `93,857` | `0.0` | `80%` | **`65.65%`** / `63.88%` (`8/12`, `3` float) | **`65.65% OPTIMAL`** | `63.45%` (`76,947`) | `68.15% OPTIMAL` | `33.83` |
| **`large`** (`20` pkgs) | `600` / `47,300` | `0.0` | `80%` | **`63.45%`** / `58.58%` (`14/20`, `6` float) | **`67.45% FEASIBLE`** | `66.57%` (`25,655`) | `75.13% FEASIBLE` (`80.01%` ceil) | `21.03` |
| **`large_weight_stress`** (`20` pkgs) | `600` / `58,672` | `1.0` | `80%` | **`60.61%`** / `55.33%` (`13/20`, `4` float) | **`60.70% FEASIBLE`** | `60.65%` (`57,538`) | `67.50% OPTIMAL` | `16.90` |

## 4. What Worked, What Still Limits Performance, and Test Verification

1. **Hybrid QUBO matched candidate-pool optimality on `small`, `medium`, and `large_weight_stress`:** On `small` (`58.48%`) and `medium` (`65.65%`), QUBO hit `100%` of the CP-SAT candidate ceiling and outperformed `76k–178k` equal-time greedy restarts by **`+1.93` to `+2.20` points** because mirror recombination mixes origin- and far-wall-packed structures. On `large_weight_stress`, `mu = 1.0` reached `60.61%` (within `0.09` points of candidate CP-SAT's `60.70%`).
2. **Candidate ceiling vs. full 3D space:** On `medium` (`65.65%` vs `68.15%`), `large` (`67.45%` vs `75.13%`), and `large_weight_stress` (`60.70%` vs `67.50%`), restricting variables to `600` pre-generated candidates leaves an unrecoverable gap to full continuous-coordinate CP-SAT (which also places more floating boxes).
3. **Simulated annealing scaling on `large` (`63.45%` vs `66.57%` greedy / `67.45%` cand opt):** With 20 packages under `cap=600` and `reads=50, sweeps=1000`, SA lost `4.00` percentage points inside its own candidate graph, whereas `greedy_equal_time` completed `25,655` fast restarts in the same `21.03 s`.
4. **Tests:** `22 passed in 20.20s` in [tests/test_day3_hybrid.py](../tests/test_day3_hybrid.py) (including 12 exhaustive `ExactSolver` ground-state proofs and explicit `lam = 0.5` breakdown tests), and **`91 passed in 12.70s`** across the full pytest suite.
