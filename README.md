# 3D Container Loading: Classical vs Hybrid QUBO (research prototype)

Status: **Day 3 of 5** (Day 1 referee + Day 2 classical & CP-SAT benchmarks + Day 3 sparse hybrid QUBO prototype). Not a certified loading system.

## Run
```bash
pip install -r requirements.txt
python day1_referee.py
python build_datasets.py
python audit_dataset.py datasets/*/dataset.json
python day2_strong_baseline.py --all
python day2_cpsat_reference.py --seconds 60 --all
python day3_hybrid.py --full-cpsat-seconds 30
python visualize_3d.py --all
pytest -q
```

## Scoring rule
A solution is valid only with zero violations. Among valid solutions the score is `packed volume / container volume`, tie-breaking on number of packages packed.

## Day 1 — Referee, Data Model & Medium Dataset

- **What needed to be done:** Define the `5.90 m × 2.35 m × 2.39 m` test container and an oversubscribed package dataset, build the integer-cm data model and feasibility checks (orientation, boundary, non-overlap, payload), and agree on the scoring rule.
- **What I did:** Built the immutable `Package` and `Placement` models, strict-inequality interval validator (`validate`, `score`, `better`) with runtime guards rejecting `float`, `NaN`, `bool`, and zero/negative sizes while accepting `numpy` integers, an independent $1\text{ cm}^3$ voxel cross-checker, a deterministic `12`-package dataset (`seed=42`, `128.83%` volume, `8,600 kg` payload), and a 3D `draw()` visualizer (fixing a Matplotlib `3.10.6` `Poly3DCollection` crash).
- **Results:** `8/8` hand-written geometry cases passed, `8,000` randomized cross-checks (`5,000` in `__main__` + `3,000` in tests) matched cell-for-cell with zero disagreements, and all adversarial referee probes passed.

![Day 1 coordinate and flush-face check](outputs/day1/eyeball.png)

## Day 2 — Classical Baseline, CP-SAT Reference & 3D Visualisation

- **What needed to be done:** Build a classical baseline using candidate points (`(0, 0, 0)` plus 3 adjacent points per placed box, sorted `(z, y, x)`), add a `20`-package large dataset (`70–180 cm`, `110–130%` volume), benchmark placement rules with validated metrics and timing, compute a geometry-free upper bound, and produce 3D visuals.
- **What I did:** Implemented a greedy packer across 4 package orderings (`volume`, `longest_edge`, `weight`, `footprint`) × 3 placement rules (`first_feasible`, `lowest_z_then_x`, `tight_far_wall`) plus 2,000 random-order restarts, `StageTimer` splitting solver/packing time from referee validation and wall-clock time, an `O(n)`-memory DFS upper bound, an `unsupported()` overhang check, an OR-Tools CP-SAT 3D reference solver (`60 s` budget), a 4-tier `datasets/` suite (`small`, `medium`, `large`, `large_weight_stress`) + dataset audit script, and a 3D exporter generating offline interactive Plotly HTMLs and 2-panel (3D + top-down floor plan) static PNGs.
- **Results (4-tier classical benchmarks):**

| Dataset | Single-Pass Best | Restarts (`×2000`, `StageTimer`) | CP-SAT (`60 s`) | 1D Bound |
| :--- | :--- | :--- | :--- | :--- |
| **`small`** (`10` pkgs) | `50.63%` (`3/10`, `0.2 ms`) | **`56.55%`** (`4/10`, `0.38 s` wall / `0.25 s` pack, `0` float) | **`58.48%` OPTIMAL** (`5/10`, `0.22 s`, `0` float) | `99.95%` |
| **`medium`** (`12` pkgs) | `57.41%` (`6/12`, `0.3 ms`) | **`63.45%`** (`7/12`, `0.68 s` wall / `0.44 s` pack, `1` float) | **`68.15%` OPTIMAL** (`8/12`, `0.08 s`, `3` float) | `99.95%` |
| **`large`** (`20` pkgs) | `61.46%` (`11/20`, `1.1 ms`) | **`63.83%`** (`14/20`, `3.16 s` wall / `2.26 s` pack, `3` float) | **`75.16%` FEASIBLE** (`15/20`, `84.84%` bound, `60.1 s`, `5` float) | `100.00%` |
| **`large_weight_stress`** (`20` pkgs) | `53.26%` (`7/20`, `0.3 ms`) | **`57.53%`** (`11/20`, `1.09 s` wall / `0.56 s` pack, `2` float) | **`67.50%` OPTIMAL** (`12/20`, `0.39 s`, `5` float) | `72.42%` |

CP-SAT proved the true 3D optima for `small` (`58.48%`), `medium` (`68.15%`), and `large_weight_stress` (`67.50%`), showing my restarts baseline is within `1.9–4.7` points on geometry-bound sets while `large_weight_stress` leaves a `9.97`-point gap for Day 3 QUBO to target. Interactive HTML demos: `outputs/day2/greedy/<dataset>/day2_best_<dataset>.html`.

![Day 2 best baseline on medium dataset](outputs/day2/greedy/medium/day2_best_medium_front_iso.png)

