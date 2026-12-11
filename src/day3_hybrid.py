"""
Day 3: hybrid classical + QUBO container loading.

Pipeline (each stage timed separately via StageTimer):
  1. candidates : generate greedy layouts (orderings x rules + random restarts),
                  keep the best K layouts and their mirror images, and fill any
                  remaining cap with corner placements.
  2. qubo_build : one binary variable per candidate (package, orientation, x, y, z).
  3. solver     : modular dimod QUBO sampler (default SimulatedAnnealingSampler;
                  supports pimc, tabu, steepest, random, or any dimod.Sampler).
  4. repair     : decode, drop conflicts, trim weight, optional support trim,
                  greedy backfill, validate.
  5. validate   : Day 1 referee checks final feasibility.

QUBO energy (volumes normalized by largest candidate volume):
  E(x) = - sum_k r_k x_k                                   reward, r_k = volume_k / max_volume
         + lam_assign  * sum_{k<l, same pid} x_k x_l       assignment penalty (duplicate package)
         + lam_overlap * sum_{k<l, 3D overlap} x_k x_l     overlap penalty (different packages)
         + weight term ("price": linear mu * w_k / payload, or "slack": binary slack bits)

Variable k <-> cands[k] = (pid, l, w, h, x, y, z); slack bits are "s0", "s1", ...
With r_k <= 1, lam_assign > 1 and lam_overlap > 1 prove dropping either box of any
conflicting pair lowers energy by >= lam - r_k > 0, keeping the conflict ground state valid.

Run:  python src/day3_hybrid.py --full-cpsat-seconds 30
"""
from __future__ import annotations

import argparse
import csv
import inspect
import itertools
import json
import math
import platform
import random
import statistics
import time
from datetime import datetime, timezone
from functools import reduce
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
    support_fraction,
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

RUN_HEADER = [
    "dataset", "method", "seed", "utilisation_pct", "packed", "packed_volume_cm3",
    "raw_valid", "raw_duplicates", "raw_overlap_pairs", "raw_overweight_kg",
    "final_violations", "seconds", "sampler", "util_after_conflict_removal_pct",
    "qubo_energy", "greedy_restarts",
]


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
    extra_layouts: list[list[Placement]] | None = None,
    min_support: float = 0.0,
):
    """Build deterministic candidate placements from top greedy layouts, mirrors, and corners."""
    rng = random.Random(seed)
    layouts: dict = {}

    def add(pl: list[Placement]) -> None:
        key = tuple(sorted((q.pid, q.x, q.y, q.z, q.l, q.w, q.h) for q in pl))
        layouts.setdefault(key, pl)

    for rule in RULES:
        for o in ORDERS:
            add(greedy_pack(sorted(packages, key=ORDERS[o]), container, payload, rule, min_support=min_support))
    pool, rules = list(packages), list(RULES)
    for _ in range(n_random):
        rng.shuffle(pool)
        add(greedy_pack(list(pool), container, payload, rng.choice(rules), min_support=min_support))
    for pl in extra_layouts or []:
        add(list(pl))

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

    n_extra = 0
    if extra_points and min_support == 0 and len(chosen) < cap:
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
def slack_coefficients(p_scaled: int) -> list[int]:
    """Bounded binary expansion whose subset sums cover 0..p_scaled."""
    coeffs, rem, c = [], p_scaled, 1
    while rem > 0:
        take = min(c, rem)
        coeffs.append(take)
        rem -= take
        c *= 2
    return coeffs


