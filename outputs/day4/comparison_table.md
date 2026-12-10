
### small  (10 packages, payload 7752 kg, container volume 33,137,350 cm3)

| Method | Runs | Util mean % | Util best % | Std | Packed (best) | Seconds/run | Raw violations/run | Final violations | Note |
|---|---|---|---|---|---|---|---|---|---|
| FFD (volume order, first fit) | 1 | 50.63 | 50.63 | 0.00 | 3 | 0.00 | n/a (0 by construction) | 0 | deterministic |
| Greedy restarts, equal time (5 seeds) | 5 | 56.55 | 56.55 | 0.00 | 4 | 8.90 | n/a (0 by construction) | 0 | 32976 restarts/run |
| Hybrid QUBO + repair (sa, 5 seeds) | 5 | 56.63 | 58.48 | 1.98 | 5 | 8.90 | 1 | 0 | before backfill: mean 56.63% |
| CP-SAT over candidate pool (OPTIMAL) | 1 | 58.48 | 58.48 | 0.00 | 5 | 1.40 | n/a | 0 | proven ceiling for this pool |
| Full CP-SAT (OPTIMAL) | 1 | 58.48 | 58.48 | 0.00 | 5 | 0.21 | n/a | 0 | proven 3D bound 58.48% |

### medium  (12 packages, payload 8600 kg, container volume 33,137,350 cm3)

| Method | Runs | Util mean % | Util best % | Std | Packed (best) | Seconds/run | Raw violations/run | Final violations | Note |
|---|---|---|---|---|---|---|---|---|---|
| FFD (volume order, first fit) | 1 | 57.41 | 57.41 | 0.00 | 6 | 0.00 | n/a (0 by construction) | 0 | deterministic |
| Greedy restarts, equal time (5 seeds) | 5 | 63.45 | 63.45 | 0.00 | 7 | 7.21 | n/a (0 by construction) | 0 | 16963 restarts/run |
| Hybrid QUBO + repair (sa, 5 seeds) | 5 | 63.88 | 65.65 | 2.31 | 8 | 7.21 | 2 | 0 | before backfill: mean 63.72% |
| CP-SAT over candidate pool (OPTIMAL) | 1 | 65.65 | 65.65 | 0.00 | 8 | 2.07 | n/a | 0 | proven ceiling for this pool |
| Full CP-SAT (OPTIMAL) | 1 | 68.15 | 68.15 | 0.00 | 8 | 0.12 | n/a | 0 | proven 3D bound 68.15% |

### large  (20 packages, payload 9009 kg, container volume 33,137,350 cm3)

| Method | Runs | Util mean % | Util best % | Std | Packed (best) | Seconds/run | Raw violations/run | Final violations | Note |
|---|---|---|---|---|---|---|---|---|---|
| FFD (volume order, first fit) | 1 | 62.72 | 62.72 | 0.00 | 9 | 0.00 | n/a (0 by construction) | 0 | deterministic |
| Greedy restarts, equal time (5 seeds) | 5 | 69.71 | 72.00 | 1.34 | 14 | 6.03 | n/a (0 by construction) | 0 | 5486 restarts/run |
| Hybrid QUBO + repair (sa, 5 seeds) | 5 | 66.97 | 70.27 | 4.85 | 14 | 6.03 | 2.60 | 0 | before backfill: mean 66.03% |
| CP-SAT over candidate pool (FEASIBLE) | 1 | 71.81 | 71.81 | 0.00 | 15 | 30.04 | n/a | 0 | NOT proven; upper bound 79.14% |
| Full CP-SAT (FEASIBLE) | 1 | 81.19 | 81.19 | 0.00 | 15 | 30.03 | n/a | 0 | proven 3D bound 91.54% |

### large_weight_stress  (20 packages, payload 3417 kg, container volume 33,137,350 cm3)

| Method | Runs | Util mean % | Util best % | Std | Packed (best) | Seconds/run | Raw violations/run | Final violations | Note |
|---|---|---|---|---|---|---|---|---|---|
| FFD (volume order, first fit) | 1 | 40.96 | 40.96 | 0.00 | 4 | 0.00 | n/a (0 by construction) | 0 | deterministic |
| Greedy restarts, equal time (5 seeds) | 5 | 62.56 | 63.50 | 0.80 | 10 | 5.48 | n/a (0 by construction) | 0 | 13299 restarts/run |
| Hybrid QUBO + repair (sa, 5 seeds) | 5 | 59.74 | 63.05 | 5.39 | 10 | 5.48 | 2 | 0 | before backfill: mean 57.14% |
| CP-SAT over candidate pool (FEASIBLE) | 1 | 65.66 | 65.66 | 0.00 | 11 | 30.05 | n/a | 0 | NOT proven; upper bound 71.33% |
| Full CP-SAT (OPTIMAL) | 1 | 68.68 | 68.68 | 0.00 | 11 | 0.94 | n/a | 0 | proven 3D bound 68.68% |
