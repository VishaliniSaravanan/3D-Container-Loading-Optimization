# Hybrid 3D Container Loading: Classical Baseline vs. QUBO Search (5-Day Prototype)

**Status: Complete (Days 1–5)** — End-to-end 3D container-loading prototype comparing classical heuristics, OR-Tools CP-SAT, and hybrid QUBO solvers across 4 oversubscribed datasets (`93 passed in 7.91s`, `0` final referee violations). Research prototype only, not a certified cargo-loading system; all `dwave-samplers` backends run classically with no quantum hardware required and no claim of quantum advantage.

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
`python src/day4_experiments.py all --quick` runs tiny smoke-test settings only (not for reports). Equal-time greedy restart counts depend on machine speed, while random seeds remain fixed.

## Scoring Rule
A layout is valid only with zero violations (`validate()` in [src/day1_referee.py](src/day1_referee.py)). Valid solutions rank by `(packed_volume_cm3, packed_count)`.

## Day 1 — Referee, Data Model & Medium Dataset
- **What needed to be done:** Define the `5.90 m × 2.35 m × 2.39 m` (`33,137,350 cm³`) container and an oversubscribed package dataset, build the integer-centimetre 3D data model and feasibility rules (orientation, bounds, pairwise non-overlap, payload), and fix the scoring rule.
- **What I did:** Implemented immutable `Package` / `Placement` models, strict-inequality interval checks (`overlaps`, `validate`, `score`, `better`) with runtime `numbers.Integral` and positive-size guards (accepting `numpy` integers while rejecting `float`, `NaN`, and `bool`), an independent $1\text{ cm}^3$ voxel cross-checker (`slow_check`), deterministic `12`-package data (`seed=42`, `128.83%` volume, `8,600 kg` payload), and a 2-panel 3D + floor-plan Matplotlib plotter (`draw()`).
- **Results:** `8/8` hand-written geometry edge cases passed, `8,000/8,000` random voxel cross-checks (`5,000` in `__main__` + `3,000` in pytest) matched cell-for-cell with `0` disagreements, and all adversarial referee probes passed.

![Day 1 coordinate and flush-face check](outputs/day1/eyeball.png)

## Day 2 — Classical Baseline, CP-SAT Reference & 3D Visualisation
- **What needed to be done:** Build a candidate-point classical baseline (`(0, 0, 0)` plus `3` adjacent corners per placed box, sorted `(z, y, x)`), benchmark placement rules with validated metrics and separated timing, create a `20`-package large dataset (`70–180 cm`), compute tight upper bounds, and export 3D visualisations.
- **What I did:** Built `greedy_pack` across `4` descending orderings × `3` placement rules + `2,000` random restarts in [src/day2_strong_baseline.py](src/day2_strong_baseline.py), `StageTimer` ([src/timing.py](src/timing.py)), `O(n)`-memory DFS 1D bound + `unsupported()` overhang tracking, an exact/bounded 3D OR-Tools CP-SAT reference ([src/day2_cpsat_reference.py](src/day2_cpsat_reference.py)), a 4-tier `datasets/` suite ([src/build_datasets.py](src/build_datasets.py)), and offline Plotly HTML + multi-angle PNG exports ([src/visualize_3d.py](src/visualize_3d.py)).
- **Results (`outputs/day2/`, Day 2 initial 4-tier benchmarks):**

| Dataset | Single-Pass Best | Restarts (`×2000`, `StageTimer`) | OR-Tools CP-SAT (`60 s`) | 1D Bound |
| :--- | :--- | :--- | :--- | :---: |
| **`small`** (`10` pkgs) | `50.63%` (`3/10`, `0.2 ms`) | **`56.55%`** (`4/10`, `0.38 s` wall, `0` float) | **`58.48%` OPTIMAL** (`5/10`, `0.22 s`, `0` float) | `99.95%` |
| **`medium`** (`12` pkgs) | `57.41%` (`6/12`, `0.3 ms`) | **`63.45%`** (`7/12`, `0.68 s` wall, `1` float) | **`68.15%` OPTIMAL** (`8/12`, `0.08 s`, `3` float) | `99.95%` |
| **`large`** (`20` pkgs) | `61.46%` (`11/20`, `1.1 ms`) | **`63.83%`** (`14/20`, `3.16 s` wall, `3` float) | **`75.16%` FEASIBLE** (`15/20`, `84.84%` bound, `60.07 s`) | `100.00%` |
| **`large_weight_stress`** (`20` pkgs, `3,323 kg`) | `53.26%` (`7/20`, `0.3 ms`) | **`57.53%`** (`11/20`, `1.09 s` wall, `2` float) | **`67.50%` OPTIMAL** (`12/20`, `0.39 s`, `5` float) | `72.42%` |

