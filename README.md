# Hybrid 3D Container Loading: Classical Baseline vs. QUBO Search (5-Day Prototype)

**Status: Complete (Days 1–5)** — End-to-end 3D container-loading prototype comparing classical heuristics, OR-Tools CP-SAT, and hybrid QUBO solvers across 4 oversubscribed datasets (**`94 passed in 11.59s`**, `0` final referee violations across all runs). Research prototype only, not a certified cargo-loading system; all `dwave-samplers` backends run classically with no quantum hardware required and no claim of quantum advantage.

## Live App, Presentation & Report
- **Live Interactive 3D App (Days 1–4):** **https://3d-container-loading-optimization.streamlit.app/**  
  Because the standalone Plotly 3D HTML files and multi-tier outputs in `outputs/` are large, I deployed an all-in-one Streamlit explorer ([app.py](app.py)) covering the Day 1 referee probe, Day 2 classical & CP-SAT 3D models, Day 3 hybrid QUBO layouts, and Day 4 side-by-side comparisons, sampler benchmarks, sweeps, and support-cost tables directly in the browser.
- **Technical Report (PDF, 4 pages):** [docs/DAY5_REPORT.pdf](docs/DAY5_REPORT.pdf) (Markdown source: [docs/DAY5_REPORT.md](docs/DAY5_REPORT.md); editable Word version: [outputs/final/technical_report.docx](outputs/final/technical_report.docx))
- **Presentation Deck (10 slides):** [docs/presentation.pptx](docs/presentation.pptx) (check `docs/` for any exported slide PDF copies)

