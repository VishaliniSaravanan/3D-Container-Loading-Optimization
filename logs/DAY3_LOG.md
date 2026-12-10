# Day 3 Log — Sparse Hybrid Classical + QUBO Prototype

**Date:** 2026-12-09 to 2026-12-10

## Goal for Today
Create a reduced candidate-placement set, formulate a QUBO selection model with assignment and overlap conflict penalties, solve with simulated annealing (`dwave-samplers`) across multiple seeds, implement a classical repair + backfill pipeline validated by the Day 1 referee, and benchmark cleanly against candidate-set CP-SAT and equal wall-clock greedy restarts.

## Tasks / Activities Worked On
- Installed `dimod` (`0.12.24`) and `dwave-samplers` (`1.9.0`) and recorded project dependencies in `requirements.txt`.
- Built and ran an initial dense slack-bit QUBO prototype (`day3_qubo.py`) across all 4 tiers + `--ablation` (`large`, `cap=300`), diagnosed why it timed out slowly (`96–213 s`) with `0%` raw feasibility, and removed it cleanly.
- Implemented the sparse hybrid QUBO pipeline (`day3_hybrid.py`) with `mirror_variants()` candidate generation (`top_k=15`, `n_random=2000`, `cap=600` + round-robin corner fill), vectorised `conflict_pairs()`, sparse `build_qubo()` (`lam=1.1`, adaptive `mu`), multi-seed `solve_qubo()`, `repair()` with `greedy_pack(..., preplaced=...)` backfill, `exact_over_candidates()`, and `greedy_equal_time()`.
- Wrote and ran `tests/test_day3_hybrid.py` covering `12` exhaustive `ExactSolver` small-instance ground states, `lam=0.5` penalty breakdown proof, exact vs vectorised conflict checks, BQM sparsity invariants, mirror validity, broken-input `repair()`, candidate ceiling bounds, `weight_is_binding()`, and end-to-end determinism.
- Documented the QUBO mathematical formulation and engineering notebook pages (`notebook/DAY1.md`, `notebook/DAY2.md`, `notebook/DAY3.md`, `notebook/DAY3_QUBO_DESIGN.md`), updated `DECISIONS.md` (#14), and recorded the Day 3 run across all 4 datasets (`outputs/day3/results_day3_hybrid.csv`).

## What I Built
- [day3_hybrid.py](../day3_hybrid.py): Sparse hybrid candidate + QUBO + SA + repair/backfill pipeline with `StageTimer` attribution, equal-time greedy, candidate CP-SAT ceiling, and optional full CP-SAT comparison.
- [tests/test_day3_hybrid.py](../tests/test_day3_hybrid.py): `22` unit, exact-ground-state, property, and integration tests.
- [notebook/](../notebook/DAY3.md): Organized Day 1–3 engineering notebook summaries plus [DAY3_QUBO_DESIGN.md](../notebook/DAY3_QUBO_DESIGN.md).
- [outputs/day3/](../outputs/day3/results_day3_hybrid.csv): Benchmark CSV plus per-dataset `layout_<name>.json`, `hybrid_<name>.png`, and interactive `hybrid_<name>.html` files.

## Commands I Ran
```powershell
Remove-Item "day3_qubo.py", "tests\test_day3_qubo.py" -ErrorAction SilentlyContinue
Remove-Item "outputs\day3\*" -Recurse -Force -ErrorAction SilentlyContinue
pytest -q tests/test_day3_hybrid.py
python day3_hybrid.py --full-cpsat-seconds 30
pytest -q
```

## Outcomes / Deliverables & Results
- **Tests:** `22 passed in 20.20s` (`tests/test_day3_hybrid.py`), **`91 passed in 12.70s`** across the full suite.
- **4-tier sparse hybrid benchmark (`outputs/day3/results_day3_hybrid.csv`, `cap=600, seeds=5, reads=50, sweeps=1000, lam=1.1`):**

| Dataset | Conflicts | `mu` | Raw Valid | Pre-Fill Best / Mean | Post-Fill Best / Mean | Packed / Float | Cand CP-SAT (`20 s`) | Equal-Time Greedy | Full CP-SAT (`30 s`) | Wall (`s`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`small`** | `122,937` | `0.0` | `80%` | `58.48%` / `56.63%` | **`58.48%`** / `56.63%` | `5/10` / `0` | **`58.48% OPTIMAL`** | `56.55%` (`178,248` iters) | `58.48% OPTIMAL` (`58.48%` ceil) | `47.77` |
| **`medium`** | `93,857` | `0.0` | `80%` | `65.65%` / `63.72%` | **`65.65%`** / `63.88%` | `8/12` / `3` | **`65.65% OPTIMAL`** | `63.45%` (`76,947` iters) | `68.15% OPTIMAL` (`68.15%` ceil) | `33.83` |
| **`large`** | `47,300` | `0.0` | `80%` | `63.45%` / `56.95%` | **`63.45%`** / `58.58%` | `14/20` / `6` | **`67.45% FEASIBLE`** | `66.57%` (`25,655` iters) | `75.13% FEASIBLE` (`80.01%` ceil) | `21.03` |
| **`large_weight_stress`** | `58,672` | `1.0` | `80%` | `58.35%` / `52.98%` | **`60.61%`** / `55.33%` | `13/20` / `4` | **`60.70% FEASIBLE`** | `60.65%` (`57,538` iters) | `67.50% OPTIMAL` (`67.50%` ceil) | `16.90` |

- **Timing breakdown (`s`):**
  - `small`: `47.77 s` (`candidates=0.52`, `qubo=1.05`, `annealing=46.19`, `repair=0.01`, `referee=0.00`)
  - `medium`: `33.83 s` (`candidates=0.78`, `qubo=0.52`, `annealing=32.53`, `repair=0.01`, `referee=0.00`)
  - `large`: `21.03 s` (`candidates=2.39`, `qubo=0.27`, `annealing=18.35`, `repair=0.02`, `referee=0.00`)
  - `large_weight_stress`: `16.90 s` (`candidates=0.57`, `qubo=0.23`, `annealing=16.10`, `repair=0.01`, `referee=0.00`)

## Decisions & Changes Made
- **Replaced quadratic slack-bit payload constraints with adaptive linear pricing (`mu`) + classical trim (`repair()`):** Eliminates the dense `O(N²)` weight graph that stalled SA and drops `large_weight_stress` wall time `12.6×` (`212.92 s -> 16.90 s`) while raising `raw_valid_pct` from `0% -> 80%`.
- **Used `lam = 1.1` on sparse conflict edges:** Lowest value above `1.0` needed to prove conflict-free ground states while preserving small energy gaps for annealing.
- **Included `mirror_variants()` in candidate generation:** Let QUBO combine origin-packed and far-wall-packed boxes, hitting `65.65%` on `medium` (`+2.20` points above equal-time greedy's `63.45%`).

## Blockers, Problems & Fixes
- **Dense slack-bit QUBO failure in `day3_qubo.py`:** Encoding $\sum w'_k x_k + \sum 2^b s_b = P'$ squared kilogram penalties up to `~10^5` against `[0, 1]` volume rewards and coupled every pair of variables, yielding `0%` raw feasibility (`96.31 s` on `medium`, `204.05 s` on `large`, `212.92 s` on `large_weight_stress`) and worse post-fill scores than equal-time greedy. Fixed completely by `day3_hybrid.py`'s sparse conflict-only BQM (`80%` raw feasibility on all 4 sets, `16.9–47.8 s` wall time).
- **Wrong CP-SAT module import & unanchored paths in temp draft:** Fixed `from cpsat_reference import solve` -> `from day2_cpsat_reference import solve` and anchored `--out` and `datasets/` to `BASE_DIR`.
- **`small` SA runtime exceeding `large` (`46.19 s` vs `18.35 s`):** Caused by `10` packages packed into `600` candidates sharing denser overlap regions (`122,937` edges on `small` vs `47,300` on `large`).
- **20-package scaling gap on `large` (`63.45%` QUBO vs `66.57%` equal-time greedy vs `75.13%` full CP-SAT):** Candidate cap (`600`) across 20 boxes plus SA sweep noise left a `4.00`-point gap to `exact_over_candidates` (`67.45%`) and `11.68` points to continuous-coordinate CP-SAT (`75.13%`).

## Open Questions / Risks
- On `large` (`20` packages), increasing candidate diversity or tuning sweeps/cap might close the gap to `67.45%` candidate optimum, whereas full CP-SAT (`75.13%`) benefits from unconstrained coordinates (`floating=6+`).
- Multi-seed `80%` raw feasibility means 1 of 5 seeds still produces a minor conflict/overweight raw sample that `repair()` cleanly fixes.

## Next Steps / Plan for Tomorrow (Day 4)
1. Run sensitivity / stress checks (parameter sweeps, failure-mode & repair diagnostics, floating/support audit, and runtime scaling) and verify all deliverables (`D1`–`D6`) for final reporting on Day 5.
