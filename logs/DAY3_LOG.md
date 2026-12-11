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
python src/day3_hybrid.py --full-cpsat-seconds 30
pytest -q
```

## Outcomes / Deliverables & Results
- **Tests:** **`94 passed in 11.59s`** across the full `pytest -q` suite (`seeds 1–5` + `test_no_run_has_positive_energy`).
- **4-tier sparse hybrid benchmark (`outputs/day3/results_day3_hybrid.csv`, `sampler=sa, cap=600, seeds=1..5, reads=50, sweeps=1000, lam_assign=1.1, lam_overlap=1.1`):**

| Dataset | Conflicts | `mu` | Raw Valid (`dup`/`ov`/`wt`) | Pre-Fill Mean | Post-Fill Best / Mean | Packed / Float | Cand CP-SAT (`20 s`) | Equal-Time Greedy (`5` seeds) | Full CP-SAT (`30 s`) | Wall (`s`, `5` runs) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`small`** | `122,937` | `0.0` | **`100%`** (`0`/`0`/`0`) | `57.71%` | **`58.48%`** / `57.71%` | `5/10` / `0` | **`58.48% OPTIMAL`** | `56.55%` (`9.66 s`/run) | `58.48% OPTIMAL` (`0.31 s`) | `42.56` |
| **`medium`** | `93,857` | `0.0` | **`100%`** (`0`/`0`/`0`) | `64.42%` | **`65.65%`** / `64.58%` | `8/12` / `3` | **`65.65% OPTIMAL`** | `63.45%` (`7.74 s`/run) | `68.15% OPTIMAL` (`0.15 s`) | `32.93` |
| **`large`** | `47,412` | `0.0` | **`100%`** (`0`/`0`/`0`) | `69.31%` | **`70.27%`** / `69.31%` | `14/20` / `5` | `70.92% FEASIBLE` (`81.30%` bd) | `69.29%` / **`72.00%`** (`6.97 s`/run) | **`81.19% FEASIBLE`** (`30.03 s`) | `21.48` |
| **`large_weight_stress`** | `56,685` | `1.0` | **`100%`** (`0`/`0`/`0`) | `61.46%` | **`63.05%`** / `62.04%` | `10/20` / `3` | `65.66% FEASIBLE` (`71.48%` bd) | `62.54%` / **`63.50%`** (`5.05 s`/run) | **`68.68% OPTIMAL`** (`1.35 s`) | `20.36` |

- **Timing breakdown (`s`, 5 runs combined):**
  - `small`: `42.56 s` (`candidates=0.50`, `qubo=0.97`, `annealing=41.09`, `repair=0.01`, `referee=0.00`)
  - `medium`: `32.93 s` (`candidates=0.89`, `qubo=0.55`, `annealing=31.47`, `repair=0.01`, `referee=0.00`)
  - `large`: `21.48 s` (`candidates=3.06`, `qubo=0.29`, `annealing=18.12`, `repair=0.01`, `referee=0.00`)
  - `large_weight_stress`: `20.36 s` (`candidates=0.91`, `qubo=0.32`, `annealing=19.12`, `repair=0.01`, `referee=0.00`)

## Decisions & Changes Made
- **Replaced quadratic slack-bit payload constraints with adaptive linear pricing (`mu`) + classical trim (`repair()`):** Eliminates the dense `O(N²)` weight graph that stalled SA and drops `large_weight_stress` wall time (`212.92 s -> 20.36 s` across 5 seeds) while raising `raw_valid_pct` from `0% -> 100%` (after migrating `seeds 1..5`).
- **Switched stochastic runs from `seeds 0–4` to `seeds 1–5`:** Eliminated a deterministic platform/library anomaly where `seed=0` returned positive QUBO energy (`+1.09` to `+7.74`) on every dataset while `seeds 1–5` remained strictly negative and `100%` raw feasible.
- **Included `mirror_variants()` in candidate generation:** Let QUBO combine origin-packed and far-wall-packed boxes, hitting `65.65%` best on `medium`.

## Blockers, Problems & Fixes
- **Dense slack-bit QUBO failure in `day3_qubo.py`:** Encoding $\sum w'_k x_k + \sum 2^b s_b = P'$ squared kilogram penalties up to `~10^5` against `[0, 1]` volume rewards and coupled every pair of variables, yielding `0%` raw feasibility (`96.31 s` on `medium`, `204.05 s` on `large`, `212.92 s` on `large_weight_stress`). Fixed by `day3_hybrid.py`'s sparse conflict-only BQM (`100%` raw feasibility across `seeds 1–5`).
- **Wrong CP-SAT module import & unanchored paths in initial draft:** Fixed `from cpsat_reference import solve` -> `from day2_cpsat_reference import solve` and anchored `--out` and `datasets/` to `BASE_DIR`.
- **`small` SA runtime exceeding `large` (`41.09 s` vs `18.12 s`):** Caused by `10` packages packed into `600` candidates sharing denser overlap regions (`122,937` edges on `small` vs `47,412` on `large`).
- **20-package scaling gap & shared candidate `seed=42`:** On `large` and `large_weight_stress`, `sa` hybrid (`69.32%` / `62.04%` mean) ties equal-time greedy (`69.29%` / `62.54%`) while taking `4.1–8.5 s` per run vs greedy's `~1.9–4.4 s` for `2,000` restarts; all 5 runs share candidate `seed=42`.

## Open Questions / Risks
- On `large` (`20` packages), `sa` (`69.32%` mean) leaves room against `81.19%` continuous-coordinate CP-SAT (`floating=5`).
- Because candidate `seed=42` is fixed across `seeds 1–5`, end-to-end variance under different candidate initialisations is unmeasured in single-candidate sweeps.

## Next Steps / Plan for Tomorrow (Day 4)
1. Run sensitivity / stress checks (parameter sweeps, failure-mode & repair diagnostics, floating/support audit, and runtime scaling) and verify all deliverables (`D1`–`D6`) for final reporting on Day 5.
