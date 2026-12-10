"""
Day 2: classical baseline (candidate points, 4 orderings x 3 placement rules, random restarts).

Run:  python src/day2_strong_baseline.py --all
      python src/day2_strong_baseline.py --restarts 2000 --seed 42 --rule first_feasible
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
from pathlib import Path

from day1_referee import (
    CONTAINER_CM,
    Package,
    Placement,
    better,
    container_volume,
    draw,
    load_dataset,
    make_dataset,
    save_dataset,
    score,
)
from timing import StageTimer

BASE_DIR = Path(__file__).resolve().parent.parent

# Placement rules (None takes first feasible in candidate order)
RULES = {
    "first_feasible": None,
    "lowest_z_then_x": lambda p, C: (p.z, p.x, p.y),
    # Prefer the option that leaves the least slack to the far x and y walls
    "tight_far_wall": lambda p, C: ((C[0] - p.x - p.l) + (C[1] - p.y - p.w), p.z, p.x),
}

# Orderings: always descending, ties broken by package id so runs are deterministic
ORDERS = {
    "volume": lambda p: (-p.volume, p.pid),
    "longest_edge": lambda p: (-max(p.l, p.w, p.h), p.pid),
    "weight": lambda p: (-p.weight_kg, p.pid),
    "footprint": lambda p: (-p.l * p.w, p.pid),
}


def _free(x: int, y: int, z: int, l: int, w: int, h: int, placed: list[Placement]) -> bool:
    """True if the box overlaps nothing already placed (strict inequalities)."""
    for q in placed:
        if (
            x < q.x + q.l and q.x < x + l and
            y < q.y + q.w and q.y < y + w and
            z < q.z + q.h and q.z < z + h
        ):
            return False
    return True


def candidate_points(
    placed: list[Placement],
    container: tuple[int, int, int] = CONTAINER_CM,
) -> list[tuple[int, int, int]]:
    """Origin plus three points beside every placed box, deduplicated and sorted by (z, y, x)."""
    pts = {(0, 0, 0)}
    for q in placed:
        pts.add((q.x + q.l, q.y, q.z))
        pts.add((q.x, q.y + q.w, q.z))
        pts.add((q.x, q.y, q.z + q.h))
    inside = [
        pt for pt in pts
        if pt[0] < container[0] and pt[1] < container[1] and pt[2] < container[2]
    ]
    return sorted(inside, key=lambda q: (q[2], q[1], q[0]))


def support_fraction(x: int, y: int, z: int, l: int, w: int, placed: list[Placement]) -> float:
    """Fraction of a box base at z resting on the floor or on top faces directly below."""
    if z == 0:
        return 1.0
    covered = 0
    for q in placed:
        if q.z + q.h == z:
            dx = min(x + l, q.x + q.l) - max(x, q.x)
            dy = min(y + w, q.y + q.w) - max(y, q.y)
            if dx > 0 and dy > 0:
                covered += dx * dy
    return min(1.0, covered / (l * w))


def greedy_pack(
    order: list[Package],
    container: tuple[int, int, int] = CONTAINER_CM,
    payload_kg: int | None = None,
    rule: str = "first_feasible",
    preplaced: list[Placement] | None = None,
    preplaced_weight: int = 0,
    min_support: float = 0.0,
) -> list[Placement]:
    """Place packages in order, optionally enforcing min_support (0.0 keeps brief defaults)."""
    keyfn = RULES[rule]
    placed: list[Placement] = list(preplaced) if preplaced else []
    seen_pids = {p.pid for p in placed}
    weight = preplaced_weight
    C0, C1, C2 = container
    for pkg in order:
        if pkg.pid in seen_pids:
            continue
        if payload_kg is not None and weight + pkg.weight_kg > payload_kg:
            continue
        best, best_key = None, None
        done = False
        for (x, y, z) in candidate_points(placed, container):
            for (l, w, h) in pkg.orientations():
                if x + l > C0 or y + w > C1 or z + h > C2:
                    continue
                if not _free(x, y, z, l, w, h, placed):
                    continue
                if min_support > 0 and support_fraction(x, y, z, l, w, placed) < min_support - 1e-9:
                    continue
                cand = Placement(pkg.pid, x, y, z, l, w, h)
                if keyfn is None:
                    best, done = cand, True
                    break
                k = keyfn(cand, container)
                if best is None or k < best_key:
                    best, best_key = cand, k
            if done:
                break
        if best is not None:
            placed.append(best)
            seen_pids.add(pkg.pid)
            weight += pkg.weight_kg
    return placed


# Informational support check (not a referee violation)
def unsupported(placements: list[Placement]) -> list[int]:
    """pids of boxes with z > 0 whose base is not fully covered by boxes directly below."""
    out = []
    for p in placements:
        if p.z == 0:
            continue
        covered = 0
        for q in placements:
            if q.pid != p.pid and q.z + q.h == p.z:
                dx = min(p.x + p.l, q.x + q.l) - max(p.x, q.x)
                dy = min(p.y + p.w, q.y + q.w) - max(p.y, q.y)
                if dx > 0 and dy > 0:
                    covered += dx * dy
        if covered < p.l * p.w:
            out.append(p.pid)
    return out


# Geometry-free 1D upper bound (O(n)-memory DFS branch-and-bound)
def volume_upper_bound(
    packages: list[Package],
    container_vol: int,
    payload_kg: int | None,
) -> int:
    """Maximum packed volume ignoring 3D geometry, respecting container volume and payload."""
    items = sorted(((p.volume, p.weight_kg) for p in packages), reverse=True)
    n = len(items)
    suffix_vol = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        suffix_vol[i] = suffix_vol[i + 1] + items[i][0]

    best = 0

    def dfs(idx: int, cur_vol: int, cur_wt: int) -> None:
        nonlocal best
        if cur_vol > best:
            best = cur_vol
        if idx == n or cur_vol + suffix_vol[idx] <= best:
            return
        v, w = items[idx]
        if cur_vol + v <= container_vol and (payload_kg is None or cur_wt + w <= payload_kg):
            dfs(idx + 1, cur_vol + v, cur_wt + w)
        dfs(idx + 1, cur_vol, cur_wt)

    dfs(0, 0, 0)
    return best


# Benchmark runners
def run_single(
    packages: list[Package],
    container: tuple[int, int, int],
    payload: int | None,
    order_name: str,
    rule: str,
) -> dict:
    t = StageTimer()
    with t.stage("pack"):
        order = sorted(packages, key=ORDERS[order_name])
        placed = greedy_pack(order, container, payload, rule)
    with t.stage("validate"):
        res = score(placed, packages, container, payload)
    assert res["valid"], f"INVALID layout from {order_name}/{rule}: {res['violations']}"
    rep = t.report()
    return {
        "placed": placed,
        "seconds": rep["pack"],
        "stages": rep,
        "res": res,
        "floating": len(unsupported(placed)),
    }


def run_restarts(
    packages: list[Package],
    container: tuple[int, int, int],
    payload: int | None,
    n: int = 2000,
    seed: int = 42,
    rule: str = "first_feasible",
) -> dict:
    rng = random.Random(seed)
    pool = list(packages)
    vols = []
    best_res, best_placed = None, None
    t = StageTimer()
    for _ in range(n):
        rng.shuffle(pool)
        with t.stage("pack"):
            placed = greedy_pack(list(pool), container, payload, rule)
        with t.stage("validate"):
            res = score(placed, packages, container, payload)
        assert res["valid"], f"INVALID restart layout: {res['violations']}"
        vols.append(res["packed_volume_cm3"])
        if best_res is None or better(res, best_res):
            best_res, best_placed = res, placed
    rep = t.report()
    assert best_placed is not None and best_res is not None
    return {
        "placed": best_placed,
        "res": best_res,
        "seconds": rep["total_wall"],
        "stages": rep,
        "seed": seed,
        "n": n,
        "rule": rule,
        "mean_vol": statistics.mean(vols),
        "std_vol": statistics.pstdev(vols),
        "worst_vol": min(vols),
        "floating": len(unsupported(best_placed)),
    }


# Dataset loading and large-set generator
def make_large_dataset(
    seed: int = 42,
    container: tuple[int, int, int] = CONTAINER_CM,
    n: int = 20,
    target: tuple[float, float] = (1.10, 1.30),
) -> tuple[list[Package], int]:
    """20 packages, sides 70 to 180 cm, total volume 110 to 130 percent."""
    cvol = container_volume(container)
    for attempt in range(100000):
        rng = random.Random(seed * 100000 + attempt)
        dims = [
            (rng.randint(70, 180), rng.randint(70, 180), rng.randint(70, 180))
            for _ in range(n)
        ]
        total = sum(a * b * c for a, b, c in dims)
        if target[0] <= total / cvol <= target[1]:
            packages = []
            for i, (l, w, h) in enumerate(dims, start=1):
                weight = max(1, round(l * w * h / 1e6 * rng.randint(100, 400)))
                packages.append(Package(i, l, w, h, weight, rng.random() < 0.7))
            return packages, int(0.9 * sum(p.weight_kg for p in packages))
    raise RuntimeError("no large dataset found in range")


def get_datasets(root: Path = BASE_DIR, use_suite: bool = False) -> dict:
    """Load either the 4-tier datasets/ suite or default medium + large sets from datasets/."""
    ds_root = root / "datasets"
    if use_suite and (ds_root / "small" / "packages.csv").exists():
        return {
            name: load_dataset(ds_root / name)
            for name in ("small", "medium", "large", "large_weight_stress")
            if (ds_root / name / "packages.csv").exists()
        }
    out = {}
    med = ds_root / "medium"
    if not (med / "packages.csv").exists():
        pk, pay = make_dataset(seed=42)
        save_dataset(pk, pay, folder=med)
    out["medium"] = load_dataset(med)

    big = ds_root / "large"
    if not ((big / "packages.csv").exists() and (big / "container.json").exists()):
        pk, pay = make_large_dataset(seed=42)
        save_dataset(pk, pay, folder=big)
    out["large"] = load_dataset(big)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--restarts", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--rule", default="first_feasible", choices=list(RULES))
    ap.add_argument("--all", action="store_true", help="Run all 4 sets in datasets/ if built")
    args = ap.parse_args()

    out_dir = BASE_DIR / "outputs" / "day2" / "greedy"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, (packages, container, payload) in get_datasets(BASE_DIR, use_suite=args.all).items():
        cvol = container_volume(container)
        total = sum(p.volume for p in packages)
        ub = volume_upper_bound(packages, cvol, payload)
        bound_note = " (weak)" if ub >= 0.90 * cvol else " (weight-limited)"
        print(
            f"\n=== {name}: {len(packages)} packages, {100 * total / cvol:.1f}% of container, "
            f"payload {payload} kg, 1D bound {100 * ub / cvol:.2f}%{bound_note} ==="
        )

        print("  single pass, every order x rule:")
        best_single = None
        for rule in RULES:
            for order_name in ORDERS:
                r = run_single(packages, container, payload, order_name, rule)
                res = r["res"]
                pct_ub = 100.0 * res["packed_volume_cm3"] / ub if ub else 0.0
                print(
                    f"    {rule:<16} {order_name:<13} packed={res['packed_count']:>2}/{len(packages)} "
                    f"util={res['utilisation_pct']:6.2f}%  of_ub={pct_ub:5.2f}%  "
                    f"floating={r['floating']}  time={r['seconds']:.4f}s"
                )
                rows.append([
                    name, "single", rule, order_name, res["packed_count"],
                    res["packed_volume_cm3"], round(res["utilisation_pct"], 3),
                    r["floating"], round(r["seconds"], 5), "", "", "",
                    round(r["stages"]["pack"], 5), round(r["stages"]["validate"], 5),
                ])
                if best_single is None or better(res, best_single["res"]):
                    best_single = r | {"rule": rule, "order": order_name}
        assert best_single is not None
        bs = best_single["res"]
        print(
            f"  -> best single pass: {best_single['rule']} / {best_single['order']} "
            f"= {bs['utilisation_pct']:.2f}%"
        )

        rs = run_restarts(packages, container, payload, args.restarts, args.seed, args.rule)
        r = rs["res"]
        pct_ub_rs = 100.0 * r["packed_volume_cm3"] / ub if ub else 0.0
        print(f"  random restarts ({rs['n']} orders, rule={rs['rule']}, seed={rs['seed']}):")
        print(
            f"    best  = {r['utilisation_pct']:.2f}%  of_ub={pct_ub_rs:.2f}%  "
            f"({r['packed_count']} packed, floating={rs['floating']})"
        )
        print(
            f"    mean  = {100 * rs['mean_vol'] / cvol:.2f}%   std = "
            f"{100 * rs['std_vol'] / cvol:.2f} points   worst = {100 * rs['worst_vol'] / cvol:.2f}%"
        )
        st = rs["stages"]
        print(
            f"    time  = {st['total_wall']:.2f}s wall clock "
            f"(pack {st['pack']:.2f}s, referee validation {st['validate']:.2f}s, other {st['other']:.2f}s)"
        )
        rows.append([
            name, "restarts", rs["rule"], f"random x{rs['n']}", r["packed_count"],
            r["packed_volume_cm3"], round(r["utilisation_pct"], 3), rs["floating"],
            round(rs["seconds"], 3), round(100 * rs["mean_vol"] / cvol, 3),
            round(100 * rs["std_vol"] / cvol, 3), rs["seed"],
            round(st["pack"], 3), round(st["validate"], 3),
        ])

        ds_dir = out_dir / name
        ds_dir.mkdir(parents=True, exist_ok=True)
        used = {p.pid for p in rs["placed"]}
        draw(
            rs["placed"],
            container,
            str(ds_dir / f"day2_restart_best_{name}.png"),
            title=f"{name}: best of {rs['n']} restarts",
            unpacked=[p.pid for p in packages if p.pid not in used],
        )
        with open(ds_dir / f"day2_restart_best_{name}.json", "w") as f:
            json.dump([p.__dict__ for p in rs["placed"]], f, indent=1)

    with open(out_dir / "results_day2_strong.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow([
            "dataset", "method", "rule", "order", "packed", "packed_volume_cm3",
            "utilisation_pct", "floating_boxes", "seconds",
            "mean_util_pct", "std_util_pct", "seed", "pack_seconds", "validate_seconds",
        ])
        wr.writerows(rows)
    print("\nwrote outputs/day2/greedy/results_day2_strong.csv and per-dataset restart outputs")


if __name__ == "__main__":
    main()
