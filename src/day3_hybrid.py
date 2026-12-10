"""
Day 3: hybrid classical + QUBO container loading.

Pipeline (each stage timed separately via StageTimer):
  1. candidates : generate greedy layouts (orderings x rules + random restarts),
                  keep the best K layouts and their mirror images, and fill any
                  remaining cap with corner placements.
  2. qubo_build : one binary variable per candidate (package, orientation, x, y, z).
  3. solver     : modular dimod QUBO sampler (default SimulatedAnnealingSampler;
                  supports pimc, tabu, steepest, random, or any dimod.Sampler).
  4. repair     : decode, drop conflicts, trim weight, greedy backfill, validate.
  5. validate   : Day 1 referee checks final feasibility.

QUBO energy (volumes normalized by largest candidate volume):
  E(x) = - sum_k r_k x_k                      reward, r_k = volume_k / max_volume
         + mu * sum_k (w_k / payload) x_k     optional linear weight price
         + lam * sum_{(k,l) conflict} x_k x_l assignment and overlap penalty

A pair (k, l) conflicts when both candidates share a package ID or overlap in 3D space.
With r_k <= 1, any lam > 1 guarantees dropping one conflicting variable strictly reduces E.
Payload weight is priced linearly via mu when binding and enforced exactly in repair,
avoiding dense slack-bit couplings.

Run:  python src/day3_hybrid.py
      python src/day3_hybrid.py --full-cpsat-seconds 30 --seeds 5 --sampler pimc
"""
from __future__ import annotations

import argparse
import csv
import inspect
import itertools
import json
import platform
import random
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple

import dimod
import numpy as np
from ortools.sat.python import cp_model

from day1_referee import (
    CONTAINER_CM,
    Package,
    Placement,
    better,
    container_volume,
    draw,
    load_dataset,
    score,
    validate,
)
from day2_strong_baseline import (
    BASE_DIR,
    ORDERS,
    RULES,
    candidate_points,
    greedy_pack,
    unsupported,
    volume_upper_bound,
)
from timing import StageTimer

DATASETS = ["small", "medium", "large", "large_weight_stress"]

SAMPLERS = {
    "sa": "SimulatedAnnealingSampler",
    "pimc": "PathIntegralAnnealingSampler",
    "tabu": "TabuSampler",
    "steepest": "SteepestDescentSampler",
    "random": "RandomSampler",
}
SAMPLER_DEFAULTS = {"tabu": {"timeout": 50}}


class Candidate(NamedTuple):
    pid: int
    l: int
    w: int
    h: int
    x: int
    y: int
    z: int

    @property
    def volume(self) -> int:
        return self.l * self.w * self.h

    def to_placement(self) -> Placement:
        return Placement(self.pid, self.x, self.y, self.z, self.l, self.w, self.h)


def _sampler():
    try:
        from dwave.samplers import SimulatedAnnealingSampler
        return SimulatedAnnealingSampler()
    except ImportError:
        import neal
        return neal.SimulatedAnnealingSampler()


def make_sampler(name: str = "sa"):
    """Instantiate any bundled dwave-samplers backend by short name."""
    if name not in SAMPLERS:
        raise ValueError(f"unknown sampler {name!r}; choose from {sorted(SAMPLERS)}")
    if name == "sa":
        return _sampler()
    import dwave.samplers as ds
    return getattr(ds, SAMPLERS[name])()


# Candidate generation
def mirror_variants(layout: list[Placement], container: tuple[int, int, int]) -> list[list[Placement]]:
    """Return layout plus reflections along length, width, and both axes."""
    L, W, _ = container
    return [
        layout,
        [Placement(q.pid, L - q.x - q.l, q.y, q.z, q.l, q.w, q.h) for q in layout],
        [Placement(q.pid, q.x, W - q.y - q.w, q.z, q.l, q.w, q.h) for q in layout],
        [Placement(q.pid, L - q.x - q.l, W - q.y - q.w, q.z, q.l, q.w, q.h) for q in layout],
    ]


