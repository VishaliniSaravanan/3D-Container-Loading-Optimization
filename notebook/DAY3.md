# Day 3 Engineering Notebook — Sparse Hybrid Classical + QUBO Prototype

**Date:** 2026-12-09 to 2026-12-10

## Goal
Build a reduced candidate-placement set, formulate a QUBO selection model with assignment and overlap conflict penalties, solve with `dwave-samplers` simulated annealing across multiple seeds, apply classical repair + backfill for exact feasibility, and attribute QUBO performance cleanly against equal-time greedy restarts and exact candidate-set CP-SAT.

## What Went Wrong in My First Prototype (`day3_qubo.py`) & How I Fixed It

### 1. Quadratic binary slack encoding created a dense, badly scaled QUBO (`96–213 s`, `0%` raw feasibility)
- **What went wrong:** In `day3_qubo.py`, I encoded the payload weight constraint quadratically using binary slack variables ($\lambda_{\text{weight}}(\sum w'_k x_k + \sum 2^b s_b - P')^2$). That single squared term:
  1. **Destroyed sparsity:** Every candidate variable coupled quadratically with every other candidate variable and every slack bit, turning the graph almost completely dense across `177` (`small`), `424` (`medium`), `614` (`large`), and `612` (`large_weight_stress`) variables.
  2. **Dwarfed the volume rewards:** Squared integer kilogram terms (`~10^5`) completely overwhelmed `[0, 1]` volume rewards (`-r_k`), creating steep, rugged energy barriers that froze `SimulatedAnnealingSampler`.
  3. **Failed on runtime and quality:** Across all 4 datasets, raw solver feasibility was **`0%`**, wall-clock runtimes ballooned to **`10.68 s` (`small`), `96.31 s` (`medium`), `204.05 s` (`large`), and `212.92 s` (`large_weight_stress`)**, and post-repair results trailed equal-time greedy restarts everywhere (`46.75%` vs `56.55%` on `small`; `56.27%` vs `63.45%` on `medium`; `53.47%` vs `67.85%` on `large`; `49.94%` vs `63.18%` on `large_weight_stress`).
- **How I fixed it (`day3_hybrid.py`):**
  1. **Eliminated slack variables and kept the BQM sparse (`build_qubo`):** Quadratic couplings exist **only** between conflicting pairs `(same pid)` or `(3D spatial overlap)` using vectorised NumPy overlap detection (`conflict_pairs()`). With rewards $r_k = \text{vol}_k / V_{\max} \le 1$, choosing $\lambda = 1.1 > 1$ proves that dropping either box from an active conflicting pair changes energy by at most $r_k - \lambda \le -0.1 < 0$, keeping the QUBO ground state conflict-free without large penalty distortion (verified exhaustively across 12 `ExactSolver` cases and an explicit `lam = 0.5` failure test).
  2. **Adaptive linear weight price (`weight_is_binding` + `mu`):** Instead of quadratic slack couplings, `weight_is_binding()` compares exact DFS `volume_upper_bound` with and without payload weight (`95%` threshold). On geometry-bound datasets (`small`, `medium`, `large`), `mu = 0.0` so annealing does not avoid useful dense cargo; on payload-bound `large_weight_stress`, `mu = 1.0` automatically activates a linear term `+(w_k / payload) * x_k`, while `repair()` enforces exact `payload_kg` feasibility by dropping lowest `volume / weight_kg` items if needed.
  3. **Mirror-augmented candidate pool (`mirror_variants`):** Reflecting the top `15` greedy layouts across length (`L - x - l`), width (`W - y - w`), and both axes lets the QUBO combine boxes packed from the origin with boxes packed against the far wall—a recombination that no single greedy pass produces.
  4. **Fast repair + backfill (`repair`):** Decodes the best SA read, greedily accepts highest-volume non-conflicting boxes, trims overweight boxes by lowest volume-per-kg, backfills remaining unplaced packages via `greedy_pack(..., preplaced=...)`, and validates via `score()` from `day1_referee.py`.

### 2. Remaining behavior & bottlenecks observed after the fix
- **Why `small` (`47.77 s`) took longer than `large` (`21.03 s`):** With `--cap 600`, `10` packages share `~60` placements per package in the same front/back regions, creating **`122,937`** conflict couplings (`~68%` graph density), whereas `20` packages across `600` candidates only had **`47,300`** conflicts (`~26%` density) — `2.6×` fewer quadratic edges per SA sweep.
- **Why `large` QUBO (`63.45%`) trailed equal-time greedy (`66.57%`) and full CP-SAT (`75.13%`):** First, restricting `20` packages to `600` discrete candidates caps any candidate selector at `67.45%` (`exact_over_candidates`), already `7.68` points below full continuous-coordinate CP-SAT (`75.13%`). Second, simulated annealing with `reads=50, sweeps=1000` dropped `4.00` percentage points inside that candidate pool (`63.45%` vs `67.45%`), while `greedy_equal_time` executed `25,655` full greedy restarts in the same `21.03 s` wall time to hit `66.57%`.

## Observed Benchmark Results (`outputs/day3/results_day3_hybrid.csv`)
Run command: `python day3_hybrid.py --full-cpsat-seconds 30` (`cap=600, top_k=15, seeds=5, reads=50, sweeps=1000, lam=1.1`):

| Dataset | Conflicts (`mu`) | Raw Valid | Hybrid Pre-Fill Best / Mean | Hybrid Final Best / Mean | Cand CP-SAT Ceiling | Equal-Time Greedy | Full CP-SAT (`30 s`) | Wall (`s`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`small`** (`10` pkgs) | `122,937` (`0.0`) | **`80%`** | `58.48%` / `56.63%` | **`58.48%`** / `56.63%` (`5/10`, `0` float) | **`58.48% OPTIMAL`** | `56.55%` (`178,248`) | `58.48% OPTIMAL` | `47.77` |
| **`medium`** (`12` pkgs) | `93,857` (`0.0`) | **`80%`** | `65.65%` / `63.72%` | **`65.65%`** / `63.88%` (`8/12`, `3` float) | **`65.65% OPTIMAL`** | `63.45%` (`76,947`) | `68.15% OPTIMAL` | `33.83` |
| **`large`** (`20` pkgs) | `47,300` (`0.0`) | **`80%`** | `63.45%` / `56.95%` | **`63.45%`** / `58.58%` (`14/20`, `6` float) | **`67.45% FEASIBLE`** | `66.57%` (`25,655`) | `75.13% FEASIBLE` (`80.01%` ceil) | `21.03` |
| **`large_weight_stress`** (`20` pkgs) | `58,672` (`1.0`) | **`80%`** | `58.35%` / `52.98%` | **`60.61%`** / `55.33%` (`13/20`, `4` float) | **`60.70% FEASIBLE`** | `60.65%` (`57,538`) | `67.50% OPTIMAL` | `16.90` |

- **Pytest verification:** `22 passed in 20.20s` (`tests/test_day3_hybrid.py`), **`91 passed in 12.70s`** across the full repository suite.

![Day 3 hybrid QUBO on medium dataset](../outputs/day3/medium/hybrid_medium.png)

## Reference Files
- Detailed log: [logs/DAY3_LOG.md](../logs/DAY3_LOG.md)
- Day 3 report: [docs/DAY3_REPORT.md](../docs/DAY3_REPORT.md)
- Mathematical QUBO spec: [DAY3_QUBO_DESIGN.md](DAY3_QUBO_DESIGN.md)
- Sparse hybrid module: [day3_hybrid.py](../day3_hybrid.py)
- Hybrid test suite: [tests/test_day3_hybrid.py](../tests/test_day3_hybrid.py)