def build_qubo(
    cands: list[Candidate],
    packages: list[Package],
    payload: int | None = None,
    lam_assign: float = 1.1,
    lam_overlap: float = 1.1,
    mu: float = 0.0,
    weight_mode: str = "price",
    lam_weight: float = 10.0,
):
    """Build QUBO over candidates with separate assignment/overlap penalties and price or slack weight."""
    if weight_mode not in ("price", "slack"):
        raise ValueError("weight_mode must be 'price' or 'slack'")
    vmax = max(c.volume for c in cands)
    wt = {p.pid: p.weight_kg for p in packages}
    lin = {}
    for k, c in enumerate(cands):
        price = mu * wt[c.pid] / payload if (weight_mode == "price" and mu and payload) else 0.0
        lin[k] = -c.volume / vmax + price
    same, overlap = conflict_pairs(cands)
    quad = {}
    for i, j in same:
        quad[(int(i), int(j))] = lam_assign
    for i, j in overlap:
        quad[(int(i), int(j))] = lam_overlap
    offset = 0.0
    info = {
        "n_same_package_pairs": int(len(same)),
        "n_overlap_pairs": int(len(overlap)),
        "n_slack_bits": 0,
        "weight_mode": weight_mode,
    }

    if weight_mode == "slack" and payload is not None:
        g = reduce(math.gcd, [payload] + [wt[c.pid] for c in cands])
        P = payload // g
        slack = slack_coefficients(P)
        names = list(range(len(cands))) + [f"s{b}" for b in range(len(slack))]
        coef = [wt[c.pid] // g for c in cands] + slack
        b = [a / P for a in coef]
        for i, name in enumerate(names):
            lin[name] = lin.get(name, 0.0) + lam_weight * (b[i] * b[i] - 2.0 * b[i])
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                key = (names[i], names[j])
                quad[key] = quad.get(key, 0.0) + 2.0 * lam_weight * b[i] * b[j]
        offset += lam_weight
        info["n_slack_bits"] = len(slack)
        info["weight_gcd"] = g

    bqm = dimod.BinaryQuadraticModel(lin, quad, offset, dimod.BINARY)
    return bqm, info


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
    min_support: float = 0.0,
) -> dict:
    """Decode solver sample, drop conflicts/overweight/unsupported boxes, greedy backfill, validate."""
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

    if min_support > 0:
        while True:
            bad = [
                p for p in placed
                if support_fraction(p.x, p.y, p.z, p.l, p.w, [q for q in placed if q is not p]) < min_support - 1e-9
            ]
            if not bad:
                break
            placed.remove(max(bad, key=lambda p: (p.z, -p.volume, p.pid)))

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
        min_support=min_support,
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


# Attribution baselines
def exact_over_candidates(
    cands: list[Candidate],
    packages: list[Package],
    payload: int | None,
    seconds: int = 20,
    workers: int = 4,
) -> dict:
    """Solve maximum-volume independent set over the candidate pool via CP-SAT.

    status == OPTIMAL proves a hard ceiling on this pool; otherwise only an upper bound."""
    _, overlap = conflict_pairs(cands)
    m = cp_model.CpModel()
    x = [m.NewBoolVar(f"x{k}") for k in range(len(cands))]
    by_pid: dict[int, list] = {}
    for k, c in enumerate(cands):
        by_pid.setdefault(c.pid, []).append(x[k])
    for lits in by_pid.values():
        m.AddAtMostOne(lits)
    for i, j in overlap:
        m.AddAtMostOne([x[int(i)], x[int(j)]])
    if payload is not None:
        wt = {p.pid: p.weight_kg for p in packages}
        m.Add(sum(wt[c.pid] * x[k] for k, c in enumerate(cands)) <= payload)
    m.Maximize(sum(c.volume * x[k] for k, c in enumerate(cands)))
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = seconds
    s.parameters.num_workers = workers
    s.parameters.random_seed = 42
    t0 = time.perf_counter()
    st = s.Solve(m)
    secs = time.perf_counter() - t0
    ok = st in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    placed = [cands[k].to_placement() for k in range(len(cands)) if ok and s.Value(x[k])]
    return {
        "status": s.StatusName(st),
        "placed": placed,
        "bound_cm3": int(s.BestObjectiveBound()) if ok else None,
        "seconds": secs,
        "proven": st == cp_model.OPTIMAL,
    }


