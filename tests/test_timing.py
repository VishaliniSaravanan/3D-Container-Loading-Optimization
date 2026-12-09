"""Run with:  pytest -q"""
import time
from day1_referee import CONTAINER_CM, make_dataset
from day2_strong_baseline import run_restarts, run_single
from timing import StageTimer


def test_stage_timer_accumulates_and_splits_other():
    t = StageTimer()
    with t.stage("a"):
        time.sleep(0.02)
    with t.stage("a"):
        time.sleep(0.02)
    time.sleep(0.02)
    r = t.report()
    assert r["a"] >= 0.04
    assert r["other"] >= 0.02
    assert abs(r["total_wall"] - (r["a"] + r["other"])) < 0.01


def test_stage_is_recorded_even_if_block_raises():
    t = StageTimer()
    try:
        with t.stage("boom"):
            raise ValueError
    except ValueError:
        pass
    assert "boom" in t.stages


def test_baseline_reports_pack_and_validate_separately():
    pk, pay = make_dataset(seed=42)
    r = run_single(pk, CONTAINER_CM, pay, "volume", "first_feasible")
    s = r["stages"]
    assert s["pack"] > 0 and s["validate"] > 0
    assert s["pack"] + s["validate"] <= s["total_wall"] + 1e-6
    rs = run_restarts(pk, CONTAINER_CM, pay, n=30, seed=1)
    assert rs["stages"]["pack"] > 0 and rs["stages"]["validate"] > 0
