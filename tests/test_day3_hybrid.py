"""Tests for the Day 3/4 hybrid QUBO pipeline, split penalties, slack mode, 5-seed baseline, and support."""
import itertools
import random

import dimod
import pytest

from day1_referee import CONTAINER_CM, Package, make_dataset, overlaps, score, validate
from day2_strong_baseline import ORDERS, greedy_pack, unsupported
from day3_hybrid import (
    SAMPLERS,
    Candidate,
    build_qubo,
    conflict_pairs,
    exact_over_candidates,
    ffd_baseline,
    generate_candidates,
    greedy_equal_time_multi,
    make_sampler,
    repair,
    slack_coefficients,
    solve_qubo,
    weight_is_binding,
)
from timing import StageTimer

CONT = (10, 5, 5)


def tiny():
    """Container 10x5x5, two 5x5x5 boxes; candidates at x=0 and x=5 for each package."""
    pk = [Package(1, 5, 5, 5, 1, False), Package(2, 5, 5, 5, 1, False)]
    cands = [Candidate(pid, 5, 5, 5, x, 0, 0) for pid in (1, 2) for x in (0, 5)]
    return pk, cands


def energy(bqm, ones, n=4):
    return bqm.energy({k: int(k in ones) for k in range(n)})


def test_two_penalty_weights_are_separate():
    pk, cands = tiny()
    bqm, info = build_qubo(cands, pk, None, lam_assign=2.0, lam_overlap=3.0)
    assert bqm.get_quadratic(0, 1) == 2.0
    assert bqm.get_quadratic(2, 3) == 2.0
    assert bqm.get_quadratic(0, 2) == 3.0
    assert bqm.get_quadratic(1, 3) == 3.0
    assert info["n_same_package_pairs"] == 2 and info["n_overlap_pairs"] == 2


def test_energy_ordering_valid_below_duplicate_and_overlap():
    pk, cands = tiny()
    bqm, _ = build_qubo(cands, pk, None, lam_assign=1.1, lam_overlap=1.1)
    valid = energy(bqm, {0, 3})
    single = energy(bqm, {0})
    duplicate = energy(bqm, {0, 1})
    overlap = energy(bqm, {0, 2})
    assert valid < single < 0
    assert valid < duplicate and valid < overlap
    assert single < duplicate and single < overlap


def test_exact_ground_state_equals_cpsat_candidate_optimum():
    pk, cands = tiny()
    bqm, _ = build_qubo(cands, pk, None, lam_assign=1.1, lam_overlap=1.1)
    best = dimod.ExactSolver().sample(bqm).first
    chosen = [cands[k] for k in range(4) if best.sample[k]]
    ex = exact_over_candidates(cands, pk, None, seconds=5)
    assert ex["status"] == "OPTIMAL" and ex["proven"]
    assert sum(c.volume for c in chosen) == sum(p.volume for p in ex["placed"]) == 250
    placed = [c.to_placement() for c in chosen]
    assert score(placed, pk, CONT, None)["utilisation_pct"] == pytest.approx(100.0)


def test_slack_coefficients_cover_range():
    for P in (1, 2, 5, 8, 37, 100):
        co = slack_coefficients(P)
        sums = {0}
        for c in co:
            sums |= {s + c for s in sums}
        assert sums == set(range(P + 1))


def test_slack_mode_ground_state_respects_payload():
    pk = [Package(i, 5, 5, 5, 4, False) for i in (1, 2, 3)]
    cands = [Candidate(pid, 5, 5, 5, x, 0, 0) for pid in (1, 2, 3) for x in (0, 5, 10)]
    bqm, info = build_qubo(
        cands, pk, payload=8, lam_assign=1.5, lam_overlap=1.5, weight_mode="slack", lam_weight=10.0
    )
    assert info["n_slack_bits"] >= 1
    best = dimod.ExactSolver().sample(bqm).first
    chosen = [k for k in range(len(cands)) if best.sample[k]]
    assert 4 * len(chosen) <= 8 and len(chosen) == 2


