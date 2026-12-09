# Day 2 Documentation — Classical Baseline, CP-SAT Reference & 3D Visualisation

**Status:** Complete ([day2_strong_baseline.py](../day2_strong_baseline.py), [day2_cpsat_reference.py](../day2_cpsat_reference.py), [visualize_3d.py](../visualize_3d.py))  
**Builds on:** [day1_referee.py](../day1_referee.py) (referee, data models, scoring rule, and `draw()`).

## 1. What Changed from Day 1 to Day 2

| Aspect | Day 1 | Day 2 |
| :--- | :--- | :--- |
| **Role** | Referee & dataset generator only (no solver) | Classical greedy/restarts baseline + CP-SAT 3D reference + interactive 3D visuals |
| **Datasets** | Medium set (`12` packages, `128.83%` vol) | Medium (`12` pkgs) + Large (`20` pkgs, `116.4%` vol), plus 4-tier `datasets/` (`small`, `medium`, `large`, `large_weight_stress`) |
| **Placement Positions** | Manual coordinates | Candidate points: `(0,0,0)` + 3 points beside each placed box, sorted `(z, y, x)` |
| **Solvers** | None | Greedy packer (**4 orderings × 3 rules** + **2,000 random restarts**) + **OR-Tools CP-SAT** (`60 s`) |
| **Physics Diagnostics** | Geometry + payload only | Informational `unsupported()` check counting boxes at `z > 0` with `< 100%` base coverage |
| **Visualisation & Outputs** | `outputs/day1/eyeball.png` | `outputs/day2/greedy/` & `outputs/day2/cpsat/` (CSVs, JSONs, interactive HTMLs, 3-angle PNGs) |

## 2. How My Day 2 System Works

1. **Candidate-Point Generator (`candidate_points`):** Starts with `(0, 0, 0)` and adds `(x + l, y, z)`, `(x, y + w, z)`, and `(x, y, z + h)` for each placed box, filters inside container bounds, deduplicates, and sorts by `(z, y, x)`. Day 3 reuses this exact set as its QUBO variables.
2. **Fast Greedy Packer (`greedy_pack`):** Iterates packages in a given order, skips any package exceeding `payload_kg` or lacking a feasible fit so large boxes never block small fillers, and validates every finished layout via `score()` (`assert res["valid"]`).
3. **Orderings, Rules & Restarts:** Tests 4 descending orderings (`volume`, `longest_edge`, `weight`, `footprint`) × 3 placement rules (`first_feasible`, `lowest_z_then_x`, `tight_far_wall`), plus `run_restarts(..., n=2000, seed=42)`.
4. **Memory-Safe 1D Upper Bound (`volume_upper_bound`):** Exact `O(n)`-memory DFS branch-and-bound with suffix volume sums over container volume and payload.
5. **Exact 3D Classical Reference (`day2_cpsat_reference.py`):** OR-Tools CP-SAT formulation over continuous integer `(x, y, z)` coordinates with `6`-way pairwise separation and `60 s` budget (`workers=8`), tightening the weak 1D bound into a proven 3D ceiling.
6. **Stage Timing & 4-Tier Synthetic Suite (`timing.py`, `build_datasets.py`, `audit_dataset.py`):** `StageTimer` separates `pack` (solver) time from referee `validate` time and `total_wall` in `results_day2_strong.csv`. `build_datasets.py` generates `datasets/{small, medium, large, large_weight_stress}` (`large_weight_stress` keeps the 20 `large` box sizes with log-uniform random densities `80–1200 kg/m³` and a bisected payload giving a `~72%` 1D bound), and `audit_dataset.py` verifies hardness and integer compatibility.
7. **Interactive & Report Visualisation (`visualize_3d.py`):** Produces standalone offline Plotly HTMLs (mouse rotate/zoom/pan, faint container wireframe for empty space, `#pid` labels, hover details, utilisation %, `Unpacked PIDs`) for demos (D6), plus 3 camera-angle 2-panel (3D + top-down floor plan) static PNGs (`front_iso`, `rear_iso`, `top_side`) for reports (D5).

## 3. Observed Benchmark Results

### 4-Tier Classical Summary (`small`, `medium`, `large`, `large_weight_stress`)

From `outputs/day2/greedy/results_day2_strong.csv` and `outputs/day2/cpsat/results_day2_cpsat.csv`:

