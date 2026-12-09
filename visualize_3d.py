"""
3D Visualisation for container loading layouts (Deliverables D3, D5, D6).

Produces:
  1. Standalone offline interactive Plotly HTML (rotate/zoom/pan, hover tooltips,
     package ID labels, utilisation %, and unpacked package IDs) for D6 / demos.
  2. Multi-angle static PNG figures for D5 PDF reports.

Run:  python visualize_3d.py
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from day1_referee import CONTAINER_CM, Package, Placement, draw, score
from day2_strong_baseline import BASE_DIR, get_datasets, run_restarts, unsupported

PALETTE = [
    "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
    "#8c564b", "#e377c2", "#17becf", "#bcbd22", "#393b79",
    "#637939", "#8c6d31", "#843c39", "#7b4173", "#3182bd",
    "#e6550d", "#31a354", "#756bb1", "#636363", "#6baed6",
]

DEFAULT_ANGLES: tuple[tuple[str, float, float], ...] = (
    ("front_iso", 24, -58),
    ("rear_iso", 24, 122),
    ("top_side", 48, -25),
)

_QUAD_FACES = (
    (0, 1, 2, 3),  # bottom
    (4, 5, 6, 7),  # top
    (0, 1, 5, 4),  # front
    (2, 3, 7, 6),  # back
    (1, 2, 6, 5),  # right
    (0, 3, 7, 4),  # left
)

_EDGES = (
    (0, 1), (1, 2), (2, 3), (3, 0),
    (4, 5), (5, 6), (6, 7), (7, 4),
    (0, 4), (1, 5), (2, 6), (3, 7),
)


def _vertices(x: int, y: int, z: int, l: int, w: int, h: int) -> list[tuple[int, int, int]]:
    return [
        (x, y, z),
        (x + l, y, z),
        (x + l, y + w, z),
        (x, y + w, z),
        (x, y, z + h),
        (x + l, y, z + h),
        (x + l, y + w, z + h),
        (x, y + w, z + h),
    ]


def cuboid_mesh(x: int, y: int, z: int, l: int, w: int, h: int) -> tuple[list[int], list[int], list[int], list[int], list[int], list[int]]:
    """Return (vx, vy, vz, ti, tj, tk) triangle mesh for an axis-aligned cuboid."""
    verts = _vertices(x, y, z, l, w, h)
    vx = [v[0] for v in verts]
    vy = [v[1] for v in verts]
    vz = [v[2] for v in verts]
    ti, tj, tk = [], [], []
    for a, b, c, d in _QUAD_FACES:
        ti.extend([a, a])
        tj.extend([b, c])
        tk.extend([c, d])
    return vx, vy, vz, ti, tj, tk


def wireframe_segments(x: int, y: int, z: int, l: int, w: int, h: int) -> tuple[list[int | None], list[int | None], list[int | None]]:
    """Return disconnected line coordinates (with None breaks) for cuboid edges."""
    verts = _vertices(x, y, z, l, w, h)
    ex: list[int | None] = []
    ey: list[int | None] = []
    ez: list[int | None] = []
    for a, b in _EDGES:
        ex.extend([verts[a][0], verts[b][0], None])
        ey.extend([verts[a][1], verts[b][1], None])
        ez.extend([verts[a][2], verts[b][2], None])
    return ex, ey, ez


def layout_summary(
    placements: list[Placement],
    packages: list[Package],
    container: tuple[int, int, int] = CONTAINER_CM,
    payload_kg: int | None = None,
) -> dict:
    """Compute validated metrics, unpacked pids, weight, and floating pids."""
    res = score(placements, packages, container, payload_kg)
    by_id = {p.pid: p for p in packages}
    packed_ids = {p.pid for p in placements}
    unpacked_pids = sorted(p.pid for p in packages if p.pid not in packed_ids)
    total_weight_kg = sum(by_id[pid].weight_kg for pid in packed_ids if pid in by_id)
    floating_pids = sorted(unsupported(placements)) if res["valid"] else []
    return {
        **res,
        "total_packages": len(packages),
        "unpacked_pids": unpacked_pids,
        "total_weight_kg": total_weight_kg,
        "payload_kg": payload_kg,
        "floating_pids": floating_pids,
    }


def build_plotly_figure(
    placements: list[Placement],
    packages: list[Package],
    container: tuple[int, int, int] = CONTAINER_CM,
    payload_kg: int | None = None,
    title_prefix: str = "3D Container Loading",
):
    """Build an interactive Plotly Figure with wireframe container, solid boxes,
    PID labels, hover details, utilisation %, and unpacked package IDs."""
    import plotly.graph_objects as go

    info = layout_summary(placements, packages, container, payload_kg)
    by_id = {p.pid: p for p in packages}
    floating_set = set(info["floating_pids"])
    fig = go.Figure()

    # Faint container wireframe so empty volume is clearly visible
    cx, cy, cz = wireframe_segments(0, 0, 0, *container)
    fig.add_trace(
        go.Scatter3d(
            x=cx,
            y=cy,
            z=cz,
            mode="lines",
            line=dict(color="rgba(40, 40, 40, 0.45)", width=3),
            name=f"Container ({container[0]}×{container[1]}×{container[2]} cm)",
            hoverinfo="skip",
        )
    )

    label_x, label_y, label_z, label_txt = [], [], [], []
    edge_x: list[int | None] = []
    edge_y: list[int | None] = []
    edge_z: list[int | None] = []

    for p in placements:
        color = PALETTE[(p.pid - 1) % len(PALETTE)]
        vx, vy, vz, ti, tj, tk = cuboid_mesh(p.x, p.y, p.z, p.l, p.w, p.h)
        pkg = by_id.get(p.pid)
        wt_str = f"{pkg.weight_kg} kg" if pkg else "n/a"
        support_str = "OVERHANGING (<100% base support)" if p.pid in floating_set else "Supported"
        hover_text = (
            f"<b>Package #{p.pid}</b><br>"
            f"Corner: ({p.x}, {p.y}, {p.z}) cm<br>"
            f"Placed size: {p.l} × {p.w} × {p.h} cm<br>"
            f"Volume: {p.volume:,} cm³<br>"
            f"Weight: {wt_str}<br>"
            f"Support: {support_str}"
        )
        fig.add_trace(
            go.Mesh3d(
                x=vx,
                y=vy,
                z=vz,
                i=ti,
                j=tj,
                k=tk,
                color=color,
                opacity=0.82,
                flatshading=True,
                name=f"#{p.pid} ({p.l}×{p.w}×{p.h})",
                hovertext=hover_text,
                hoverinfo="text",
                showlegend=True,
            )
        )

        bx, by, bz = wireframe_segments(p.x, p.y, p.z, p.l, p.w, p.h)
        edge_x.extend(bx)
        edge_y.extend(by)
        edge_z.extend(bz)

        label_x.append(p.x + p.l / 2)
        label_y.append(p.y + p.w / 2)
        label_z.append(p.z + p.h / 2)
        label_txt.append(f"#{p.pid}")

    if edge_x:
        fig.add_trace(
            go.Scatter3d(
                x=edge_x,
                y=edge_y,
                z=edge_z,
                mode="lines",
                line=dict(color="rgba(15, 15, 15, 0.7)", width=2),
                name="Box edges",
                hoverinfo="skip",
            )
        )

    if label_txt:
        fig.add_trace(
            go.Scatter3d(
                x=label_x,
                y=label_y,
                z=label_z,
                mode="text",
                text=label_txt,
                textfont=dict(size=12, color="#111111"),
                name="Package IDs",
                hoverinfo="skip",
            )
        )

    unpacked_str = ", ".join(str(pid) for pid in info["unpacked_pids"]) or "None"
    wt_summary = (
        f"{info['total_weight_kg']:,} / {payload_kg:,} kg"
        if payload_kg is not None
        else f"{info['total_weight_kg']:,} kg"
    )
    subtitle = (
        f"Utilisation: <b>{info['utilisation_pct']:.2f}%</b> | "
        f"Packed: <b>{info['packed_count']}/{info['total_packages']}</b> | "
        f"Weight: <b>{wt_summary}</b> | "
        f"Valid: <b>{info['valid']}</b> | "
        f"Unpacked PIDs: <b>[{unpacked_str}]</b>"
    )

    fig.update_layout(
        title=dict(
            text=f"{title_prefix}<br><sup>{subtitle}</sup>",
            x=0.02,
            xanchor="left",
        ),
        scene=dict(
            aspectmode="data",
            xaxis=dict(range=[0, container[0]], title="x — Length (cm)"),
            yaxis=dict(range=[0, container[1]], title="y — Width (cm)"),
            zaxis=dict(range=[0, container[2]], title="z — Height (cm)"),
            camera=dict(eye=dict(x=1.45, y=-1.55, z=0.95)),
        ),
        legend=dict(itemsizing="constant"),
        margin=dict(l=10, r=10, t=75, b=10),
    )
    return fig


def save_interactive_html(
    placements: list[Placement],
    packages: list[Package],
    container: tuple[int, int, int] = CONTAINER_CM,
    payload_kg: int | None = None,
    out_html: str | Path = "container_3d.html",
    title_prefix: str = "3D Container Loading",
) -> Path:
    """Save a self-contained offline Plotly HTML file (no server needed)."""
    fig = build_plotly_figure(placements, packages, container, payload_kg, title_prefix)
    out = Path(out_html)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(out), include_plotlyjs=True, full_html=True)
    return out


def save_multi_angle_pngs(
    placements: list[Placement],
    packages: list[Package],
    container: tuple[int, int, int] = CONTAINER_CM,
    payload_kg: int | None = None,
    out_dir: str | Path = BASE_DIR,
    stem: str = "layout",
    angles: tuple[tuple[str, float, float], ...] = DEFAULT_ANGLES,
    title_prefix: str = "3D Container Loading",
) -> list[Path]:
    """Save static PNG snapshots from multiple camera angles for PDF reports (D5)."""
    info = layout_summary(placements, packages, container, payload_kg)
    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for tag, elev, azim in angles:
        p = folder / f"{stem}_{tag}.png"
        draw(
            placements,
            container,
            str(p),
            elev=elev,
            azim=azim,
            title=title_prefix,
            unpacked=info["unpacked_pids"],
        )
        paths.append(p)
    return paths


def _load_or_run_best(name: str, packages: list[Package], container: tuple[int, int, int], payload: int) -> list[Placement]:
    for candidate in (
        BASE_DIR / "outputs" / "day2" / "greedy" / name / f"day2_restart_best_{name}.json",
        BASE_DIR / "outputs" / "day2" / f"day2_restart_best_{name}.json",
        BASE_DIR / f"day2_restart_best_{name}.json",
    ):
        if candidate.exists():
            raw = json.loads(candidate.read_text())
            return [Placement(**item) for item in raw]
    return run_restarts(packages, container, payload, n=2000, seed=42, rule="first_feasible")["placed"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="Export HTML/PNGs for all 4 sets in datasets/ if built")
    args = ap.parse_args()
    for name, (packages, container, payload) in get_datasets(BASE_DIR, use_suite=args.all).items():
        ds_dir = BASE_DIR / "outputs" / "day2" / "greedy" / name
        ds_dir.mkdir(parents=True, exist_ok=True)
        placements = _load_or_run_best(name, packages, container, payload)
        label = f"Day 2 Best Baseline — {name.capitalize()} Dataset"
        html_path = save_interactive_html(
            placements,
            packages,
            container,
            payload,
            out_html=ds_dir / f"day2_best_{name}.html",
            title_prefix=label,
        )
        pngs = save_multi_angle_pngs(
            placements,
            packages,
            container,
            payload,
            out_dir=ds_dir,
            stem=f"day2_best_{name}",
            title_prefix=label,
        )
        print(f"[{name}] wrote outputs/day2/greedy/{name}/{html_path.name} and {[p.name for p in pngs]}")


if __name__ == "__main__":
    main()
