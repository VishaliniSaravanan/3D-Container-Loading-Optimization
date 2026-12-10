"""Tests for the sparse hybrid Day 3 QUBO prototype and modular sampler backends."""
import itertools
import random
from types import SimpleNamespace

import dimod
import pytest

from day1_referee import CONTAINER_CM, Package, Placement, make_dataset, overlaps, score, validate
from day3_hybrid import (
    SAMPLERS,
    Candidate,
    build_qubo,
    conflict_pairs,
    exact_over_candidates,
    generate_candidates,
    make_sampler,
    mirror_variants,
    repair,
    run_dataset,
    solve_qubo,
    weight_is_binding,
)


def tiny_instance(seed: int):
    """Build 3 packages with random floor candidates small enough for exhaustive search."""
    rng = random.Random(seed)
    C = (10, 10, 4)
    pk = [Package(i, rng.randint(3, 6), rng.randint(3, 6), rng.randint(2, 4), 10, False) for i in range(1, 4)]
    cands = []
    for p in pk:
        for _ in range(4):
            x, y = rng.randint(0, 10 - p.l), rng.randint(0, 10 - p.w)
            c = Candidate(p.pid, p.l, p.w, p.h, x, y, 0)
            if c not in cands:
                cands.append(c)
    return pk, C, cands


def best_feasible_volume(cands, pk, C) -> int:
    best = 0
    for r in range(len(cands) + 1):
        for sel in itertools.combinations(range(len(cands)), r):
            pl = [cands[k].to_placement() for k in sel]
            if not validate(pl, pk, C, None):
                best = max(best, sum(p.volume for p in pl))
    return best


@pytest.mark.parametrize("seed", range(12))
def test_qubo_ground_state_is_feasible_and_optimal(seed):
    pk, C, cands = tiny_instance(seed)
    bqm, _ = build_qubo(cands, pk, None, lam=1.1, mu=0.0)
    ground = dimod.ExactSolver().sample(bqm).first.sample
    chosen = [cands[k].to_placement() for k in range(len(cands)) if ground[k]]
    assert validate(chosen, pk, C, None) == []
    assert sum(p.volume for p in chosen) == best_feasible_volume(cands, pk, C)


def test_penalty_below_one_breaks_the_guarantee():
    a = Candidate(1, 5, 5, 5, 0, 0, 0)
    b = Candidate(2, 5, 5, 5, 2, 2, 0)
    pk = [Package(1, 5, 5, 5, 1, False), Package(2, 5, 5, 5, 1, False)]
    for lam, expect_valid in ((0.5, False), (1.1, True)):
        bqm, _ = build_qubo([a, b], pk, None, lam=lam)
        ground = dimod.ExactSolver().sample(bqm).first.sample
        pl = [c.to_placement() for k, c in enumerate([a, b]) if ground[k]]
        assert (validate(pl, pk, (20, 20, 20), None) == []) == expect_valid


def test_conflict_pairs_match_slow_pairwise_check():
    pk, _ = make_dataset(seed=42)
    cands, _ = generate_candidates(pk, CONTAINER_CM, None, top_k=5, n_random=100, cap=150)
    same, ov = conflict_pairs(cands)
    slow_same = {
        (i, j) for i, j in itertools.combinations(range(len(cands)), 2) if cands[i].pid == cands[j].pid
    }
    slow_ov = {
        (i, j)
        for i, j in itertools.combinations(range(len(cands)), 2)
        if cands[i].pid != cands[j].pid and overlaps(cands[i].to_placement(), cands[j].to_placement())
    }
    assert {tuple(map(int, p)) for p in same} == slow_same
    assert {tuple(map(int, p)) for p in ov} == slow_ov


def test_qubo_is_sparse_and_has_one_variable_per_candidate():
    pk, payload = make_dataset(seed=42)
    cands, _ = generate_candidates(pk, CONTAINER_CM, payload, top_k=5, n_random=100, cap=150)
    bqm, info = build_qubo(cands, pk, payload, lam=1.1, mu=1.0)
    assert len(bqm.variables) == len(cands)
    assert bqm.num_interactions == info["n_same_package_pairs"] + info["n_overlap_pairs"]


