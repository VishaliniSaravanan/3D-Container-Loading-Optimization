# Day 1 Report — Referee, Data Model & Medium Dataset

**Module:** [src/day1_referee.py](../src/day1_referee.py)  
**Tests:** [test_referee.py](../tests/test_referee.py), [test_referee_adversarial.py](../tests/test_referee_adversarial.py)  
**Detailed Chronological Log:** [DAY1_LOG.md](../logs/DAY1_LOG.md)

## 1. Goal
Establish the foundational geometry model, feasibility rules, fixed scoring metric, and test dataset so every downstream solver (classical or QUBO) is judged by one trusted authority.

## 2. What Needed to Be Done
- Define the `590 × 235 × 239 cm` (`33,137,350 cm³`) test container and an oversubscribed test package list (`≥ 10` items with dimensions, weight, and rotation flags).
- Build integer-centimetre 3D coordinate, orientation (`90°` in-plane rotation), container-boundary, pairwise non-overlap, and payload checks.
- Agree on one unchanging scoring metric (`score`, `better`) and verify geometry checks independently.

## 3. What Was Recommended vs. What I Used & Why

| Component | Project Brief Recommendation | What I Implemented & Why |
| :--- | :--- | :--- |
| **Language & Geometry** | Python 3.10+, NumPy (optional `trimesh`) | Pure Python dataclasses (`Package`, `Placement`) + exact integer arithmetic; avoided float meshes (`trimesh`) because float precision silently corrupts flush face contact. |
| **Feasibility Checker** | Check inside container & non-overlap | Strict-inequality interval `overlaps()` (`validate` returns `list[str]` instead of a bool so Day 4 failure analysis can inspect exact violations), cross-checked cell-by-cell against an independent $1\text{ cm}^3$ voxel `slow_check()`. |
| **Visual Check** | Plotly or Matplotlib 3D view | Matplotlib 2-panel plotter (`draw()`: 3D isometric + top-down floor plan) to confirm coordinates visually (`outputs/day1/eyeball.png`). |
| **Dataset Format** | One CSV or JSON file with container + ≥ 10 packages | Deterministic `seed=42` generator (`make_dataset`) writing `packages.csv`, `container.json`, and combined `dataset.json` (`12` packages, `128.83%` container volume, `8,600 kg` payload). |

## 4. How It Was Done
1. **Data Model:** Immutable `Package(pid, l, w, h, weight_kg, rotatable)` and `Placement(pid, x, y, z, l, w, h)` classes. Only `l ↔ w` swaps are allowed (`height` stays vertical).
2. **Validation (`validate`):** Rejects non-integer coordinates/sizes (`float`, `NaN`, `bool`) while allowing `numpy` integers, rejects `min(l, w, h) < 1`, verifies package IDs, uniqueness, allowed orientations, container bounds, pairwise non-overlap, and total `payload_kg`.
3. **Scoring Rule (`score`, `better`):** Valid solutions (`violations == []`) beat invalid ones; valid solutions rank by `(packed_volume_cm3, packed_count)`.
4. **Independent Verification:** Tested `8` tricky hand-written edge cases (shared face, edge, corner, box-inside-box, 1 cm slab overlap, 1 cm protrusion, identical boxes, separation) plus `8,000` random layouts (`5,000` in `__main__` + `3,000` in pytest) against `slow_check()`.

## 5. What Went Wrong & How I Fixed It
1. **Matplotlib `3.10.6` `Poly3DCollection` crash:** Rendering the container wireframe with `facecolor="none"` raised `ValueError: not enough values to unpack (expected 5, got 0)`. Fixed by drawing explicit 12-edge container line segments and upgrading `draw()` to a 2-panel 3D + floor-plan figure.
2. **Adversarial validation holes (floats, `NaN`, `bool`, and zero/negative sizes):** Initially `validate()` accepted floats and `0`-width boxes, and my initial float-overlap probe (`0.1 + 0.2 + 5` vs `5.3`) failed because IEEE-754 rounding made those boxes touch by coincidence. Added `numbers.Integral` (excluding `bool`) and `min(l, w, h) >= 1` runtime guards, filtered `well_formed` placements before pairwise `overlaps()` so one malformed placement cannot hide real overlaps elsewhere, and locked these into [test_referee_adversarial.py](../tests/test_referee_adversarial.py).
3. **CWD-relative path fragility & unverified JSON format:** Anchored `BASE_DIR = Path(__file__).resolve().parent.parent` (`datasets/medium/`, `outputs/day1/eyeball.png`), added `load_dataset_json()`, and added parity tests against CSV+JSON round-trips.

## 6. Limitations Found & How I Addressed Them
- **No vertical support / gravity check:** Floating boxes (`z > 0`) pass `validate()` intentionally because stability physics is out of scope in the brief. Documented in [DECISIONS.md](../DECISIONS.md) (#9), and tracked separately via `unsupported()` starting on Day 2.
- **Unfiltered `Package.orientations()`:** Long items (`#1: 287×72×100`, `#2: 245×61×100`) emit rotated footprints (`287 > 235`, `245 > 235`) wider than the container; boundary checks catch them at placement time, so downstream solvers must filter feasible orientations.

## 7. Output & Verified Results
- **Hand-written geometry edge cases:** `8/8` passed (`fast_check == slow_check`).
- **Random voxel cross-checks:** `8,000/8,000` layouts matched cell-for-cell (`0` disagreements across `clean`, `overlap`, and `outside` mixes).
- **Medium dataset (`seed=42`):** `12` packages totaling `42,691,993 cm³` (`128.83%` of container) and `9,556 kg` vs. `8,600 kg` payload (`111.12%`).
- **Coordinate sanity plot:** [outputs/day1/eyeball.png](../outputs/day1/eyeball.png) confirms flush contact along `x = 100` for two `100×100×100 cm` cubes.

![Day 1 coordinate and flush-face sanity check](../outputs/day1/eyeball.png)
