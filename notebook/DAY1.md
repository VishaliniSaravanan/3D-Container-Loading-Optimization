# Day 1 Engineering Notebook — Referee, Data Model & Medium Dataset

**Date:** 2026-12-07 to 2026-12-08

## Goal
Define the `590 × 235 × 239 cm` test container and an oversubscribed `12`-package test dataset, build the integer-centimetre 3D data model and feasibility validator, establish the scoring rule, and verify geometry checks against an independent voxel checker.

## Tasks Completed
- Defined immutable `Package` and `Placement` dataclasses with integer-cm geometry, `volume`, and `l ↔ w` rotation ("this side up").
- Implemented strict-inequality overlap checking (`overlaps`), axis boundary checks (`boundary_violations`), full validation returning violation messages (`validate`), and fixed ranking (`score`, `better`).
- Cross-checked `fast_check` against an independent $1\text{ cm}^3$ voxel `slow_check` on `8` hand-written corner/face/edge cases and `8,000` random layouts (`5,000` in `__main__` + `3,000` in pytest).
- Hardened `validate()` via adversarial probes rejecting `float`, `NaN`, `bool`, and non-positive box sizes while preserving `numpy` integer compatibility.
- Generated the deterministic `seed=42` medium dataset (`12` packages, `42,691,993 cm³` = `128.83%` of container volume, `9,556 kg` vs. `8,600 kg` payload).
- Built the 2-panel 3D + floor-plan Matplotlib visualizer (`outputs/day1/eyeball.png`) verifying `(x, y, z)` coordinates and flush touching along `x = 100`.

## What Went Wrong & How I Fixed It

### 1. Matplotlib `3.10.6` crash when drawing a transparent container wireframe
- **What went wrong:** Calling `Poly3DCollection(faces(...), alpha=0.03, facecolor="none")` failed at runtime with `ValueError: not enough values to unpack (expected 5, got 0)` under Matplotlib `3.10.6`, blocking visual confirmation of the container axes.
- **How I fixed it:** Replaced the `Poly3DCollection` container face call with explicit 3D wireframe line segments for the 12 container edges, and upgraded `draw()` into a 2-panel figure (left: 3D view with `tab20` package colors and white `#pid` pill labels; right: top-down floor plan with dashed stacked-box outlines).

### 2. Adversarial probes uncovered silent validation gaps (floats, `NaN`, `bool`, and zero/negative sizes)
- **What went wrong:**
  - Initially, `validate()` trusted raw Python values without checking types or positive sizes. A zero-width box (`0 × 4 × 3`) could never overlap anything under strict inequalities and passed every check cleanly, and non-integer coordinates slipped past the integer-centimetre contract.
  - Worse, my first adversarial float test (`Placement(1, 0.1 + 0.2, ...)` vs `Placement(2, 5.3, ...)`) asserted `"overlap"` and **failed** (`44 passed, 1 failed`): `0.1 + 0.2 + 5` evaluates to `5.3` cleanly enough in binary floating point here that the two boxes touched without overlapping by pure luck, proving that relying on `overlaps()` alone could not enforce integer coordinates.
- **How I fixed it:** Added explicit runtime guards in `validate()` using `numbers.Integral` while rejecting `bool` (since `bool` subclasses `int` in Python), rejecting `NaN`/`float`, rejecting `min(l, w, h) < 1`, and preserving acceptance of `numpy` integers (`np.int64`, `np.int32`) needed on Day 3. Filtered `well_formed` placements before running pairwise `overlaps()` checks so a single malformed placement cannot crash the loop or mask a real overlap between other valid boxes, and codified these checks in `tests/test_referee_adversarial.py`.

### 3. Path fragility across working directories & unverified JSON format
- **What went wrong:** Output paths (`"data"`, `"eyeball.png"`) resolved relative to the shell's current working directory, and `save_dataset()` wrote `dataset.json` without a reader or round-trip parity test.
- **How I fixed it:** Anchored paths to `BASE_DIR = Path(__file__).resolve().parent` (saving Day 1 plots cleanly into `outputs/day1/eyeball.png`), added `load_dataset_json()`, and added parity tests verifying `dataset.json` matches `packages.csv` + `container.json` field for field.

### 4. Intentional scope limits documented upfront
- **Rotation bounds caveat:** `Package.orientations()` includes `(w, l, h)` whenever `rotatable=True` and `l != w`, which yields widths exceeding `235 cm` on `#1` (`287 > 235`) and `#2` (`245 > 235`); downstream solvers must filter orientations by container bounds rather than assuming every orientation fits.
- **Gravity out of scope:** `validate()` accepts boxes at `z > 0` without vertical support, recorded in [DECISIONS.md](../DECISIONS.md) so Day 2 and Day 3 can track overhangs separately instead of embedding physics assumptions silently.

## Key Results
- **Hand-written geometry tests:** `8/8` passed.
- **Voxel cross-checks:** `8,000/8,000` random layouts (`clean`, `overlap`, `outside`) matched cell-for-cell with `0` disagreements.
- **Adversarial referee probes:** Confirmed rejection of floats, `NaN`, `bool`, and zero/negative sizes while verifying `numpy` integers and documented floating boxes (`z > 0`) behave as designed.

![Day 1 coordinate and flush-face check](../outputs/day1/eyeball.png)

## Reference Files
- Detailed log: [logs/DAY1_LOG.md](../logs/DAY1_LOG.md)
- Day 1 report: [docs/DAY1_REPORT.md](../docs/DAY1_REPORT.md)
- Referee module: [day1_referee.py](../day1_referee.py)
