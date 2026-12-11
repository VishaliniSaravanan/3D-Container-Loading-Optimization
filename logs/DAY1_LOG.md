# Day 1 Log — Referee, Data Model & Medium Dataset

**Date:** 2026-12-07 to 2026-12-08  

## Goal for Today
Define the `590 × 235 × 239 cm` container and an oversubscribed `12`-package test dataset, build the integer-centimetre 3D data model and feasibility validator, agree on the fixed scoring rule, and verify geometry checks against an independent voxel checker.

## Tasks / Activities Worked On
- Defined immutable `Package` and `Placement` dataclasses with integer centimetre dimensions, `volume`, and `l ↔ w` rotation support ("this side up").
- Implemented strict-inequality pairwise overlap detection (`overlaps`), axis-by-axis boundary checks (`boundary_violations`), full layout validation returning human-readable violation strings (`validate`), and fixed-rule ranking (`score`, `better`).
- Built an independent $1\text{ cm}^3$ cell-by-cell reference checker (`slow_check`) and cross-checked it against `fast_check` across `8` hand-written edge cases and `8,000` random layouts (`5,000` in `__main__`, `3,000` in tests).
- Generated the deterministic `seed=42` medium dataset (`12` packages totaling `128.83%` of container volume and `9,556 kg` total weight with an `8,600 kg` payload limit) and exported `packages.csv`, `container.json`, and `dataset.json`.
- Built and fixed the `draw()` 3D Matplotlib visualizer to sanity-check coordinates and flush touching faces (`eyeball.png`).
- Wrote adversarial referee probes (`test_referee_adversarial.py`) to test float coordinates, `NaN`, `bool`, zero/negative box sizes, and mid-air placements, then hardened `validate()` with runtime guards.

## What I Built
- [src/day1_referee.py](../src/day1_referee.py): Data model, interval validator with runtime type/size guards, voxel cross-checker, dataset I/O, and Matplotlib 3D plotter.
- [tests/test_referee.py](../tests/test_referee.py): Core unit and property tests covering hand cases, `3,000` cross-check trials, dataset bounds, round-trip I/O, violation messages, and scoring order.
- [tests/test_referee_adversarial.py](../tests/test_referee_adversarial.py): Adversarial tests for float/NaN/bool rejection, zero/negative sizes, `numpy` integer compatibility, floating boxes, and non-masking of real overlaps.
- [datasets/medium/](../datasets/medium/dataset.json): Deterministic `12`-package medium dataset (`packages.csv`, `container.json`, `dataset.json`; originally generated into `data/` and unified under `datasets/` on Day 2–3).
- [outputs/day1/eyeball.png](../outputs/day1/eyeball.png): Visual coordinate and flush-face sanity check (two `100×100×100 cm` cubes touching at `x=100`).

## Commands I Ran
```powershell
python src/day1_referee.py
pytest -q
```

## Outcomes / Deliverables & Results
- **Hand-written geometry cases:** `8/8` passed (`fast_check` agreed with `slow_check` on flush face, edge, corner, containment, out-of-bounds, and overlap cases).
- **Randomized cross-check:** `5,000` random layouts (`clean: 1572`, `overlap: 1544`, `outside: 1884`) and `3,000` test layouts (`clean: 944`, `overlap: 948`, `outside: 1108`) matched `fast_check == slow_check` on every trial.
- **Medium dataset (`seed=42`):** `12` packages (`2` long, `2` tiny, `8` medium; `10` rotatable, `2` fixed), total volume `42,691,993 cm³` (`128.83%` of container), total weight `9,556 kg` vs. `8,600 kg` payload (`111.12%`).
- **Deliberate bad-layout demo:** Reported `valid=False`, `utilisation=10.99%`, `- packages 1 and 2 overlap`.
- **Visual coordinate check (`outputs/day1/eyeball.png`):** Verified that `(x, y, z)` maps cleanly to `(length, width, height)` inside `(590, 235, 239)` and that two `100×100×100 cm` test cubes placed at `(0, 0, 0)` and `(100, 0, 0)` sit flush along the `x=100` face with no gap or overlap:

![Day 1 coordinate and flush-face sanity check](../outputs/day1/eyeball.png)

## Decisions & Changes Made
- **Integer centimetres everywhere:** Avoids float rounding errors on flush faces; enforced at runtime using `numbers.Integral` (excluding `bool`, accepting `numpy` integers for Day 3 solver output).
- **Strict-inequality overlap:** Allows flush face, edge, and corner contact without false overlap violations.
- **2-orientation rotation (`l ↔ w` only):** Models "this side up" cargo and keeps Day 3 QUBO candidate sets compact.
- **Return violation list instead of boolean:** Preserves diagnostic detail needed for Day 4 failure analysis.
- **No gravity/support check in referee:** Keeps Day 1 geometry and Day 3 QUBO constraints within scope; floating boxes are accepted by design and tracked separately on Day 2.
- **120–130% volume & 90% payload:** Ensures both volume and weight force real selection trade-offs.

## Blockers, Problems & Fixes
- **Matplotlib `3.10.6` crash in `draw()`:** `Poly3DCollection(..., alpha=0.03, facecolor="none")` raised `ValueError: not enough values to unpack (expected 5, got 0)`. Fixed by drawing solid container wireframe edges and upgrading `draw()` to a 2-panel layout (3D view + top-down floor plan with `tab20` colors and white pill labels).
- **Adversarial validation gaps:** `validate()` originally accepted `float`, `NaN`, `bool`, and zero/negative sizes silently, and an initial float-overlap test failed (`0.1 + 0.2 + 5` rounded to `5.3` in IEEE-754). Fixed by adding runtime `numbers.Integral` and `min(l, w, h) >= 1` checks and filtering `well_formed` placements before pairwise overlap checks.
- **CWD-relative paths & missing `dataset.json` reader:** Anchored `DATA_DIR` and output paths to `BASE_DIR` and added `load_dataset_json()` + round-trip parity tests.
- **Missing `pytest` in initial environment:** Installed `pytest` (`9.2.0`) so `pytest -q` runs directly.

## Open Questions / Risks
- `Package.orientations()` includes `(w, l, h)` even when rotated width exceeds container width (`287 > 235` for `#1`, `245 > 235` for `#2`), so downstream solvers must filter orientations against container bounds.
- Without a gravity check in `validate()`, solvers can achieve higher utilisation via overhanging or mid-air boxes unless tracked separately.

## Next Steps / Plan for Tomorrow (Day 2)
1. Implement the candidate-point generator (`(0, 0, 0)` plus 3 adjacent points per placed box, sorted `(z, y, x)`).
2. Add the `20`-package large dataset (`70–180 cm` sides, `110–130%` volume).
3. Build and benchmark the classical greedy/restarts baseline, 1D upper bound, and 3D visualisation.