![Day 2 best baseline on medium dataset](outputs/day2/greedy/medium/day2_best_medium_front_iso.png)

## Day 3 — Sparse Hybrid Classical + QUBO Prototype
- **What needed to be done:** Generate a reduced candidate-placement pool (`cap=600`), formulate a QUBO selection model with separate assignment and overlap penalties, run simulated annealing / quantum-inspired backends (`≥ 5` seeds), repair raw samples into Day 1 referee-valid layouts, and attribute gains fairly.
- **What went wrong initially & how I fixed it:** My first QUBO (`day3_qubo.py`) encoded payload weight quadratically using binary slack bits, creating an all-to-all dense graph whose kilogram terms dwarfed `[0, 1]` volume rewards (`96.31 s`–`212.92 s`, `0%` raw valid). I replaced it with [src/day3_hybrid.py](src/day3_hybrid.py): mirror-reflected top-15 greedy candidates (`L - x - l`, `W - y - w`, both), sparse conflict-only penalties (`lam_assign = lam_overlap = 1.1` against normalized rewards $r_k \le 1$), adaptive linear weight pricing (`mu = 1.0` when `weight_is_binding()`, else `0.0`, plus optional `--weight-mode slack` for comparison), modular `dimod` backends (`sa`, `pimc`, `tabu`, `steepest`, `random`), greedy conflict-drop + weight-trim + greedy-backfill `repair()`, and 5-seed per-run equal-time greedy baselines.
- **Results (`outputs/day3/results_day3_hybrid.csv`, `sampler=sa`, `5` seeds `0–4`):**

| Dataset | Conflicts (`mu`) | Raw Valid (`dup`/`ov`/`wt`) | Hybrid Mean / Best | Pool CP-SAT | Equal-Time Greedy (`5` seeds) | Full CP-SAT (`30 s`) | Wall (`s`, `5` runs) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`small`** (`10` pkgs) | `122,937` (`0.0`) | `80%` (`3`/`2`/`0`) | `56.63%` / **`58.48%`** (`5/10`, `0` float) | `58.48% OPTIMAL` | `56.55%` (`7.97 s`/run) | `58.48% OPTIMAL` (`0.3 s`) | `35.25` |
| **`medium`** (`12` pkgs) | `93,857` (`0.0`) | `80%` (`7`/`2`/`1`) | `63.88%` / **`65.65%`** (`8/12`, `3` float) | `65.65% OPTIMAL` | `63.45%` (`4.97 s`/run) | `68.15% OPTIMAL` (`0.2 s`) | `20.77` |
| **`large`** (`20` pkgs, `9,009 kg`) | `47,412` (`0.0`) | `80%` (`8`/`5`/`0`) | `66.97%` / **`70.27%`** (`14/20`, `5` float) | `69.56% FEASIBLE` (`79.14%` bd) | `69.71%` / **`72.00%`** (`6.10 s`/run) | `82.18% FEASIBLE` (`91.54%` bd) | `20.25` |
| **`large_weight_stress`** (`20` pkgs, `3,417 kg`) | `56,685` (`1.0`) | `80%` (`7`/`2`/`1`) | `59.74%` / **`63.05%`** (`10/20`, `3` float) | `65.66% FEASIBLE` (`71.33%` bd) | `62.56%` / **`63.50%`** (`5.20 s`/run) | `68.68% OPTIMAL` (`1.6 s`) | `21.86` |

![Day 3 hybrid QUBO on medium dataset](outputs/day3/medium/hybrid_medium.png)

