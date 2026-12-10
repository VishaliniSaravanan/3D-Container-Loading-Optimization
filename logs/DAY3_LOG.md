# Day 3 Log — Sparse Hybrid Classical + QUBO Prototype

**Date:** 2026-12-09 to 2026-12-10

## Goal for Today
Create a reduced candidate-placement set, formulate a QUBO selection model with assignment and overlap conflict penalties, solve with simulated annealing (`dwave-samplers`) across multiple seeds, implement a classical repair + backfill pipeline validated by the Day 1 referee, and benchmark cleanly against candidate-set CP-SAT and equal wall-clock greedy restarts.

## Tasks / Activities Worked On
- Installed `dimod` (`0.12.24`) and `dwave-samplers` (`1.9.0`) and recorded project dependencies in `requirements.txt`.
- Built and ran an initial dense slack-bit QUBO prototype (`day3_qubo.py`) across all 4 tiers + `--ablation` (`large`, `cap=300`), diagnosed why it timed out slowly (`96–213 s`) with `0%` raw feasibility, and removed it cleanly.
- Implemented the sparse hybrid QUBO pipeline (`day3_hybrid.py`) with `mirror_variants()` candidate generation (`top_k=15`, `n_random=2000`, `cap=600` + round-robin corner fill), vectorised `conflict_pairs()`, sparse `build_qubo()` (`lam=1.1`, adaptive `mu`), modular `make_sampler()` / `solve_qubo()` (`sa`, `pimc` simulated quantum annealing, `tabu`, `steepest`, `random`, or any `dimod.Sampler`), `repair()` with detailed raw violation counters and `greedy_pack(..., preplaced=...)` backfill, `exact_over_candidates()`, and `greedy_equal_time()`.
- Wrote `tests/test_day3_hybrid.py` covering `12` exhaustive `ExactSolver` small-instance ground states, `lam=0.5` penalty breakdown proof, exact vs vectorised conflict checks, BQM sparsity invariants, mirror validity, broken-input `repair()`, candidate ceiling bounds, `weight_is_binding()`, end-to-end determinism, and parametrized tests over all 5 modular solver backends + arbitrary `dimod.RandomSampler()` injection (`7` new modular-backend test cases added after the initial `22`-test run).
- Documented the QUBO mathematical formulation and modular backend architecture inside `docs/DAY3_REPORT.md` and `DECISIONS.md` (#14–#15), moved source modules cleanly into `src/`, and recorded the Day 3 run across all 4 datasets (`outputs/day3/results_day3_hybrid.csv`).

## What I Built
- [src/day3_hybrid.py](../src/day3_hybrid.py): Sparse hybrid candidate + QUBO + SA + repair/backfill pipeline with `StageTimer` attribution, equal-time greedy, candidate CP-SAT ceiling, and optional full CP-SAT comparison.
- [tests/test_day3_hybrid.py](../tests/test_day3_hybrid.py): `29` unit, exact-ground-state, modular-backend, property, and integration tests.
- [docs/DAY3_REPORT.md](../docs/DAY3_REPORT.md): Formal Day 3 report incorporating QUBO mathematical formulation (variables, objective, penalties), brief comparison, fixes, limitations, and benchmark results.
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
- **Tests:** **`29 passed in 15.31s`** in `tests/test_day3_hybrid.py` (including all `5` modular solver backends `sa`, `pimc`, `tabu`, `steepest`, `random` plus `dimod.RandomSampler()` injection, `12` exhaustive `ExactSolver` proofs, and `lam = 0.5` breakdown checks) and **`98 passed in 13.04s`** across the full repository suite.
- **4-tier sparse hybrid benchmark (`outputs/day3/results_day3_hybrid.csv`, `sampler=sa, cap=600, seeds=5, reads=50, sweeps=1000, lam=1.1`):**

| Dataset | Conflicts | `mu` | Raw Valid (dup / ov / wt) | Pre-Fill Best / Mean | Post-Fill Best / Mean | Packed / Float | Cand CP-SAT (`20 s`) | Equal-Time Greedy | Full CP-SAT (`30 s`) | Wall (`s`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`small`** | `122,937` | `0.0` | `80%` (`3 / 2 / 0`) | `58.48%` / `56.63%` | **`58.48%`** / `56.63%` | `5/10` / `0` | **`58.48% OPTIMAL`** | `56.55%` (`340,168` iters) | `58.48% OPTIMAL` (`0.2 s`) | `58.88` |
| **`medium`** | `93,857` | `0.0` | `80%` (`7 / 2 / 1`) | `65.65%` / `63.72%` | **`65.65%`** / `63.88%` | `8/12` / `3` | **`65.65% OPTIMAL`** | `63.45%` (`103,665` iters) | `68.15% OPTIMAL` (`0.1 s`) | `27.38` |
| **`large`** | `47,300` | `0.0` | `80%` (`8 / 4 / 0`) | `63.45%` / `56.95%` | **`63.45%`** / `58.58%` | `14/20` / `6` | **`66.79% FEASIBLE`** | `66.57%` (`19,687` iters) | `75.13% FEASIBLE` (`84.84%` ceil, `30.0 s`) | `13.63` |
| **`large_weight_stress`** | `58,672` | `1.0` | `80%` (`8 / 0 / 1`) | `58.35%` / `52.98%` | **`60.61%`** / `55.33%` | `13/20` / `4` | **`60.31% FEASIBLE`** | `60.65%` (`55,550` iters) | `67.50% OPTIMAL` (`0.3 s`) | `13.74` |

- **Timing breakdown (`s`):**
  - `small`: `58.88 s` (`candidates=0.42`, `qubo=0.84`, `annealing=57.61`, `repair=0.00`, `referee=0.00`)
  - `medium`: `27.38 s` (`candidates=0.54`, `qubo=0.31`, `annealing=26.53`, `repair=0.01`, `referee=0.00`)
  - `large`: `13.63 s` (`candidates=1.71`, `qubo=0.17`, `annealing=11.74`, `repair=0.01`, `referee=0.00`)
  - `large_weight_stress`: `13.74 s` (`candidates=0.54`, `qubo=0.21`, `annealing=12.99`, `repair=0.01`, `referee=0.00`)

## Decisions & Changes Made
- **Replaced quadratic slack-bit payload constraints with adaptive linear pricing (`mu`) + classical trim (`repair()`):** Eliminates the dense `O(N²)` weight graph that stalled SA and drops `large_weight_stress` wall time (`212.92 s -> 13.74 s`, `15.5×` faster) while raising `raw_valid_pct` from `0% -> 80%`.
- **Used `lam = 1.1` on sparse conflict edges:** Lowest value above `1.0` needed to prove conflict-free ground states while preserving small energy gaps for annealing.
- **Included `mirror_variants()` in candidate generation:** Let QUBO combine origin-packed and far-wall-packed boxes, hitting `65.65%` on `medium` (`+2.20` points above equal-time greedy's `63.45%`).

## Blockers, Problems & Fixes
- **Dense slack-bit QUBO failure in `day3_qubo.py`:** Encoding $\sum w'_k x_k + \sum 2^b s_b = P'$ squared kilogram penalties up to `~10^5` against `[0, 1]` volume rewards and coupled every pair of variables, yielding `0%` raw feasibility (`96.31 s` on `medium`, `204.05 s` on `large`, `212.92 s` on `large_weight_stress`) and worse post-fill scores than equal-time greedy. Fixed completely by `day3_hybrid.py`'s sparse conflict-only BQM (`80%` raw feasibility on all 4 sets, `13.6–58.9 s` wall time).
- **Wrong CP-SAT module import & unanchored paths in temp draft:** Fixed `from cpsat_reference import solve` -> `from day2_cpsat_reference import solve` and anchored `--out` and `datasets/` to `BASE_DIR`.
- **`small` SA runtime exceeding `large` (`57.61 s` vs `11.74 s`):** Caused by `10` packages packed into `600` candidates sharing denser overlap regions (`122,937` edges on `small` vs `47,300` on `large`).
- **20-package scaling gap on `large` (`63.45%` QUBO vs `66.57%` equal-time greedy vs `75.13%` full CP-SAT):** Candidate cap (`600`) across 20 boxes plus SA sweep noise left a `3.34`-point gap to `exact_over_candidates` (`66.79% FEASIBLE`) and `11.68` points to continuous-coordinate CP-SAT (`75.13%`).

## Open Questions / Risks
- On `large` (`20` packages), increasing candidate diversity or tuning sweeps/cap might close the gap to `67.45%` candidate optimum, whereas full CP-SAT (`75.13%`) benefits from unconstrained coordinates (`floating=6+`).
- Multi-seed `80%` raw feasibility means 1 of 5 seeds still produces a minor conflict/overweight raw sample that `repair()` cleanly fixes.

## Next Steps / Plan for Tomorrow (Day 4)
1. Run sensitivity / stress checks (parameter sweeps, failure-mode & repair diagnostics, floating/support audit, and runtime scaling) and verify all deliverables (`D1`–`D6`) for final reporting on Day 5.