def generate_candidates(
    packages: list[Package],
    container: tuple[int, int, int] = CONTAINER_CM,
    payload: int | None = None,
    top_k: int = 15,
    n_random: int = 2000,
    cap: int = 600,
    seed: int = 42,
    mirrors: bool = True,
    extra_points: bool = True,
):
    """Build deterministic candidate placements from top greedy layouts, mirrors, and corner points."""
    rng = random.Random(seed)
    layouts: dict = {}

    def add(pl: list[Placement]) -> None:
        key = tuple(sorted((q.pid, q.x, q.y, q.z, q.l, q.w, q.h) for q in pl))
        layouts.setdefault(key, pl)

    for rule in RULES:
        for o in ORDERS:
            add(greedy_pack(sorted(packages, key=ORDERS[o]), container, payload, rule))
    pool, rules = list(packages), list(RULES)
    for _ in range(n_random):
        rng.shuffle(pool)
        add(greedy_pack(list(pool), container, payload, rng.choice(rules)))

    ranked = sorted(layouts.values(), key=lambda pl: (-sum(q.volume for q in pl), -len(pl)))
    top = ranked[:top_k]
    best_vol: dict[Candidate, int] = {}
    for pl in top:
        vol = sum(q.volume for q in pl)
        for variant in (mirror_variants(pl, container) if mirrors else [pl]):
            for q in variant:
                c = Candidate(q.pid, q.l, q.w, q.h, q.x, q.y, q.z)
                best_vol[c] = max(best_vol.get(c, 0), vol)
    chosen = sorted(best_vol, key=lambda c: (-best_vol[c], c))[:cap]

    # Fill spare room under cap with corner placements round-robin across packages
    n_extra = 0
    if extra_points and len(chosen) < cap:
        points = {(0, 0, 0)}
        for pl in top:
            for variant in (mirror_variants(pl, container) if mirrors else [pl]):
                points.update(candidate_points(variant, container))
        L, W, H = container
        have = set(chosen)
        extra: dict[int, list[Candidate]] = {}
        for pkg in sorted(packages, key=lambda p: (-p.volume, p.pid)):
            for (l, w, h) in pkg.orientations():
                for (x, y, z) in sorted(points, key=lambda q: (q[2], q[1], q[0])):
                    c = Candidate(pkg.pid, l, w, h, x, y, z)
                    if x + l <= L and y + w <= W and z + h <= H and c not in have:
                        have.add(c)
                        extra.setdefault(pkg.pid, []).append(c)
        queues = {pid: list(lst) for pid, lst in extra.items()}
        while len(chosen) < cap and any(queues.values()):
            for pid in sorted(queues):
                if queues[pid] and len(chosen) < cap:
                    chosen.append(queues[pid].pop(0))
                    n_extra += 1
    cands = sorted(chosen)
    info = {
        "distinct_layouts": len(layouts),
        "used_layouts": len(top),
        "best_layout_vol": sum(q.volume for q in top[0]) if top else 0,
        "extra_candidates": n_extra,
    }
    return cands, info


def conflict_pairs(cands: list[Candidate]) -> tuple[np.ndarray, np.ndarray]:
    """Return (same_package_pairs, overlap_pairs) index arrays using vectorised box checks."""
    n = len(cands)
    if n < 2:
        z = np.zeros((0, 2), dtype=np.int64)
        return z, z
    a = np.asarray(cands, dtype=np.int64)
    pid = a[:, 0]
    x0, y0, z0 = a[:, 4], a[:, 5], a[:, 6]
    x1, y1, z1 = x0 + a[:, 1], y0 + a[:, 2], z0 + a[:, 3]
    ov = (
        (x0[:, None] < x1[None, :]) & (x0[None, :] < x1[:, None]) &
        (y0[:, None] < y1[None, :]) & (y0[None, :] < y1[:, None]) &
        (z0[:, None] < z1[None, :]) & (z0[None, :] < z1[:, None])
    )
    same = pid[:, None] == pid[None, :]
    return np.argwhere(np.triu(same, 1)), np.argwhere(np.triu(ov & ~same, 1))


