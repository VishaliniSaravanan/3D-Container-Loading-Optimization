"""Run with:  pytest -q"""
from day1_referee import Package, score
from day2_cpsat_reference import solve


def test_cpsat_packs_two_cubes_optimally():
    pkgs = [Package(1, 5, 5, 5, 1, False), Package(2, 5, 5, 5, 1, False)]
    r = solve(pkgs, container=(10, 5, 5), payload=100, seconds=10, workers=2)
    assert r["status"] == "OPTIMAL"
    assert len(r["placed"]) == 2
    assert score(r["placed"], pkgs, (10, 5, 5), 100)["valid"]


def test_cpsat_respects_non_rotatable_orientation():
    pkgs = [Package(1, 6, 4, 5, 1, False)]
    r = solve(pkgs, container=(4, 6, 5), payload=100, seconds=10, workers=2)
    assert r["status"] == "OPTIMAL"
    assert r["placed"] == []


def test_cpsat_respects_payload_limit():
    pkgs = [Package(1, 5, 5, 5, 60, False), Package(2, 5, 5, 5, 60, False)]
    r = solve(pkgs, container=(10, 5, 5), payload=100, seconds=10, workers=2)
    assert r["status"] == "OPTIMAL"
    assert len(r["placed"]) == 1
    assert score(r["placed"], pkgs, (10, 5, 5), 100)["valid"]
