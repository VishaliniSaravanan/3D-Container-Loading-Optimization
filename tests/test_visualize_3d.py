"""Run with:  pytest -q"""
from day1_referee import CONTAINER_CM, Package, Placement
from visualize_3d import (
    cuboid_mesh,
    layout_summary,
    save_interactive_html,
    save_multi_angle_pngs,
    wireframe_segments,
)


def test_cuboid_mesh_and_wireframe_geometry():
    vx, vy, vz, ti, tj, tk = cuboid_mesh(1, 2, 3, 4, 5, 6)
    assert len(vx) == len(vy) == len(vz) == 8
    assert len(ti) == len(tj) == len(tk) == 12
    ex, ey, ez = wireframe_segments(1, 2, 3, 4, 5, 6)
    # 12 edges × (2 endpoints + 1 None separator) = 36 entries
    assert len(ex) == len(ey) == len(ez) == 36


def test_layout_summary_reports_unpacked_and_floating():
    pkgs = [
        Package(1, 5, 5, 5, 10, False),
        Package(2, 5, 5, 5, 12, False),
        Package(3, 5, 5, 5, 8, False),
    ]
    placed = [
        Placement(1, 0, 0, 0, 5, 5, 5),
        Placement(3, 0, 0, 6, 5, 5, 5),  # floating above pid 1
    ]
    info = layout_summary(placed, pkgs, container=(10, 10, 20), payload_kg=50)
    assert info["valid"]
    assert info["packed_count"] == 2
    assert info["unpacked_pids"] == [2]
    assert info["total_weight_kg"] == 18
    assert info["floating_pids"] == [3]


def test_save_multi_angle_pngs(tmp_path):
    pkgs = [Package(1, 100, 100, 100, 200, False), Package(2, 100, 100, 100, 200, False)]
    placed = [Placement(1, 0, 0, 0, 100, 100, 100)]
    paths = save_multi_angle_pngs(
        placed, pkgs, CONTAINER_CM, payload_kg=1000, out_dir=tmp_path, stem="sample"
    )
    assert len(paths) == 3
    for p in paths:
        assert p.exists() and p.stat().st_size > 0


def test_save_interactive_html_is_self_contained(tmp_path):
    pkgs = [Package(1, 100, 100, 100, 200, False), Package(2, 100, 100, 100, 200, False)]
    placed = [Placement(1, 0, 0, 0, 100, 100, 100)]
    out = save_interactive_html(
        placed, pkgs, CONTAINER_CM, payload_kg=1000, out_html=tmp_path / "demo.html"
    )
    assert out.exists() and out.stat().st_size > 100_000
    html = out.read_text(encoding="utf-8")
    assert "Unpacked PIDs" in html
    assert "#1" in html