# QUBO formulation and modular dimod sampler interface
def build_qubo(
    cands: list[Candidate],
    packages: list[Package],
    payload: int | None = None,
    lam: float = 1.1,
    mu: float = 0.0,
):
    """Build sparse QUBO over candidate placements. Variable k represents cands[k]."""
    vmax = max(c.volume for c in cands)
    wt = {p.pid: p.weight_kg for p in packages}
    lin = {}
    for k, c in enumerate(cands):
        price = mu * wt[c.pid] / payload if (mu and payload) else 0.0
        lin[k] = -c.volume / vmax + price
    same, overlap = conflict_pairs(cands)
    quad = {}
    for i, j in np.vstack([same, overlap]) if (len(same) or len(overlap)) else []:
        quad[(int(i), int(j))] = lam
    bqm = dimod.BinaryQuadraticModel(lin, quad, 0.0, dimod.BINARY)
    return bqm, {"n_same_package_pairs": int(len(same)), "n_overlap_pairs": int(len(overlap))}


def solve_qubo(
    bqm: dimod.BinaryQuadraticModel,
    seeds,
    reads: int = 50,
    sweeps: int = 1000,
    sampler=None,
    sampler_name: str = "sa",
):
    """Sample the BQM once per seed with any dimod sampler, passing only supported kwargs."""
    sampler = sampler or make_sampler(sampler_name)
    params = inspect.signature(sampler.sample).parameters
    runs = []
    for s in seeds:
        kw = dict(SAMPLER_DEFAULTS.get(sampler_name, {}))
        for key, val in (("num_reads", reads), ("num_sweeps", sweeps), ("seed", int(s))):
            if key in params:
                kw[key] = val
        t0 = time.perf_counter()
        ss = sampler.sample(bqm, **kw)
        runs.append({
            "seed": int(s),
            "energy": float(ss.first.energy),
            "sample": dict(ss.first.sample),
            "solver_seconds": time.perf_counter() - t0,
        })
    return runs


# Classical feasibility repair
def _overlap(a: Candidate, b: Candidate) -> bool:
    return (
        a.x < b.x + b.l and b.x < a.x + a.l and
        a.y < b.y + b.w and b.y < a.y + a.w and
        a.z < b.z + b.h and b.z < a.z + a.h
    )


def repair(
    sample: dict,
    cands: list[Candidate],
    packages: list[Package],
    container: tuple[int, int, int] = CONTAINER_CM,
    payload: int | None = None,
) -> dict:
    """Decode solver sample, drop conflicts/overweight boxes, greedy backfill, and validate."""
    by_id = {p.pid: p for p in packages}
    chosen = [k for k in range(len(cands)) if int(round(sample.get(k, 0))) == 1]

    raw = [cands[k].to_placement() for k in chosen]
    raw_dup = len(raw) - len({p.pid for p in raw})
    raw_overlap = sum(
        1 for a, b in itertools.combinations(chosen, 2)
        if cands[a].pid != cands[b].pid and _overlap(cands[a], cands[b])
    )
    raw_wt = sum(by_id[p.pid].weight_kg for p in raw)
    raw_over = max(0, raw_wt - payload) if payload is not None else 0
    raw_ok = len(validate(raw, packages, container, payload)) == 0

    kept: list[Candidate] = []
    for k in sorted(chosen, key=lambda k: (-cands[k].volume, cands[k].pid, k)):
        c = cands[k]
        if all(c.pid != o.pid and not _overlap(c, o) for o in kept):
            kept.append(c)
    placed = [c.to_placement() for c in kept]

    if payload is not None:
        while sum(by_id[p.pid].weight_kg for p in placed) > payload:
            worst = min(
                placed,
                key=lambda p: (p.volume / max(1, by_id[p.pid].weight_kg), p.volume, -p.pid),
            )
            placed.remove(worst)

    pre = score(placed, packages, container, payload)
    assert pre["valid"], pre["violations"]

    used = {p.pid for p in placed}
    wt_now = sum(by_id[p.pid].weight_kg for p in placed)
    rest = sorted((p for p in packages if p.pid not in used), key=lambda p: (-p.volume, p.pid))
    final = greedy_pack(
        rest,
        container,
        payload,
        rule="first_feasible",
        preplaced=placed,
        preplaced_weight=wt_now,
    )
    post = score(final, packages, container, payload)
    assert post["valid"], post["violations"]
    return {
        "placed": final,
        "pre": pre,
        "post": post,
        "raw_dup": raw_dup,
        "raw_overlap": raw_overlap,
        "raw_over_kg": raw_over,
        "raw_ok": raw_ok,
        "floating": len(unsupported(final)),
    }


