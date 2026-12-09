"""Run with:  pytest -q   (after python build_datasets.py)"""
import pytest
from build_datasets import make_small_dataset, make_weight_stress
from day1_referee import container_volume, load_dataset
from day2_strong_baseline import BASE_DIR, volume_upper_bound

NAMES = ["small", "medium", "large", "large_weight_stress"]


@pytest.mark.parametrize("name", NAMES)
def test_dataset_is_usable(name):
    pk, C, payload = load_dataset(BASE_DIR / "datasets" / name)
    cvol = container_volume(C)
    assert 1.05 <= sum(p.volume for p in pk) / cvol <= 1.35
    for p in pk:
        assert any(l <= C[0] and w <= C[1] and h <= C[2] for l, w, h in p.orientations())
    assert len({p.pid for p in pk}) == len(pk)


def test_sizes():
    assert len(load_dataset(BASE_DIR / "datasets" / "small")[0]) == 10
    assert len(load_dataset(BASE_DIR / "datasets" / "large")[0]) == 20
    assert len(load_dataset(BASE_DIR / "datasets" / "large_weight_stress")[0]) == 20


def test_small_is_deterministic():
    a, pa = make_small_dataset(seed=42)
    b, pb = make_small_dataset(seed=42)
    assert a == b and pa == pb


def test_weight_stress_weight_really_binds_and_boxes_match_large():
    large, C, _ = load_dataset(BASE_DIR / "datasets" / "large")
    stress, _, payload = load_dataset(BASE_DIR / "datasets" / "large_weight_stress")
    assert [(p.l, p.w, p.h) for p in large] == [(p.l, p.w, p.h) for p in stress]
    cvol = container_volume(C)
    assert volume_upper_bound(stress, cvol, payload) < 0.8 * cvol
    assert volume_upper_bound(stress, cvol, sum(p.weight_kg for p in stress)) > 0.95 * cvol
    dens = {round(p.weight_kg / p.volume * 1e6) for p in stress}
    assert len(dens) > 10


def test_weight_stress_is_deterministic():
    large, C, _ = load_dataset(BASE_DIR / "datasets" / "large")
    assert make_weight_stress(large, C) == make_weight_stress(large, C)