def greedy_equal_time(
    packages: list[Package],
    container: tuple[int, int, int],
    payload: int | None,
    budget: float,
    seed: int = 42,
    min_support: float = 0.0,
):
    """Run randomized greedy restarts for the given wall-clock seconds budget."""
    rng = random.Random(seed)
    pool = list(packages)
    best, iters, t0 = None, 0, time.perf_counter()
    while iters == 0 or time.perf_counter() - t0 < budget:
        rng.shuffle(pool)
        pl = greedy_pack(list(pool), container, payload, "first_feasible", min_support=min_support)
        r = score(pl, packages, container, payload)
        assert r["valid"], r["violations"]
        if best is None or better(r, best):
            best = {**r, "placed": pl}
        iters += 1
    return best, iters


def greedy_equal_time_multi(
    packages: list[Package],
    container: tuple[int, int, int],
    payload: int | None,
    budget: float,
    seeds,
    min_support: float = 0.0,
) -> list[dict]:
    """Run independent greedy restart trials for each seed under identical per-run time budget."""
    runs = []
    for sd in seeds:
        t0 = time.perf_counter()
        res, iters = greedy_equal_time(packages, container, payload, budget, int(sd), min_support)
        runs.append({"seed": int(sd), "res": res, "iters": iters, "seconds": time.perf_counter() - t0})
    return runs


def ffd_baseline(packages, container, payload, min_support: float = 0.0) -> dict:
    """Deterministic First-Fit Decreasing by volume."""
    t0 = time.perf_counter()
    placed = greedy_pack(
        sorted(packages, key=ORDERS["volume"]),
        container,
        payload,
        "first_feasible",
        min_support=min_support,
    )
    secs = time.perf_counter() - t0
    res = score(placed, packages, container, payload)
    assert res["valid"], res["violations"]
    return {"placed": placed, "res": res, "seconds": secs, "floating": len(unsupported(placed))}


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
    """Run candidates, sparse/slack QUBO, sampler backend, repair, referee, and equal-time baselines."""
    t = StageTimer()
    binding = weight_is_binding(packages, container, payload)
    mu = args.mu if args.mu is not None else (1.0 if binding else 0.0)
    lam_a = getattr(args, "lam_assign", 1.1)
    lam_o = getattr(args, "lam_overlap", 1.1)
    wmode = getattr(args, "weight_mode", "price")
    ms = getattr(args, "min_support", 0.0)
    with t.stage("candidates"):
        cands, cinfo = generate_candidates(
            packages,
            container,
            payload,
            args.top_k,
            args.random_layouts,
            args.cap,
            args.seed,
            mirrors=not getattr(args, "no_mirrors", False),
            extra_points=not getattr(args, "no_extra_points", False),
            extra_layouts=getattr(args, "extra_layouts", None),
            min_support=ms,
        )
    with t.stage("qubo_build"):
        bqm, qinfo = build_qubo(
            cands, packages, payload, lam_a, lam_o, mu, wmode, getattr(args, "lam_weight", 10.0)
        )
    run_seeds = list(range(1, args.seeds + 1))
    with t.stage("solver"):
        runs = solve_qubo(
            bqm,
            run_seeds,
            args.reads,
            args.sweeps,
            sampler_name=getattr(args, "sampler", "sa"),
        )
    reps = []
    for r in runs:
        t0 = time.perf_counter()
        with t.stage("repair"):
            rep = repair(r["sample"], cands, packages, container, payload, ms)
        t1 = time.perf_counter()
        with t.stage("validate"):
            final_violations = validate(rep["placed"], packages, container, payload)
            assert not final_violations, final_violations
        t2 = time.perf_counter()
        reps.append({
            **r,
            **rep,
            "final_violations": len(final_violations),
            "repair_seconds": t1 - t0,
            "validate_seconds": t2 - t1,
        })
    stages = t.report()
    shared = stages["candidates"] + stages["qubo_build"]
    for r in reps:
        r["run_seconds"] = shared + r["solver_seconds"] + r["repair_seconds"] + r["validate_seconds"]
    per_run_budget = statistics.mean(r["run_seconds"] for r in reps)

    cvol = container_volume(container)
    ex = exact_over_candidates(cands, packages, payload, args.exact_seconds)
    ex_util = 100 * sum(p.volume for p in ex["placed"]) / cvol
    ex_bound = 100 * ex["bound_cm3"] / cvol if ex["bound_cm3"] is not None else None
    ffd = ffd_baseline(packages, container, payload, ms)
    greedy_runs = greedy_equal_time_multi(packages, container, payload, per_run_budget, run_seeds, ms)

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
                "placed": f["placed"],
                "res": fr,
            }

    best = max(reps, key=lambda r: (r["post"]["packed_volume_cm3"], r["post"]["packed_count"]))
    gbest = max(greedy_runs, key=lambda r: (r["res"]["packed_volume_cm3"], r["res"]["packed_count"]))
    return {
        "name": name,
        "n_cands": len(cands),
        "n_vars": len(bqm.variables),
        "cands": cands,
        "bqm": bqm,
        "mu": mu,
        "binding": binding,
        "lam_assign": lam_a,
        "lam_overlap": lam_o,
        "weight_mode": wmode,
        "qinfo": qinfo,
        "cinfo": cinfo,
        "runs": reps,
        "best": best,
        "stages": stages,
        "per_run_budget": per_run_budget,
        "raw_ok_rate": 100 * sum(r["raw_ok"] for r in reps) / len(reps),
        "raw_dup": sum(r["raw_dup"] for r in reps),
        "raw_overlap": sum(r["raw_overlap"] for r in reps),
        "raw_overweight_runs": sum(1 for r in reps if r["raw_over_kg"] > 0),
        "pre": [r["pre"]["utilisation_pct"] for r in reps],
        "post": [r["post"]["utilisation_pct"] for r in reps],
        "exact": ex,
        "exact_util": ex_util,
        "exact_bound": ex_bound,
        "exact_status": ex["status"],
        "ffd": ffd,
        "greedy_runs": greedy_runs,
        "greedy_best": gbest,
        "greedy_utils": [g["res"]["utilisation_pct"] for g in greedy_runs],
        "full": full,
    }