# Attribution baselines (candidate-set CP-SAT ceiling and equal-time greedy)
def exact_over_candidates(
    cands: list[Candidate],
    packages: list[Package],
    payload: int | None,
    seconds: int = 20,
    workers: int = 4,
) -> dict:
    """Solve exact maximum-volume independent set over the candidate pool using CP-SAT."""
    same, overlap = conflict_pairs(cands)
    m = cp_model.CpModel()
    x = [m.NewBoolVar(f"x{k}") for k in range(len(cands))]
    for i, j in np.vstack([same, overlap]) if (len(same) or len(overlap)) else []:
        m.Add(x[int(i)] + x[int(j)] <= 1)
    if payload is not None:
        wt = {p.pid: p.weight_kg for p in packages}
        m.Add(sum(wt[c.pid] * x[k] for k, c in enumerate(cands)) <= payload)
    m.Maximize(sum(c.volume * x[k] for k, c in enumerate(cands)))
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = seconds
    s.parameters.num_workers = workers
    s.parameters.random_seed = 42
    st = s.Solve(m)
    placed = [cands[k].to_placement() for k in range(len(cands)) if s.Value(x[k])]
    return {"status": s.StatusName(st), "placed": placed}


def greedy_equal_time(
    packages: list[Package],
    container: tuple[int, int, int],
    payload: int | None,
    budget: float,
    seed: int = 42,
):
    """Run randomized greedy restarts for the given wall-clock seconds budget."""
    rng = random.Random(seed)
    pool = list(packages)
    best, iters, t0 = None, 0, time.perf_counter()
    while iters == 0 or time.perf_counter() - t0 < budget:
        rng.shuffle(pool)
        pl = greedy_pack(list(pool), container, payload, "first_feasible")
        r = score(pl, packages, container, payload)
        assert r["valid"], r["violations"]
        if best is None or better(r, best):
            best = r
        iters += 1
    return best, iters


# Dataset runner and weight-binding check
def weight_is_binding(
    packages: list[Package],
    container: tuple[int, int, int],
    payload: int | None,
    tolerance: float = 0.95,
) -> bool:
    """True when the payload limit restricts achievable volume below geometry-only volume."""
    if payload is None or len(packages) > 22:
        return payload is not None and sum(p.weight_kg for p in packages) > payload
    cvol = container_volume(container)
    with_weight = volume_upper_bound(packages, cvol, payload)
    without = volume_upper_bound(packages, cvol, sum(p.weight_kg for p in packages))
    return with_weight < tolerance * without