def test_repair_always_valid_on_random_samples():
    rng = random.Random(3)
    pk = [
        Package(i, rng.randint(1, 4), rng.randint(1, 4), rng.randint(1, 4), rng.randint(1, 9), True)
        for i in range(1, 9)
    ]
    container, payload = (8, 6, 5), 20
    cands, _ = generate_candidates(pk, container, payload, top_k=5, n_random=50, cap=120)
    for _ in range(25):
        sample = {k: int(rng.random() < 0.1) for k in range(len(cands))}
        rep = repair(sample, cands, pk, container, payload)
        assert validate(rep["placed"], pk, container, payload) == []
        assert score(rep["placed"], pk, container, payload)["valid"]
        assert rep["post"]["packed_volume_cm3"] >= rep["pre"]["packed_volume_cm3"]


def test_fixed_seed_is_deterministic():
    pk, cands = tiny()
    bqm, _ = build_qubo(cands, pk, None, lam_assign=1.1, lam_overlap=1.1)
    a = solve_qubo(bqm, [7], reads=10, sweeps=100)[0]
    b = solve_qubo(bqm, [7], reads=10, sweeps=100)[0]
    assert a["energy"] == b["energy"] and a["sample"] == b["sample"]


def test_greedy_baseline_runs_five_seeds_and_is_valid():
    pk = [Package(i, 3, 2, 2, 1, True) for i in range(1, 7)]
    runs = greedy_equal_time_multi(pk, (6, 4, 4), None, budget=0.02, seeds=range(1, 6))
    assert [r["seed"] for r in runs] == [1, 2, 3, 4, 5]
    assert all(r["res"]["valid"] and r["iters"] >= 1 for r in runs)


def test_no_run_has_positive_energy():
    pk, payload = make_dataset(seed=42)
    cands, _ = generate_candidates(pk, CONTAINER_CM, payload, top_k=6, n_random=100, cap=150)
    bqm, _ = build_qubo(cands, pk, payload, lam_assign=1.1, lam_overlap=1.1, mu=0.0)
    runs = solve_qubo(bqm, range(1, 6), reads=20, sweeps=200, sampler_name="sa")
    assert all(r["energy"] < 0 for r in runs), [r["energy"] for r in runs]


def test_ffd_baseline_is_valid_and_deterministic():
    pk = [Package(i, 3, 2, 2, 1, True) for i in range(1, 7)]
    a = ffd_baseline(pk, (6, 4, 4), None)
    b = ffd_baseline(pk, (6, 4, 4), None)
    assert a["res"]["valid"] and a["res"]["packed_volume_cm3"] == b["res"]["packed_volume_cm3"]


def test_conflict_pairs_disjoint_and_match_slow_check():
    pk, cands = tiny()
    same, overlap = conflict_pairs(cands)
    s = {tuple(map(int, p)) for p in same}
    o = {tuple(map(int, p)) for p in overlap}
    assert s == {(0, 1), (2, 3)} and o == {(0, 2), (1, 3)} and not (s & o)

    pk2, _ = make_dataset(seed=42)
    cands2, _ = generate_candidates(pk2, CONTAINER_CM, None, top_k=5, n_random=100, cap=150)
    same2, ov2 = conflict_pairs(cands2)
    slow_same = {(i, j) for i, j in itertools.combinations(range(len(cands2)), 2) if cands2[i].pid == cands2[j].pid}
    slow_ov = {
        (i, j) for i, j in itertools.combinations(range(len(cands2)), 2)
        if cands2[i].pid != cands2[j].pid and overlaps(cands2[i].to_placement(), cands2[j].to_placement())
    }
    assert {tuple(map(int, p)) for p in same2} == slow_same
    assert {tuple(map(int, p)) for p in ov2} == slow_ov


