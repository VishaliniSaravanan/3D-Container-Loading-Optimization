# Day 2 Report — Classical Baseline, CP-SAT Reference & 3D Visualisation

**Modules:** [src/day2_strong_baseline.py](../src/day2_strong_baseline.py), [src/day2_cpsat_reference.py](../src/day2_cpsat_reference.py), [src/visualize_3d.py](../src/visualize_3d.py), [src/timing.py](../src/timing.py), [src/build_datasets.py](../src/build_datasets.py), [src/audit_dataset.py](../src/audit_dataset.py)  
**Tests:** [test_day2_strong_baseline.py](../tests/test_day2_strong_baseline.py), [test_day2_cpsat_reference.py](../tests/test_day2_cpsat_reference.py), [test_visualize_3d.py](../tests/test_visualize_3d.py), [test_timing.py](../tests/test_timing.py), [test_datasets.py](../tests/test_datasets.py)  
**Detailed Chronological Log:** [DAY2_LOG.md](../logs/DAY2_LOG.md)

## 1. Goal
Build a strong, deterministic, validated classical baseline over candidate positions, compute meaningful upper bounds across geometry- and weight-limited benchmark tiers, and export both interactive (D6) and static multi-angle (D5) 3D visualisations.

## 2. What Needed to Be Done
- Implement a candidate-point generator (`(0,0,0)` plus 3 adjacent points per placed box, sorted `(z, y, x)`).
- Build a `20`-package oversubscribed large dataset (`70–180 cm` sides, `110–130%` volume).
- Benchmark packing heuristics and orderings with `score()` assertions and separated stage timings.
- Compute geometry-free and exact 3D upper bounds, plus produce 3D container visualisations showing empty space and unpacked IDs.

## 3. What Was Recommended vs. What I Used & Why

| Component | Project Brief Recommendation | What I Implemented & Why |
| :--- | :--- | :--- |
| **Classical Baseline** | FFD / BFD heuristic **or** OR-Tools CP-SAT | Implemented **both**: fast candidate-point heuristic (`4` orderings × `3` rules + `2,000` random restarts) as the fair discrete peer to QUBO, **plus** OR-Tools CP-SAT (`60 s`) to prove tight 3D bounds instead of relying on weak 1D knapsack ceilings. |
| **Test Scenarios** | `10–20` packages; small/medium/large if time permits | Built a deterministic 4-tier suite (`datasets/`: `small` 10, `medium` 12, `large` 20, `large_weight_stress` 20) plus an automated `audit_dataset.py` check. |
| **Timing & Support** | Wall-clock time (solver time separated) | Created `StageTimer` (`timing.py`) splitting `pack`, `validate`, and `total_wall`, plus informational `unsupported()` overhang counting. |
| **Visualisation (D3/D5/D6)** | Plotly or Matplotlib showing boxes, IDs, unused space | Exported both offline self-contained Plotly HTMLs (`visualize_3d.py`, rotate/hover/unpacked IDs for D6) and 3-angle 2-panel PNGs (`front_iso`, `rear_iso`, `top_side` for D5). |

## 4. How It Was Done
1. **Candidate Points (`candidate_points`):** Starts at `(0,0,0)` and appends `(x+l, y, z)`, `(x, y+w, z)`, `(x, y, z+h)` for each placed box, deduplicates, clips within container bounds, and sorts by `(z, y, x)`.
2. **Greedy & Restarts (`greedy_pack`, `run_restarts`):** Skips packages exceeding `payload_kg` or lacking a feasible point so oversized items never block small fillers. Evaluates `4` descending orderings (`volume`, `longest_edge`, `weight`, `footprint`) × `3` placement rules (`first_feasible`, `lowest_z_then_x`, `tight_far_wall`) plus `2,000` random permutations (`seed=42`).
3. **Bounds (`volume_upper_bound`, `day2_cpsat_reference`):** Fast `O(n)`-memory DFS knapsack bound (1D) paired with continuous-coordinate 3D CP-SAT (`workers=8`, `60 s` budget).

