"""
Audit one or more dataset JSON files to check hardness and referee compatibility.

Usage:  python src/audit_dataset.py datasets/*/dataset.json
"""
import glob
import json
import random
import sys

from day1_referee import Package, container_volume, score
from day2_strong_baseline import ORDERS, greedy_pack, volume_upper_bound

L_KEYS = ("length_cm", "length", "l", "L")
W_KEYS = ("width_cm", "width", "w", "W")
H_KEYS = ("height_cm", "height", "h", "H")
WT_KEYS = ("weight_kg", "weight", "wt")


def pick(d, keys, default=None):
    for k in keys:
        if k in d:
            return d[k]
    return default


def load(path):
    with open(path) as f:
        raw = json.load(f)
    c = raw.get("container", raw.get("container_cm", raw))
    if isinstance(c, (list, tuple)):
        container, payload = tuple(int(v) for v in c[:3]), raw.get("payload_kg")
    else:
        container = (int(pick(c, L_KEYS)), int(pick(c, W_KEYS)), int(pick(c, H_KEYS)))
        payload = pick(
            c,
            ("payload_kg", "payload", "max_weight", "max_weight_kg"),
            pick(raw, ("payload_kg", "max_weight", "max_weight_kg")),
        )
    items = raw.get("packages", raw.get("boxes", raw.get("items")))
    if items is None:
        raise KeyError(f"cannot find the package list; top-level keys are {list(raw)}")
    pk = []
    non_int = 0
    for d in items:
        for keys in (L_KEYS, W_KEYS, H_KEYS):
            v = pick(d, keys)
            if v is not None and (isinstance(v, bool) or not isinstance(v, int)):
                non_int += 1
    if non_int:
        print(
            f"  WARNING: {non_int} box dimensions in the JSON are not stored as integers "
            "(for example 235.0). The referee rejects non-integer values, so the loader must round and cast."
        )
    for i, d in enumerate(items, start=1):
        for name, keys in (("length", L_KEYS), ("width", W_KEYS), ("height", H_KEYS)):
            if pick(d, keys) is None:
                raise KeyError(f"box {i} has no {name}; its keys are {list(d)}")
        pk.append(
            Package(
                int(pick(d, ("pid", "id"), i)),
                int(pick(d, L_KEYS)),
                int(pick(d, W_KEYS)),
                int(pick(d, H_KEYS)),
                int(round(pick(d, WT_KEYS, 1))),
                bool(d.get("rotatable", True)),
            )
        )
    return pk, container, payload


def audit(path):
    pk, C, payload = load(path)
    cvol = container_volume(C)
    total = sum(p.volume for p in pk)
    pay = payload if payload is not None else sum(p.weight_kg for p in pk)
    print(f"\n{path}")
    print(f"  container {C} cm | {len(pk)} packages | payload {payload if payload is not None else 'none'} kg")
    print(f"  total package volume = {100 * total / cvol:.1f}% of container")
    shapes = {tuple(sorted((p.l, p.w, p.h))) for p in pk}
    print(f"  distinct box shapes: {len(shapes)} of {len(pk)} (many repeats means interchangeable boxes)")
    total_w = sum(p.weight_kg for p in pk)
    print(f"  total weight {total_w} kg ({100 * total_w / pay:.0f}% of payload)")

    too_big = [
        p.pid
        for p in pk
        if not any(l <= C[0] and w <= C[1] and h <= C[2] for l, w, h in p.orientations())
    ]
    if too_big:
        print(f"  WARNING: packages that can never fit alone: {too_big}")

    best = None
    for order in ORDERS:
        placed = greedy_pack(sorted(pk, key=ORDERS[order]), C, pay, "first_feasible")
        r = score(placed, pk, C, pay)
        assert r["valid"], r["violations"]
        if best is None or r["packed_volume_cm3"] > best["packed_volume_cm3"]:
            best = r
    rng, pool = random.Random(42), list(pk)
    for _ in range(500):
        rng.shuffle(pool)
        placed = greedy_pack(list(pool), C, pay, "first_feasible")
        r = score(placed, pk, C, pay)
        assert r["valid"], r["violations"]
        if r["packed_volume_cm3"] > best["packed_volume_cm3"]:
            best = r
    ub = volume_upper_bound(pk, cvol, pay) if len(pk) <= 22 else None
    print(
        f"  greedy (4 orders + 500 restarts): {best['packed_count']}/{len(pk)} packed, "
        f"{best['utilisation_pct']:.1f}% utilisation"
    )
    if ub is not None:
        print(f"  volume and weight only upper bound: {100 * ub / cvol:.1f}%")

    verdicts = []
    if total < 0.9 * cvol:
        verdicts.append("UNDERSUBSCRIBED: total volume is below 90% of the container")
    if best["packed_count"] == len(pk):
        verdicts.append("TRIVIAL: greedy packs every package, so methods cannot be told apart")
    print("  verdict: " + ("; ".join(verdicts) if verdicts else "forces real choices, usable for comparison"))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    paths = []
    for arg in sys.argv[1:]:
        matched = sorted(glob.glob(arg))
        paths.extend(matched if matched else [arg])
    for p in paths:
        try:
            audit(p)
        except Exception as e:
            print(f"\n{p}\n  could not audit: {e}")