| Dataset | Single-Pass Best | Restarts (`×2000`, `StageTimer`) | OR-Tools CP-SAT (`60 s`) | 1D Bound |
| :--- | :--- | :--- | :--- | :--- |
| **`small`** (`10` pkgs) | `50.63%` (`3/10`, `0.2 ms`, `0` float) | **`56.55%`** (`4/10`, `0.38 s` wall: `0.25 s` pack / `0.10 s` val, `0` float) | **`58.48%` OPTIMAL** (`5/10`, `0.22 s`, `0` float) | `99.95%` |
| **`medium`** (`12` pkgs) | `57.41%` (`6/12`, `0.3 ms`, `1` float) | **`63.45%`** (`7/12`, `0.68 s` wall: `0.44 s` pack / `0.21 s` val, `1` float) | **`68.15%` OPTIMAL** (`8/12`, `0.08 s`, `3` float) | `99.95%` |
| **`large`** (`20` pkgs) | `61.46%` (`11/20`, `1.1 ms`, `3` float) | **`63.83%`** (`14/20`, `3.16 s` wall: `2.26 s` pack / `0.72 s` val, `3` float) | **`75.16%` FEASIBLE** (`15/20`, `84.84%` bound, `60.07 s`, `5` float) | `100.00%` |
| **`large_weight_stress`** (`20` pkgs, `3,323 kg`) | `53.26%` (`7/20`, `0.3 ms`, `0` float) | **`57.53%`** (`11/20`, `1.09 s` wall: `0.56 s` pack / `0.43 s` val, `2` float) | **`67.50%` OPTIMAL** (`12/20`, `0.39 s`, `5` float) | `72.42%` |

*(Note: `medium` CP-SAT also ran earlier at `68.15%` in `0.2–0.5 s` with `4` floating boxes, and `large` reached `75.13%` / `80.01%` bound in an earlier `workers=8` 60 s run.)*

### Medium Dataset (`12` packages, `128.8%` volume, `8,600 kg` payload, 1D bound `99.95%`)

| Method | Rule | Order | Packed | Volume (`cm³`) | Utilisation | Floating | Time (`s`) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| Single pass | `first_feasible` | `volume` | `6/12` | `19,022,776` | `57.406%` | `1` | `0.00022` |
| Single pass | `first_feasible` | `longest_edge` | `7/12` | `15,317,406` | `46.224%` | `1` | `0.00022` |
| Single pass | `first_feasible` | `weight` | `6/12` | `15,698,571` | `47.374%` | `1` | `0.00019` |
| Single pass | `first_feasible` | `footprint` | `5/12` | `18,346,913` | `55.366%` | `0` | `0.00017` |
| Single pass | `lowest_z_then_x` | `volume` | `6/12` | `19,022,776` | `57.406%` | `1` | `0.00043` |
| Single pass | `lowest_z_then_x` | `longest_edge` | `6/12` | `13,817,380` | `41.697%` | `0` | `0.00029` |
| Single pass | `lowest_z_then_x` | `weight` | `6/12` | `15,698,571` | `47.374%` | `1` | `0.00029` |
| Single pass | `lowest_z_then_x` | `footprint` | `5/12` | `18,346,913` | `55.366%` | `0` | `0.00047` |
| Single pass | `tight_far_wall` | `volume` | `6/12` | `19,022,776` | `57.406%` | `1` | `0.00028` |
| Single pass | `tight_far_wall` | `longest_edge` | `7/12` | `15,317,406` | `46.224%` | `1` | `0.00038` |
| Single pass | `tight_far_wall` | `weight` | `6/12` | `15,698,571` | `47.374%` | `1` | `0.00028` |
| Single pass | `tight_far_wall` | `footprint` | `5/12` | `18,346,913` | `55.366%` | `0` | `0.00023` |
| **Restarts (best)** | **`first_feasible`** | **`random ×2000`** | **`7/12`** | **`21,025,824`** | **`63.451%`** | **`1`** | **`0.908`** |

- **Restarts distribution (medium):** mean `48.081%`, std `6.812` percentage points, worst `21.20%`.
- **Visual inspection:** Six boxes (`8`, `11`, `2`, `6`, `4`, `3`) sit flush on `z=0` inside `(590, 235, 239)`. Box `1` (`287 × 72 × 100`) rests at `(227, 162, 100)` atop box `2` (`245 × 61 × 100`), overhanging `42 cm` along `x` and `11 cm` along `y` over box `4` (`floating_boxes = 1`).