def run_dataset(
    name: str,
    packages: list[Package],
    container: tuple[int, int, int],
    payload: int | None,
    args,
) -> dict:
    """Run candidates, sparse QUBO, sampler backend, repair, referee validation, and attribution."""
    t = StageTimer()
    binding = weight_is_binding(packages, container, payload)
    mu = args.mu if args.mu is not None else (1.0 if binding else 0.0)
    with t.stage("candidates"):
        cands, cinfo = generate_candidates(
            packages, container, payload, args.top_k, args.random_layouts, args.cap, args.seed
        )
    with t.stage("qubo_build"):
        bqm, qinfo = build_qubo(cands, packages, payload, args.lam, mu)
    with t.stage("solver"):
        runs = solve_qubo(
            bqm,
            range(args.seeds),
            args.reads,
            args.sweeps,
            sampler_name=getattr(args, "sampler", "sa"),
        )
    reps = []
    for r in runs:
        with t.stage("repair"):
            rep = repair(r["sample"], cands, packages, container, payload)
        with t.stage("validate"):
            assert score(rep["placed"], packages, container, payload)["valid"]
        reps.append({**r, **rep})
    stages = t.report()

    cvol = container_volume(container)
    ex = exact_over_candidates(cands, packages, payload, args.exact_seconds)
    ex_util = 100 * sum(p.volume for p in ex["placed"]) / cvol
    g, g_iters = greedy_equal_time(packages, container, payload, stages["total_wall"], args.seed)

    full = None
    if args.full_cpsat_seconds > 0:
        try:
            from day2_cpsat_reference import solve as full_solve
        except ImportError:
            print("  (day2_cpsat_reference not found, skipping full CP-SAT reference)")
        else:
            f = full_solve(packages, container, payload, args.full_cpsat_seconds, workers=4)
            fr = score(f["placed"], packages, container, payload)
            assert fr["valid"], fr["violations"]
            full = {
                "util": fr["utilisation_pct"],
                "status": f["status"],
                "bound": 100 * f["bound_cm3"] / cvol,
                "seconds": f["seconds"],
            }

    best = max(reps, key=lambda r: (r["post"]["packed_volume_cm3"], r["post"]["packed_count"]))
    return {
        "name": name,
        "n_cands": len(cands),
        "n_vars": len(bqm.variables),
        "mu": mu,
        "binding": binding,
        "qinfo": qinfo,
        "cinfo": cinfo,
        "runs": reps,
        "best": best,
        "stages": stages,
        "raw_ok_rate": 100 * sum(r["raw_ok"] for r in reps) / len(reps),
        "raw_dup": sum(r["raw_dup"] for r in reps),
        "raw_overlap": sum(r["raw_overlap"] for r in reps),
        "raw_overweight_runs": sum(1 for r in reps if r["raw_over_kg"] > 0),
        "pre": [r["pre"]["utilisation_pct"] for r in reps],
        "post": [r["post"]["utilisation_pct"] for r in reps],
        "exact_util": ex_util,
        "exact_status": ex["status"],
        "greedy_util": g["utilisation_pct"],
        "greedy_iters": g_iters,
        "full": full,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+", default=DATASETS)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--reads", type=int, default=50)
    ap.add_argument("--sweeps", type=int, default=1000)
    ap.add_argument(
        "--sampler",
        default="sa",
        choices=sorted(SAMPLERS),
        help="QUBO backend: sa (default), pimc (simulated quantum annealing), tabu, steepest, random",
    )
    ap.add_argument("--lam", type=float, default=1.1)
    ap.add_argument(
        "--mu",
        type=float,
        default=None,
        help="weight price; default 1.0 when payload restricts achievable volume, else 0",
    )
    ap.add_argument("--top-k", type=int, default=15)
    ap.add_argument("--cap", type=int, default=600)
    ap.add_argument("--random-layouts", type=int, default=2000)
    ap.add_argument("--exact-seconds", type=int, default=20)
    ap.add_argument("--full-cpsat-seconds", type=int, default=0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(BASE_DIR / "outputs" / "day3"))
    args = ap.parse_args()

    out = Path(args.out)
    if not out.is_absolute():
        out = BASE_DIR / out
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in args.datasets:
        packages, container, payload = load_dataset(BASE_DIR / "datasets" / name)
        R = run_dataset(name, packages, container, payload, args)
        st, b = R["stages"], R["best"]
        print(
            f"\n=== {name}: {len(packages)} packages | {R['n_cands']} candidates | "
            f"{R['qinfo']['n_overlap_pairs'] + R['qinfo']['n_same_package_pairs']} conflict couplings "
            f"| mu={R['mu']} (weight {'binds' if R['binding'] else 'does not bind'}) ==="
        )
        fail_detail = (
            ""
            if R["raw_ok_rate"] == 100
            else f"   (failures: {R['raw_dup']} duplicate package, {R['raw_overlap']} overlapping pairs, "
            f"{R['raw_overweight_runs']} runs over the payload)"
        )
        print(f"  raw solver output valid before repair : {R['raw_ok_rate']:.0f}% of {args.seeds} runs{fail_detail}")
        print(f"  after conflict removal                : best {max(R['pre']):.2f}%  mean {statistics.mean(R['pre']):.2f}%")
        print(
            f"  after greedy backfill (final)         : best {max(R['post']):.2f}%  mean {statistics.mean(R['post']):.2f}%  "
            f"packed {b['post']['packed_count']}/{len(packages)}  floating {b['floating']}"
        )
        print(
            f"  exact optimum over the SAME candidates: {R['exact_util']:.2f}% ({R['exact_status']})   <- ceiling for any QUBO solver here"
        )
        print(f"  greedy restarts, equal wall time      : {R['greedy_util']:.2f}% ({R['greedy_iters']} restarts)")
        if R["full"]:
            print(
                f"  full CP-SAT reference                 : {R['full']['util']:.2f}% ({R['full']['status']}), "
                f"proven ceiling {R['full']['bound']:.2f}%, solver time {R['full']['seconds']:.1f}s"
            )
        print(
            f"  time (s): wall {st['total_wall']:.2f} = candidates {st['candidates']:.2f} + qubo {st['qubo_build']:.2f} "
            f"+ annealing {st['solver']:.2f} + repair {st['repair']:.2f} + referee {st['validate']:.2f}"
        )

        d = out / name
        d.mkdir(parents=True, exist_ok=True)
        (d / f"layout_{name}.json").write_text(json.dumps([p.__dict__ for p in b["placed"]], indent=1))
        used = {p.pid for p in b["placed"]}
        draw(
            b["placed"],
            container,
            str(d / f"hybrid_{name}.png"),
            title=f"{name}: hybrid QUBO + repair",
            unpacked=[p.pid for p in packages if p.pid not in used],
        )
        try:
            from visualize_3d import save_interactive_html
            save_interactive_html(
                b["placed"],
                packages,
                container,
                payload,
                out_html=d / f"hybrid_{name}.html",
                title_prefix=f"Hybrid QUBO: {name}",
            )
        except Exception:
            pass

        rows.append([
            name, len(packages), R["n_cands"], R["n_vars"],
            R["qinfo"]["n_same_package_pairs"], R["qinfo"]["n_overlap_pairs"],
            args.lam, R["mu"], args.reads, args.sweeps, args.seeds, args.seed,
            getattr(args, "sampler", "sa"), round(R["raw_ok_rate"], 1), R["raw_dup"],
            R["raw_overlap"], R["raw_overweight_runs"],
            round(statistics.mean(R["pre"]), 3), round(max(R["pre"]), 3),
            round(statistics.mean(R["post"]), 3), round(max(R["post"]), 3),
            round(statistics.pstdev(R["post"]), 3),
            b["post"]["packed_count"], b["floating"],
            round(R["exact_util"], 3), R["exact_status"],
            round(R["greedy_util"], 3), R["greedy_iters"],
            round(R["full"]["util"], 3) if R["full"] else "",
            R["full"]["status"] if R["full"] else "",
            round(R["full"]["seconds"], 3) if R["full"] else "",
            round(st["candidates"], 3), round(st["qubo_build"], 3), round(st["solver"], 3),
            round(st["repair"], 3), round(st["validate"], 3), round(st["total_wall"], 3),
            platform.python_version(), datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
        ])

    with open(out / "results_day3_hybrid.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "dataset", "n_packages", "n_candidates", "n_qubo_vars", "same_package_pairs",
            "overlap_pairs", "lambda", "mu", "reads", "sweeps", "seeds", "seed",
            "sampler", "raw_valid_pct", "raw_duplicates", "raw_overlap_pairs",
            "raw_overweight_runs", "mean_after_conflict_removal_pct", "best_after_conflict_removal_pct",
            "mean_final_pct", "best_final_pct", "std_final_pct", "packed", "floating_boxes",
            "exact_over_candidates_pct", "exact_status", "greedy_equal_time_pct", "greedy_restarts",
            "full_cpsat_pct", "full_cpsat_status", "t_full_cpsat", "t_candidates", "t_qubo_build",
            "t_annealing", "t_repair", "t_referee", "t_total_wall", "python_version", "timestamp_utc",
        ])
        w.writerows(rows)
    print(f"\nwrote {out / 'results_day3_hybrid.csv'} and per-dataset layouts and pictures")


if __name__ == "__main__":
    main()
