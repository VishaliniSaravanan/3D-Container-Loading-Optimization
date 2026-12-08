# Project Log

## Day 1 — Referee, Data Model & Medium Dataset
- **What I built:** Integer-cm `Package` and `Placement` models, strict-inequality interval validator and scoring rule (`score`, `better`), independent cell-by-cell cross-checker (`8/8` hand cases + `8,000` random trials agreed), deterministic `12`-package medium dataset (`seed=42`, `128.83%` volume, `8,600 kg` payload), and `draw()` 3D visualizer.
- **What surprised me:** `Package.orientations()` includes rotated `(w, l, h)` orientations even when `w` (`287` and `245 cm`) exceeds the `235 cm` container width, and the `12` medium boxes (`115–194 cm`) cause heavy 3D cross-section blocking even though the 1D volume/weight bound is `99.95%`.
- **What broke:** `draw()` crashed on Matplotlib `3.10.6` (`ValueError` from `Poly3DCollection(..., facecolor="none")`) and `pytest` was missing; fixed `facecolor=(0, 0, 0, 0)`, anchored `DATA_DIR` to the script directory, and added `load_dataset_json()`.

## Day 2 — Classical Baseline, Large Dataset & 3D Visualisation
- **What I built:** Greedy packer with candidate points sorted `(z, y, x)`, 4 orderings × 3 placement rules, 2,000 random restarts, `20`-package large dataset (`70–180 cm`), `unsupported()` floating check, `O(n)`-memory DFS upper bound, interactive offline Plotly HTML + 3-angle PNG exporter, and clean `tests/`, `docs/`, `outputs/` layout.
- **What surprised me:** Single-pass `volume` FFD reached only `57.406%` (medium) and `55.573%` (large), beaten by `weight` (`60.773%`) and `tight_far_wall` + `longest_edge` (`61.465%`) on large, while 2,000 random restarts reached `63.451%` (medium, `0.908 s`) and `63.825%` (large, `2.451 s`). Inspecting the best medium layout confirmed all 6 floor boxes sit flush while `pid 1` rests on `pid 2` and overhangs `42 cm` in `x` and `11 cm` in `y` (`floating_boxes = 1`).
- **What broke:** An adversarial probe exposed two referee holes—`validate()` silently accepted non-integer values (`float`, `NaN`, `bool`) and zero/negative sizes (which can never overlap anything)—while my initial test wrongly assumed `0.1 + 0.2 + 5` wouldn't round to `5.3` (`1 failed, 44 passed`). Fixed with `numbers.Integral` (excluding `bool`) and `min(l, w, h) >= 1` guards in `validate()`.

## Day 2b — OR-Tools CP-SAT Reference
- **What I built:** Exact/bounded OR-Tools CP-SAT 3D reference solver and unit tests (`58 passed in 6.07s`).
- **What surprised me:** CP-SAT proved the true 3D global optimum on medium is `68.15%` (`8/12` packed in `0.2–0.5 s`), showing my candidate-point baseline (`63.451%`) is within `4.70` points of optimal rather than `36.5` points behind the weak `99.95%` 1D bound—and CP-SAT gains that `4.70%` via `4` floating/mid-air boxes (`pid 1` at `z=135`, `pid 4` at `z=176`). On large (`60 s` cap, `workers=8`), CP-SAT reached `75.16%` (`bound 87.77%`, `floating=4`) on run 1 and `75.13%` (`bound 80.01%`, `floating=8`) on run 2.
- **What broke / watch-outs:** Installing `ortools 9.15.6755` upgraded global `protobuf` to `6.33.6` (unrelated `google-ai-generativelanguage` dependency warnings only), and `workers=8` CP-SAT search is non-deterministic across `60 s` wall-clock timeouts on large.