def test_stage_timer_reports_all_stages():
    t = StageTimer()
    for name in ("candidates", "qubo_build", "solver", "repair", "validate"):
        with t.stage(name):
            pass
    rep = t.report()
    for name in ("candidates", "qubo_build", "solver", "repair", "validate", "total_wall", "other"):
        assert name in rep


def test_support_aware_greedy_leaves_no_floating_boxes():
    rng = random.Random(5)
    pk = [Package(i, rng.randint(2, 5), rng.randint(2, 5), rng.randint(1, 4), 1, True) for i in range(1, 12)]
    cont = (8, 8, 12)
    for order in ("volume", "footprint"):
        pl = greedy_pack(sorted(pk, key=ORDERS[order]), cont, None, "first_feasible", min_support=1.0)
        assert score(pl, pk, cont, None)["valid"]
        assert unsupported(pl) == []


def test_default_min_support_zero_matches_original_greedy():
    rng = random.Random(6)
    pk = [Package(i, rng.randint(2, 5), rng.randint(2, 5), rng.randint(1, 4), 1, True) for i in range(1, 12)]
    cont = (8, 8, 12)
    a = greedy_pack(sorted(pk, key=ORDERS["volume"]), cont, None, "first_feasible")
    b = greedy_pack(sorted(pk, key=ORDERS["volume"]), cont, None, "first_feasible", min_support=0.0)
    assert a == b


def test_repair_with_support_threshold_leaves_no_floating_boxes():
    rng = random.Random(8)
    pk = [
        Package(i, rng.randint(2, 5), rng.randint(2, 5), rng.randint(1, 4), rng.randint(1, 5), True)
        for i in range(1, 11)
    ]
    cont = (8, 8, 12)
    cands, _ = generate_candidates(pk, cont, None, top_k=5, n_random=60, cap=150, min_support=1.0)
    for _ in range(15):
        sample = {k: int(rng.random() < 0.08) for k in range(len(cands))}
        rep = repair(sample, cands, pk, cont, None, min_support=1.0)
        assert score(rep["placed"], pk, cont, None)["valid"]
        assert unsupported(rep["placed"]) == []


def test_weight_binding_detection():
    pk, _ = make_dataset(seed=42)
    total = sum(p.weight_kg for p in pk)
    assert not weight_is_binding(pk, CONTAINER_CM, total)
    assert weight_is_binding(pk, CONTAINER_CM, int(0.2 * total))


@pytest.mark.parametrize("name", sorted(SAMPLERS))
def test_every_backend_runs_and_its_output_repairs_to_a_valid_layout(name):
    pk, payload = make_dataset(seed=42)
    cands, _ = generate_candidates(pk, CONTAINER_CM, payload, top_k=4, n_random=50, cap=80)
    bqm, _ = build_qubo(cands, pk, payload, lam_assign=1.1, lam_overlap=1.1, mu=0.0)
    runs = solve_qubo(bqm, range(2), reads=3, sweeps=30, sampler_name=name)
    assert len(runs) == 2 and all(len(r["sample"]) == len(cands) for r in runs)
    for r in runs:
        rep = repair(r["sample"], cands, pk, CONTAINER_CM, payload)
        assert score(rep["placed"], pk, CONTAINER_CM, payload)["valid"]


def test_any_dimod_sampler_object_can_be_passed_in():
    pk, payload = make_dataset(seed=42)
    cands, _ = generate_candidates(pk, CONTAINER_CM, payload, top_k=3, n_random=30, cap=40)
    bqm, _ = build_qubo(cands, pk, payload, lam_assign=1.1, lam_overlap=1.1, mu=0.0)
    runs = solve_qubo(bqm, range(1), reads=2, sweeps=10, sampler=dimod.RandomSampler())
    assert len(runs) == 1


def test_unknown_backend_name_is_rejected():
    with pytest.raises(ValueError):
        make_sampler("nope")
