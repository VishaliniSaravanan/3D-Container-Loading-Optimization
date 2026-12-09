# Design decisions

Each entry: the choice, then why, then what it costs.

1. Integer centimetres everywhere. Touching faces must compare exactly equal, and floats make "touching" unreliable. Cost: resolution is 1 cm.
2. Overlap uses strict inequalities. Packages sit flush in real loading, so shared faces, edges and corners are legal.
3. Only length and width may swap, height stays vertical. Models "this side up" cargo and keeps the Day 3 candidate set small. Cost: some real six-orientation packings are not reachable.
4. The validator returns a list of violations, not a boolean. Day 4 requires investigating invalid placements.
5. Scoring rule: valid only with zero violations; then packed volume / container volume; tie-break on package count.
6. Dataset total volume is 120-130% of the container so methods must choose what to leave out. Otherwise both score 100% and the comparison says nothing.
7. Payload is 90% of total package weight. This is my assumption so the weight check can bind. Not operational data.
8. The fast interval checker is cross-checked against an independent cell-by-cell checker on thousands of random layouts, balanced across legal, overlapping and out-of-bounds cases.
9. Floating boxes are accepted by design, because gravity and vertical support are out of scope in the brief. Overhanging boxes (`z > 0` with `< 100%` base coverage) are tracked separately via `unsupported()`. Cost: valid layouts can place boxes overhanging lower ones (e.g., `pid 1` in my Day 2 best medium layout).
10. Upper bound (`volume_upper_bound`) ignores 3D geometry and checks only container volume and payload weight. It runs fast and gives an indisputable ceiling without solving 3D packing to optimality. Cost: the bound is weak (`99.95%` on the medium set vs. `63.451%` packed) because it misses 3D cross-section blocking in the `235 × 239 cm` frame.
11. The referee rejects non-integer (`float`, `NaN`, `bool`) and non-positive (`<= 0`) values at runtime, because float coordinates silently break exact touching and zero-width boxes can never overlap anything. Uses `numbers.Integral` (excluding `bool`) so `numpy` integers from Day 3 solvers remain valid.
12. I keep two classical references: the fast candidate-point heuristic (`~1–2.5 s`) as the direct search-space peer to Day 3 QUBO, plus an OR-Tools CP-SAT solver (`60 s` cap) to establish a tight proven 3D upper bound. Cost: CP-SAT searches arbitrary integer coordinates (not just candidate points) and has no vertical-support constraint, so its floating box count is reported alongside utilisation.
13. Wall-clock time is split into stage timings (`pack`, `validate`, `other`) via `StageTimer`, and I build a 4-tier synthetic `datasets/` suite (`small`, `medium`, `large`, `large_weight_stress`) so geometry-limited cases (`~100%` 1D bound) are tested separately from a weight-limited regime (`~72%` bisected 1D bound).