## Day 4 — Controlled Experiments, Attribution & Physical Support Cost
- **What needed to be done:** Run identical-case, multi-seed comparisons (`compare`), split-penalty & slack sensitivity (`sweep`), equal wall-clock backend benchmarks (`samplers`), pool vs. annealer attribution (`ablation`), vertical support cost checks (`support`), and interactive 3D comparison views (`dashboard`).
- **What I did:** Built [src/day4_experiments.py](src/day4_experiments.py) and executed all 6 subcommands across all 4 tiers (`outputs/day4/`, `93 passed in 7.91s` post-run verification).
- **Results (`outputs/day4/comparison_table.csv`):**

| Dataset | FFD (`1` run) | Greedy Restarts (`5` seeds, equal time) | Hybrid QUBO `sa` (`5` seeds) | Pool CP-SAT | Full 3D CP-SAT |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`small`** (`10` pkgs) | `50.63%` (`3/10`) | `56.55%` (`32,976` iters) | `56.63% ± 1.98` / **`58.48%`** (`5/10`) | `58.48% OPTIMAL` | **`58.48% OPTIMAL`** (`0.21 s`) |
| **`medium`** (`12` pkgs) | `57.41%` (`6/12`) | `63.45%` (`16,963` iters) | `63.88% ± 2.31` / **`65.65%`** (`8/12`) | `65.65% OPTIMAL` | **`68.15% OPTIMAL`** (`0.12 s`) |
| **`large`** (`20` pkgs) | `62.72%` (`9/20`) | `69.71% ± 1.34` / **`72.00%`** (`5,486` iters) | `66.97% ± 4.85` / `70.27%` (`14/20`) | `71.81% FEASIBLE` (`79.14%` bd) | **`81.19% FEASIBLE`** (`91.54%` bd) |
| **`large_weight_stress`** (`20` pkgs) | `40.96%` (`4/20`) | **`62.56% ± 0.80`** / `63.50%` (`13,299` iters) | `59.74% ± 5.39` / `63.05%` (`10/20`) | `65.66% FEASIBLE` (`71.33%` bd) | **`68.68% OPTIMAL`** (`0.94 s`) |

- **Key Attribution Takeaways:**
  - **`TabuSampler` outperformed `sa`, `pimc`, and greedy means on all 4 datasets** in equal `5.0 s`/rep runs (`57.71%` small, `65.65%` medium, **`72.65%`** large, **`64.33%`** stress), whereas `random + repair` hit `55.36%–66.02%` from `0%` raw validity, showing repair/backfill rescues weak samples.
  - **Penalty & slack sweeps:** Both $\lambda_{\text{assign}}$ and $\lambda_{\text{overlap}}$ fail at $\le 0.8$ (`0%` raw valid at `0.6`); quadratic `slack` bits reached only `0%–33.3%` raw validity (`17.8–25.4 s`), confirming sparse linear pricing is strictly superior.
  - **Pool ablation:** Mirrors add `+2.2`–`+2.8` points to pool capacity, and even with Full CP-SAT layouts injected (`81.35% OPTIMAL` pool ceiling on `large`), `sa` averaged only `67.17%`.
  - **Support safety cost (`support_cost.csv`, `kpis.csv`):** Full CP-SAT places `2` (`medium`), `8` (`large`), and `6` (`stress`) unsupported floating boxes; enforcing `min_support = 1.0` eliminates floating boxes at `0` cost on `small`/`medium` greedy, `6.16` pts (`large`), and `3.24` pts (`stress`).

![Method comparison across all four datasets](outputs/day4/comparison_bar.png)
![Equal wall-clock sampler comparison](outputs/day4/samplers.png)

## Day 5 — Technical Report, Verification Matrix & Live Demo
- **What needed to be done:** Consolidate all findings, limitations, and operational recommendations into a concise technical report, verify end-to-end acceptance coverage, and prepare an `8`-minute demonstration walkthrough.
- **What I did:** Authored the full quantitative technical report and demo walkthrough in [docs/DAY5_REPORT.md](docs/DAY5_REPORT.md), documented full requirement-to-test traceability in [docs/BRIEF_TRACEABILITY.md](docs/BRIEF_TRACEABILITY.md), and logged final consolidation in [logs/DAY5_LOG.md](logs/DAY5_LOG.md).

