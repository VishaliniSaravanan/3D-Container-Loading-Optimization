# Day 2 Log — Classical Baseline, CP-SAT Reference & 3D Visualisation

**Date:** 2026-12-08  

## Goal for Today
Implement the Day 2 classical baseline using candidate points (`(0,0,0)` + 3 adjacent points per box), create the `20`-package large dataset (`70–180 cm`), compare placement rules and orderings with validated scores and `perf_counter()` timing, compute a geometry-free upper bound, and build interactive + static 3D visualisations.

## Tasks / Activities Worked On
- Built `candidate_points` (deduplicated, bounded, sorted `(z, y, x)`), `greedy_pack` across `4` descending orderings (`volume`, `longest_edge`, `weight`, `footprint`) × `3` placement rules (`first_feasible`, `lowest_z_then_x`, `tight_far_wall`), and `run_restarts` (`2,000` random permutations, `seed=42`).
- Generated and saved the `20`-package large dataset (`data_large/`, sides `70–180 cm`, `116.4%` volume, `8,355 kg` payload).
- Replaced an `O(2^n)`-RAM NumPy subset bound with an exact `O(n)`-memory DFS branch-and-bound (`volume_upper_bound`).
- Added an informational `unsupported()` overhang check counting boxes at `z > 0` with `< 100%` base coverage.
- Added `day2_cpsat_reference.py` using OR-Tools CP-SAT (`60 s` limit, `workers=8`) to prove tight 3D bounds.
- Built `visualize_3d.py` producing offline interactive Plotly HTML files (hover tooltips, `#pid` labels, utilisation %, unpacked PIDs) and 3 camera-angle static PNGs per layout.
- Reorganized the repository into `tests/`, `docs/`, `logs/`, and `outputs/day2/{greedy,cpsat}/{medium,large}/`, and pushed to GitHub (`main` + `day2-done`).
- Added `StageTimer` (`timing.py`) to separate `pack`, `validate`, and `total_wall` times, built the 4-tier synthetic `datasets/` suite (`build_datasets.py`: `small`, `medium`, `large`, `large_weight_stress` with bisected payload for a `~72%` bound), added `audit_dataset.py`, and upgraded `draw()` to a 2-panel (3D + top-down floor plan) figure.

## What I Built
- `day2_strong_baseline.py`: Candidate-point greedy/restarts baseline, `StageTimer` stage breakdown, `--all` flag for `datasets/`, `make_large_dataset`, `unsupported()` check, and `O(n)` DFS upper bound.
- `day2_cpsat_reference.py`: OR-Tools CP-SAT exact/bounded 3D solver with referee validation and visual exports.
- `timing.py`, `build_datasets.py`, `audit_dataset.py`: Stage timer, 4-tier synthetic dataset builder (`small`, `medium`, `large`, `large_weight_stress`), and JSON hardness/type auditor.
- `visualize_3d.py`: Offline Plotly HTML exporter (D6) and 3-angle 2-panel PNG exporter (D5).
- `tests/test_day2_strong_baseline.py`, `tests/test_day2_cpsat_reference.py`, `tests/test_visualize_3d.py`, `tests/test_timing.py`, `tests/test_datasets.py`: Unit tests covering packing, skips, payload limits, determinism, bounds, overhangs, CP-SAT, stage timers, dataset suite constraints, and HTML/PNG generation.
- `outputs/day2/`: Benchmark CSVs (`results_day2_strong.csv`, `results_day2_cpsat.csv`), layout JSONs, interactive HTMLs, and multi-angle PNGs organized by solver and dataset.

## Commands I Ran
```powershell
pip install plotly ortools pytest
python build_datasets.py
python audit_dataset.py datasets/*/dataset.json
python day2_strong_baseline.py --all
python visualize_3d.py --all
python day2_cpsat_reference.py --seconds 60 --all
```

## Outcomes / Deliverables & Results
- **4-tier classical benchmarks (`outputs/day2/greedy/results_day2_strong.csv` & `outputs/day2/cpsat/results_day2_cpsat.csv`):**

| Dataset | Single-Pass Best | Restarts (`×2000`, `StageTimer`) | OR-Tools CP-SAT (`60 s`) | 1D Bound |
| :--- | :--- | :--- | :--- | :--- |
| `small` (`10` pkgs) | `50.63%` (`3/10`) | **`56.55%`** (`4/10`, `0.38 s` wall / `0.25 s` pack, `0` float) | **`58.48%` OPTIMAL** (`5/10`, `0.22 s`, `0` float) | `99.95%` |
| `medium` (`12` pkgs) | `57.41%` (`6/12`) | **`63.45%`** (`7/12`, `0.68 s` wall / `0.44 s` pack, `1` float) | **`68.15%` OPTIMAL** (`8/12`, `0.08 s`, `3` float) | `99.95%` |
| `large` (`20` pkgs) | `61.46%` (`11/20`) | **`63.83%`** (`14/20`, `3.16 s` wall / `2.26 s` pack, `3` float) | **`75.16%` FEASIBLE** (`15/20`, `84.84%` bound, `60.07 s`, `5` float) | `100.00%` |
| `large_weight_stress` (`20` pkgs) | `53.26%` (`7/20`) | **`57.53%`** (`11/20`, `1.09 s` wall / `0.56 s` pack, `2` float) | **`67.50%` OPTIMAL** (`12/20`, `0.39 s`, `5` float) | `72.42%` |