## Day 3 — Sparse Hybrid Classical + QUBO Prototype

- **What needed to be done:** Construct a reduced candidate-placement set, formulate a QUBO selection model with assignment and overlap conflict penalties, solve with simulated annealing (`dwave-samplers`), repair any raw violations back into validated layouts, and attribute gains against equal-time greedy restarts and exact candidate-set CP-SAT.
- **What went wrong initially & how I fixed it:** My first QUBO prototype (`day3_qubo.py`) encoded payload weight quadratically with binary slack bits, creating an all-to-all dense graph whose squared kilogram terms dwarfed `[0, 1]` volume rewards (`96.31 s`–`212.92 s` runtimes, `0%` raw feasibility, worse than greedy everywhere). I replaced it with [day3_hybrid.py](day3_hybrid.py): mirror-reflected greedy candidates (`--cap 600`), sparse conflict-only couplings (`lam = 1.1`), an adaptive linear weight price `mu` triggered by `weight_is_binding()`, a modular `--sampler` interface (`sa`, `pimc` simulated quantum annealing, `tabu`, `steepest`, `random`, or any `dimod.Sampler`), and deterministic conflict-drop + weight-trim + greedy-backfill `repair()` logging raw violation breakdown (`raw_duplicates`, `raw_overlap_pairs`, `raw_overweight_runs`).
- **Results (`outputs/day3/results_day3_hybrid.csv`, `sampler=sa`, `98 passed in 13.04s`):**

| Dataset | Conflicts (`mu`) | Raw Valid (dup/ov/wt) | Hybrid Final | Cand CP-SAT (`20 s`) | Equal-Time Greedy | Full CP-SAT (`30 s`) | Wall (`s`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`small`** (`10` pkgs) | `122,937` (`0.0`) | `80%` (`3/2/0`) | **`58.48%`** (`5/10`, `0` float) | `58.48% OPTIMAL` | `56.55%` (`340,168`) | `58.48% OPTIMAL` (`0.2 s`) | `58.88` |
| **`medium`** (`12` pkgs) | `93,857` (`0.0`) | `80%` (`7/2/1`) | **`65.65%`** (`8/12`, `3` float) | `65.65% OPTIMAL` | `63.45%` (`103,665`) | `68.15% OPTIMAL` (`0.1 s`) | `27.38` |
| **`large`** (`20` pkgs) | `47,300` (`0.0`) | `80%` (`8/4/0`) | **`63.45%`** (`14/20`, `6` float) | `66.79% FEASIBLE` | `66.57%` (`19,687`) | `75.13% FEASIBLE` (`30.0 s`) | `13.63` |
| **`large_weight_stress`** (`20` pkgs) | `58,672` (`1.0`) | `80%` (`8/0/1`) | **`60.61%`** (`13/20`, `4` float) | `60.31% FEASIBLE` | `60.65%` (`55,550`) | `67.50% OPTIMAL` (`0.3 s`) | `13.74` |

![Day 3 hybrid QUBO on medium dataset](outputs/day3/medium/hybrid_medium.png)

## Project structure

```text
Container_Optimization/
├── README.md                  # Overview, Day 1/2 results & run commands
├── requirements.txt           # Python dependencies (including dimod & dwave-samplers)
├── DECISIONS.md               # Modelling choices, rationale & costs
├── day1_referee.py            # Data model, validator, voxel cross-checker
├── day2_strong_baseline.py    # Candidate points, 4x3 greedy rules, 2000 restarts, DFS bound
├── day2_cpsat_reference.py    # OR-Tools CP-SAT exact/bounded 3D reference
├── day3_hybrid.py             # Hybrid QUBO (mirror candidates, sparse BQM, SA, repair, attribution)
├── timing.py                  # StageTimer (pack / validate / wall-clock split)
├── build_datasets.py          # Builds 4-tier datasets/ (small, medium, large, weight stress)
├── audit_dataset.py           # Dataset hardness & referee compatibility audit
├── visualize_3d.py            # Offline Plotly HTML (D6) + 3-angle PNGs (D5)
├── data/                      # Medium dataset (12 packages, seed=42)
├── data_large/                # Large dataset (20 packages, 70-180 cm)
├── datasets/                  # 4-tier comparison suite (small, medium, large, large_weight_stress)
├── tests/                     # Pytest suites
├── notebook/                  # Day 1, Day 2, and Day 3 engineering notes + QUBO design
├── docs/                      # Daily reports
├── logs/                      # Detailed daily logs (DAY1_LOG.md, DAY2_LOG.md, DAY3_LOG.md)
└── outputs/
    ├── day1/                  # eyeball.png (coordinate & flush-face sanity check)
    ├── day2/
    │   ├── greedy/            # results_day2_strong.csv + small/, medium/, large/, large_weight_stress/
    │   └── cpsat/             # results_day2_cpsat.csv  + small/, medium/, large/, large_weight_stress/
    └── day3/                  # results_day3_hybrid.csv + per-dataset JSON, PNG, and HTML layouts
```

## Known limitations
See `DECISIONS.md` and `docs/`. Test dimensions are illustrative only; floating/overhanging boxes are accepted by design and tracked separately via `unsupported()`.
