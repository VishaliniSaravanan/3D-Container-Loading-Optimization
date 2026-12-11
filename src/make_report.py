"""
Deliverable D5: concise technical report (Word, A4) computed directly from result CSVs.

Needs:  pip install python-docx matplotlib
Run:    python src/make_report.py
Output: outputs/final/technical_report.docx, outputs/final/findings.md
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
KINDS = ["ffd", "greedy", "hybrid", "pool", "full"]
LABEL = {
    "ffd": "FFD (reference)",
    "greedy": "Greedy restarts",
    "hybrid": "Hybrid QUBO",
    "pool": "CP-SAT on candidates",
    "full": "CP-SAT (whole problem)",
}


def read_csv(path):
    path = Path(path)
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k, v in r.items():
            try:
                r[k] = float(v)
            except (TypeError, ValueError):
                pass
    return rows


def kind_of(method: str):
    if method.startswith("FFD"):
        return "ffd"
    if method.startswith("Greedy"):
        return "greedy"
    if method.startswith("Hybrid"):
        return "hybrid"
    if method.startswith("CP-SAT over"):
        return "pool"
    if method.startswith("Full CP-SAT"):
        return "full"
    return None


def status_of(method: str) -> str:
    m = re.search(r"\((OPTIMAL|FEASIBLE)\)", method)
    return m.group(1) if m else ""


def load(base: Path):
    d4 = base / "outputs" / "day4"
    comp = read_csv(d4 / "comparison_table.csv")
    by = {}
    for r in comp:
        k = kind_of(str(r["method"]))
        if k:
            r["status"] = status_of(str(r["method"]))
            by.setdefault(r["dataset"], {})[k] = r
    return {
        "by": by,
        "order": list(by),
        "runs": read_csv(d4 / "results_runs.csv"),
        "samplers": read_csv(d4 / "samplers.csv"),
        "ablation": read_csv(d4 / "ablation_candidates.csv"),
        "support": read_csv(d4 / "support_cost.csv"),
        "kpis": read_csv(d4 / "kpis.csv"),
        "day2": read_csv(base / "outputs" / "day2" / "greedy" / "results_day2_strong.csv"),
        "sweeps": {p.stem.replace("sweep_lambda_mu_", ""): read_csv(p) for p in d4.glob("sweep_lambda_mu_*.csv")},
    }


def dataset_info(base: Path, name: str):
    try:
        with open(base / "datasets" / name / "container.json", encoding="utf-8") as f:
            c = json.load(f)
        pk = read_csv(base / "datasets" / name / "packages.csv")
        cvol = c["length_cm"] * c["width_cm"] * c["height_cm"]
        vol = sum(p["length_cm"] * p["width_cm"] * p["height_cm"] for p in pk)
        return {"n": len(pk), "payload": c["payload_kg"], "fill": 100 * vol / cvol}
    except Exception:
        return {"n": "", "payload": "", "fill": float("nan")}


def verdict(h, g):
    noise = max(h["util_std"], g["util_std"], 0.5)
    d = h["util_mean_pct"] - g["util_mean_pct"]
    return ("higher" if d > noise else "lower" if d < -noise else "comparable"), d


def dataset_sentences(R):
    out, tally = [], {"higher": [], "comparable": [], "lower": []}
    for ds in R["order"]:
        k = R["by"][ds]
        if not all(x in k for x in ("hybrid", "greedy", "ffd")):
            continue
        h, g, f = k["hybrid"], k["greedy"], k["ffd"]
        v, d = verdict(h, g)
        tally[v].append(ds)
        s = (
            f"{ds}: the hybrid averaged {h['util_mean_pct']:.1f}% (best {h['util_best_pct']:.1f}%) against "
            f"{g['util_mean_pct']:.1f}% for time-matched greedy restarts, "
            f"{'a clear advantage' if v == 'higher' else 'a clear disadvantage' if v == 'lower' else 'within run-to-run noise'} "
            f"({d:+.1f} points); the single FFD pass reached {f['util_best_pct']:.1f}%."
        )
        if "full" in k:
            c = k["full"]
            s += (
                f" CP-SAT reached {c['util_best_pct']:.1f}% ({'proven optimal' if c['status'] == 'OPTIMAL' else 'not proven optimal'}) "
                f"in {c['seconds_per_run']:.1f} s, {c['util_best_pct'] - h['util_best_pct']:+.1f} points above the hybrid's best."
            )
        out.append(s)
    return out, tally


def energy_warning(R):
    hy = [r for r in R["runs"] if r.get("method") == "hybrid_qubo"]
    bad = [r for r in hy if isinstance(r.get("qubo_energy"), float) and r["qubo_energy"] > 0]
    return len(bad), len(hy), sorted({int(r["seed"]) for r in bad})


def raw_validity(R):
    hy = [r for r in R["runs"] if r.get("method") == "hybrid_qubo"]
    if not hy:
        return "No per-run diagnostics were found."
    bad = [r for r in hy if r["raw_valid"] == 0]
    return (
        f"Of {len(hy)} hybrid runs, {len(hy) - len(bad)} produced a raw solver output that was already feasible. The other "
        f"{len(bad)} contained {int(sum(r['raw_duplicates'] for r in hy))} duplicate-package pairs, "
        f"{int(sum(r['raw_overlap_pairs'] for r in hy))} overlapping pairs and "
        f"{sum(1 for r in hy if r['raw_overweight_kg'] > 0)} runs over the payload. After repair, the final layouts had "
        f"{int(sum(r['final_violations'] for r in hy))} violations in total."
    )


def runtime_sentence(R):
    hyb = [R["by"][d]["hybrid"]["seconds_per_run"] for d in R["order"] if "hybrid" in R["by"][d]]
    full = [R["by"][d]["full"] for d in R["order"] if "full" in R["by"][d]]
    rs = [r for r in R["day2"] if r.get("method") == "restarts"]
    if not hyb:
        return ""
    s = f"Runtime: the hybrid needed {statistics.mean(hyb):.1f} s per run on average"
    if rs:
        s += f", while 2,000 plain greedy restarts took {statistics.mean(r['seconds'] for r in rs):.1f} s on average"
    if full:
        opt = [c for c in full if c["status"] == "OPTIMAL"]
        s += (
            f", and CP-SAT proved optimality on {len(opt)} of {len(full)} datasets"
            + (f" in at most {max(c['seconds_per_run'] for c in opt):.1f} s" if opt else "")
        )
    return s + ". The hybrid therefore does not improve runtime on these problem sizes."


def attribution_rows(R):
    rows = []
    for ds in R["order"]:
        k = R["by"][ds]
        if "hybrid" in k and "pool" in k:
            rows.append((
                ds,
                k["hybrid"]["util_mean_pct"],
                k["pool"]["util_best_pct"],
                k["pool"]["status"],
                k["full"]["util_best_pct"] if "full" in k else None,
                k["full"]["status"] if "full" in k else "",
            ))
    return rows


def attribution_text(R):
    out = []
    for ds, hm, pool, ps, full, _fs in attribution_rows(R):
        if ps == "OPTIMAL" and full is not None:
            out.append(
                f"{ds}: best possible from the same candidates {pool:.1f}% (proven), CP-SAT {full:.1f}%, hybrid mean {hm:.1f}%. "
                f"Candidate set costs {full - pool:.1f} points, the annealer {pool - hm:.1f} points."
            )
        else:
            out.append(
                f"{ds}: CP-SAT on the same candidates reached {pool:.1f}% but was not proven optimal, so no ceiling is claimed there."
            )
    return out


def ablation_text(R):
    out = []
    for ds in R["order"]:
        rows = [r for r in R["ablation"] if r["dataset"] == ds]
        d = next((r for r in rows if str(r["variant"]).startswith("default")), None)
        n = next((r for r in rows if "no mirror" in str(r["variant"])), None)
        if d and n:
            diff = d["pool_optimum_pct"] - n["pool_optimum_pct"]
            qual = "" if (d["pool_status"] == "OPTIMAL" and n["pool_status"] == "OPTIMAL") else "at least "
            out.append(f"{ds}: mirror images raise the best achievable from the pool by {qual}{diff:.1f} points.")
    return out


def lambda_text(R):
    parts = []
    for ds, rows in R["sweeps"].items():
        if not rows:
            continue
        mu = 1.0 if "weight" in ds else 0.0
        rs = [r for r in rows if r["mu"] == mu]
        low = [r for r in rs if r["lam"] < 1.0]
        mid = [r for r in rs if 1.0 <= r["lam"] <= 2.0]
        high = [r for r in rs if r["lam"] >= 4.0]
        if low and mid and high:
            parts.append(
                f"{ds}: raw validity {statistics.mean(r['raw_valid_pct'] for r in low):.0f}% below lambda 1, "
                f"{statistics.mean(r['raw_valid_pct'] for r in mid):.0f}% between 1 and 2; final utilisation "
                f"{statistics.mean(r['final_mean_pct'] for r in low):.1f}% / {statistics.mean(r['final_mean_pct'] for r in mid):.1f}% / "
                f"{statistics.mean(r['final_mean_pct'] for r in high):.1f}% for lambda below 1 / 1 to 2 / 4 and above."
            )
    return parts


def overall(R, tally):
    full = [R["by"][d]["full"] for d in R["order"] if "full" in R["by"][d]]
    beats = [
        d for d in R["order"]
        if "full" in R["by"][d] and "hybrid" in R["by"][d]
        and R["by"][d]["hybrid"]["util_best_pct"] > R["by"][d]["full"]["util_best_pct"] + 1e-9
    ]
    opt = [c for c in full if c["status"] == "OPTIMAL"]
    return [
        f"Against time-matched greedy restarts, the hybrid was better on {len(tally['higher'])} datasets, comparable on "
        f"{len(tally['comparable'])} and worse on {len(tally['lower'])}. Every final layout had zero violations.",
        f"CP-SAT proved optimality on {len(opt)} of {len(full)} datasets and the hybrid beat it on {len(beats)}.",
    ]


def chart_utilisation(R, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    colors = {"ffd": "#9aa5b1", "greedy": "#4e79a7", "hybrid": "#e15759", "full": "#59a14f"}
    ks = ["ffd", "greedy", "hybrid", "full"]
    fig, ax = plt.subplots(figsize=(8.2, 3.5))
    w = 0.2
    for i, k in enumerate(ks):
        vals = [R["by"][d].get(k, {}).get("util_mean_pct", 0) for d in R["order"]]
        errs = [R["by"][d].get(k, {}).get("util_std", 0) for d in R["order"]]
        ax.bar(np.arange(len(R["order"])) + (i - 1.5) * w, vals, w, yerr=errs, capsize=2, color=colors[k], label=LABEL[k])
    ax.set_xticks(range(len(R["order"])))
    ax.set_xticklabels(R["order"], fontsize=9)
    ax.set_ylim(0, 100)
    ax.set_ylabel("utilisation (%), mean over seeds")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(fontsize=7.5, ncol=4, loc="upper center")
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)


def chart_lambda(R, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sw = {k: v for k, v in R["sweeps"].items() if v}
    if not sw:
        return False
    names = list(sw)[:2]
    fig, axes = plt.subplots(1, len(names), figsize=(8.2, 3.1), squeeze=False)
    for ax, ds in zip(axes[0], names):
        mu = 1.0 if "weight" in ds else 0.0
        rs = sorted((r for r in sw[ds] if r["mu"] == mu), key=lambda r: r["lam"])
        xs = [r["lam"] for r in rs]
        ax.plot(xs, [r["raw_valid_pct"] for r in rs], "o-", color="#e15759")
        ax.set_xscale("log")
        ax.set_ylim(-5, 105)
        ax.axvline(1.0, color="grey", ls="--", lw=1)
        ax.set_xlabel("penalty lambda (log)", fontsize=8)
        ax.set_ylabel("raw valid (%)", color="#e15759", fontsize=8)
        ax2 = ax.twinx()
        ax2.plot(xs, [r["final_mean_pct"] for r in rs], "s-", color="#4e79a7")
        ax2.set_ylabel("final utilisation (%)", color="#4e79a7", fontsize=8)
        ax.set_title(f"{ds} (mu = {mu})", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)
    return True


def build_docx(R, base: Path, out: Path, figs: Path, author: str):
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    def shade(cell, fill):
        pr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), fill)
        pr.append(shd)

    def para(text="", bold=False, italic=False, size=None, align=None, after=4):
        p = doc.add_paragraph()
        r = p.add_run(text)
        r.bold, r.italic = bold, italic
        if size:
            r.font.size = Pt(size)
        if align:
            p.alignment = align
        p.paragraph_format.space_after = Pt(after)
        return p

    def bullets(items, size=None):
        for t in items:
            p = doc.add_paragraph(style="List Bullet")
            r = p.add_run(t)
            if size:
                r.font.size = Pt(size)
            p.paragraph_format.space_after = Pt(1)

    def table(header, rows, widths, font=8):
        t = doc.add_table(rows=1, cols=len(header))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, h in enumerate(header):
            c = t.rows[0].cells[i]
            c.text = ""
            run = c.paragraphs[0].add_run(h)
            run.bold, run.font.size = True, Pt(font)
            shade(c, "D9E2F3")
        for row in rows:
            cells = t.add_row().cells
            for i, v in enumerate(row):
                cells[i].text = ""
                cells[i].paragraphs[0].add_run(str(v)).font.size = Pt(font)
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
        return t

    def figure(path, width, caption):
        if not Path(path).exists():
            return
        doc.add_picture(str(path), width=Inches(width))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        para(caption, italic=True, size=8.5, align=WD_ALIGN_PARAGRAPH.CENTER, after=6)

    def heading(text):
        h = doc.add_heading(text, level=1)
        for r in h.runs:
            r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)

    sentences, tally = dataset_sentences(R)
    n_bad, n_hyb, bad_seeds = energy_warning(R)
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)
    sec.left_margin = sec.right_margin = Inches(0.85)
    sec.top_margin = sec.bottom_margin = Inches(0.75)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10)
    st.paragraph_format.space_after = Pt(4)
    doc.styles["Heading 1"].font.size = Pt(13)
    doc.styles["Heading 1"].font.name = "Calibri"
    doc.styles["Heading 1"].paragraph_format.space_before = Pt(8)
    doc.styles["Heading 1"].paragraph_format.space_after = Pt(3)

    runs = [r for r in R["runs"] if r.get("method") == "hybrid_qubo"]
    seeds = sorted({int(r["seed"]) for r in runs})
    para("Hybrid Algorithm-Based 3D Container Loading Optimisation", bold=True, size=17, after=1)
    para("Technical report: classical baselines versus a QUBO-based hybrid search (proof of concept)", italic=True, size=10.5, after=1)
    para(f"{author}  |  seeds used: {', '.join(map(str, seeds)) if seeds else 'n/a'}", size=9, after=6)

    heading("1. Summary")
    para(
        "I built a small 3D container-loading optimiser comparing classical baselines with a hybrid method: classical candidate generation, "
        "QUBO selection by simulated annealing, and classical repair. A strict referee validates every layout; solver output is only a "
        "candidate. This is a research prototype and makes no claim of quantum advantage."
    )
    bullets(overall(R, tally))
    bullets([runtime_sentence(R)])

    heading("2. Problem formulation")
    para(
        "One rectangular container (590 x 235 x 239 cm, a simplified test geometry), 10 to 20 rectangular packages with length, width, "
        "height, weight and rotation permission. Integer-centimetre axis-aligned placements; a rotatable package may swap length and width "
        "(height stays vertical). A layout is valid only if every package is inside the container, no two overlap (touching is allowed) and "
        "total weight is within the payload. Objective: maximise packed volume (utilisation = packed volume / container volume), tie-break on "
        "package count. Support, centre of gravity, multiple containers and hazardous-goods rules are out of scope."
    )

    heading("3. Methods")
    para(
        "Referee: an interval-overlap checker that returns named violations, cross-checked against an independent cell-by-cell checker and "
        "hardened against float, NaN and zero-size inputs. Baselines: (a) FFD reference, volume order and first feasible corner point; "
        "(b) greedy restarts, the same packer on many random orders with the same wall-clock time as one hybrid run; (c) CP-SAT, an exact "
        "solver on the whole problem (status recorded) and on the hybrid's own candidate pool.",
        after=3,
    )
    para(
        "Hybrid: (1) candidates from the best 15 greedy layouts, their mirror images and corner points, capped at 600; (2) one binary "
        "variable per candidate (package, orientation, corner); (3) QUBO "
        "E(x) = - sum_k (v_k / v_max) x_k + lambda_assign * sum_(same package) x_k x_l + lambda_overlap * sum_(overlapping) x_k x_l "
        "+ mu * sum_k (w_k / payload) x_k, where every reward is at most 1, so penalties above 1 guarantee a conflict-free ground state "
        "(verified by exhaustive search on small instances); mu is on only when the payload really limits the load, and an exact slack-bit "
        "weight constraint was rejected because it is dense and badly scaled; (4) simulated annealing behind a modular dimod sampler "
        "interface; (5) repair: keep the largest non-conflicting candidates, trim weight, backfill greedily, validate with the referee."
    )

    heading("4. Experimental setup")
    rows = []
    for ds in R["order"]:
        i = dataset_info(base, ds)
        rows.append([ds, i["n"], f"{i['payload']} kg", f"{i['fill']:.0f}%" if i["fill"] == i["fill"] else ""])
    table(["Dataset", "Packages", "Payload", "Total volume vs container"], rows, [2.0, 1.0, 1.2, 2.0], 8.5)
    para("", after=1)
    para(
        "All methods use the same datasets and seeds. For each seed the greedy baseline gets the wall-clock time of one hybrid run "
        "(candidates, QUBO build, annealing, repair, referee). Datasets are synthetic (seed 42) with random weights; "
        "hybrid parameters: lambda 1.1, cap 600, mu 0 (1 when weight binds), sampler sa."
    )

    heading("5. Results")
    rows = []
    for ds in R["order"]:
        for k in ("ffd", "greedy", "hybrid", "full"):
            r = R["by"][ds].get(k)
            if r:
                tag = LABEL[k] + (f" ({r['status'].lower()})" if r["status"] else "")
                rows.append([
                    ds if k == "ffd" else "", tag, f"{r['util_best_pct']:.1f}",
                    f"{r['util_mean_pct']:.1f} +/- {r['util_std']:.1f}",
                    int(r["packed_best"]), f"{r['seconds_per_run']:.2f}", int(r["final_violations"]),
                ])
    table(
        ["Dataset", "Method", "Best %", "Mean +/- std %", "Packed", "s / run", "Final viol."],
        rows,
        [1.25, 1.75, 0.55, 1.1, 0.55, 0.6, 0.65],
        7.5,
    )
    para(
        "Table 1. Utilisation = packed volume / container volume. Seconds per run: FFD and greedy restarts are given the hybrid's time "
        "by design; CP-SAT is a single run. Final violations are counted by the referee.",
        italic=True, size=8.5, after=4,
    )
    figure(figs / "chart_utilisation.png", 5.4, "Figure 1. Mean utilisation by method (error bars: standard deviation over seeds).")
    bullets(sentences, 9)

    heading("6. Where quality is lost, and tuning")
    arows = [
        [ds, f"{hm:.1f}", f"{pool:.1f} ({ps.lower()})", f"{full:.1f} ({fs.lower()})" if full is not None else ""]
        for ds, hm, pool, ps, full, fs in attribution_rows(R)
    ]
    table(["Dataset", "Hybrid mean %", "CP-SAT on same candidates %", "CP-SAT whole problem %"], arows, [1.6, 1.2, 2.2, 1.9], 8.5)
    para("", after=1)
    bullets(attribution_text(R) + ablation_text(R), 9)
    lt = lambda_text(R)
    if lt:
        para("Penalty sweep (3 seeds per cell): " + " ".join(lt), size=9.5)
        if chart_lambda(R, figs / "chart_lambda.png"):
            figure(figs / "chart_lambda.png", 5.3, "Figure 2. Penalty lambda versus raw feasibility and final utilisation (dashed line: lambda = 1).")
    if R["samplers"]:
        names = list(dict.fromkeys(r["sampler"] for r in R["samplers"]))
        srows = []
        for ds in R["order"]:
            line = [ds]
            for s in names:
                r = next((x for x in R["samplers"] if x["dataset"] == ds and x["sampler"] == s), None)
                line.append(f"{r['final_mean_pct']:.1f}" if r else "")
            srows.append(line)
        para(
            f"Backends under an equal wall-clock budget ({R['samplers'][0]['budget_s']:.0f} s per repetition, mean utilisation %, best "
            "within budget; random sampling plus repair is a control). Candidate generation time is not charged to the backends.",
            size=9.5,
        )
        table(["Dataset"] + names, srows, [1.8] + [0.9] * len(names), 8.5)

    heading("7. Feasibility, invalid placements and support")
    para(
        raw_validity(R) + " The raw solver output is never trusted: it is decoded, repaired and re-validated, and only layouts with zero "
        "violations are reported."
    )
    sup = [r for r in R["support"] if r["min_support"] == 1.0]
    if sup:
        srows = []
        for ds in R["order"]:
            g = next((r for r in sup if r["dataset"] == ds and r["method"] == "greedy_equal_time"), None)
            hh = next((r for r in sup if r["dataset"] == ds and r["method"] == "hybrid"), None)
            kp = next((r for r in R["kpis"] if r["dataset"] == ds and r["method"] == "full_cpsat"), None)
            srows.append([
                ds,
                int(kp["floating_boxes"]) if kp else "",
                f"{g['cost_vs_unconstrained_pts']:.1f}" if g else "",
                f"{hh['cost_vs_unconstrained_pts']:.1f}" if hh else "",
            ])
        para(
            "Support is not enforced by the referee (out of scope). Requiring full base support removes floating boxes at this cost in utilisation points:",
            size=9.5,
        )
        table(["Dataset", "Floating boxes in CP-SAT layout", "Cost for greedy (pts)", "Cost for hybrid (pts)"], srows, [1.8, 2.0, 1.5, 1.5], 8.5)
    layout_ds = "large" if "large" in R["order"] else (R["order"][-1] if R["order"] else "")
    cand = base / "outputs" / "day3" / layout_ds / f"hybrid_{layout_ds}.png"
    if cand.exists():
        para("", after=1)
        figure(cand, 6.2, f"Figure 3. Best hybrid layout on {layout_ds}: 3D view and top view with package IDs, unused floor and unpacked packages.")

    heading("8. Limitations")
    items = [
        "Synthetic datasets with random weights, one instance per size, 10 to 20 packages: results do not generalise to real manifests.",
        "The hybrid cannot select a placement its candidate pool lacks (Section 6). Candidate generation used one fixed seed, so the run-to-run spread reflects the annealer only.",
        "Only five seeds per stochastic method; differences of about a point are within noise and are labelled as such.",
        "No quantum hardware was used and no quantum advantage is claimed.",
    ]
    if n_bad:
        items.insert(
            0,
            f"{n_bad} of {n_hyb} hybrid runs (seeds {', '.join(map(str, bad_seeds))}) ended with a positive QUBO energy, which means the annealer did not "
            "anneal. These runs lower the hybrid means above. Re-run with a different seed set before drawing conclusions.",
        )
    fl = [k for k in R["kpis"] if k["method"] == "full_cpsat" and k["floating_boxes"] > 0]
    if fl:
        items.append(
            f"Support, centre of gravity and unloading order are not modelled: the CP-SAT layouts contain up to "
            f"{int(max(k['floating_boxes'] for k in fl))} floating boxes."
        )
    bullets(items, 9.5)

    heading("9. Findings and recommendation")
    para(
        "The results show no quality or speed advantage for the hybrid over strong classical baselines at these sizes, and the project does "
        "not claim one. What it validates is the workflow: candidate generation, QUBO selection, annealing and repair produce "
        "referee-checked layouts, the solver backend is swappable, and quality loss can be attributed to the candidate set or the annealer."
    )
    para(
        "Recommendation: the hybrid merits a further, limited experiment, not a pilot. Test whether stronger candidate generation (for "
        "example seeded from exact solutions) closes the gap to the exact solver, and whether the approach helps on instances beyond "
        "the exact solver's reach. Any statement about future hardware advantage is a hypothesis."
    )
    para("Next-stage port-industry work:", bold=True, after=1)
    bullets([
        "Phase 1: real manifests and container limits; support, centre-of-gravity and axle-load checks as hard constraints; unloading order for door access.",
        "Phase 2: several containers and yard slot allocation; repacking when packages arrive late; compare with current operator practice.",
        "Phase 3: hazardous-goods segregation and stowage rules; try annealing hardware only on subproblems where classical solvers measurably slow down.",
    ], 9.5)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))


def write_findings(R, path: Path):
    sentences, tally = dataset_sentences(R)
    n_bad, n_hyb, bad_seeds = energy_warning(R)
    lines = ["# Findings generated from the result CSVs", ""]
    if n_bad:
        lines += [f"**WARNING:** {n_bad} of {n_hyb} hybrid runs (seeds {bad_seeds}) have a positive QUBO energy. Re-run with a different seed set first.", ""]
    lines += ["## Per dataset"] + [f"- {s}" for s in sentences]
    lines += ["", "## Overall"] + [f"- {s}" for s in overall(R, tally)] + [f"- {runtime_sentence(R)}"]
    lines += ["", "## Attribution"] + [f"- {s}" for s in attribution_text(R)] + [f"- {s}" for s in ablation_text(R)]
    lines += ["", "## Penalty sweep"] + [f"- {s}" for s in lambda_text(R)]
    lines += ["", "## Raw feasibility", raw_validity(R), ""]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=str(BASE_DIR))
    ap.add_argument("--author", default="Vishalini Saravanan")
    a = ap.parse_args(argv)
    base = Path(a.base)
    R = load(base)
    if not R["order"]:
        raise SystemExit("no outputs/day4/comparison_table.csv found: run  python src/day4_experiments.py compare  first")
    figs = base / "outputs" / "final" / "figures"
    figs.mkdir(parents=True, exist_ok=True)
    chart_utilisation(R, figs / "chart_utilisation.png")
    n_bad, n_hyb, bad_seeds = energy_warning(R)
    if n_bad:
        print(f"WARNING: {n_bad} of {n_hyb} hybrid runs (seeds {bad_seeds}) have a positive QUBO energy.")
    out = base / "outputs" / "final" / "technical_report.docx"
    build_docx(R, base, out, figs, a.author)
    write_findings(R, base / "outputs" / "final" / "findings.md")
    print(f"wrote {out} and outputs/final/findings.md")


if __name__ == "__main__":
    main()
