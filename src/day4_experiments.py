"""
Day 4 experiments for the hybrid container-loading prototype.

Subcommands (all write to outputs/day4/):
  compare    D4 results table: FFD, greedy restarts (equal time, 5 seeds), hybrid QUBO (5 seeds),
             CP-SAT over candidate pool, full CP-SAT; plus KPIs and bottleneck classification
  sweep      penalty sensitivity: split lam_assign x lam_overlap grid, shared lam x mu grid,
             and slack-bit weight penalty versus linear weight price
  samplers   SA vs PIMC vs tabu vs steepest vs random, equal wall-clock budget per repetition
  ablation   candidate-pool ablation (mirrors, single layout, cap 300/600/1200, CP-SAT seeded)
  support    cost of physical safety: min base support 0 / 0.7 / 1.0 for greedy and hybrid
  dashboard  side-by-side HTML: greedy | hybrid | CP-SAT, raw QUBO output with conflicts, KPIs
  all        compare, sweep, samplers, ablation, support, dashboard

Run:  python src/day4_experiments.py compare
      python src/day4_experiments.py all --quick
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import time
from pathlib import Path
from types import SimpleNamespace

import day3_hybrid as h
from day1_referee import Placement, container_volume, load_dataset
from day2_strong_baseline import BASE_DIR

OUT = BASE_DIR / "outputs" / "day4"
SAMPLER_LIST = ["sa", "pimc", "tabu", "steepest", "random"]


def make_args(**kw) -> SimpleNamespace:
    """Build default arguments matching day3_hybrid.py."""
    base = dict(
        seeds=5, reads=50, sweeps=1000, sampler="sa", lam_assign=1.1, lam_overlap=1.1, mu=None,
        weight_mode="price", lam_weight=10.0, top_k=15, cap=600, random_layouts=2000,
        no_mirrors=False, no_extra_points=False, extra_layouts=None, exact_seconds=20,
        full_cpsat_seconds=30, seed=42,
    )
    base.update(kw)
    return SimpleNamespace(**base)


def load(name: str):
    return load_dataset(BASE_DIR / "datasets" / name)


def write_csv(path: Path, header: list, rows: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def save_layout(path: Path, placed) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([p.__dict__ for p in placed], indent=1))


def load_layout(path: Path) -> list[Placement]:
    return [Placement(**d) for d in json.loads(path.read_text())]


# Post-hoc operational KPIs and bottleneck classifier
def support_ratios(placed: list[Placement]) -> dict[int, float]:
    """Fraction of each box base resting on the floor or on boxes directly below."""
    out = {}
    for p in placed:
        if p.z == 0:
            out[p.pid] = 1.0
            continue
        covered = 0
        for q in placed:
            if q.pid != p.pid and q.z + q.h == p.z:
                dx = min(p.x + p.l, q.x + q.l) - max(p.x, q.x)
                dy = min(p.y + p.w, q.y + q.w) - max(p.y, q.y)
                if dx > 0 and dy > 0:
                    covered += dx * dy
        out[p.pid] = min(1.0, covered / (p.l * p.w))
    return out


def layout_kpis(placed, packages, container, payload) -> dict:
    """Centre of gravity offset, base support, and payload usage for a finished layout."""
    by = {p.pid: p for p in packages}
    L, W, H = container
    tw = sum(by[q.pid].weight_kg for q in placed)
    if tw:
        cx = sum(by[q.pid].weight_kg * (q.x + q.l / 2) for q in placed) / tw
        cy = sum(by[q.pid].weight_kg * (q.y + q.w / 2) for q in placed) / tw
        cz = sum(by[q.pid].weight_kg * (q.z + q.h / 2) for q in placed) / tw
    else:
        cx, cy, cz = L / 2, W / 2, 0
    sr = support_ratios(placed)
    stacked = [sr[q.pid] for q in placed if q.z > 0]
    return {
        "packed": len(placed),
        "weight_kg": tw,
        "payload_used_pct": round(100 * tw / payload, 1) if payload else "",
        "cog_x_offset_pct": round(100 * (cx - L / 2) / L, 2),
        "cog_y_offset_pct": round(100 * (cy - W / 2) / W, 2),
        "cog_height_pct": round(100 * cz / H, 1),
        "stacked_boxes": len(stacked),
        "mean_support_pct": round(100 * statistics.mean(stacked), 1) if stacked else 100.0,
        "min_support_pct": round(100 * min(stacked), 1) if stacked else 100.0,
        "floating_boxes": sum(1 for r in sr.values() if r < 1 - 1e-9),
    }


def bottlenecks(placed, packages, container, payload) -> dict[int, str]:
    """Classify each unpacked package as weight-, volume-, or geometry-limited."""
    cvol = container_volume(container)
    free = cvol - sum(q.volume for q in placed)
    by = {p.pid: p for p in packages}
    wt = sum(by[q.pid].weight_kg for q in placed)
    used = {q.pid for q in placed}
    out = {}
    for p in packages:
        if p.pid in used:
            continue
        if payload is not None and wt + p.weight_kg > payload:
            out[p.pid] = "weight"
        elif p.volume > free:
            out[p.pid] = "volume"
        else:
            out[p.pid] = "geometry"
    return out


# Evaluation helpers
def evaluate(
    cands, packages, container, payload, *,
    seeds, reads, sweeps, lam_assign, lam_overlap, mu,
    weight_mode="price", lam_weight=10.0, sampler_name="sa", sampler=None, min_support=0.0,
):
    bqm, _ = h.build_qubo(cands, packages, payload, lam_assign, lam_overlap, mu, weight_mode, lam_weight)
    runs = h.solve_qubo(bqm, seeds, reads, sweeps, sampler=sampler, sampler_name=sampler_name)
    return [{**r, **h.repair(r["sample"], cands, packages, container, payload, min_support)} for r in runs]


def summarise(runs) -> dict:
    n = len(runs)
    return {
        "raw_valid_pct": round(100 * sum(r["raw_ok"] for r in runs) / n, 1),
        "raw_conflicts_mean": round(statistics.mean(r["raw_dup"] + r["raw_overlap"] for r in runs), 2),
        "raw_over_kg_mean": round(statistics.mean(r["raw_over_kg"] for r in runs), 1),
        "pre_fill_mean_pct": round(statistics.mean(r["pre"]["utilisation_pct"] for r in runs), 3),
        "final_mean_pct": round(statistics.mean(r["post"]["utilisation_pct"] for r in runs), 3),
        "final_best_pct": round(max(r["post"]["utilisation_pct"] for r in runs), 3),
        "energy_mean": round(statistics.mean(r["energy"] for r in runs), 4),
        "solver_s_mean": round(statistics.mean(r["solver_seconds"] for r in runs), 3),
    }


def get_cands(packages, container, payload, cap=600, **kw):
    return h.generate_candidates(packages, container, payload, 15, 2000, cap, 42, **kw)


def mu_default(packages, container, payload) -> float:
    return 1.0 if h.weight_is_binding(packages, container, payload) else 0.0


def plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as p
    return p


# Comparison table, KPIs, and bottlenecks
def cmd_compare(a):
    rows, kpi_rows, bott_rows, md = [], [], [], []
    run_rows_all = []
    for name in a.datasets:
        packages, container, payload = load(name)
        args = make_args(
            full_cpsat_seconds=a.full_cpsat_seconds,
            exact_seconds=a.exact_seconds,
            reads=a.reads,
            sweeps=a.sweeps,
            seeds=a.seeds,
        )
        R = h.run_dataset(name, packages, container, payload, args)
        run_rows_all.extend(h.run_rows(R, args))
        cvol = container_volume(container)
        n = len(packages)
        ffd, gu, hy = R["ffd"], R["greedy_utils"], R["post"]
        raw_viol = [r["raw_dup"] + r["raw_overlap"] + (1 if r["raw_over_kg"] > 0 else 0) for r in R["runs"]]
        ex = R["exact"]
        table = [
            ["FFD (volume order, first fit)", 1, ffd["res"]["utilisation_pct"], ffd["res"]["utilisation_pct"], 0.0,
             ffd["res"]["packed_count"], ffd["seconds"], "n/a (0 by construction)", 0, "deterministic"],
            [f"Greedy restarts, equal time ({a.seeds} seeds)", a.seeds, statistics.mean(gu), max(gu),
             statistics.pstdev(gu), R["greedy_best"]["res"]["packed_count"], R["per_run_budget"],
             "n/a (0 by construction)", 0, f"{statistics.mean(g['iters'] for g in R['greedy_runs']):.0f} restarts/run"],
            [f"Hybrid QUBO + repair ({args.sampler}, {a.seeds} seeds)", a.seeds, statistics.mean(hy), max(hy),
             statistics.pstdev(hy), R["best"]["post"]["packed_count"], R["per_run_budget"],
             round(statistics.mean(raw_viol), 2), max(r["final_violations"] for r in R["runs"]),
             f"before backfill: mean {statistics.mean(R['pre']):.2f}%"],
            [f"CP-SAT over candidate pool ({ex['status']})", 1, R["exact_util"], R["exact_util"], 0.0,
             len(ex["placed"]), ex["seconds"], "n/a", 0,
             "proven ceiling for this pool" if ex["proven"]
             else f"NOT proven; upper bound {R['exact_bound']:.2f}%" if R["exact_bound"] is not None else "NOT proven"],
        ]
        if R["full"]:
            f = R["full"]
            table.append([
                f"Full CP-SAT ({f['status']})", 1, f["util"], f["util"], 0.0, f["res"]["packed_count"],
                f["seconds"], "n/a", 0, f"proven 3D bound {f['bound']:.2f}%",
            ])
        for t in table:
            rows.append([name] + [round(v, 3) if isinstance(v, float) else v for v in t])

        md.append(f"\n### {name}  ({n} packages, payload {payload} kg, container volume {cvol:,} cm3)\n")
        md.append(
            "| Method | Runs | Util mean % | Util best % | Std | Packed (best) | Seconds/run | "
            "Raw violations/run | Final violations | Note |"
        )
        md.append("|---|---|---|---|---|---|---|---|---|---|")
        for t in table:
            md.append("| " + " | ".join(f"{v:.2f}" if isinstance(v, float) else str(v) for v in t) + " |")

        layouts = {
            "ffd": ffd["placed"],
            "greedy_restarts": R["greedy_best"]["res"]["placed"],
            "hybrid": R["best"]["placed"],
        }
        if R["full"]:
            layouts["full_cpsat"] = R["full"]["placed"]
        for meth, pl in layouts.items():
            save_layout(OUT / "layouts" / f"{name}_{meth}.json", pl)
            k = layout_kpis(pl, packages, container, payload)
            kpi_rows.append([name, meth] + list(k.values()))
            bn = bottlenecks(pl, packages, container, payload)
            cnt = {c: sum(1 for v in bn.values() if v == c) for c in ("weight", "volume", "geometry")}
            bott_rows.append([
                name, meth, len(bn), cnt["weight"], cnt["volume"], cnt["geometry"],
                ";".join(f"{pid}:{why}" for pid, why in sorted(bn.items())),
            ])
        save_layout(OUT / "layouts" / f"{name}_hybrid_exact_pool.json", ex["placed"])

    OUT.mkdir(parents=True, exist_ok=True)
    write_csv(
        OUT / "comparison_table.csv",
        ["dataset", "method", "runs", "util_mean_pct", "util_best_pct", "util_std", "packed_best",
         "seconds_per_run", "raw_violations_per_run", "final_violations", "note"],
        rows,
    )
    write_csv(OUT / "results_runs.csv", h.RUN_HEADER, run_rows_all)
    write_csv(
        OUT / "kpis.csv",
        ["dataset", "method", "packed", "weight_kg", "payload_used_pct", "cog_x_offset_pct",
         "cog_y_offset_pct", "cog_height_pct", "stacked_boxes", "mean_support_pct",
         "min_support_pct", "floating_boxes"],
        kpi_rows,
    )
    write_csv(
        OUT / "bottlenecks.csv",
        ["dataset", "method", "unpacked", "weight_bound", "volume_bound", "geometry_bound", "detail"],
        bott_rows,
    )
    (OUT / "comparison_table.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    print(f"\nwrote {OUT}/comparison_table.(csv|md), results_runs.csv, kpis.csv, bottlenecks.csv, layouts/")

    p = plt()
    fig, ax = p.subplots(figsize=(9, 4.2))
    names = list(dict.fromkeys(r[0] for r in rows))
    labels = ["FFD", "Greedy equal-time", "Hybrid QUBO", "CP-SAT (pool)", "Full CP-SAT"]
    width = 0.16
    for mi, lab in enumerate(labels):
        xs, ys, es, bs = [], [], [], []
        for di, nm in enumerate(names):
            sub = [r for r in rows if r[0] == nm]
            if mi < len(sub):
                xs.append(di + (mi - 2) * width)
                ys.append(sub[mi][3])
                es.append(sub[mi][5])
                bs.append(sub[mi][4])
        if xs:
            ax.bar(xs, ys, width, yerr=es, capsize=2, label=lab)
            ax.scatter(xs, bs, marker="_", s=120, color="black", zorder=3)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names)
    ax.set_ylabel("container utilisation %")
    ax.set_title("Mean (bar, +-std) and best (black tick) utilisation by method")
    ax.legend(fontsize=7, ncol=3)
    fig.tight_layout()
    fig.savefig(OUT / "comparison_bar.png", dpi=160)
    p.close(fig)


# Penalty sensitivity sweeps
def _heat(ax, M, xs, ys, title, fmt="{:.0f}"):
    im = ax.imshow(M, origin="lower", aspect="auto")
    ax.set_xticks(range(len(xs)))
    ax.set_xticklabels(xs)
    ax.set_yticks(range(len(ys)))
    ax.set_yticklabels(ys)
    for i in range(len(ys)):
        for j in range(len(xs)):
            ax.text(j, i, fmt.format(M[i][j]), ha="center", va="center", color="white", fontsize=8)
    ax.set_title(title, fontsize=9)
    return im


def cmd_sweep(a):
    p = plt()
    for name in a.datasets:
        packages, container, payload = load(name)
        cands, _ = get_cands(packages, container, payload)
        mu0 = mu_default(packages, container, payload)
        common = dict(seeds=range(1, a.sweep_seeds + 1), reads=a.reads, sweeps=a.sweeps)
        print(f"\n[{name}] {len(cands)} candidates, default mu={mu0}")

        grid = a.split_grid
        rows, V, U = [], [], []
        s = {}
        for lo in grid:
            rv, ru = [], []
            for la in grid:
                s = evaluate(cands, packages, container, payload, lam_assign=la, lam_overlap=lo, mu=mu0, **common)
                sm = summarise(s)
                rows.append([name, la, lo, mu0] + list(sm.values()))
                rv.append(sm["raw_valid_pct"])
                ru.append(sm["final_mean_pct"])
            V.append(rv)
            U.append(ru)
            print(f"  split lam_overlap={lo}: raw valid {rv}  final {ru}")
        hdr = ["dataset", "lam_assign", "lam_overlap", "mu"] + list(summarise(s).keys())
        write_csv(OUT / f"sweep_split_{name}.csv", hdr, rows)
        fig, axs = p.subplots(1, 2, figsize=(9, 3.6))
        _heat(axs[0], V, grid, grid, "raw QUBO valid before repair (%)")
        _heat(axs[1], U, grid, grid, "final utilisation after repair (%)", "{:.1f}")
        for ax in axs:
            ax.set_xlabel("lam_assign")
            ax.set_ylabel("lam_overlap")
        fig.suptitle(f"{name}: split penalty weights")
        fig.tight_layout()
        fig.savefig(OUT / f"sweep_split_{name}.png", dpi=160)
        p.close(fig)

        rows = []
        series = {}
        for mu in a.mu_grid:
            for lam in a.lam_grid:
                sm = summarise(
                    evaluate(cands, packages, container, payload, lam_assign=lam, lam_overlap=lam, mu=mu, **common)
                )
                rows.append([name, lam, mu] + list(sm.values()))
                series.setdefault(mu, []).append((lam, sm))
            print(f"  lam sweep at mu={mu}: raw valid {[sm['raw_valid_pct'] for _, sm in series[mu]]}")
        write_csv(OUT / f"sweep_lambda_mu_{name}.csv", ["dataset", "lam", "mu"] + list(series[a.mu_grid[0]][0][1].keys()), rows)
        fig, axs = p.subplots(1, 3, figsize=(13, 3.6))
        for mu, lst in series.items():
            xs = [l for l, _ in lst]
            axs[0].plot(xs, [sm["raw_valid_pct"] for _, sm in lst], marker="o", label=f"mu={mu}")
            axs[1].plot(xs, [sm["pre_fill_mean_pct"] for _, sm in lst], marker="o", label=f"mu={mu}")
            axs[2].plot(xs, [sm["final_mean_pct"] for _, sm in lst], marker="o", label=f"mu={mu}")
        for ax, t in zip(
            axs,
            ["raw valid before repair (%)", "util after conflict removal (%)", "final util after backfill (%)"],
        ):
            ax.set_xscale("log")
            ax.set_xlabel("lam (assign = overlap)")
            ax.set_title(t, fontsize=9)
            ax.axvline(1.0, color="grey", ls=":")
        axs[0].legend(fontsize=7)
        fig.suptitle(f"{name}: penalty sensitivity (dotted line: lam = max reward = 1)")
        fig.tight_layout()
        fig.savefig(OUT / f"sweep_lambda_mu_{name}.png", dpi=160)
        p.close(fig)

        if mu0 > 0:
            rows = []
            base = summarise(
                evaluate(cands, packages, container, payload, lam_assign=1.1, lam_overlap=1.1, mu=mu0, **common)
            )
            rows.append([name, "price", mu0, ""] + list(base.values()))
            for lw in a.slack_grid:
                t0 = time.perf_counter()
                sm = summarise(
                    evaluate(
                        cands, packages, container, payload, lam_assign=1.1, lam_overlap=1.1,
                        mu=0.0, weight_mode="slack", lam_weight=lw, **common,
                    )
                )
                rows.append([name, "slack", 0.0, lw] + list(sm.values()))
                print(
                    f"  slack lam_weight={lw}: raw valid {sm['raw_valid_pct']}%  over {sm['raw_over_kg_mean']} kg  "
                    f"final {sm['final_mean_pct']}%  ({time.perf_counter() - t0:.1f}s)"
                )
            write_csv(
                OUT / f"sweep_weight_mode_{name}.csv",
                ["dataset", "weight_mode", "mu", "lam_weight"] + list(base.keys()),
                rows,
            )
    print(f"\nwrote sweep_* csv/png in {OUT}")


# Equal wall-clock sampler comparison
def cmd_samplers(a):
    p = plt()
    summary = []
    for name in a.datasets:
        packages, container, payload = load(name)
        cands, _ = get_cands(packages, container, payload)
        mu0 = mu_default(packages, container, payload)
        bqm, _ = h.build_qubo(cands, packages, payload, 1.1, 1.1, mu0)
        print(f"\n[{name}] {len(cands)} candidates, budget {a.budget}s per repetition, {a.reps} repetitions (QUBO solver time only; candidate generation excluded)")
        for sname in SAMPLER_LIST:
            sampler = h.make_sampler(sname)
            cap = min(a.reads, 20) if sname == "tabu" else a.reads
            t0 = time.perf_counter()
            h.solve_qubo(bqm, [1], 1, a.sweeps, sampler=sampler, sampler_name=sname)
            t_read = max(time.perf_counter() - t0, 1e-4)
            reads = max(1, min(cap, int(a.budget / 6 / t_read)))
            finals, calls_l, raws, elapsed = [], [], [], []
            for rep in range(a.reps):
                t0, best, calls, raw_ok = time.perf_counter(), 0.0, 0, 0
                seed = (rep + 1) * 1000
                while calls == 0 or time.perf_counter() - t0 < a.budget:
                    r = h.solve_qubo(bqm, [seed + calls], reads, a.sweeps, sampler=sampler, sampler_name=sname)[0]
                    rp = h.repair(r["sample"], cands, packages, container, payload)
                    best = max(best, rp["post"]["utilisation_pct"])
                    raw_ok += int(rp["raw_ok"])
                    calls += 1
                finals.append(best)
                calls_l.append(calls)
                raws.append(100 * raw_ok / calls)
                elapsed.append(time.perf_counter() - t0)
            summary.append([
                name, sname, a.reps, round(a.budget, 2), round(statistics.mean(elapsed), 2), reads,
                round(statistics.mean(calls_l), 1), round(statistics.mean(finals), 3),
                round(max(finals), 3), round(statistics.pstdev(finals), 3),
                round(statistics.mean(raws), 1),
            ])
            print(
                f"  {sname:<9} reads/call {reads:>3}  best-of-budget mean {statistics.mean(finals):6.2f}%  "
                f"best {max(finals):6.2f}%  std {statistics.pstdev(finals):.2f}  "
                f"calls/rep {statistics.mean(calls_l):.1f}  elapsed {statistics.mean(elapsed):.1f}s  "
                f"raw valid {statistics.mean(raws):.0f}%"
            )
    write_csv(
        OUT / "samplers.csv",
        ["dataset", "sampler", "repetitions", "budget_s", "elapsed_s", "reads_per_call",
         "calls_per_rep", "final_mean_pct", "final_best_pct", "final_std", "raw_valid_pct"],
        summary,
    )
    fig, ax = p.subplots(figsize=(8, 3.8))
    names = list(dict.fromkeys(r[0] for r in summary))
    for si, sname in enumerate(SAMPLER_LIST):
        ys = [next(r[7] for r in summary if r[0] == n and r[1] == sname) for n in names]
        es = [next(r[9] for r in summary if r[0] == n and r[1] == sname) for n in names]
        ax.bar([i + (si - 2) * 0.16 for i in range(len(names))], ys, 0.16, yerr=es, capsize=2, label=sname)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names)
    ax.set_ylabel("final utilisation % (best within budget)")
    ax.set_title(f"Samplers at equal wall-clock ({a.budget}s per repetition)")
    ax.legend(fontsize=7, ncol=5)
    fig.tight_layout()
    fig.savefig(OUT / "samplers.png", dpi=160)
    p.close(fig)
    print(f"\nwrote {OUT}/samplers.(csv|png)")


# Candidate-pool ablation
def cmd_ablation(a):
    from day2_cpsat_reference import solve as full_solve
    rows = []
    for name in a.datasets:
        packages, container, payload = load(name)
        cvol = container_volume(container)
        mu0 = mu_default(packages, container, payload)
        cp_layout = None
        if a.full_cpsat_seconds > 0:
            f = full_solve(packages, container, payload, a.full_cpsat_seconds, workers=4)
            cp_layout = f["placed"]
        variants = [
            ("default: top15 + mirrors + corners, cap 600", dict(cap=600)),
            ("no mirror images", dict(cap=600, mirrors=False)),
            ("single best layout + corners", dict(cap=600, top_k=1, mirrors=False)),
            ("cap 300", dict(cap=300)),
            ("cap 1200", dict(cap=1200)),
        ]
        if cp_layout is not None:
            variants.append(("CP-SAT layout injected, cap 600", dict(cap=600, extra_layouts=[cp_layout])))
        for label, kw in variants:
            cap = kw.pop("cap")
            top_k = kw.pop("top_k", 15)
            cands, _ = h.generate_candidates(packages, container, payload, top_k, 2000, cap, 42, **kw)
            ex = h.exact_over_candidates(cands, packages, payload, a.exact_seconds)
            runs = evaluate(
                cands, packages, container, payload, seeds=range(1, a.seeds + 1), reads=a.reads,
                sweeps=a.sweeps, lam_assign=1.1, lam_overlap=1.1, mu=mu0,
            )
            sm = summarise(runs)
            solved = ex["status"] in ("OPTIMAL", "FEASIBLE")
            ex_util = 100 * sum(q.volume for q in ex["placed"]) / cvol if solved else None
            bound = 100 * ex["bound_cm3"] / cvol if ex["bound_cm3"] is not None else ""
            gap = round(ex_util - sm["final_mean_pct"], 3) if (ex_util is not None and ex["proven"]) else ""
            rows.append([
                name, label, len(cands), round(ex_util, 3) if solved else "", ex["status"],
                round(bound, 3) if bound != "" else "", sm["raw_valid_pct"], sm["pre_fill_mean_pct"],
                sm["final_mean_pct"], sm["final_best_pct"], gap,
            ])
            shown = f"{ex_util:6.2f}%" if solved else "  n/a  "
            print(
                f"[{name}] {label:<44} n={len(cands):>4}  pool CP-SAT {shown} ({ex['status']:<8}) "
                f"hybrid mean {sm['final_mean_pct']:6.2f}%  best {sm['final_best_pct']:6.2f}%"
            )
    write_csv(
        OUT / "ablation_candidates.csv",
        ["dataset", "variant", "n_candidates", "pool_optimum_pct", "pool_status", "pool_bound_pct",
         "raw_valid_pct", "hybrid_pre_fill_mean_pct", "hybrid_final_mean_pct", "hybrid_final_best_pct",
         "annealer_gap_pct"],
        rows,
    )
    print(f"\nwrote {OUT}/ablation_candidates.csv")


# Support constraint cost and interactive side-by-side dashboard
def cmd_support(a):
    """Measure cost of enforcing min_support (0 / 0.7 / 1.0) on greedy and hybrid."""
    rows = []
    for name in a.datasets:
        packages, container, payload = load(name)
        mu0 = mu_default(packages, container, payload)
        base = {}
        for ms in a.support_levels:
            t0 = time.perf_counter()
            cands, _ = h.generate_candidates(packages, container, payload, 15, 2000, 600, 42, min_support=ms)
            t_c = time.perf_counter() - t0
            t0 = time.perf_counter()
            runs = evaluate(
                cands, packages, container, payload, seeds=range(1, a.seeds + 1), reads=a.reads,
                sweeps=a.sweeps, lam_assign=1.1, lam_overlap=1.1, mu=mu0, min_support=ms,
            )
            budget = t_c + (time.perf_counter() - t0) / a.seeds
            g = h.greedy_equal_time_multi(packages, container, payload, budget, range(1, a.seeds + 1), ms)
            for meth, utils, best_pl in (
                ("hybrid", [r["post"]["utilisation_pct"] for r in runs],
                 max(runs, key=lambda r: r["post"]["packed_volume_cm3"])["placed"]),
                ("greedy_equal_time", [x["res"]["utilisation_pct"] for x in g],
                 max(g, key=lambda x: x["res"]["packed_volume_cm3"])["res"]["placed"]),
            ):
                k = layout_kpis(best_pl, packages, container, payload)
                base.setdefault(meth, statistics.mean(utils))
                rows.append([
                    name, ms, meth, a.seeds, round(statistics.mean(utils), 3), round(max(utils), 3),
                    round(statistics.pstdev(utils), 3), round(base[meth] - statistics.mean(utils), 3),
                    k["packed"], k["floating_boxes"], k["mean_support_pct"], k["min_support_pct"],
                ])
                print(
                    f"[{name}] min_support={ms:<4} {meth:<18} mean {statistics.mean(utils):6.2f}%  "
                    f"best {max(utils):6.2f}%  cost vs unconstrained {base[meth] - statistics.mean(utils):5.2f} pts  "
                    f"floating {k['floating_boxes']}  min support {k['min_support_pct']}%"
                )
    write_csv(
        OUT / "support_cost.csv",
        ["dataset", "min_support", "method", "runs", "util_mean_pct", "util_best_pct", "util_std",
         "cost_vs_unconstrained_pts", "packed_best", "floating_boxes_best", "mean_support_pct_best",
         "min_support_pct_best"],
        rows,
    )
    print(f"\nwrote {OUT}/support_cost.csv")


def cmd_dashboard(a):
    from visualize_3d import build_plotly_figure, wireframe_segments
    import plotly.graph_objects as go
    for name in a.datasets:
        packages, container, payload = load(name)
        lay = OUT / "layouts"
        methods = [
            ("Greedy restarts (equal time)", f"{name}_greedy_restarts.json"),
            ("Hybrid QUBO + repair", f"{name}_hybrid.json"),
            ("Full CP-SAT reference", f"{name}_full_cpsat.json"),
        ]
        figs, kp = [], []
        first = True
        for title, fn in methods:
            if not (lay / fn).exists():
                continue
            pl = load_layout(lay / fn)
            fig = build_plotly_figure(pl, packages, container, payload, title_prefix=title)
            fig.update_layout(height=520)
            figs.append((title, fig.to_html(full_html=False, include_plotlyjs=True if first else False)))
            first = False
            kp.append((title, layout_kpis(pl, packages, container, payload), bottlenecks(pl, packages, container, payload)))

        cands, _ = get_cands(packages, container, payload)
        mu0 = mu_default(packages, container, payload)
        r = evaluate(
            cands, packages, container, payload, seeds=[1], reads=a.reads, sweeps=a.sweeps,
            lam_assign=0.5, lam_overlap=0.5, mu=mu0,
        )[0]
        chosen = [k for k in range(len(cands)) if int(r["sample"].get(k, 0)) == 1]
        raw = [cands[k].to_placement() for k in chosen]
        bad = set()
        for i in range(len(chosen)):
            for j in range(i + 1, len(chosen)):
                ci, cj = cands[chosen[i]], cands[chosen[j]]
                if ci.pid == cj.pid or h._overlap(ci, cj):
                    bad.update((chosen[i], chosen[j]))
        rawfig = build_plotly_figure(
            raw, packages, container, payload,
            title_prefix=f"Raw QUBO sample at lam=0.5 ({len(bad)} boxes in conflicts, red)",
        )
        for k in bad:
            c = cands[k]
            ex, ey, ez = wireframe_segments(c.x, c.y, c.z, c.l, c.w, c.h)
            rawfig.add_trace(
                go.Scatter3d(x=ex, y=ey, z=ez, mode="lines", line=dict(color="red", width=6),
                             hoverinfo="skip", showlegend=False)
            )
        rawfig.update_layout(height=520)
        rep = build_plotly_figure(
            r["placed"], packages, container, payload,
            title_prefix="After classical repair + backfill",
        )
        rep.update_layout(height=520)

        def kpi_table():
            if not kp:
                return "<p>Run <code>python src/day4_experiments.py compare</code> first to populate KPIs.</p>"
            head = "".join(f"<th>{t}</th>" for t, _, _ in kp)
            keys = list(kp[0][1].keys())
            body = "".join(
                "<tr><td>" + key + "</td>" + "".join(f"<td>{k[key]}</td>" for _, k, _ in kp) + "</tr>"
                for key in keys
            )
            bn = "<tr><td>unpacked: weight / volume / geometry</td>" + "".join(
                "<td>" + " / ".join(str(sum(1 for v in b.values() if v == c)) for c in ("weight", "volume", "geometry"))
                + "</td>" for _, _, b in kp
            ) + "</tr>"
            return f"<table><tr><th></th>{head}</tr>{body}{bn}</table>"

        cells = "".join(f"<div class='cell'>{html}</div>" for _, html in figs)
        raw_html = rawfig.to_html(full_html=False, include_plotlyjs=False if not first else True)
        rep_html = rep.to_html(full_html=False, include_plotlyjs=False)
        page = f"""<!doctype html><html><head><meta charset="utf-8"><title>{name} dashboard</title>
