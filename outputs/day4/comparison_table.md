
### small  (10 packages, payload 7752 kg, container volume 33,137,350 cm3)

| Method | Runs | Util mean % | Util best % | Std | Packed (best) | Seconds/run | Raw violations/run | Final violations | Note |
|---|---|---|---|---|---|---|---|---|---|
| FFD (volume order, first fit) | 1 | 50.63 | 50.63 | 0.00 | 3 | 0.00 | n/a (0 by construction) | 0 | deterministic |
| Greedy restarts, equal time (5 seeds) | 5 | 56.55 | 56.55 | 0.00 | 4 | 8.33 | n/a (0 by construction) | 0 | 24844 restarts/run |
| Hybrid QUBO + repair (sa, 5 seeds) | 5 | 57.71 | 58.48 | 0.94 | 5 | 8.33 | 0 | 0 | before backfill: mean 57.71% |
| CP-SAT over candidate pool (OPTIMAL) | 1 | 58.48 | 58.48 | 0.00 | 5 | 1.58 | n/a | 0 | proven ceiling for this pool |
| Full CP-SAT (OPTIMAL) | 1 | 58.48 | 58.48 | 0.00 | 5 | 0.29 | n/a | 0 | proven 3D bound 58.48% |

### medium  (12 packages, payload 8600 kg, container volume 33,137,350 cm3)

| Method | Runs | Util mean % | Util best % | Std | Packed (best) | Seconds/run | Raw violations/run | Final violations | Note |
|---|---|---|---|---|---|---|---|---|---|
| FFD (volume order, first fit) | 1 | 57.41 | 57.41 | 0.00 | 6 | 0.00 | n/a (0 by construction) | 0 | deterministic |
| Greedy restarts, equal time (5 seeds) | 5 | 63.45 | 63.45 | 0.00 | 7 | 8.17 | n/a (0 by construction) | 0 | 15742 restarts/run |
| Hybrid QUBO + repair (sa, 5 seeds) | 5 | 64.58 | 65.65 | 1.34 | 8 | 8.17 | 0 | 0 | before backfill: mean 64.42% |
| CP-SAT over candidate pool (OPTIMAL) | 1 | 65.65 | 65.65 | 0.00 | 8 | 2.40 | n/a | 0 | proven ceiling for this pool |
| Full CP-SAT (OPTIMAL) | 1 | 68.15 | 68.15 | 0.00 | 8 | 0.16 | n/a | 0 | proven 3D bound 68.15% |

### large  (20 packages, payload 9009 kg, container volume 33,137,350 cm3)

| Method | Runs | Util mean % | Util best % | Std | Packed (best) | Seconds/run | Raw violations/run | Final violations | Note |
|---|---|---|---|---|---|---|---|---|---|
| FFD (volume order, first fit) | 1 | 62.72 | 62.72 | 0.00 | 9 | 0.00 | n/a (0 by construction) | 0 | deterministic |
| Greedy restarts, equal time (5 seeds) | 5 | 69.12 | 72.00 | 1.51 | 14 | 6.64 | n/a (0 by construction) | 0 | 5088 restarts/run |
| Hybrid QUBO + repair (sa, 5 seeds) | 5 | 69.31 | 70.27 | 0.71 | 14 | 6.64 | 0 | 0 | before backfill: mean 69.31% |
| CP-SAT over candidate pool (FEASIBLE) | 1 | 72.19 | 72.19 | 0.00 | 14 | 30.04 | n/a | 0 | NOT proven; upper bound 81.30% |
| Full CP-SAT (FEASIBLE) | 1 | 81.35 | 81.35 | 0.00 | 15 | 30.08 | n/a | 0 | proven 3D bound 91.54% |

### large_weight_stress  (20 packages, payload 3417 kg, container volume 33,137,350 cm3)

| Method | Runs | Util mean % | Util best % | Std | Packed (best) | Seconds/run | Raw violations/run | Final violations | Note |
|---|---|---|---|---|---|---|---|---|---|
| FFD (volume order, first fit) | 1 | 40.96 | 40.96 | 0.00 | 4 | 0.00 | n/a (0 by construction) | 0 | deterministic |
| Greedy restarts, equal time (5 seeds) | 5 | 62.54 | 63.50 | 0.81 | 10 | 5.77 | n/a (0 by construction) | 0 | 12065 restarts/run |
| Hybrid QUBO + repair (sa, 5 seeds) | 5 | 62.04 | 63.05 | 0.85 | 10 | 5.77 | 0 | 0 | before backfill: mean 61.46% |
| CP-SAT over candidate pool (FEASIBLE) | 1 | 65.66 | 65.66 | 0.00 | 11 | 30.04 | n/a | 0 | NOT proven; upper bound 71.39% |
| Full CP-SAT (OPTIMAL) | 1 | 68.68 | 68.68 | 0.00 | 11 | 1.78 | n/a | 0 | proven 3D bound 68.68% |
