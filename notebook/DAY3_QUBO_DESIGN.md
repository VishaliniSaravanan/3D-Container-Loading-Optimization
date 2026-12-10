# Day 3 QUBO Design (Variables, Objective, and Penalties)

## Variables
I use one binary variable $x_k \in \{0, 1\}$ per candidate placement $k = (\text{pid}, l, w, h, x, y, z)$, where $x_k = 1$ means placing that package in that orientation at corner $(x, y, z)$. There are no slack variables.

## Candidate Set (Classical Stage)
1. Run 12 deterministic greedy configurations (`4` orderings × `3` rules) plus `2,000` random permutation restarts.
2. Keep the top `15` distinct layouts together with their mirror reflections (`L - x - l`, `W - y - w`, and both axes). Reflecting a valid layout preserves feasibility, letting the QUBO combine origin-packed boxes with far-wall-packed boxes that no single greedy pass produces.
3. If spare capacity remains under `--cap` (default `600`), add corner placements across candidate points round-robin by package.

## Objective (Normalized to Largest Candidate Volume $V_{\max}$)
$$E(x) = -\sum_k \frac{\text{vol}_k}{V_{\max}} x_k + \mu \sum_k \frac{w_k}{\text{payload}} x_k + \lambda \sum_{(k, l) \in \mathcal{C}} x_k x_l$$

The conflict set $\mathcal{C}$ includes every pair $(k, l)$ that shares a `pid` (assignment uniqueness) or overlaps in 3D space (strict inequalities). Both use the same quadratic penalty $\lambda$.

## Parameter Choices
- **Penalty weight ($\lambda = 1.1$):** Since every normalized reward satisfies $r_k \le 1$, any $\lambda > 1$ guarantees that dropping one variable from a conflicting pair lowers total energy by at least $\lambda - r_k \ge 0.1 > 0$. Therefore, the QUBO ground state is conflict-free. Setting $\lambda = 1.1$ instead of a huge penalty preserves a smooth energy landscape for simulated annealing.
- **Linear weight price ($\mu$):** Set $\mu = 0$ unless `weight_is_binding()` detects that payload caps the achievable volume below `95%` of the volume-only bound; when weight binds, set $\mu = 1.0$. This avoids pushing the solver away from heavy boxes on geometry-limited sets while steering annealing toward lighter high-volume boxes under tight payloads.

## Why Weight Is Not Encoded as a Quadratic Inequality
Encoding $\sum w_k x_k \le P$ exactly inside a QUBO requires binary slack bits and a penalty squared over kilogram weights, generating coefficients orders of magnitude larger than $[0, 1]$ rewards and creating an all-to-all dense coupling graph across every pair of variables. In my earlier dense trial (`day3_qubo.py`), that caused annealing runs up to `212.9 s` per dataset with `0%` raw feasibility. Dropping slack bits keeps the QUBO sparse (couplings exist only along $\mathcal{C}$), while repair enforces the exact kilogram limit.

## Repair, Modular Samplers & Attribution (Classical Stage)
1. **Modular QUBO Solver Interface (`make_sampler`, `solve_qubo`):** `solve_qubo()` accepts `--sampler` (`sa` default for `SimulatedAnnealingSampler`, `pimc` for `PathIntegralAnnealingSampler` simulated quantum annealing, `tabu` with `50 ms` timeout, `steepest`, `random`) or any custom `dimod.Sampler` object by inspecting `sampler.sample` parameters dynamically.
2. Decode the lowest-energy sample and record raw constraint violations (`raw_duplicates`, `raw_overlap_pairs`, `raw_overweight_runs`, `raw_valid_pct`).
3. Greedily retain non-conflicting boxes sorted by decreasing volume.
4. Trim lowest volume-per-kg boxes until total weight fits within `payload`.
5. Backfill remaining unplaced packages using `greedy_pack(..., preplaced=...)`.
6. Validate with `score()` from the Day 1 referee as the sole feasibility authority.

Each run compares the QUBO output against the exact CP-SAT optimum over the identical candidate set (`exact_over_candidates`), an equal wall-clock greedy restart budget (`greedy_equal_time`), and optionally the full 3D CP-SAT reference (`t_full_cpsat` recorded alongside status and bound).