*(Prior test run: `58 passed in 6.07s` before adding `test_timing.py` and `test_datasets.py`; run `pytest -q` to verify the full suite.)*
- **Benchmark comparison (`medium`: 12 pkgs, `128.8%` vol; `large`: 20 pkgs, `116.4%` vol):**

| Dataset | Method | Status | Packed | Utilisation | Upper Bound | Floating | Time (`s`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Medium | Single-pass best (`first_feasible / volume`) | Heuristic | `6/12` | `57.41%` | `99.95%` (1D) | `1` | `0.0002` |
| Medium | Restarts (`2,000` orders, `first_feasible`) | Heuristic | `7/12` | **`63.45%`** | `99.95%` (1D) | `1` | `0.908` |
| Medium | OR-Tools CP-SAT (`60 s`) | **`OPTIMAL`** | **`8/12`** | **`68.15%`** | **`68.15%` (3D)** | `4` | `0.2–0.5` |
| Large | Single-pass best (`tight_far_wall / longest_edge`) | Heuristic | `11/20` | `61.46%` | `100.00%` (1D) | `3` | `0.0008` |
| Large | Restarts (`2,000` orders, `first_feasible`) | Heuristic | `14/20` | **`63.83%`** | `100.00%` (1D) | `3` | `2.451` |
| Large | OR-Tools CP-SAT (`60 s`, run 1) | `FEASIBLE` | `15/20` | `75.16%` | `87.77%` (3D) | `4` | `60.1` |
| Large | OR-Tools CP-SAT (`60 s`, run 2) | `FEASIBLE` | `16/20` | `75.13%` | `80.01%` (3D) | `8` | `60.1` |

- **By-eye visual check:** On medium greedy restarts (`63.45%`), all 6 floor boxes (`8, 11, 2, 6, 4, 3`) sit flush with `pid 1` overhanging `pid 2` by `42 cm` in `x` and `11 cm` in `y`. On medium CP-SAT (`68.15%`), 4 boxes are flagged by `unsupported()` (including `pid 4` hovering at `z=176` and `pid 1` at `z=135` above `pid 2`):

![Day 2 best greedy restarts on medium](../outputs/day2/greedy/medium/day2_best_medium_front_iso.png)
![Day 2 CP-SAT optimal on medium](../outputs/day2/cpsat/medium/day2_cpsat_medium_front_iso.png)

## Decisions & Changes Made
- **Upgraded from single-pass FFD to 4×3 + 2,000 random restarts:** Raised the classical benchmark from `57.41%` to `63.45%` (medium) and `55.57%` to `63.83%` (large), preventing Day 3 QUBO from competing against an artificially weak bar.
- **Added OR-Tools CP-SAT as an exact 3D reference:** Replaced the weak `99.95%` / `100.00%` 1D upper bound with a proven 3D ceiling (`68.15%` medium optimal, `80.01%` large proven bound), revealing that candidate-point restarts are within `4.70` percentage points of global optimality on medium.
- **Dual visual outputs:** Kept interactive offline Plotly HTML for live demos (D6) and multi-angle Matplotlib PNGs for reports (D5).
- **Cleaned folder hierarchy:** Split tests, docs, logs, and outputs into dedicated directories to avoid root clutter.

## Blockers, Problems & Fixes
- **`volume_upper_bound` memory scaling:** Initial `np.concatenate` approach used `O(2^n)` RAM; replaced with `O(n)`-memory DFS branch-and-bound.
- **CP-SAT run-to-run variance on `large`:** Multi-threaded `workers=8` search under a `60 s` wall-clock timeout yielded `75.16%` (`87.77%` bound) on run 1 vs. `75.13%` (`80.01%` bound) on run 2.
- **Nested folder lock on Windows:** Moving files out of `container_loading_day1/` left the empty wrapper locked until Explorer/IDE handles closed; resolved by opening `Container_Optimization` directly.
- **`pip` protobuf warning:** Installing `ortools 9.15.6755` upgraded global `protobuf` to `6.33.6` (warnings only for unrelated global Google packages; project tests unaffected).

## Open Questions / Risks
- Should I keep the current `medium` (`12` pkgs) and `large` (`20` pkgs) datasets or expand into a 4-tier `datasets/{small, medium, large, large_weight_stress}` suite (with tighter weight constraints)?
- With `dimod` + `neal` on Day 3, candidate-point counts must stay pruned so quadratic overlap/assignment penalty terms remain manageable for simulated annealing.

## Next Steps / Plan for Tomorrow (Day 3)
1. Formulate the hybrid QUBO model over reduced candidate placements (volume reward + one-placement-per-package penalty + pairwise overlap penalty + payload penalty).
2. Solve via `dimod` + `neal` simulated annealing and implement a classical feasibility repair pass validated by the Day 1 referee.
3. Benchmark Day 3 QUBO against Day 2's `63.45%` / `63.83%` classical bar and CP-SAT's `68.15%` / `75.16%` reference.
