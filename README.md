# Hybrid 3D Container Loading: Classical Baseline vs. QUBO Search (5-Day Prototype)

**Status: Complete (Days 1–5)** — All brief deliverables (**D1–D7**) implemented, executed, and verified (`93 passed in 7.91s`, `0` final violations across all runs). Research prototype, not a certified cargo-loading system; all `dwave-samplers` backends run classically with no hardware dependency or claim of quantum advantage.

## Setup
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -q
python src/build_datasets.py
```

## Reproduce Everything (Seed 42; Stochastic Seeds 0–4)
```powershell
python src/day1_referee.py
python src/audit_dataset.py datasets/*/dataset.json
python src/day2_strong_baseline.py --all
python src/day2_cpsat_reference.py --seconds 60 --all
python src/day3_hybrid.py --full-cpsat-seconds 30
python src/day4_experiments.py compare
python src/day4_experiments.py sweep
python src/day4_experiments.py samplers
python src/day4_experiments.py ablation
python src/day4_experiments.py support
python src/day4_experiments.py dashboard
pytest -q
```
`python src/day4_experiments.py all --quick` runs tiny smoke-test settings only (not for final reports). Equal-time greedy restart counts vary by CPU speed while random seeds remain fixed.

## Scoring Rule
A solution is valid only with zero violations (`validate()` in [src/day1_referee.py](src/day1_referee.py)). Valid layouts rank by `(packed_volume_cm3, packed_count)`.

## Summary of Measured Results (Days 1–5)

### Main Method Comparison (`outputs/day4/comparison_table.csv`)
| Dataset | FFD (`1` run) | Greedy Restarts (`5` seeds, equal time) | Hybrid QUBO `sa` (`5` seeds) | Pool CP-SAT | Full 3D CP-SAT |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`small`** (`10` pkgs, `7,752 kg`) | `50.63%` (`3/10`) | `56.55%` (`32,976` iters) | `56.63% ± 1.98` / **`58.48%`** (`5/10`) | `58.48% OPTIMAL` | **`58.48% OPTIMAL`** (`0.21 s`) |
| **`medium`** (`12` pkgs, `8,600 kg`) | `57.41%` (`6/12`) | `63.45%` (`16,963` iters) | `63.88% ± 2.31` / **`65.65%`** (`8/12`) | `65.65% OPTIMAL` | **`68.15% OPTIMAL`** (`0.12 s`) |
| **`large`** (`20` pkgs, `9,009 kg`) | `62.72%` (`9/20`) | `69.71% ± 1.34` / **`72.00%`** (`5,486` iters) | `66.97% ± 4.85` / `70.27%` (`14/20`) | `71.81% FEASIBLE` (`79.14%` bd) | **`81.19% FEASIBLE`** (`91.54%` bd) |
| **`large_weight_stress`** (`20` pkgs, `3,417 kg`) | `40.96%` (`4/20`) | **`62.56% ± 0.80`** / `63.50%` (`13,299` iters) | `59.74% ± 5.39` / `63.05%` (`10/20`) | `65.66% FEASIBLE` (`71.33%` bd) | **`68.68% OPTIMAL`** (`0.94 s`) |

![Method comparison across all four datasets](outputs/day4/comparison_bar.png)

### Key Findings (Full Details in [docs/DAY5_REPORT.md](docs/DAY5_REPORT.md))
- **Exact 3D CP-SAT leads overall:** Solves `small` (`58.48%`), `medium` (`68.15%`), and `large_weight_stress` (`68.68%`) to proven optimality in `< 1 s`, though unconstrained placement stacks floating boxes (`kpis.csv`).
- **Default `sa` vs. `TabuSampler` (`outputs/day4/samplers.csv`, `5.0 s`/rep × `5` reps):** While default `sa` beats greedy on `small`/`medium` (`58.48%`/`65.65%`) and trails on `large`/`stress` (`66.97%` vs `69.71%`, `59.74%` vs `62.56%`), **`TabuSampler`** beats both `sa`, `pimc`, and greedy means on **all 4 sets** (`57.71%`, `65.65%`, **`72.65%`**, **`64.33%`**).
- **Sparse `price` beats quadratic `slack` bits:** Both $\lambda_{\text{assign}}$ and $\lambda_{\text{overlap}}$ fail at $\le 0.8$ (`0%` raw valid), and slack-bit weight constraints reached only `0%–33.3%` raw feasibility (`17.8–25.4 s`).
- **Safety cost (`outputs/day4/support_cost.csv`):** Requiring `100%` vertical base support (`min_support=1.0`) removes all floating boxes at `0` cost on `small`/`medium` greedy, `6.16` pts (`large`), and `3.24` pts (`stress`).

![Equal wall-clock sampler comparison](outputs/day4/samplers.png)

## Fairness Rules Used in Every Comparison
- Identical datasets, container bounds, payload limits, and Day 1 referee validation.
- At least `5` seeds (`0–4`) per stochastic method, recording mean, best, std, and one CSV row per run.
- Equal wall-clock budget: each greedy restart seed runs for the mean wall-clock duration of **one** hybrid run (`candidates + qubo_build + 1 anneal + repair + referee`).
- Candidate-pool CP-SAT is reported as a ceiling only when `status == OPTIMAL`.

## Project Structure
```text
Container_Optimization/
├── README.md                  # Overview, verified Day 1-5 summary & reproduction commands (D7)
├── requirements.txt           # Python dependencies
├── DECISIONS.md               # Design choices, mathematical proofs & trade-offs
├── src/
│   ├── day1_referee.py        # Data model, integer-cm validator, voxel cross-checker
│   ├── day2_strong_baseline.py# Candidate points, greedy heuristics, min_support, DFS bound
│   ├── day2_cpsat_reference.py# OR-Tools CP-SAT exact/bounded 3D reference
│   ├── day3_hybrid.py         # Hybrid QUBO (mirrors, split penalties, slack/price, modular samplers, repair)
│   ├── day4_experiments.py    # Compare, sweeps, samplers, ablation, support cost, 3D dashboards
│   ├── timing.py              # StageTimer stage breakdown
│   ├── build_datasets.py      # Generates 4-tier datasets/ suite
│   ├── audit_dataset.py       # Dataset hardness & type audit
│   └── visualize_3d.py        # Offline Plotly HTML (D6) + multi-angle PNGs (D5)
├── datasets/                  # 4-tier benchmark suite (small, medium, large, large_weight_stress) (D2)
├── tests/                     # Pytest suites (93 passed)
├── docs/                      # Formal daily reports, BRIEF_TRACEABILITY.md & final DAY5_REPORT.md (D5)
├── logs/                      # Chronological daily logs (DAY1_LOG.md through DAY5_LOG.md)
└── outputs/
    ├── day1/                  # eyeball.png
    ├── day2/                  # Greedy & CP-SAT CSVs, JSONs, PNGs, HTMLs
    ├── day3/                  # results_day3_hybrid.csv, results_day3_runs.csv, per-dataset layouts
    └── day4/                  # comparison_table.(csv|md), kpis.csv, samplers.(csv|png), sweeps, dashboards (D3/D4/D6)
```

## Known Limitations
- The referee omits vertical support, so unconstrained layouts can float stacked boxes (`kpis.csv` and `support_cost.csv` quantify this trade-off; CP-SAT is not support-aware).
- Centre of gravity, lashing, hazardous goods, multiple containers, and stop-order unloading are out of scope.
- Synthetic dimensions and payloads are illustrative test values only.
- Candidate-pool methods are bounded by the greedy-generated discrete candidate menu.