<style>body{{font-family:Arial,sans-serif;margin:16px}} .grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}}
.two{{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}} .cell{{border:1px solid #ddd}}
table{{border-collapse:collapse;font-size:13px}} td,th{{border:1px solid #ccc;padding:4px 8px}}</style></head><body>
<h2>Container loading dashboard: {name}</h2>
<p>Top: best layout from each method (drag to rotate). Bottom: raw QUBO output with deliberately weak penalties
(conflicting boxes outlined in red) next to the repaired, referee-valid layout. KPIs are post-hoc and never part of the objective.</p>
<div class="grid">{cells}</div><h3>Operational KPIs (post-hoc)</h3>{kpi_table()}
<h3>Raw QUBO output versus repaired packing</h3><div class="two"><div class="cell">{raw_html}</div><div class="cell">{rep_html}</div></div>
</body></html>"""
        (OUT / f"dashboard_{name}.html").write_text(page, encoding="utf-8")
        print(f"wrote {OUT}/dashboard_{name}.html")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["compare", "sweep", "samplers", "ablation", "support", "dashboard", "all"])
    ap.add_argument("--datasets", nargs="+", default=h.DATASETS)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--reads", type=int, default=50)
    ap.add_argument("--sweeps", type=int, default=1000)
    ap.add_argument("--exact-seconds", type=int, default=30)
    ap.add_argument("--full-cpsat-seconds", type=int, default=30)
    ap.add_argument("--sweep-seeds", type=int, default=3)
    ap.add_argument("--split-grid", type=float, nargs="+", default=[0.6, 1.1, 2.0, 4.0])
    ap.add_argument("--lam-grid", type=float, nargs="+", default=[0.5, 0.8, 1.0, 1.1, 1.5, 2.0, 4.0, 8.0])
    ap.add_argument("--mu-grid", type=float, nargs="+", default=[0.0, 0.5, 1.0, 2.0])
    ap.add_argument("--slack-grid", type=float, nargs="+", default=[1.0, 10.0, 100.0, 1000.0])
    ap.add_argument("--support-levels", type=float, nargs="+", default=[0.0, 0.7, 1.0])
    ap.add_argument("--budget", type=float, default=5.0, help="sampler comparison: seconds per repetition")
    ap.add_argument("--reps", type=int, default=5, help="sampler comparison: repetitions")
    ap.add_argument("--quick", action="store_true", help="tiny settings for a smoke test; NOT for the report")
    a = ap.parse_args()
    if a.quick:
        a.reads, a.sweeps, a.exact_seconds, a.full_cpsat_seconds = 5, 100, 3, 0
        a.sweep_seeds, a.budget, a.reps = 2, 0.5, 2
        a.split_grid, a.lam_grid, a.mu_grid, a.slack_grid = [0.6, 2.0], [0.5, 1.1, 4.0], [0.0, 1.0], [10.0]
        print("QUICK MODE: results are for smoke testing only")
    elif a.seeds < 5 or a.reps < 5:
        print("WARNING: brief section 6 asks for at least 5 runs of stochastic methods")
    OUT.mkdir(parents=True, exist_ok=True)
    todo = ["compare", "sweep", "samplers", "ablation", "support", "dashboard"] if a.cmd == "all" else [a.cmd]
    for c in todo:
        print(f"\n########## {c} ##########")
        globals()["cmd_" + c](a)


if __name__ == "__main__":
    main()