## Final Project Outcome
1. **Working Proof of Concept:** Modular Python codebase (`src/`), 4-tier synthetic benchmark suite (`datasets/`), interactive 3D visualizations + side-by-side HTML dashboards (`outputs/day4/dashboard_*.html`), and `93` passing automated tests.
2. **Validated 3D Packing Result:** Every reported layout across all baselines, samplers, and hybrid configurations passes `day1_referee.validate()` with **`0` boundary, orientation, overlap, or payload violations**.
3. **Honest Quantitative Baseline Comparison:** Under equal per-run wall-clock budgets across `5` fixed seeds, exact OR-Tools **CP-SAT** achieves the highest density (`58.48%` small, `68.15%` medium, `68.68%` stress proven optimal in `< 1 s`; `81.19%` on `large`), default **`sa` Hybrid QUBO** matches proven pool optima on `small`/`medium` (`58.48%`/`65.65%`) via mirror recombination while trailing greedy on 20-package tiers (`66.97%` vs `69.71%` on `large`), and **`TabuSampler`** outperforms both `sa`, `pimc`, and equal-time greedy means on all 4 tiers (`57.71%`–`72.65%` in `5 s`).
4. **Recommendation on Hybrid Development:** Quantum hardware is **not warranted** for 10–20 package single-container loads where classical CP-SAT and greedy heuristics already dominate. Hybrid combinatorial optimization merits further port-industry investment **only** after upgrading to tabu/strong solvers, seeding candidate pools with support-aware exact sub-layouts, and embedding vertical base support and centre-of-gravity limits directly into the model ([docs/DAY5_REPORT.md](docs/DAY5_REPORT.md), Phases 1–3).

## Fairness Rules Used in Every Comparison
- Identical datasets, container bounds, payload limits, and Day 1 referee validation.
- At least `5` seeds (`0–4`) per stochastic method, recording mean, best, std, and one CSV row per run.
- Equal wall-clock budget: each greedy restart seed runs for the mean wall-clock duration of **one** hybrid run (`candidates + qubo_build + 1 anneal + repair + referee`).
- Candidate-pool CP-SAT is reported as a ceiling only when `status == OPTIMAL`.

## Project Structure
```text
Container_Optimization/
├── README.md                  # Chronological Day 1-5 results, Final Outcome & reproduction guide
├── requirements.txt           # Python dependencies
├── DECISIONS.md               # Design choices, proofs & trade-offs
├── src/
│   ├── day1_referee.py        # Data model, integer-cm validator, voxel cross-checker
│   ├── day2_strong_baseline.py# Candidate points, greedy heuristics, min_support, DFS bound
│   ├── day2_cpsat_reference.py# OR-Tools CP-SAT exact/bounded 3D reference
│   ├── day3_hybrid.py         # Hybrid QUBO (mirrors, split penalties, slack/price, modular samplers, repair)
│   ├── day4_experiments.py    # Compare, sweeps, samplers, ablation, support cost, 3D dashboards
│   ├── timing.py              # StageTimer stage breakdown
│   ├── build_datasets.py      # Generates 4-tier datasets/ suite
│   ├── audit_dataset.py       # Dataset hardness & type audit
│   └── visualize_3d.py        # Offline Plotly HTML & multi-angle PNGs
├── datasets/                  # 4-tier benchmark suite (small, medium, large, large_weight_stress)
├── tests/                     # Pytest suites (93 passed)
├── docs/                      # Formal Day 1-4 reports, verification checklist & final DAY5_REPORT.md
├── logs/                      # Chronological daily logs (DAY1_LOG.md through DAY5_LOG.md)
└── outputs/
    ├── day1/                  # eyeball.png
    ├── day2/                  # Greedy & CP-SAT CSVs, JSONs, PNGs, HTMLs
    ├── day3/                  # results_day3_hybrid.csv, results_day3_runs.csv, per-dataset layouts
    └── day4/                  # comparison_table.(csv|md), kpis.csv, samplers.(csv|png), sweeps, dashboards
```

## Known Limitations
- The referee omits vertical support, so unconstrained layouts can float stacked boxes (`kpis.csv` and `support_cost.csv` quantify this trade-off; CP-SAT is not support-aware).
- Centre of gravity, lashing, hazardous goods, multiple containers, and stop-order unloading are out of scope.
- Synthetic dimensions and payloads are illustrative test values only.
- Candidate-pool methods are bounded by the greedy-generated discrete candidate menu.
