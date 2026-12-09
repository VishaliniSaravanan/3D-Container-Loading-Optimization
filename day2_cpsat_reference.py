"""
Day 2 CP-SAT reference solver (OR-Tools).

Same rules as the Day 1 referee: axis-aligned boxes, integer centimetres,
allowed orientations only, inside the container, no overlap, payload limit,
and no vertical support rule. Maximises packed volume.

The result is either proven optimal, or a best feasible layout plus a proven
3D upper bound. Every layout is re-checked by the Day 1 referee before reporting.

Run:  python day2_cpsat_reference.py                 (both datasets, 60 s each)
      python day2_cpsat_reference.py --seconds 300
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import time

from ortools.sat.python import cp_model

from day1_referee import CONTAINER_CM, Placement, container_volume, score
from day2_strong_baseline import BASE_DIR, get_datasets, unsupported
from visualize_3d import save_interactive_html, save_multi_angle_pngs


def solve(packages, container=CONTAINER_CM, payload=None, seconds=60, workers=8):
    L, W, H = container
    m = cp_model.CpModel()
    n = len(packages)

    present, rot = [], []
    x, y, z, dl, dw = [], [], [], [], []
    for i, p in enumerate(packages):
        present.append(m.NewBoolVar(f"in{i}"))
        r = m.NewBoolVar(f"rot{i}")
        orients = p.orientations()
        if len(orients) == 1:
            m.Add(r == 0)
        rot.append(r)
        dl.append(p.l + r * (p.w - p.l) if len(orients) == 2 else p.l)
        dw.append(p.w + r * (p.l - p.w) if len(orients) == 2 else p.w)
        x.append(m.NewIntVar(0, L, f"x{i}"))
        y.append(m.NewIntVar(0, W, f"y{i}"))
        z.append(m.NewIntVar(0, H, f"z{i}"))
        m.Add(x[i] + dl[i] <= L).OnlyEnforceIf(present[i])
        m.Add(y[i] + dw[i] <= W).OnlyEnforceIf(present[i])
        m.Add(z[i] + p.h <= H).OnlyEnforceIf(present[i])

    for i, j in itertools.combinations(range(n), 2):
        sep = [m.NewBoolVar(f"s{i}_{j}_{k}") for k in range(6)]
        m.Add(x[i] + dl[i] <= x[j]).OnlyEnforceIf(sep[0])
        m.Add(x[j] + dl[j] <= x[i]).OnlyEnforceIf(sep[1])
        m.Add(y[i] + dw[i] <= y[j]).OnlyEnforceIf(sep[2])
        m.Add(y[j] + dw[j] <= y[i]).OnlyEnforceIf(sep[3])
        m.Add(z[i] + packages[i].h <= z[j]).OnlyEnforceIf(sep[4])
        m.Add(z[j] + packages[j].h <= z[i]).OnlyEnforceIf(sep[5])
        m.AddBoolOr(sep + [present[i].Not(), present[j].Not()])

    if payload is not None:
        m.Add(sum(p.weight_kg * present[i] for i, p in enumerate(packages)) <= payload)
    m.Maximize(sum(p.volume * present[i] for i, p in enumerate(packages)))

    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = seconds
    s.parameters.num_workers = workers
    s.parameters.random_seed = 42
    t0 = time.perf_counter()
    status = s.Solve(m)
    secs = time.perf_counter() - t0

    out = {
        "status": s.StatusName(status),
        "seconds": secs,
        "bound_cm3": int(s.BestObjectiveBound()),
        "placed": [],
    }
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for i, p in enumerate(packages):
            if s.Value(present[i]):
                l = p.l if not s.Value(rot[i]) else p.w
                w = p.w if not s.Value(rot[i]) else p.l
                out["placed"].append(
                    Placement(p.pid, s.Value(x[i]), s.Value(y[i]), s.Value(z[i]), l, w, p.h)
                )
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=60)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--all", action="store_true", help="Run all 4 sets in datasets/ if built")
    args = ap.parse_args()

    out_dir = BASE_DIR / "outputs" / "day2" / "cpsat"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []

    for name, (packages, container, payload) in get_datasets(BASE_DIR, use_suite=args.all).items():
        cvol = container_volume(container)
        r = solve(packages, container, payload, seconds=args.seconds, workers=args.workers)
        res = score(r["placed"], packages, container, payload)
        assert res["valid"], f"CP-SAT layout rejected by referee: {res['violations']}"
        floating = len(unsupported(r["placed"]))
        bound_pct = 100.0 * r["bound_cm3"] / cvol
        print(
            f"[{name}] status={r['status']}  packed={res['packed_count']}/{len(packages)}  "
            f"util={res['utilisation_pct']:.2f}%  proven_3d_bound={bound_pct:.2f}%  "
            f"floating={floating}  time={r['seconds']:.1f}s"
        )

        ds_dir = out_dir / name
        ds_dir.mkdir(parents=True, exist_ok=True)
        label = f"Day 2 CP-SAT Reference ({r['status']}) — {name.capitalize()} Dataset"
        (ds_dir / f"day2_cpsat_{name}.json").write_text(
            json.dumps([p.__dict__ for p in r["placed"]], indent=1)
        )
        save_interactive_html(
            r["placed"],
            packages,
            container,
            payload,
            out_html=ds_dir / f"day2_cpsat_{name}.html",
            title_prefix=label,
        )
        save_multi_angle_pngs(
            r["placed"],
            packages,
            container,
            payload,
            out_dir=ds_dir,
            stem=f"day2_cpsat_{name}",
            title_prefix=label,
        )
        rows.append([
            name,
            r["status"],
            res["packed_count"],
            res["packed_volume_cm3"],
            round(res["utilisation_pct"], 3),
            r["bound_cm3"],
            round(bound_pct, 3),
            floating,
            round(r["seconds"], 3),
        ])

    with open(out_dir / "results_day2_cpsat.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow([
            "dataset",
            "status",
            "packed",
            "packed_volume_cm3",
            "utilisation_pct",
            "proven_bound_cm3",
            "proven_bound_pct",
            "floating_boxes",
            "seconds",
        ])
        wr.writerows(rows)
    print("\nwrote outputs/day2/cpsat/results_day2_cpsat.csv and {medium,large}/day2_cpsat_*.{html,png,json}")


if __name__ == "__main__":
    main()