def test_candidates_are_individually_legal_deterministic_and_mirrors_valid():
    pk, payload = make_dataset(seed=42)
    a, _ = generate_candidates(pk, CONTAINER_CM, payload, top_k=6, n_random=200, cap=200)
    b, _ = generate_candidates(pk, CONTAINER_CM, payload, top_k=6, n_random=200, cap=200)
    assert a == b
    by_id = {p.pid: p for p in pk}
    for c in a:
        assert (c.l, c.w, c.h) in by_id[c.pid].orientations()
        assert validate([c.to_placement()], pk, CONTAINER_CM, None) == []
    lay = [Placement(1, 0, 0, 0, 100, 50, 40), Placement(2, 100, 0, 0, 80, 60, 30)]
    for m in mirror_variants(lay, CONTAINER_CM):
        assert validate(m, [Package(1, 100, 50, 40, 1, False), Package(2, 80, 60, 30, 1, False)],
                        CONTAINER_CM, None) == []


@pytest.mark.parametrize("mode", ["all_ones", "all_zeros", "random"])
def test_repair_always_returns_a_valid_layout(mode):
    pk, payload = make_dataset(seed=42)
    cands, _ = generate_candidates(pk, CONTAINER_CM, payload, top_k=8, n_random=200, cap=200)
    rng = random.Random(1)
    sample = {k: {"all_ones": 1, "all_zeros": 0, "random": rng.randint(0, 1)}[mode] for k in range(len(cands))}
    rep = repair(sample, cands, pk, CONTAINER_CM, payload)
    assert score(rep["placed"], pk, CONTAINER_CM, payload)["valid"]
    if mode == "all_ones":
        assert not rep["raw_ok"]


def test_exact_ceiling_is_not_below_any_repaired_prefill_result():
    pk, payload = make_dataset(seed=42)
    cands, _ = generate_candidates(pk, CONTAINER_CM, payload, top_k=8, n_random=200, cap=200)
    rng = random.Random(2)
    ex = exact_over_candidates(cands, pk, payload, seconds=10, workers=1)
    ceiling = sum(p.volume for p in ex["placed"])
    for _ in range(5):
        sample = {k: int(rng.random() < 0.05) for k in range(len(cands))}
        rep = repair(sample, cands, pk, CONTAINER_CM, payload)
        assert rep["pre"]["packed_volume_cm3"] <= ceiling


def test_weight_binding_detection():
    pk, _ = make_dataset(seed=42)
    total = sum(p.weight_kg for p in pk)
    assert not weight_is_binding(pk, CONTAINER_CM, total)
    assert weight_is_binding(pk, CONTAINER_CM, int(0.2 * total))


def test_end_to_end_small_run_is_valid_and_reproducible():
    pk, payload = make_dataset(seed=42)
    args = SimpleNamespace(
        mu=None, top_k=6, random_layouts=100, cap=150, seed=42, lam=1.1,
        seeds=2, reads=5, sweeps=100, exact_seconds=5, full_cpsat_seconds=0,
    )
    r1 = run_dataset("t", pk, CONTAINER_CM, payload, args)
    r2 = run_dataset("t", pk, CONTAINER_CM, payload, args)
    assert score(r1["best"]["placed"], pk, CONTAINER_CM, payload)["valid"]
    assert r1["post"] == r2["post"]
    assert r1["exact_util"] >= max(r1["pre"]) - 1e-9


@pytest.mark.parametrize("name", sorted(SAMPLERS))
def test_every_backend_runs_and_its_output_repairs_to_a_valid_layout(name):
    pk, payload = make_dataset(seed=42)
    cands, _ = generate_candidates(pk, CONTAINER_CM, payload, top_k=4, n_random=50, cap=80)
    bqm, _ = build_qubo(cands, pk, payload, 1.1, 0.0)
    runs = solve_qubo(bqm, range(2), reads=3, sweeps=30, sampler_name=name)
    assert len(runs) == 2 and all(len(r["sample"]) == len(cands) for r in runs)
    for r in runs:
        rep = repair(r["sample"], cands, pk, CONTAINER_CM, payload)
        assert score(rep["placed"], pk, CONTAINER_CM, payload)["valid"]


def test_any_dimod_sampler_object_can_be_passed_in():
    pk, payload = make_dataset(seed=42)
    cands, _ = generate_candidates(pk, CONTAINER_CM, payload, top_k=3, n_random=30, cap=40)
    bqm, _ = build_qubo(cands, pk, payload, 1.1, 0.0)
    runs = solve_qubo(bqm, range(1), reads=2, sweeps=10, sampler=dimod.RandomSampler())
    assert len(runs) == 1


def test_unknown_backend_name_is_rejected():
    with pytest.raises(ValueError):
        make_sampler("nope")