### Greedy & Restarts — Large (`20` packages, `116.4%` volume, `8,355 kg` payload, 1D bound `100.00%`)

| Method | Rule | Order | Packed | Volume (`cm³`) | Utilisation | Floating | Time (`s`) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| Single pass | `first_feasible` | `volume` | `8/20` | `18,415,341` | `55.573%` | `1` | `0.00054` |
| Single pass | `first_feasible` | `longest_edge` | `10/20` | `18,556,721` | `55.999%` | `2` | `0.00051` |
| Single pass | `first_feasible` | `weight` | `10/20` | `20,138,415` | `60.773%` | `2` | `0.00070` |
| Single pass | `first_feasible` | `footprint` | `9/20` | `18,381,248` | `55.470%` | `1` | `0.00103` |
| Single pass | `lowest_z_then_x` | `volume` | `8/20` | `18,415,341` | `55.573%` | `1` | `0.00041` |
| Single pass | `lowest_z_then_x` | `longest_edge` | `9/20` | `18,112,662` | `54.659%` | `2` | `0.00128` |
| Single pass | `lowest_z_then_x` | `weight` | `10/20` | `20,138,415` | `60.773%` | `2` | `0.00078` |
| Single pass | `lowest_z_then_x` | `footprint` | `9/20` | `18,381,248` | `55.470%` | `1` | `0.00067` |
| Single pass | `tight_far_wall` | `volume` | `8/20` | `18,415,341` | `55.573%` | `1` | `0.00114` |
| Single pass | `tight_far_wall` | `longest_edge` | `11/20` | `20,367,832` | `61.465%` | `3` | `0.00077` |
| Single pass | `tight_far_wall` | `weight` | `10/20` | `20,138,415` | `60.773%` | `2` | `0.00054` |
| Single pass | `tight_far_wall` | `footprint` | `9/20` | `18,381,248` | `55.470%` | `1` | `0.00116` |
| **Restarts (best)** | **`first_feasible`** | **`random ×2000`** | **`14/20`** | **`21,149,835`** | **`63.825%`** | **`3`** | **`2.451`** |

- **Restarts distribution (large):** mean `51.623%`, std `4.297` percentage points, worst `36.05%`.

### Exact 3D Reference — OR-Tools CP-SAT (`60 s` cap, `workers=8`)

| Dataset | Method | Status | Packed | Utilisation | Proven 3D Bound | Floating | Time (`s`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Medium (`12` pkgs) | Restarts ×2000 | Heuristic | `7/12` | `63.45%` | `99.95%` (1D weak) | `1` | `0.91` |
| Medium (`12` pkgs) | **CP-SAT (`60s`)** | **`OPTIMAL`** | **`8/12`** | **`68.15%`** | **`68.15%`** | **`4`** | **`0.2–0.5`** |
| Large (`20` pkgs) | Restarts ×2000 | Heuristic | `14/20` | `63.83%` | `100.00%` (1D weak) | `3` | `2.45` |
| Large (`20` pkgs) | **CP-SAT (`60s`, run 1)** | `FEASIBLE` | `15/20` | `75.16%` | `87.77%` | `4` | `60.1` |
| Large (`20` pkgs) | **CP-SAT (`60s`, run 2)** | `FEASIBLE` | `16/20` | `75.13%` | `80.01%` | `8` | `60.1` |

## 4. Key Takeaways for Day 3

1. **Reference Classical Bar:** Day 3 QUBO must be measured against **`63.451%` (medium)** and **`63.825%` (large)** on candidate points, and against CP-SAT's **`68.15%`** proven 3D optimum on medium (`floating=4`).
2. **My heuristic is close to optimal:** CP-SAT proved the true 3D ceiling on medium is `68.15%` (not `99.95%`), so my candidate-point baseline is within `4.70` percentage points of optimal—and CP-SAT gains that `4.70%` via unrestricted mid-air placements (`pid 4` at `z=176`, `pid 1` at `z=135` above `pid 2`).
3. **Insertion order dominates tie-break rules:** Single-pass `volume` FFD trailed `weight` and `longest_edge`, while random orderings lifted utilisation by `+6.04` points on medium and `+2.36` points on large.
