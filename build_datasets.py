"""
Builds datasets/ with four synthetic comparison problems (seed=42):
  small                 10 packages (115-130% container volume)
  medium                12 packages copied from data/
  large                 20 packages copied from data_large/
  large_weight_stress   large boxes with per-box densities and bisected payload (~72% bound)

Run:  python build_datasets.py
"""
from __future__ import annotations

import json
import math
import random
import shutil
from pathlib import Path

from day1_referee import CONTAINER_CM, Package, container_volume, load_dataset, save_dataset
from day2_strong_baseline import BASE_DIR, volume_upper_bound

OUT = BASE_DIR / "datasets"
SEED = 42


def make_small_dataset(seed=SEED, container=CONTAINER_CM, n=10, target=(1.15, 1.30)):
    """10 large packages, total volume 115 to 130 percent of the container."""
    cvol = container_volume(container)
    for attempt in range(100000):
        rng = random.Random(seed * 100000 + attempt)
        dims = [
            (rng.randint(120, 230), rng.randint(100, 200), rng.randint(90, 200))
            for _ in range(n)
        ]
        total = sum(a * b * c for a, b, c in dims)
        if target[0] <= total / cvol <= target[1]:
            packages = []
            for i, (l, w, h) in enumerate(dims, start=1):
                weight = max(1, round(l * w * h / 1e6 * rng.randint(100, 400)))
                packages.append(Package(i, l, w, h, weight, rng.random() < 0.7))
            return packages, int(0.9 * sum(p.weight_kg for p in packages))
    raise RuntimeError("no small dataset found in range")


def make_weight_stress(packages, container=CONTAINER_CM, seed=SEED, target_frac=0.72):
    """Same boxes with log-uniform random densities (80-1200 kg/m3) and bisected payload."""
    rng = random.Random(seed)
    cvol = container_volume(container)
    heavy = []
    for p in packages:
        density = math.exp(rng.uniform(math.log(80), math.log(1200)))
        heavy.append(
            Package(p.pid, p.l, p.w, p.h, max(1, round(p.volume / 1e6 * density)), p.rotatable)
        )
    target = target_frac * cvol
    lo, hi = 1, sum(p.weight_kg for p in heavy)
    while lo < hi:
        mid = (lo + hi) // 2
        if volume_upper_bound(heavy, cvol, mid) >= target:
            hi = mid
        else:
            lo = mid + 1
    return heavy, lo


def main():
    OUT.mkdir(exist_ok=True)
    small, pay_small = make_small_dataset()
    save_dataset(small, pay_small, folder=OUT / "small")

    for name, src_name in (("medium", "data"), ("large", "data_large")):
        src = BASE_DIR / src_name
        if not (src / "dataset.json").exists():
            raise SystemExit(f"missing {src}/dataset.json; run the Day 1 / Day 2 scripts first")
        (OUT / name).mkdir(exist_ok=True)
        for fname in ("packages.csv", "container.json", "dataset.json"):
            shutil.copy(src / fname, OUT / name / fname)

    large, container, _ = load_dataset(OUT / "large")
    stress, pay_stress = make_weight_stress(large, container)
    save_dataset(stress, pay_stress, container, folder=OUT / "large_weight_stress")

    cvol = container_volume(container)
    ub = volume_upper_bound(stress, cvol, pay_stress)
    meta = {
        "seed": SEED,
        "note": "synthetic datasets; large_weight_stress shares box sizes with large "
        "but has per-box random densities; payload chosen by bisection",
        "weight_stress_payload_kg": pay_stress,
        "weight_stress_volume_weight_bound_pct": round(100 * ub / cvol, 2),
    }
    with open(OUT / "README_datasets.json", "w") as f:
        json.dump(meta, f, indent=2)
    print(f"wrote {OUT}/small, medium, large, large_weight_stress")
    print(f"weight stress payload {pay_stress} kg, volume and weight bound {100 * ub / cvol:.1f}%")


if __name__ == "__main__":
    main()