## Setup
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -q
python src/build_datasets.py
```

## Reproduce Everything (Candidate Seed 42; Stochastic Seeds 1–5)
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
python src/export_deliverables.py
python src/make_report.py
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
- **Results (`outputs/day2/`, synced to 4-tier `datasets/`):**

| Dataset | Single-Pass Best | Restarts (`×2000`, `StageTimer`) | OR-Tools CP-SAT (`60 s`) | 1D Bound |
| :--- | :--- | :--- | :--- | :---: |
| **`small`** (`10` pkgs, `7,752 kg`) | `50.63%` (`3/10`, `0.2 ms`) | **`56.55%`** (`4/10`, `0.71 s` wall, `0` float) | **`58.48%` OPTIMAL** (`5/10`, `0.89 s`, `0` float) | `99.95%` |
| **`medium`** (`12` pkgs, `8,600 kg`) | `57.41%` (`6/12`, `0.6 ms`) | **`63.45%`** (`7/12`, `1.57 s` wall, `1` float) | **`68.15%` OPTIMAL** (`8/12`, `0.21 s`, `4` float) | `99.95%` |
| **`large`** (`20` pkgs, `9,009 kg`) | `64.20%` (`10/20`, `0.7 ms`) | **`67.83%`** (`13/20`, `4.37 s` wall, `3` float) | **`81.19%` FEASIBLE** (`15/20`, `91.54%` bound, `60.14 s`) | `100.00%` |
| **`large_weight_stress`** (`20` pkgs, `3,417 kg`) | `54.41%` (`7/20`, `4.7 ms`) | **`62.14%`** (`12/20`, `1.93 s` wall, `4` float) | **`68.68%` OPTIMAL** (`11/20`, `2.78 s`, `5` float) | `73.35%` |

![Day 2 best baseline on medium dataset](outputs/day2/greedy/medium/day2_best_medium_front_iso.png)

## Day 3 — Sparse Hybrid Classical + QUBO Prototype
- **What needed to be done:** Generate a reduced candidate-placement pool (`cap=600`), formulate a QUBO selection model with separate assignment and overlap penalties, run simulated annealing / quantum-inspired backends (`≥ 5` seeds), repair raw samples into Day 1 referee-valid layouts, and attribute gains fairly.
- **What went wrong initially & how I fixed it:** My first QUBO (`day3_qubo.py`) encoded payload weight quadratically using binary slack bits, creating an all-to-all dense graph whose kilogram terms dwarfed `[0, 1]` volume rewards (`96.31 s`–`212.92 s`, `0%` raw valid). Next, earlier runs on `seeds 0–4` hit a deterministic Windows/library `seed=0` anomaly returning positive QUBO energy (`+1.09` to `+7.74`). Replacing slack-bit weight constraints with [src/day3_hybrid.py](src/day3_hybrid.py) (mirror-reflected top-15 greedy candidates, sparse conflict-only penalties `lam_assign = lam_overlap = 1.1`, linear weight price `mu = 1.0` when weight binds, modular `dimod` backends, greedy repair + backfill) and shifting to `seeds 1–5` achieved **`100.0%` raw feasibility** and zero positive energies across all 4 tiers.
- **Results (`outputs/day3/results_day3_hybrid.csv`, `sampler=sa`, `seeds 1–5`):**

| Dataset | Conflicts (`mu`) | Raw Valid (`dup`/`ov`/`wt`) | Hybrid Mean / Best | Pool CP-SAT | Equal-Time Greedy (`5` seeds) | Full CP-SAT (`30 s`) | Wall (`s`, `5` runs) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`small`** (`10` pkgs) | `122,937` (`0.0`) | **`100%`** (`0`/`0`/`0`) | `57.71%` / **`58.48%`** (`5/10`, `0` float) | `58.48% OPTIMAL` | `56.55%` (`9.66 s`/run) | `58.48% OPTIMAL` (`0.31 s`) | `42.56` |
| **`medium`** (`12` pkgs) | `93,857` (`0.0`) | **`100%`** (`0`/`0`/`0`) | `64.58%` / **`65.65%`** (`8/12`, `3` float) | `65.65% OPTIMAL` | `63.45%` (`7.74 s`/run) | `68.15% OPTIMAL` (`0.15 s`) | `32.93` |
| **`large`** (`20` pkgs, `9,009 kg`) | `47,412` (`0.0`) | **`100%`** (`0`/`0`/`0`) | `69.31%` / **`70.27%`** (`14/20`, `5` float) | `70.92% FEASIBLE` (`81.30%` bd) | `69.29%` / **`72.00%`** (`6.97 s`/run) | `81.19% FEASIBLE` (`30.03 s`) | `21.48` |
| **`large_weight_stress`** (`20` pkgs, `3,417 kg`) | `56,685` (`1.0`) | **`100%`** (`0`/`0`/`0`) | `62.04%` / **`63.05%`** (`10/20`, `3` float) | `65.66% FEASIBLE` (`71.48%` bd) | `62.54%` / **`63.50%`** (`5.05 s`/run) | `68.68% OPTIMAL` (`1.35 s`) | `20.36` |

![Day 3 hybrid QUBO on medium dataset](outputs/day3/medium/hybrid_medium.png)

## Day 4 — Controlled Experiments, Attribution & Physical Support Cost
- **What needed to be done:** Run identical-case, multi-seed comparisons (`compare`), split-penalty & slack sensitivity (`sweep`), equal solver-time backend benchmarks (`samplers`), pool vs. annealer attribution (`ablation`), vertical support cost checks (`support`), and interactive 3D comparison views (`dashboard`).
- **What I did:** Built [src/day4_experiments.py](src/day4_experiments.py) and executed all 6 subcommands cleanly on `seeds 1–5` across all 4 tiers (`outputs/day4/`).
- **Results (`outputs/day4/comparison_table.csv`):**

| Dataset | FFD (`1` run) | Greedy Restarts (`5` seeds, equal time) | Hybrid QUBO `sa` (`5` seeds) | Pool CP-SAT | Full 3D CP-SAT |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`small`** (`10` pkgs) | `50.63%` (`3/10`) | `56.55%` (`24,844` iters) | `57.71% ± 0.94` / **`58.48%`** (`5/10`) | `58.48% OPTIMAL` (`1.58 s`) | **`58.48% OPTIMAL`** (`0.29 s`) |
| **`medium`** (`12` pkgs) | `57.41%` (`6/12`) | `63.45%` (`15,742` iters) | `64.58% ± 1.34` / **`65.65%`** (`8/12`) | `65.65% OPTIMAL` (`2.40 s`) | **`68.15% OPTIMAL`** (`0.16 s`) |
| **`large`** (`20` pkgs) | `62.72%` (`9/20`) | `69.12% ± 1.51` / **`72.00%`** (`5,088` iters) | `69.31% ± 0.71` / `70.27%` (`14/20`) | `72.19% FEASIBLE` (`81.30%` bd) | **`81.35% FEASIBLE`** (`91.54%` bd) |
| **`large_weight_stress`** (`20` pkgs) | `40.96%` (`4/20`) | `62.54% ± 0.81` / **`63.50%`** (`12,065` iters) | `62.04% ± 0.85` / `63.05%` (`10/20`) | `65.66% FEASIBLE` (`71.39%` bd) | **`68.68% OPTIMAL`** (`1.78 s`) |

- **Key Attribution Takeaways:**
  - **Runtime vs. quality honesty:** Default `sa` hybrid takes `5.77–8.33 s` per run (`+1.16` pts over greedy on `small`, within `1` std on `medium`, statistical ties on `large` and `large_weight_stress`), while `2,000` greedy restarts finish in `0.71–4.37 s` and CP-SAT solves `small`, `medium`, and `large_weight_stress` to `OPTIMAL` in `< 2 s`.
  - **`TabuSampler` led all QUBO samplers (`5.0 s`/rep on pre-built pools, excluding candidate build):** Reached `56.94%` (`small`), `65.65%` (`medium`), **`72.65%`** (`large`), and **`64.33%`** (`stress`), while `random + repair` hit `50.63%–66.29%` from `0%` raw validity.
  - **Penalty & slack sweeps:** $\lambda_{\text{assign}} = 0.6$ always yielded `0.0%` raw validity across every dataset; $\lambda_{\text{overlap}} = 0.6$ collapsed `medium` (`0.0%`) while staying `66.7%–100.0%` valid on `large`/`stress`. Under binding weight, `mu = 0.0` yielded `0.0%` raw valid for $\lambda \ge 1.1$, and `slack` bits reached only `0.0%–33.3%` raw validity (`6.7–9.1 s`/run).
  - **Pool ablation:** Mirrors raise pool capacity on `medium`, `large`, and `stress`; injecting Full CP-SAT lifted `large` pool ceiling to `79.02% OPTIMAL`, yet `sa` averaged `70.90%`.
  - **Support safety cost (`support_cost.csv`, `kpis.csv`):** Full CP-SAT places `3` (`medium`), `5` (`large`), and `6` (`stress`) floating boxes; enforcing `min_support = 1.0` removes floating boxes at `0.0` (`small`/`medium`), `5.91` (`large`), and `3.68` pts (`stress`) cost for greedy, and `2.10` / `1.13` / `14.80` / `6.30` pts for hybrid.

![Method comparison across all four datasets](outputs/day4/comparison_bar.png)
![Equal wall-clock sampler comparison](outputs/day4/samplers.png)

## Day 5 — Technical Report, Slides & Live Demo
- **What needed to be done:** Consolidate all findings, limitations, and operational recommendations into a concise technical report, export presentation slides, verify acceptance coverage, and prepare an `8`-minute demonstration walkthrough.
- **What I did:** Authored [docs/DAY5_REPORT.md](docs/DAY5_REPORT.md), automated PDF report ([docs/DAY5_REPORT.pdf](docs/DAY5_REPORT.pdf)) + slide deck ([docs/presentation.pptx](docs/presentation.pptx)) generation in [src/export_deliverables.py](src/export_deliverables.py) and Word report generation in [src/make_report.py](src/make_report.py), deployed the live Days 1–4 interactive explorer ([app.py](app.py) at https://3d-container-loading-optimization.streamlit.app/), and logged final verification in [logs/DAY5_LOG.md](logs/DAY5_LOG.md).

## Final Project Outcome
1. **Working Proof of Concept:** Modular Python codebase (`src/`), 4-tier synthetic benchmark suite (`datasets/`), live deployed Days 1–4 web app (https://3d-container-loading-optimization.streamlit.app/), interactive 3D visualizations + side-by-side HTML dashboards (`outputs/day4/dashboard_*.html`), automated report/slide exporters, and comprehensive `pytest` verification.
2. **Validated 3D Packing Result:** Every reported layout across all baselines, samplers, and hybrid configurations passes `day1_referee.validate()` with **`0` boundary, orientation, overlap, or payload violations**.
3. **Honest Quantitative Comparison:** OR-Tools **CP-SAT** achieves the highest density (`58.48%` small, `68.15%` medium, `68.68%` stress proven `OPTIMAL` in `0.16–1.78 s`; `81.35%` on `large`), default **`sa` Hybrid QUBO** (`5.77–8.33 s`/run) edges greedy on `small`, overlaps within `1` std on `medium`, and ties greedy on `large` and `large_weight_stress`, while **`TabuSampler`** outperforms `sa` and `pimc` across all 4 tiers in `5.0 s` solver budgets.
4. **Recommendation on Hybrid Development:** Quantum hardware is **not warranted** for `10–20` package single-container loads where classical CP-SAT and greedy heuristics already match or outperform `sa`. Hybrid combinatorial optimization merits further port-industry investment **only** after upgrading to tabu/exact pool seeding and embedding vertical base support and centre-of-gravity limits directly into the model ([docs/DAY5_REPORT.md](docs/DAY5_REPORT.md), Phases 1–3).

## Fairness Rules Used in Every Comparison
- Identical datasets, container bounds, payload limits, and Day 1 referee validation.
- Stochastic methods run `5` seeds (`1–5`, sharing candidate `seed=42` — so `std` tracks solver variance only), recording mean, best, std, and one CSV row per run.
- Equal wall-clock budget: each greedy restart seed runs for the mean wall-clock duration of **one** hybrid run (`candidates + qubo_build + 1 anneal + repair + referee`), whereas `samplers.csv` (`5.0 s`/rep) budgets QUBO solver execution on pre-built candidate pools (excluding candidate generation).
- Candidate-pool CP-SAT is reported as a ceiling only when `status == OPTIMAL`.

## Project Structure
```text
Container_Optimization/
├── app.py                     # All-in-one Day 1-4 interactive Streamlit app (streamlit run app.py)
├── index.html                 # Static multi-day interactive 3D showcase portal (Vercel-ready)
├── vercel.json                # Static header configuration for same-origin 3D HTML embeds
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
│   ├── visualize_3d.py        # Offline Plotly HTML & multi-angle PNGs
│   ├── export_deliverables.py # Exports DAY5_REPORT.pdf and presentation.pptx
│   └── make_report.py         # Exports A4 Word technical_report.docx and findings.md
├── datasets/                  # 4-tier benchmark suite (small, medium, large, large_weight_stress)
├── tests/                     # Automated pytest suites
├── docs/                      # Daily reports, verification matrix, DAY5_REPORT.pdf & presentation.pptx
├── logs/                      # Chronological daily logs (DAY1_LOG.md through DAY5_LOG.md)
└── outputs/
    ├── day1/                  # eyeball.png
    ├── day2/                  # Greedy & CP-SAT CSVs, JSONs, PNGs, HTMLs
    ├── day3/                  # results_day3_hybrid.csv, results_day3_runs.csv, per-dataset layouts
    └── day4/                  # comparison_table.(csv|md), kpis.csv, samplers.(csv|png), sweeps, dashboards
```

## Known Limitations
- Only flat `90°` (`l ↔ w`) rotations are modeled while `height` stays vertical ("this side up"); full 6-DOF orientations across all axes are intentionally omitted ([DECISIONS.md](DECISIONS.md#L7)).
- The referee omits vertical support, so unconstrained layouts can float stacked boxes (`kpis.csv` and `support_cost.csv` quantify this trade-off; CP-SAT is not support-aware).
- Centre of gravity, lashing, hazardous goods, multiple containers, and stop-order unloading are out of scope.
- Synthetic dimensions and payloads are illustrative test values only.
- Candidate-pool methods are bounded by the greedy-generated discrete candidate menu.
