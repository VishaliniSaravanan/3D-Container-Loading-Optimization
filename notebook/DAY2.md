# Day 2 Engineering Notebook — Classical Baseline, CP-SAT Reference & 3D Visuals

**Date:** 2026-12-08 to 2026-12-09

## Goal
Implement the candidate-point classical baseline, build the `20`-package large dataset (`70–180 cm` sides, `110–130%` volume), compare heuristics with validated scoring and stage timings, establish proven 3D bounds with OR-Tools CP-SAT, and export interactive + static 3D visualisations.

## Tasks Completed
- Built `candidate_points` (`(0, 0, 0)` + 3 adjacent corner points per placed box, sorted `(z, y, x)`), `greedy_pack` across `4` descending orderings × `3` placement rules, `2,000` random-order restarts, `O(n)`-memory DFS `volume_upper_bound`, and `unsupported()` overhang tracking.
- Implemented `StageTimer` (`timing.py`) splitting packing, validation, and wall-clock time, plus the 4-tier synthetic benchmark suite (`build_datasets.py`: `small`, `medium`, `large`, `large_weight_stress`) and dataset hardness auditor (`audit_dataset.py`).
- Built `day2_cpsat_reference.py` (`60 s` budget, `workers=8`) to obtain exact/bounded 3D baselines.
- Built `visualize_3d.py` exporting self-contained interactive Plotly HTMLs and 3-angle 2-panel PNGs.

## What Went Wrong & How I Fixed It

### 1. Broken volume arithmetic on the initial 20-package large dataset spec
- **What went wrong:** The original rough specification (`40–120 cm` sides across 16–20 boxes) could not reach oversubscription: 18 boxes averaging `80 cm` per side total only ~`9.2 M cm³` (`~28%` of the `33,137,350 cm³` container), allowing any trivial heuristic to pack `100%` of the boxes.
- **How I fixed it:** Adjusted `make_large_dataset()` to sample `20` packages with sides `70–180 cm`, hitting `116.4%` of container volume (`8,355 kg` payload) so geometry and weight force genuine selection trade-offs.

### 2. Weak single-pass FFD (`57.41%` medium / `55.57%` large) set an artificially low bar
- **What went wrong:** My first baseline sorted strictly by decreasing volume with `first_feasible` placement (`57.41%` on medium, `55.57%` on large). Relying on one insertion order left `~6–8` percentage points of classical capacity untouched, which would have flattered Day 3 QUBO unfairly.
- **How I fixed it:** Replaced the weak single pass with `day2_strong_baseline.py`, evaluating `4` deterministic orderings × `3` placement rules plus `2,000` random permutation restarts (`seed=42`), raising the classical benchmark to **`63.45%`** (`medium`), **`63.83%`** (`large`), **`56.55%`** (`small`), and **`57.53%`** (`large_weight_stress`).

### 3. `O(2^n)` memory growth in the geometry-free upper bound
- **What went wrong:** Expanding all `2^n` subset totals simultaneously using `np.concatenate([vol, vol + p.volume])` scaled poorly in RAM as package count approached 20+ (`2^20 = 1,048,576` elements per array).
- **How I fixed it:** Replaced the vectorized power-set array with a depth-first branch-and-bound (`volume_upper_bound`) using precomputed suffix volume sums for pruning in `O(n)` memory.

### 4. Geometry-free 1D upper bound (`99.95%` / `100.00%`) exaggerated the true 3D gap
- **What went wrong:** Comparing `63.45%` packed volume against a `99.95%` 1D knapsack bound suggested ~36.5 points of waste, whereas most of that space is geometrically unreachable inside a fixed `235 × 239 cm` cross-section with non-splittable integer boxes. Furthermore, weight constraints on `small`/`medium`/`large` (`111%` total weight) never actually capped the optimum below `~100%`.
- **How I fixed it:** Added `day2_cpsat_reference.py` (OR-Tools CP-SAT, `60 s` limit) to prove real 3D optima (**`58.48% OPTIMAL`** on `small`, **`68.15% OPTIMAL`** on `medium`, **`75.16% FEASIBLE`** / `80.01%–84.84%` bound on `large`), added `unsupported()` to expose that CP-SAT achieves its extra `4.70` points on medium via `3–4` overhanging/mid-air boxes (`pid 4` at `z=176`, `pid 1` at `z=135`), and built a dedicated `large_weight_stress` tier (`3,323 kg` bisected payload, `72.42%` 1D bound, `67.50% OPTIMAL` 3D bound) so payload-constrained QUBO formulations are tested separately.

### 5. Repository clutter, `protobuf` warnings, and Windows file/shell traps
- **What went wrong:** Iterating through Day 1 and Day 2 created nested folders (`container_loading_day1/container_loading_day1/`), duplicate test scripts, unseparated solver vs. validator timings, a Windows folder lock when moving files out, `pip` resolver warnings (`protobuf 6.33.6` installed by `ortools 9.15.6755`), and PowerShell 5.1 syntax failures when chaining git commands with `&&`.
- **How I fixed it:** Flattened the root workspace, created `timing.py` (`StageTimer` splitting `pack` / `validate` / `total_wall`), separated outputs cleanly into `outputs/day2/{greedy,cpsat}/{dataset}/`, created offline Plotly HTMLs + 3-angle PNGs (`visualize_3d.py`), and split Windows PowerShell commands with newlines/`;`.

## Key Results (4-Tier Suite)

| Dataset | Single-Pass Best | Restarts (`×2000`, `StageTimer`) | OR-Tools CP-SAT (`60 s`) | 1D Bound |
| :--- | :--- | :--- | :--- | :--- |
| `small` (`10` pkgs) | `50.63%` (`3/10`) | **`56.55%`** (`4/10`, `0.38 s` wall, `0` float) | **`58.48%` OPTIMAL** (`5/10`, `0.22 s`, `0` float) | `99.95%` |
| `medium` (`12` pkgs) | `57.41%` (`6/12`) | **`63.45%`** (`7/12`, `0.68 s` wall, `1` float) | **`68.15%` OPTIMAL** (`8/12`, `0.08 s`, `3` float) | `99.95%` |
| `large` (`20` pkgs) | `61.46%` (`11/20`) | **`63.83%`** (`14/20`, `3.16 s` wall, `3` float) | **`75.16%` FEASIBLE** (`15/20`, `84.84%` bound, `60.07 s`, `5` float) | `100.00%` |
| `large_weight_stress` (`20` pkgs) | `53.26%` (`7/20`) | **`57.53%`** (`11/20`, `1.09 s` wall, `2` float) | **`67.50%` OPTIMAL** (`12/20`, `0.39 s`, `5` float) | `72.42%` |

![Day 2 best greedy restarts on medium](../outputs/day2/greedy/medium/day2_best_medium_front_iso.png)

## Reference Files
- Detailed log: [logs/DAY2_LOG.md](../logs/DAY2_LOG.md)
- Day 2 report: [docs/DAY2_REPORT.md](../docs/DAY2_REPORT.md)
- Baseline & CP-SAT modules: [day2_strong_baseline.py](../day2_strong_baseline.py), [day2_cpsat_reference.py](../day2_cpsat_reference.py)
