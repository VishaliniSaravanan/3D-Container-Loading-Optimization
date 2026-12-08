"""Adversarial probes of the referee. Run with:  pytest -q"""
import numpy as np
import pytest
from day1_referee import Package, Placement, validate

PKGS = [Package(1, 5, 4, 3, 10, True), Package(2, 5, 5, 5, 10, False)]
C = (20, 20, 100)


def msgs(placements, container=C):
    return validate(placements, PKGS, container)


def test_floating_box_is_accepted_by_design():
    # Documented limitation: the referee has no gravity or support rule.
    assert msgs([Placement(1, 0, 0, 50, 5, 4, 3)]) == []


@pytest.mark.parametrize("bad", [
    Placement(1, 0.1 + 0.2, 0, 0, 5, 4, 3),   # float coordinate
    Placement(1, 0, 0, 0, 5.0, 4, 3),          # float that equals an int
    Placement(1, float("nan"), 0, 0, 5, 4, 3),  # NaN
    Placement(1, True, 0, 0, 5, 4, 3),          # bool is an int subclass, still wrong
])
def test_non_integer_values_are_rejected(bad):
    out = msgs([bad])
    assert any("non-integer" in m for m in out), out


def test_numpy_integers_are_accepted():
    p = Placement(1, np.int64(0), np.int32(0), 0, 5, 4, 3)
    assert msgs([p]) == []


@pytest.mark.parametrize("size", [(0, 4, 3), (5, 0, 3), (5, 4, 0), (-5, 4, 3)])
def test_zero_or_negative_sizes_are_rejected(size):
    out = msgs([Placement(1, 2, 2, 2, *size)])
    assert any("zero or negative" in m for m in out), out


def test_bad_placement_does_not_hide_a_real_overlap():
    good_a = Placement(2, 0, 0, 0, 5, 5, 5)
    good_b = Placement(2, 0, 0, 0, 5, 5, 5)
    bad = Placement(1, 0.5, 0, 0, 5, 4, 3)
    out = msgs([bad, good_a, good_b])
    assert any("non-integer" in m for m in out)
    assert any("overlap" in m for m in out)
