"""
All-in-one Streamlit dashboard showcasing Day 1 to Day 4 outputs interactively.

Run locally:   streamlit run app.py
Deploy online: https://share.streamlit.io (entrypoint: app.py)
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from day1_referee import Placement, load_dataset_json, score  # noqa: E402
from visualize_3d import build_plotly_figure, layout_summary  # noqa: E402

DATASETS = ["small", "medium", "large", "large_weight_stress"]

st.set_page_config(
    page_title="3D Container Loading Optimization (Days 1–4)",
    page_icon="📦",
    layout="wide",
)


def read_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_placements(path: Path) -> list[Placement]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [Placement(**item) for item in raw]


@st.cache_data
def get_dataset(name: str):
    return load_dataset_json(BASE_DIR / "datasets" / name)


st.title("Hybrid 3D Container Loading: Classical Baselines vs. QUBO Search")
st.caption(
    "Vishalini Saravanan | Container: 590 x 235 x 239 cm (33,137,350 cm^3) | "
    "All-in-One Day 1–4 Interactive Explorer | 94 Pytest Checks Passed"
)

tab1, tab2, tab3, tab4 = st.tabs([
    "Day 1: Referee & Datasets",
    "Day 2: Classical & CP-SAT 3D",
    "Day 3: Hybrid QUBO 3D",
    "Day 4: Comparison & Diagnostics",
])

with tab1:
    st.subheader("Day 1 — Integer-Centimetre Referee, Scoring Rule & Test Data")
    st.info(
        "Any valid layout (0 boundary, overlap, rotation, or payload violations) beats any invalid layout. "
        "Valid layouts rank by (packed_volume_cm3, packed_count). Flat 90 deg (l <-> w) rotations are allowed "
        "when rotatable=True; height stays vertical."
    )

    col_d1_left, col_d1_right = st.columns([1.0, 1.15])
    with col_d1_left:
        ds_d1 = st.selectbox("Inspect dataset", DATASETS, index=1, key="d1_ds")
        packages_d1, container_d1, payload_d1 = get_dataset(ds_d1)
        total_vol_d1 = sum(p.volume for p in packages_d1)
        cvol = container_d1[0] * container_d1[1] * container_d1[2]
        m1, m2, m3 = st.columns(3)
        m1.metric("Packages", len(packages_d1))
        m2.metric("Volume Pressure", f"{100 * total_vol_d1 / cvol:.1f}%")
        m3.metric("Payload Cap", f"{payload_d1:,} kg")

        pkg_rows = [
            {
                "PID": p.pid,
                "L (cm)": p.l,
                "W (cm)": p.w,
                "H (cm)": p.h,
                "Volume (cm3)": f"{p.volume:,}",
                "Weight (kg)": p.weight_kg,
                "Rotatable": p.rotatable,
            }
            for p in packages_d1
        ]
        st.dataframe(pkg_rows, use_container_width=True, hide_index=True, height=455)

    with col_d1_right:
        st.markdown("**Coordinate & Flush-Face Check (`outputs/day1/eyeball.png`)**")
        eyeball = BASE_DIR / "outputs" / "day1" / "eyeball.png"
        if eyeball.exists():
            st.image(str(eyeball), use_container_width=True)
        st.caption(
            "Cross-checked fast interval rules against a 1 cm^3 voxel grid across 8 edge cases and "
            "8,000 random layouts with 0 disagreements."
        )

    st.divider()
    probe_pkgs = packages_d1[:2]
    st.markdown(
        f"**Interactive Referee Probe ({ds_d1}):** Placing Box #{probe_pkgs[0].pid} "
        f"({probe_pkgs[0].l}×{probe_pkgs[0].w}×{probe_pkgs[0].h} cm) and Box #{probe_pkgs[1].pid} "
        f"({probe_pkgs[1].l}×{probe_pkgs[1].w}×{probe_pkgs[1].h} cm) into `{container_d1}` cm."
    )
    pcol1, pcol2, pcol3 = st.columns(3)
    with pcol1:
        x1 = st.number_input(f"Box #{probe_pkgs[0].pid} x (cm)", 0, container_d1[0], 0, key=f"x1_{ds_d1}")
        y1 = st.number_input(f"Box #{probe_pkgs[0].pid} y (cm)", 0, container_d1[1], 0, key=f"y1_{ds_d1}")
        z1 = st.number_input(f"Box #{probe_pkgs[0].pid} z (cm)", 0, container_d1[2], 0, key=f"z1_{ds_d1}")
    with pcol2:
        fits_side_x = (probe_pkgs[0].l + probe_pkgs[1].l) <= container_d1[0]
        default_x2 = probe_pkgs[0].l if fits_side_x else 0
        default_y2 = 0 if fits_side_x else min(probe_pkgs[0].w, container_d1[1] - probe_pkgs[1].w)
        x2 = st.number_input(f"Box #{probe_pkgs[1].pid} x (cm)", 0, container_d1[0], default_x2, key=f"x2_{ds_d1}")
        y2 = st.number_input(f"Box #{probe_pkgs[1].pid} y (cm)", 0, container_d1[1], default_y2, key=f"y2_{ds_d1}")
        z2 = st.number_input(f"Box #{probe_pkgs[1].pid} z (cm)", 0, container_d1[2], 0, key=f"z2_{ds_d1}")
    with pcol3:
        probe_layout = [
            Placement(probe_pkgs[0].pid, x1, y1, z1, probe_pkgs[0].l, probe_pkgs[0].w, probe_pkgs[0].h),
            Placement(probe_pkgs[1].pid, x2, y2, z2, probe_pkgs[1].l, probe_pkgs[1].w, probe_pkgs[1].h),
        ]
        res_probe = score(probe_layout, packages_d1, container_d1, payload_d1)
        st.metric("Valid Layout?", "Yes" if res_probe["valid"] else "No")
        st.metric("Utilisation", f"{res_probe['utilisation_pct']:.2f}%")
        if res_probe["violations"]:
            st.error("\n".join(res_probe["violations"]))
        else:
            st.success("Zero violations reported by validate(). Lower Box #2 x to test overlap detection.")

with tab2:
    st.subheader("Day 2 — Candidate-Corner Greedy Restarts & Exact OR-Tools CP-SAT")
    c2_1, c2_2 = st.columns(2)
    with c2_1:
        ds_d2 = st.selectbox("Dataset", DATASETS, index=1, key="d2_ds")
    with c2_2:
        solver_d2 = st.selectbox(
            "Classical Method",
            ["Greedy Restarts (2,000 orders)", "OR-Tools CP-SAT Reference"],
            key="d2_solver",
        )

    packages_d2, container_d2, payload_d2 = get_dataset(ds_d2)
    if solver_d2.startswith("Greedy"):
        json_p = BASE_DIR / "outputs" / "day2" / "greedy" / ds_d2 / f"day2_restart_best_{ds_d2}.json"
        title_d2 = f"Day 2 Greedy Restarts — {ds_d2}"
    else:
        json_p = BASE_DIR / "outputs" / "day2" / "cpsat" / ds_d2 / f"day2_cpsat_{ds_d2}.json"
        title_d2 = f"Day 2 OR-Tools CP-SAT — {ds_d2}"

    if json_p.exists():
        pl_d2 = load_placements(json_p)
        info_d2 = layout_summary(pl_d2, packages_d2, container_d2, payload_d2)
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Utilisation", f"{info_d2['utilisation_pct']:.2f}%")
        k2.metric("Packed", f"{info_d2['packed_count']}/{info_d2['total_packages']}")
        k3.metric("Weight", f"{info_d2['total_weight_kg']:,} / {payload_d2:,} kg")
        k4.metric("Overhanging Boxes", len(info_d2["floating_pids"]))

        fig_d2 = build_plotly_figure(pl_d2, packages_d2, container_d2, payload_d2, title_prefix=title_d2)
        fig_d2.update_layout(height=580)
        st.plotly_chart(fig_d2, use_container_width=True, key="d2_chart")
    else:
        st.warning(f"Missing layout file: {json_p}")

    col_t2_a, col_t2_b = st.columns(2)
    with col_t2_a:
        st.markdown("**Day 2 Greedy Single-Pass vs. Restarts (`results_day2_strong.csv`)**")
        rows_g = [
            r for r in read_csv_rows(BASE_DIR / "outputs" / "day2" / "greedy" / "results_day2_strong.csv")
            if r["dataset"] == ds_d2
        ]
        st.dataframe(rows_g, use_container_width=True, hide_index=True)
    with col_t2_b:
        st.markdown("**Day 2 OR-Tools CP-SAT (`results_day2_cpsat.csv`)**")
        rows_c = read_csv_rows(BASE_DIR / "outputs" / "day2" / "cpsat" / "results_day2_cpsat.csv")
        st.dataframe(rows_c, use_container_width=True, hide_index=True)

with tab3:
    st.subheader("Day 3 — Sparse Hybrid QUBO + Mirror Candidates + Repair (Seeds 1–5)")
    st.markdown(
        "Each candidate `(pid, l, w, h, x, y, z)` uses one binary variable `x_k`. "
        "Sparse conflict edges enforce `lam_assign = lam_overlap = 1.1 > 1.0`, while linear weight pricing "
        "`mu` steers heavy cargo cleanly without dense quadratic slack bits."
    )

    ds_d3 = st.selectbox("Dataset", DATASETS, index=1, key="d3_ds")
    packages_d3, container_d3, payload_d3 = get_dataset(ds_d3)
    d3_rows = read_csv_rows(BASE_DIR / "outputs" / "day3" / "results_day3_hybrid.csv")
    row_d3 = next((r for r in d3_rows if r["dataset"] == ds_d3), None)

    json_d3 = BASE_DIR / "outputs" / "day3" / ds_d3 / f"layout_{ds_d3}.json"
    if row_d3:
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Hybrid Mean / Best", f"{float(row_d3['mean_final_pct']):.2f}% / {float(row_d3['best_final_pct']):.2f}%")
        m2.metric("Raw Valid Rate", f"{row_d3['raw_valid_pct']}%")
        m3.metric("Cand Pool CP-SAT", f"{float(row_d3['cpsat_over_candidates_pct']):.2f}% ({row_d3['cpsat_over_candidates_status']})")
        m4.metric("Equal-Time Greedy", f"{float(row_d3['greedy_equal_time_mean_pct']):.2f}%")
        m5.metric("Conflict Couplings", f"{int(row_d3['same_package_pairs']) + int(row_d3['overlap_pairs']):,}")

    if json_d3.exists():
        pl_d3 = load_placements(json_d3)
        fig_d3 = build_plotly_figure(
            pl_d3, packages_d3, container_d3, payload_d3, title_prefix=f"Day 3 Hybrid QUBO Best — {ds_d3}"
        )
        fig_d3.update_layout(height=580)
        st.plotly_chart(fig_d3, use_container_width=True, key="d3_chart")

    st.markdown("**All 4 Tiers (`outputs/day3/results_day3_hybrid.csv`)**")
    st.dataframe(d3_rows, use_container_width=True, hide_index=True)

with tab4:
    st.subheader("Day 4 — Controlled Comparison, Samplers, Sweeps & Physical Support Cost")
    sub_view = st.radio(
        "Section",
        [
            "Side-by-Side 3D Layouts & Comparison Table",
            "Samplers & Candidate Ablation",
            "Penalty Sweeps & Slack vs. Price",
            "Support Cost, KPIs & Bottlenecks",
        ],
        horizontal=True,
    )

    if sub_view == "Side-by-Side 3D Layouts & Comparison Table":
        ds_d4 = st.selectbox("Select Dataset for 3D Comparison", DATASETS, index=3, key="d4_ds")
        packages_d4, container_d4, payload_d4 = get_dataset(ds_d4)
        layouts_dir = BASE_DIR / "outputs" / "day4" / "layouts"
        c_g, c_h, c_c = st.columns(3)
        for col, meth, label in (
            (c_g, "greedy_restarts", "Greedy Restarts"),
            (c_h, "hybrid", "Hybrid QUBO (sa)"),
            (c_c, "full_cpsat", "Full OR-Tools CP-SAT"),
        ):
            fp = layouts_dir / f"{ds_d4}_{meth}.json"
            with col:
                if fp.exists():
                    pl = load_placements(fp)
                    info = layout_summary(pl, packages_d4, container_d4, payload_d4)
                    st.markdown(f"**{label}**: {info['utilisation_pct']:.2f}% ({info['packed_count']}/{info['total_packages']} pkd, float={len(info['floating_pids'])})")
                    fg = build_plotly_figure(pl, packages_d4, container_d4, payload_d4, title_prefix=label)
                    fg.update_layout(height=470, showlegend=False, title_font_size=13)
                    st.plotly_chart(fg, use_container_width=True, key=f"d4_chart_{ds_d4}_{meth}")

        st.markdown("**Controlled Benchmark Table (`outputs/day4/comparison_table.csv`)**")
        comp_rows = read_csv_rows(BASE_DIR / "outputs" / "day4" / "comparison_table.csv")
        st.dataframe(comp_rows, use_container_width=True, hide_index=True)
        bar_img = BASE_DIR / "outputs" / "day4" / "comparison_bar.png"
        if bar_img.exists():
            st.image(str(bar_img), use_container_width=True)

    elif sub_view == "Samplers & Candidate Ablation":
        st.markdown("**Equal 5.0 s QUBO Solver Time Comparison (`samplers.csv`, candidate generation excluded)**")
        st.dataframe(read_csv_rows(BASE_DIR / "outputs" / "day4" / "samplers.csv"), use_container_width=True, hide_index=True)
        samp_img = BASE_DIR / "outputs" / "day4" / "samplers.png"
        if samp_img.exists():
            st.image(str(samp_img), use_container_width=True)
        st.markdown("**Candidate-Pool Ablation (`ablation_candidates.csv`)**")
        st.dataframe(read_csv_rows(BASE_DIR / "outputs" / "day4" / "ablation_candidates.csv"), use_container_width=True, hide_index=True)

    elif sub_view == "Penalty Sweeps & Slack vs. Price":
        ds_sw = st.selectbox("Sweep Dataset", DATASETS, index=3, key="d4_sw")
        sw_mu = BASE_DIR / "outputs" / "day4" / f"sweep_lambda_mu_{ds_sw}.png"
        sw_sp = BASE_DIR / "outputs" / "day4" / f"sweep_split_{ds_sw}.png"
        if sw_mu.exists():
            st.image(str(sw_mu), caption=f"Penalty sweep vs mu ({ds_sw})", use_container_width=True)
        if sw_sp.exists():
            st.image(str(sw_sp), caption=f"Split penalty grid lam_assign vs lam_overlap ({ds_sw})", use_container_width=True)
        st.markdown("**Weight Mode Comparison on `large_weight_stress` (`sweep_weight_mode_large_weight_stress.csv`)**")
        st.dataframe(
            read_csv_rows(BASE_DIR / "outputs" / "day4" / "sweep_weight_mode_large_weight_stress.csv"),
            use_container_width=True,
            hide_index=True,
        )

    else:
        st.markdown("**Physical Base Support Cost (`support_cost.csv`, enforcing `min_support = 1.0`)**")
        st.dataframe(read_csv_rows(BASE_DIR / "outputs" / "day4" / "support_cost.csv"), use_container_width=True, hide_index=True)
        col_k, col_b = st.columns(2)
        with col_k:
            st.markdown("**Operational KPIs (`kpis.csv`)**")
            st.dataframe(read_csv_rows(BASE_DIR / "outputs" / "day4" / "kpis.csv"), use_container_width=True, hide_index=True)
        with col_b:
            st.markdown("**Unpacked Box Bottlenecks (`bottlenecks.csv`)**")
            st.dataframe(read_csv_rows(BASE_DIR / "outputs" / "day4" / "bottlenecks.csv"), use_container_width=True, hide_index=True)
