# Day 1 Documentation — Referee, Data Model & Medium Dataset

**Status:** Complete  
**Scope:** Geometry and payload validation only (no packing solver yet; defines the rules and test data that Day 2+ solvers are judged against).

## 1. What I Built

1. **Immutable Data Model ([day1_referee.py](../day1_referee.py)):** `Package(pid, l, w, h, weight_kg, rotatable)` with `volume` and `orientations()`, plus `Placement(pid, x, y, z, l, w, h)` for an axis-aligned box placed at corner `(x, y, z)`.
2. **Interval-Based Referee & Scoring Rule:** `overlaps()`, `boundary_violations()`, `validate()`, `score()`, and `better()`.
3. **Independent Voxel Cross-Checker:** `slow_check()` enumerates every $1\text{ cm}^3$ cell to verify `fast_check()` across thousands of random layouts.
4. **Deterministic Medium Dataset (`seed=42`):** `make_dataset()`, `save_dataset()`, `load_dataset()`, and `load_dataset_json()`.
5. **3D Visualizer & Tests:** `draw()` for `eyeball.png` verification, plus unit and adversarial suites ([test_referee.py](../tests/test_referee.py), [test_referee_adversarial.py](../tests/test_referee_adversarial.py)).

## 2. How It Works

- **Integer-centimetre grid (enforced at runtime):** Every coordinate and size must be `numbers.Integral` (accepting `numpy` integers for Day 3 QUBO outputs while rejecting `bool`, `float`, and `NaN`) and strictly positive (`min(l, w, h) >= 1`). Malformed placements are flagged and skipped in the `overlaps()` loop so they cannot crash or mask real overlaps elsewhere.
- **Strict-inequality overlap:** Two boxes overlap iff they overlap strictly on all 3 axes; flush faces, edges, and corners are legal.
- **Rotation rule ("this side up"):** Only `l ↔ w` swaps are permitted when `rotatable=True`; `h` stays vertical. Long items (`#1: 287×72×100`, `#2: 245×61×100`) list `(w, l, h)` in `orientations()` even though `287 > 235` and `245 > 235` exceed container width, so solvers must filter orientations by container bounds.
- **Violation list:** `validate()` returns `list[str]` checking runtime integer/positive-size guards, dataset membership, uniqueness, allowed orientation, container bounds, pairwise non-overlap (`O(N²)`), and payload limit.
- **Fixed scoring rule (`better`):** Any valid solution (`violations == []`) beats any invalid solution; valid solutions rank by `(packed_volume_cm3, packed_count)`.

## 3. Medium Dataset (`seed=42`)

- **Container:** `590 × 235 × 239 cm` (`33,137,350 cm³`), **Payload limit:** `8,600 kg` (`90%` of total package weight).
- **Packages (`12` total):** `2` long (`230–290 cm`), `2` tiny fillers (`30–60 cm`), `8` medium (`140–230 cm`); `10` rotatable, `2` fixed (`#6`, `#8`).
- **Total Package Volume:** `42,691,993 cm³` (**`128.83%`** of container volume, forcing solvers to choose what to omit).
- **Total Package Weight:** `9,556 kg` (**`111.12%`** of the `8,600 kg` payload limit).
- **1D Geometry-Free Upper Bound:** `33,120,208 cm³` (`99.95%`, `8` packages, `6,726 kg`).

## 4. Results & Fixes

- **Hand-written geometry cases:** `8/8` passed (`fast_check` == `slow_check`).
- **Randomized cross-check:** `5,000` random trials in `__main__` (`clean: 1572`, `overlap: 1544`, `outside: 1884`) and `3,000` in tests (`clean: 944`, `overlap: 948`, `outside: 1108`) — `fast_check == slow_check` on every trial.
- **Deliberately bad demo layout:** `valid=False`, `utilisation=10.99%`, `- packages 1 and 2 overlap`.
- **Adversarial referee probes:** Verified floating boxes pass by design, while `float`, `NaN`, `bool`, and zero/negative sizes are rejected without hiding real overlaps elsewhere; `numpy` integers (`np.int64`, `np.int32`) are accepted.
- **Data parity:** `dataset.json` matched `container.json` + `packages.csv` exactly.
- **Fixes applied:** Resolved a Matplotlib `3.10.6` crash in `draw()` (`facecolor="none"` -> solid container edges) and upgraded `draw()` to a 2-panel figure (left: 3D view with `tab20` colors and white pill IDs; right: top-down floor plan showing unused floor and dashed stacked boxes, plus `elev/azim/title/unpacked` options), added runtime integer/positive-size guards in `validate()`, anchored paths to `BASE_DIR`, and added `load_dataset_json()`.
