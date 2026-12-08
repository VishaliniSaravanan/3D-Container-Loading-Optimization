"""Run with:  pytest -q"""
import pytest
from day1_referee import (
    CONTAINER_CM,
    Package,
    Placement,
    container_volume,
    draw,
    load_dataset,
    load_dataset_json,
    make_dataset,
    save_dataset,
    score,
)
from day2_strong_baseline import (
    ORDERS,
    RULES,
    candidate_points,
    greedy_pack,
    make_large_dataset,
    run_restarts,
    run_single,
    unsupported,
    volume_upper_bound,
)


def test_two_cubes_fit_in_tight_container():
    pk = [Package(1, 5, 5, 5, 1, False), Package(2, 5, 5, 5, 1, False)]
    placed = greedy_pack(pk, (10, 5, 5), 100)
    assert len(placed) == 2
    assert score(placed, pk, (10, 5, 5), 100)["valid"]


def test_oversized_box_is_skipped_and_loop_continues():
    pk = [
        Package(1, 50, 50, 50, 1, False),   # cannot fit in a 10 cube
        Package(2, 5, 5, 5, 1, False),
    ]
    placed = greedy_pack(pk, (10, 10, 10), 100)
    assert [p.pid for p in placed] == [2]


def test_payload_is_respected_and_loop_continues():
    pk = [
        Package(1, 4, 4, 4, 90, False),
        Package(2, 4, 4, 4, 90, False),
        Package(3, 2, 2, 2, 5, False),
    ]
    placed = greedy_pack(pk, (10, 10, 10), 100)
    assert sorted(p.pid for p in placed) == [1, 3]


def test_candidate_points_contains_origin_and_three_per_box():
    assert candidate_points([], (10, 10, 10)) == [(0, 0, 0)]
    pts = candidate_points([Placement(1, 0, 0, 0, 3, 4, 5)], (10, 10, 10))
    assert set(pts) == {(0, 0, 0), (3, 0, 0), (0, 4, 0), (0, 0, 5)}
    assert pts == sorted(pts, key=lambda q: (q[2], q[1], q[0]))


def test_points_outside_container_are_dropped():
    pts = candidate_points([Placement(1, 0, 0, 0, 10, 10, 10)], (10, 10, 10))
    assert pts == [(0, 0, 0)]


@pytest.mark.parametrize("rule", list(RULES))
@pytest.mark.parametrize("order", list(ORDERS))
def test_every_rule_and_order_is_valid_on_both_datasets(rule, order):
    for pk, payload in (make_dataset(seed=42), make_large_dataset(seed=42)):
        r = run_single(pk, CONTAINER_CM, payload, order, rule)   # asserts validity inside
        assert r["res"]["valid"]


def test_greedy_is_deterministic():
    pk, payload = make_dataset(seed=42)
    order = sorted(pk, key=ORDERS["volume"])
    assert greedy_pack(order, CONTAINER_CM, payload) == greedy_pack(order, CONTAINER_CM, payload)


def test_restarts_reproducible_with_seed_and_valid():
    pk, payload = make_dataset(seed=42)
    a = run_restarts(pk, CONTAINER_CM, payload, n=60, seed=5)
    b = run_restarts(pk, CONTAINER_CM, payload, n=60, seed=5)
    assert a["placed"] == b["placed"] and a["mean_vol"] == b["mean_vol"]
    assert a["res"]["valid"]
    assert a["res"]["packed_volume_cm3"] <= container_volume()


def test_bound_is_at_least_any_packing():
    pk, payload = make_dataset(seed=42)
    ub = volume_upper_bound(pk, container_volume(), payload)
    best = run_restarts(pk, CONTAINER_CM, payload, n=100, seed=1)["res"]["packed_volume_cm3"]
    assert best <= ub <= container_volume()


def test_large_dataset_constraints_and_roundtrip(tmp_path):
    a, pa = make_large_dataset(seed=42)
    b, pb = make_large_dataset(seed=42)
    assert a == b and pa == pb
    assert len(a) == 20
    for p in a:
        assert 70 <= p.l <= 180 and 70 <= p.w <= 180 and 70 <= p.h <= 180
    ratio = sum(p.volume for p in a) / container_volume()
    assert 1.10 <= ratio <= 1.30
    save_dataset(a, pa, CONTAINER_CM, tmp_path)
    a2, cont2, pa2 = load_dataset(tmp_path)
    a3, cont3, pa3 = load_dataset_json(tmp_path)
    assert a2 == a3 == a and cont2 == cont3 == CONTAINER_CM and pa2 == pa3 == pa


def test_unsupported_detects_floating_box_and_accepts_supported_one():
    base = Placement(1, 0, 0, 0, 5, 5, 5)
    floating = Placement(2, 0, 0, 5, 5, 8, 2)    # hangs over the edge of the base
    supported = Placement(3, 0, 0, 5, 5, 5, 2)
    assert unsupported([base, floating]) == [2]
    assert unsupported([base, supported]) == []
    assert unsupported([Placement(4, 3, 3, 4, 2, 2, 2)]) == [4]   # nothing below at all


def test_draw_best_layout_creates_png(tmp_path):
    pk, payload = make_dataset(seed=42)
    r = run_single(pk, CONTAINER_CM, payload, "volume", "first_feasible")
    out = tmp_path / "day2_best.png"
    draw(r["placed"], CONTAINER_CM, str(out))
    assert out.exists() and out.stat().st_size > 0