## 5. What Went Wrong & How I Fixed It
1. **Broken arithmetic on initial 20-box spec (`40–120 cm`):** Eighteen boxes averaging `80 cm` reach only `~28%` of the container. Fixed `make_large_dataset()` to use `70–180 cm` sides (`9,009 kg` payload on `large` in `datasets/`).
2. **Naive single-pass FFD (`57.41%` medium / `62.72%` large volume-order) set an artificially weak bar:** Fixed by adding `4 × 3` order/rule sweeps and `2,000` random restarts (`63.45%` medium, `67.83%` large).
3. **`O(2^n)` memory spike in `volume_upper_bound()`:** Replaced `np.concatenate` array expansion with an `O(n)`-memory DFS branch-and-bound.
4. **Weak 1D bound (`99.95%` / `100.00%`) overstated potential gains:** Added `day2_cpsat_reference.py` proving true 3D optima (`58.48%` small, `68.15%` medium, `68.68%` weight stress) and added `large_weight_stress` (`3,417 kg` bisected payload, `73.35%` 1D bound) so weight-bound optimization is tested cleanly.
5. **Windows folder locks, `protobuf` warnings & PowerShell syntax traps:** Flattened nested `container_loading_day1/` workspace folders, documented `ortools 9.15` global `protobuf 6.33.6` resolver warnings, and separated chained PowerShell commands without `&&`.

## 6. Limitations Found & How I Addressed Them
- **Mid-air / overhanging boxes in valid layouts:** Visual inspection showed `1` overhanging box (`pid 1`) in Day 2 greedy medium (`63.45%`) and `4–5` floating boxes in CP-SAT (`medium`, `large`, `large_weight_stress`). Added `unsupported()` to report exact floating box counts alongside utilisation instead of hiding the trade-off.
- **CP-SAT timeout bound gap on `large`:** Under a `60 s` limit (`workers=8`), CP-SAT reached `81.19%` (`91.54%` proven 3D bound) without closing optimality. Pinned deterministic seeds where applicable and always report solver status (`OPTIMAL` vs `FEASIBLE`) alongside proven bounds.

## 7. Output & Verified Results

| Dataset | Single-Pass Best | Restarts (`×2000`, `StageTimer`) | OR-Tools CP-SAT (`60 s`) | 1D Bound |
| :--- | :--- | :--- | :--- | :---: |
| **`small`** (`10` pkgs, `7,752 kg`) | `50.63%` (`3/10`, `0.2 ms`) | **`56.55%`** (`4/10`, `0.71 s` wall / `0.46 s` pack, `0` float) | **`58.48%` OPTIMAL** (`5/10`, `0.89 s`, `0` float) | `99.95%` |
| **`medium`** (`12` pkgs, `8,600 kg`) | `57.41%` (`6/12`, `0.6 ms`) | **`63.45%`** (`7/12`, `1.57 s` wall / `0.97 s` pack, `1` float) | **`68.15%` OPTIMAL** (`8/12`, `0.21 s`, `4` float) | `99.95%` |
| **`large`** (`20` pkgs, `9,009 kg`) | `64.20%` (`10/20`, `weight`, `0.7 ms`) | **`67.83%`** (`13/20`, `4.37 s` wall / `3.06 s` pack, `3` float) | **`81.19%` FEASIBLE** (`15/20`, `91.54%` bound, `60.14 s`, `5` float) | `100.00%` |
| **`large_weight_stress`** (`20` pkgs, `3,417 kg`) | `54.41%` (`7/20`, `footprint`, `4.7 ms`) | **`62.14%`** (`12/20`, `1.93 s` wall / `1.08 s` pack, `4` float) | **`68.68%` OPTIMAL** (`11/20`, `2.78 s`, `5` float) | `73.35%` |

*(CSVs: [results_day2_strong.csv](../outputs/day2/greedy/results_day2_strong.csv), [results_day2_cpsat.csv](../outputs/day2/cpsat/results_day2_cpsat.csv); interactive demos under `outputs/day2/<solver>/<dataset>/*.html`.)*

![Day 2 best greedy restarts on medium dataset](../outputs/day2/greedy/medium/day2_best_medium_front_iso.png)
