# Findings generated from the result CSVs

## Per dataset
- small: the hybrid averaged 57.7% (best 58.5%) against 56.5% for time-matched greedy restarts, a clear advantage (+1.2 points); the single FFD pass reached 50.6%. CP-SAT reached 58.5% (proven optimal) in 0.3 s, +0.0 points above the hybrid's best.
- medium: the hybrid averaged 64.6% (best 65.6%) against 63.5% for time-matched greedy restarts, within run-to-run noise (+1.1 points); the single FFD pass reached 57.4%. CP-SAT reached 68.2% (proven optimal) in 0.2 s, +2.5 points above the hybrid's best.
- large: the hybrid averaged 69.3% (best 70.3%) against 69.1% for time-matched greedy restarts, within run-to-run noise (+0.2 points); the single FFD pass reached 62.7%. CP-SAT reached 81.4% (not proven optimal) in 30.1 s, +11.1 points above the hybrid's best.
- large_weight_stress: the hybrid averaged 62.0% (best 63.1%) against 62.5% for time-matched greedy restarts, within run-to-run noise (-0.5 points); the single FFD pass reached 41.0%. CP-SAT reached 68.7% (proven optimal) in 1.8 s, +5.6 points above the hybrid's best.

## Overall
- Against time-matched greedy restarts, the hybrid was better on 1 datasets, comparable on 3 and worse on 0. Every final layout had zero violations.
- CP-SAT proved optimality on 3 of 4 datasets and the hybrid beat it on 0.
- Runtime: the hybrid needed 7.2 s per run on average, while 2,000 plain greedy restarts took 2.1 s on average, and CP-SAT proved optimality on 3 of 4 datasets in at most 1.8 s. The hybrid therefore does not improve runtime on these problem sizes.

## Attribution
- small: best possible from the same candidates 58.5% (proven), CP-SAT 58.5%, hybrid mean 57.7%. Candidate set costs 0.0 points, the annealer 0.8 points.
- medium: best possible from the same candidates 65.6% (proven), CP-SAT 68.2%, hybrid mean 64.6%. Candidate set costs 2.5 points, the annealer 1.1 points.
- large: CP-SAT on the same candidates reached 72.2% but was not proven optimal, so no ceiling is claimed there.
- large_weight_stress: CP-SAT on the same candidates reached 65.7% but was not proven optimal, so no ceiling is claimed there.
- small: mirror images raise the best achievable from the pool by 0.0 points.
- medium: mirror images raise the best achievable from the pool by 2.2 points.
- large: mirror images raise the best achievable from the pool by at least 2.2 points.
- large_weight_stress: mirror images raise the best achievable from the pool by at least 2.4 points.

## Penalty sweep
- large: raw validity 0% below lambda 1, 100% between 1 and 2; final utilisation 67.7% / 68.2% / 61.9% for lambda below 1 / 1 to 2 / 4 and above.
- large_weight_stress: raw validity 17% below lambda 1, 100% between 1 and 2; final utilisation 64.4% / 61.8% / 57.6% for lambda below 1 / 1 to 2 / 4 and above.
- medium: raw validity 0% below lambda 1, 83% between 1 and 2; final utilisation 64.9% / 64.2% / 61.4% for lambda below 1 / 1 to 2 / 4 and above.
- small: raw validity 0% below lambda 1, 100% between 1 and 2; final utilisation 56.5% / 56.3% / 56.7% for lambda below 1 / 1 to 2 / 4 and above.

## Raw feasibility
Of 20 hybrid runs, 20 produced a raw solver output that was already feasible. The other 0 contained 0 duplicate-package pairs, 0 overlapping pairs and 0 runs over the payload. After repair, the final layouts had 0 violations in total.
