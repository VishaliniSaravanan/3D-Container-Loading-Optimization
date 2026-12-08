"""Run with:  pytest -q"""
import pytest
from day1_referee import (CONTAINER_CM, Package, Placement, better, container_volume,
                          draw, fast_check, hand_written_cases, load_dataset,
                          load_dataset_json, make_dataset, run_cross_check,
                          save_dataset, score, slow_check, validate)

C10, CASES = hand_written_cases()


@pytest.mark.parametrize("name,placements,legal", CASES, ids=[c[0] for c in CASES])
def test_hand_cases_fast_and_slow(name, placements, legal):
    for checker in (fast_check, slow_check):
        pairs, outside = checker(placements, C10)
        assert (not pairs and not outside) == legal


def test_cross_check_fast_equals_slow():
    run_cross_check(trials=3000, seed=11)


def test_dataset_is_deterministic_and_in_range():
    a, pa = make_dataset(seed=42)
    b, pb = make_dataset(seed=42)
    assert a == b and pa == pb
    ratio = sum(p.volume for p in a) / container_volume()
    assert 1.20 <= ratio <= 1.30
    assert len(a) == 12


def test_every_package_fits_alone_in_some_orientation():
    pkgs, _ = make_dataset(seed=42)
    for p in pkgs:
        assert any(l <= CONTAINER_CM[0] and w <= CONTAINER_CM[1] and h <= CONTAINER_CM[2]
                   for l, w, h in p.orientations()), f"package {p.pid} can never fit"


def test_dataset_roundtrip(tmp_path):
    pkgs, payload = make_dataset(seed=42)
    save_dataset(pkgs, payload, folder=tmp_path)
    pkgs2, container, payload2 = load_dataset(tmp_path)
    pkgs3, container3, payload3 = load_dataset_json(tmp_path)
    assert pkgs == pkgs2 == pkgs3
    assert container == container3 == CONTAINER_CM
    assert payload == payload2 == payload3


def test_draw_creates_png(tmp_path):
    out = tmp_path / "eyeball.png"
    draw([Placement(1, 0, 0, 0, 100, 100, 100)], CONTAINER_CM, str(out))
    assert out.exists() and out.stat().st_size > 0


PKGS = [Package(1, 5, 4, 3, 10, True), Package(2, 5, 5, 5, 10, False)]


def test_violation_messages_are_specific():
    bad = [Placement(1, 8, 0, 0, 5, 4, 3), Placement(2, 0, 0, 0, 5, 5, 5), Placement(2, 0, 0, 0, 5, 5, 5)]
    msgs = validate(bad, PKGS, (10, 10, 10), payload_kg=15)
    text = " | ".join(msgs)
    assert "package 1 is outside the container on the x axis" in text
    assert "package 2 is placed more than once" in text
    assert "overlap" in text
    assert "exceeds payload" in text


def test_orientation_rules():
    ok_rot = [Placement(1, 0, 0, 0, 4, 5, 3)]        # swapped l and w, allowed
    bad_tilt = [Placement(1, 0, 0, 0, 3, 4, 5)]      # height changed, not allowed
    bad_norot = [Placement(2, 0, 0, 0, 5, 5, 5)]     # square, fine
    assert validate(ok_rot, PKGS, (10, 10, 10)) == []
    assert any("orientation" in m for m in validate(bad_tilt, PKGS, (10, 10, 10)))
    assert validate(bad_norot, PKGS, (10, 10, 10)) == []


def test_scoring_rule_ordering():
    big_invalid = score([Placement(1, 8, 0, 0, 5, 4, 3)], PKGS, (10, 10, 10))
    small_valid = score([Placement(1, 0, 0, 0, 5, 4, 3)], PKGS, (10, 10, 10))
    assert not big_invalid["valid"] and small_valid["valid"]
    assert better(small_valid, big_invalid)
    assert not better(big_invalid, small_valid)


def test_empty_layout_is_valid_with_zero_score():
    r = score([], PKGS, (10, 10, 10))
    assert r["valid"] and r["utilisation_pct"] == 0.0