def run_rows(R: dict, args) -> list[list]:
    """Build per-run CSV rows across FFD, greedy restarts, hybrid QUBO, and CP-SAT."""
    rows = []
    name = R["name"]
    fv = R["ffd"]
    rows.append([
        name, "ffd_volume_first_fit", "", fv["res"]["utilisation_pct"], fv["res"]["packed_count"],
        fv["res"]["packed_volume_cm3"], "", "", "", "", 0, fv["seconds"], "", "", "", "",
    ])
    for g in R["greedy_runs"]:
        rr = g["res"]
        rows.append([
            name, "greedy_restarts_equal_time", g["seed"], rr["utilisation_pct"], rr["packed_count"],
            rr["packed_volume_cm3"], "", "", "", "", 0, g["seconds"], "", "", "", g["iters"],
        ])
    for r in R["runs"]:
        pp = r["post"]
        rows.append([
            name, "hybrid_qubo", r["seed"], pp["utilisation_pct"], pp["packed_count"],
            pp["packed_volume_cm3"], int(r["raw_ok"]), r["raw_dup"], r["raw_overlap"],
            r["raw_over_kg"], r["final_violations"], r["run_seconds"],
            getattr(args, "sampler", "sa"), r["pre"]["utilisation_pct"], r["energy"], "",
        ])
    ex = R["exact"]
    rows.append([
        name, "exact_over_candidates_" + ex["status"], "", R["exact_util"], len(ex["placed"]),
        sum(p.volume for p in ex["placed"]), "", "", "", "", 0, ex["seconds"], "", "", "", "",
    ])
    if R["full"]:
        fr = R["full"]["res"]
        rows.append([
            name, "full_cpsat_" + R["full"]["status"], "", fr["utilisation_pct"], fr["packed_count"],
            fr["packed_volume_cm3"], "", "", "", "", 0, R["full"]["seconds"], "", "", "", "",
        ])
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+", default=DATASETS)
    ap.add_argument("--seeds", type=int, default=5, help="runs per stochastic method (brief: >= 5)")
    ap.add_argument("--reads", type=int, default=50)
    ap.add_argument("--sweeps", type=int, default=1000)
    ap.add_argument(
        "--sampler",
        default="sa",
        choices=sorted(SAMPLERS),
        help="QUBO backend: sa (default), pimc, tabu, steepest, random",
    )
    ap.add_argument("--lam", type=float, default=None, help="sets both lam-assign and lam-overlap")
    ap.add_argument("--lam-assign", type=float, default=1.1, help="penalty for placing same package twice")
    ap.add_argument("--lam-overlap", type=float, default=1.1, help="penalty for 3D box overlap")
    ap.add_argument(
        "--mu",
        type=float,
        default=None,
        help="weight price; default 1.0 when payload restricts achievable volume, else 0",
    )
    ap.add_argument("--weight-mode", choices=["price", "slack"], default="price")
    ap.add_argument("--lam-weight", type=float, default=10.0, help="slack-mode weight penalty")
    ap.add_argument("--top-k", type=int, default=15)
    ap.add_argument("--cap", type=int, default=600)
    ap.add_argument("--random-layouts", type=int, default=2000)
    ap.add_argument("--no-mirrors", action="store_true")
    ap.add_argument("--no-extra-points", action="store_true")
    ap.add_argument(
        "--min-support",
        type=float,
        default=0.0,
        help="minimum base support fraction for stacked boxes (0 disables check; CP-SAT ignores)",
    )
    ap.add_argument("--exact-seconds", type=int, default=20)
    ap.add_argument("--full-cpsat-seconds", type=int, default=0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(BASE_DIR / "outputs" / "day3"))
    args = ap.parse_args()
    if args.seeds < 5:
        print("WARNING: brief section 6 asks for at least 5 runs of stochastic methods")
    if args.lam is not None:
        args.lam_assign = args.lam_overlap = args.lam
    for nm, v in (("lam-assign", args.lam_assign), ("lam-overlap", args.lam_overlap)):
        if v <= 1.0:
            print(f"WARNING: --{nm} {v} <= 1: conflicts are no longer guaranteed to exceed rewards")

    out = Path(args.out)
    if not out.is_absolute():
        out = BASE_DIR / out
    out.mkdir(parents=True, exist_ok=True)
    rows, run_rows_all = [], []
    for name in args.datasets:
        packages, container, payload = load_dataset(BASE_DIR / "datasets" / name)
        R = run_dataset(name, packages, container, payload, args)
        st, b, gu = R["stages"], R["best"], R["greedy_utils"]
        print(
            f"\n=== {name}: {len(packages)} packages | {R['n_cands']} candidates | "
            f"{R['qinfo']['n_overlap_pairs'] + R['qinfo']['n_same_package_pairs']} conflict couplings "
            f"| lam_assign={R['lam_assign']} lam_overlap={R['lam_overlap']} | weight {R['weight_mode']} mu={R['mu']} "
            f"({'binds' if R['binding'] else 'does not bind'}) ==="
        )
        fail_detail = (
            ""
            if R["raw_ok_rate"] == 100
            else f"   (failures: {R['raw_dup']} duplicate package, {R['raw_overlap']} overlapping pairs, "
            f"{R['raw_overweight_runs']} runs over the payload)"
        )
        print(
            f"  FFD baseline (volume, first fit)      : {R['ffd']['res']['utilisation_pct']:.2f}%  "
            f"packed {R['ffd']['res']['packed_count']}/{len(packages)}  {R['ffd']['seconds']*1000:.1f} ms"
        )
        print(f"  raw solver output valid before repair : {R['raw_ok_rate']:.0f}% of {args.seeds} runs{fail_detail}")
        print(f"  after conflict removal                : best {max(R['pre']):.2f}%  mean {statistics.mean(R['pre']):.2f}%")
        print(
            f"  after greedy backfill (final)         : best {max(R['post']):.2f}%  mean {statistics.mean(R['post']):.2f}%  "
            f"std {statistics.pstdev(R['post']):.2f}  packed {b['post']['packed_count']}/{len(packages)}  floating {b['floating']}"
        )
        if R["exact"]["proven"]:
            print(f"  exact optimum over the SAME candidates: {R['exact_util']:.2f}% (OPTIMAL)   <- proven ceiling for any QUBO solver on this pool")
        else:
            b_str = f"{R['exact_bound']:.2f}%" if R["exact_bound"] is not None else "n/a"
            print(
                f"  CP-SAT over the SAME candidates       : {R['exact_util']:.2f}% ({R['exact_status']}, NOT proven), "
                f"upper bound {b_str}   <- no ceiling claim; raise --exact-seconds"
            )
        print(
            f"  greedy restarts, equal time/run       : best {max(gu):.2f}%  mean {statistics.mean(gu):.2f}%  "
            f"std {statistics.pstdev(gu):.2f}  ({args.seeds} seeds, {R['per_run_budget']:.2f}s each, "
            f"{statistics.mean(g['iters'] for g in R['greedy_runs']):.0f} restarts avg)"
        )
        if R["full"]:
            print(
                f"  full CP-SAT reference                 : {R['full']['util']:.2f}% ({R['full']['status']}), "
                f"proven ceiling {R['full']['bound']:.2f}%, solver time {R['full']['seconds']:.1f}s"
            )
        print(
            f"  time per hybrid run {R['per_run_budget']:.2f}s | totals (s, {args.seeds} runs): wall {st['total_wall']:.2f} = "
            f"candidates {st['candidates']:.2f} + qubo {st['qubo_build']:.2f} "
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
        except Exception as e:
            print(f"  WARNING: interactive HTML export failed for {name}: {e!r}")

        run_rows_all.extend(run_rows(R, args))
        rows.append([
            name, len(packages), R["n_cands"], R["n_vars"],
            R["qinfo"]["n_same_package_pairs"], R["qinfo"]["n_overlap_pairs"],
            R["lam_assign"], R["lam_overlap"], R["weight_mode"], R["mu"], args.reads, args.sweeps,
            args.seeds, ",".join(str(r["seed"]) for r in R["runs"]), args.seed,
            getattr(args, "sampler", "sa"), round(R["raw_ok_rate"], 1), R["raw_dup"],
            R["raw_overlap"], R["raw_overweight_runs"],
            round(statistics.mean(R["pre"]), 3), round(max(R["pre"]), 3),
            round(statistics.mean(R["post"]), 3), round(max(R["post"]), 3),
            round(statistics.pstdev(R["post"]), 3),
            b["post"]["packed_count"], b["floating"],
            round(R["exact_util"], 3), R["exact_status"],
            round(R["exact_bound"], 3) if R["exact_bound"] is not None else "",
            round(R["ffd"]["res"]["utilisation_pct"], 3),
            round(statistics.mean(gu), 3), round(max(gu), 3), round(statistics.pstdev(gu), 3),
            round(R["per_run_budget"], 3),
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
            "overlap_pairs", "lam_assign", "lam_overlap", "weight_mode", "mu", "reads", "sweeps",
            "seeds", "solver_seeds", "candidate_seed",
            "sampler", "raw_valid_pct", "raw_duplicates", "raw_overlap_pairs",
            "raw_overweight_runs", "mean_after_conflict_removal_pct", "best_after_conflict_removal_pct",
            "mean_final_pct", "best_final_pct", "std_final_pct", "packed", "floating_boxes",
            "cpsat_over_candidates_pct", "cpsat_over_candidates_status", "cpsat_over_candidates_bound_pct",
            "ffd_pct", "greedy_equal_time_mean_pct", "greedy_equal_time_best_pct", "greedy_equal_time_std_pct",
            "per_run_budget_s",
            "full_cpsat_pct", "full_cpsat_status", "t_full_cpsat", "t_candidates", "t_qubo_build",
            "t_annealing", "t_repair", "t_referee", "t_total_wall", "python_version", "timestamp_utc",
        ])
        w.writerows(rows)
    with open(out / "results_day3_runs.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(RUN_HEADER)
        w.writerows(run_rows_all)
    print(f"\nwrote {out / 'results_day3_hybrid.csv'}, {out / 'results_day3_runs.csv'} and per-dataset visuals")


if __name__ == "__main__":
    main()
