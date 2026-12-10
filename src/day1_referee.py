"""
Day 1: the referee.

Scoring rule (never change this): a solution is valid only if it has zero
violations. Among valid solutions the score is packed volume / container
volume, with the number of packages packed as the tie-breaker.

All lengths are integer centimetres. Weights are integer kilograms.
Run:  python src/day1_referee.py
"""
from __future__ import annotations

import csv
import itertools
import json
import numbers
import random
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

# 5.90 m x 2.35 m x 2.39 m, project test values only
CONTAINER_CM = (590, 235, 239)
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "datasets" / "medium"


# Data model
@dataclass(frozen=True)
class Package:
    pid: int
    l: int
    w: int
    h: int
    weight_kg: int
    rotatable: bool  # True: may swap l and w (height stays vertical)

    @property
    def volume(self) -> int:
        return self.l * self.w * self.h

    def orientations(self) -> list[tuple[int, int, int]]:
        """Allowed (l, w, h) footprints. Height never changes."""
        if self.rotatable and self.l != self.w:
            return [(self.l, self.w, self.h), (self.w, self.l, self.h)]
        return [(self.l, self.w, self.h)]


@dataclass(frozen=True)
class Placement:
    """A package at corner (x, y, z) with its already-rotated size (l, w, h)."""
    pid: int
    x: int
    y: int
    z: int
    l: int
    w: int
    h: int

    @property
    def volume(self) -> int:
        return self.l * self.w * self.h


def container_volume(container=CONTAINER_CM) -> int:
    return container[0] * container[1] * container[2]


# Interval-based referee
def overlaps(a: Placement, b: Placement) -> bool:
    """Strict inequalities: boxes that only touch do NOT overlap."""
    return (
        a.x < b.x + b.l and b.x < a.x + a.l and
        a.y < b.y + b.w and b.y < a.y + a.w and
        a.z < b.z + b.h and b.z < a.z + a.h
    )


def boundary_violations(p: Placement, container=CONTAINER_CM) -> list[str]:
    out = []
    for axis, start, size, limit in (
        ("x", p.x, p.l, container[0]),
        ("y", p.y, p.w, container[1]),
        ("z", p.z, p.h, container[2]),
    ):
        if start < 0 or start + size > limit:
            out.append(f"package {p.pid} is outside the container on the {axis} axis")
    return out


def validate(placements, packages, container=CONTAINER_CM, payload_kg=None) -> list[str]:
    """Return a list of human-readable violations. Empty list means valid."""
    by_id = {p.pid: p for p in packages}
    violations: list[str] = []
    seen: set[int] = set()

    for p in placements:
        fields = {"x": p.x, "y": p.y, "z": p.z, "l": p.l, "w": p.w, "h": p.h}
        bad_type = [
            k for k, v in fields.items()
            if isinstance(v, bool) or not isinstance(v, numbers.Integral)
        ]
        if bad_type:
            violations.append(f"package {p.pid} has non-integer values for {', '.join(bad_type)}")
            continue
        if min(p.l, p.w, p.h) < 1:
            violations.append(f"package {p.pid} has a zero or negative size")
            continue
        if p.pid not in by_id:
            violations.append(f"package {p.pid} is not in the dataset")
            continue
        if p.pid in seen:
            violations.append(f"package {p.pid} is placed more than once")
        seen.add(p.pid)
        if (p.l, p.w, p.h) not in by_id[p.pid].orientations():
            violations.append(f"package {p.pid} has a size that is not an allowed orientation")
        violations += boundary_violations(p, container)

    well_formed = [
        p for p in placements
        if all(isinstance(v, numbers.Integral) and not isinstance(v, bool)
               for v in (p.x, p.y, p.z, p.l, p.w, p.h))
        and min(p.l, p.w, p.h) >= 1
    ]
    for a, b in itertools.combinations(well_formed, 2):
        if overlaps(a, b):
            violations.append(f"packages {a.pid} and {b.pid} overlap")

    if payload_kg is not None:
        total = sum(by_id[i].weight_kg for i in seen if i in by_id)
        if total > payload_kg:
            violations.append(f"total weight {total} kg exceeds payload {payload_kg} kg")
    return violations


def score(placements, packages, container=CONTAINER_CM, payload_kg=None) -> dict:
    v = validate(placements, packages, container, payload_kg)
    vol = sum(p.volume for p in placements)
    return {
        "valid": len(v) == 0,
        "violations": v,
        "packed_count": len(placements),
        "packed_volume_cm3": vol,
        "utilisation_pct": 100.0 * vol / container_volume(container),
    }


def better(a: dict, b: dict) -> bool:
    """True if score dict a beats b under the fixed scoring rule."""
    if a["valid"] != b["valid"]:
        return a["valid"]
    return (a["packed_volume_cm3"], a["packed_count"]) > (b["packed_volume_cm3"], b["packed_count"])


# Cell-by-cell reference checker used to cross-check overlaps and bounds
def _cells(p: Placement):
    for x in range(p.x, p.x + p.l):
        for y in range(p.y, p.y + p.w):
            for z in range(p.z, p.z + p.h):
                yield (x, y, z)


def slow_check(placements, container):
    """Returns (set of overlapping pid pairs, set of pids with any cell outside)."""
    owner = defaultdict(set)
    outside = set()
    for p in placements:
        for c in _cells(p):
            owner[c].add(p.pid)
            if not all(0 <= c[i] < container[i] for i in range(3)):
                outside.add(p.pid)
    pairs = set()
    for ids in owner.values():
        if len(ids) > 1:
            pairs.update(itertools.combinations(sorted(ids), 2))
    return pairs, outside


def fast_check(placements, container):
    pairs = {
        tuple(sorted((a.pid, b.pid)))
        for a, b in itertools.combinations(placements, 2)
        if overlaps(a, b)
    }
    outside = {p.pid for p in placements if boundary_violations(p, container)}
    return pairs, outside


# Built-in checks
def hand_written_cases():
    C = (10, 10, 10)
    P = Placement
    return C, [
        ("share a face",          [P(1, 0, 0, 0, 5, 5, 5), P(2, 5, 0, 0, 5, 5, 5)], True),
        ("box inside another",    [P(1, 0, 0, 0, 8, 8, 8), P(2, 2, 2, 2, 3, 3, 3)], False),
        ("touch along an edge",   [P(1, 0, 0, 0, 5, 5, 5), P(2, 5, 5, 0, 5, 5, 5)], True),
        ("sticks out by 1 cm",    [P(1, 6, 0, 0, 5, 5, 5)],                          False),
        ("separated on one axis", [P(1, 0, 0, 0, 5, 5, 5), P(2, 0, 0, 6, 4, 4, 4)], True),
        ("identical boxes",       [P(1, 1, 1, 1, 4, 4, 4), P(2, 1, 1, 1, 4, 4, 4)], False),
        ("touch at one corner",   [P(1, 0, 0, 0, 5, 5, 5), P(2, 5, 5, 5, 5, 5, 5)], True),
        ("overlap by 1 cm slab",  [P(1, 0, 0, 0, 5, 5, 5), P(2, 4, 0, 0, 5, 5, 5)], False),
    ]


def run_hand_tests():
    C, cases = hand_written_cases()
    for name, placements, legal in cases:
        pairs, outside = fast_check(placements, C)
        got_legal = not pairs and not outside
        assert got_legal == legal, f"FAILED hand case: {name}"
    print(f"hand-written cases: {len(cases)}/{len(cases)} passed")


def run_cross_check(trials=5000, seed=7):
    """Fast interval checker must agree with the slow cell checker every time."""
    rng = random.Random(seed)
    C = (10, 10, 10)
    kinds = {"clean": 0, "overlap": 0, "outside": 0}
    for t in range(trials):
        n = rng.randint(2, 5)
        if t % 2 == 0:
            lo, hi, smax = -2, 10, 6
        else:
            lo, hi, smax = 0, 6, 4
        placements = []
        for i in range(n):
            l, w, h = (rng.randint(1, smax) for _ in range(3))
            placements.append(
                Placement(i, rng.randint(lo, hi), rng.randint(lo, hi), rng.randint(lo, hi), l, w, h)
            )
        fast = fast_check(placements, C)
        slow = slow_check(placements, C)
        assert fast == slow, f"DISAGREEMENT on trial {t}: fast={fast} slow={slow} {placements}"
        if slow[0]:
            kinds["overlap"] += 1
        elif slow[1]:
            kinds["outside"] += 1
        else:
            kinds["clean"] += 1
    print(f"cross-check: {trials} random layouts, fast == slow every time")
    print(f"  mix of cases tested (so the test is not trivial): {kinds}")


# Dataset generation and I/O
def make_dataset(seed=42, container=CONTAINER_CM, target=(1.20, 1.30), n_medium=8):
    """12 packages whose total volume is 120-130 percent of the container.
    Deterministic for a given seed. Includes 2 long items and 2 tiny items."""
    cvol = container_volume(container)
    for attempt in range(100000):
        rng = random.Random(seed * 100000 + attempt)
        dims = []
        for _ in range(2):
            dims.append((rng.randint(230, 290), rng.randint(60, 100), rng.randint(60, 100)))
        for _ in range(2):
            dims.append((rng.randint(30, 60), rng.randint(30, 60), rng.randint(30, 60)))
        for _ in range(n_medium):
            dims.append((rng.randint(140, 230), rng.randint(100, 200), rng.randint(100, 200)))
        total = sum(a * b * c for a, b, c in dims)
        if target[0] <= total / cvol <= target[1]:
            packages = []
            for i, (l, w, h) in enumerate(dims, start=1):
                density = rng.randint(100, 400)
                weight = max(1, round(l * w * h / 1e6 * density))
                packages.append(Package(i, l, w, h, weight, rng.random() < 0.7))
            payload = int(0.9 * sum(p.weight_kg for p in packages))
            return packages, payload
    raise RuntimeError("no dataset found in the target range")


def save_dataset(packages, payload, container=CONTAINER_CM, folder=DATA_DIR):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "packages.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["pid", "length_cm", "width_cm", "height_cm", "weight_kg", "rotatable"])
        for p in packages:
            wr.writerow([p.pid, p.l, p.w, p.h, p.weight_kg, int(p.rotatable)])
    with open(folder / "container.json", "w") as f:
        json.dump(
            {"length_cm": container[0], "width_cm": container[1], "height_cm": container[2], "payload_kg": payload},
            f,
            indent=2,
        )
    with open(folder / "dataset.json", "w") as f:
        json.dump(
            {
                "container": {
                    "length_cm": container[0],
                    "width_cm": container[1],
                    "height_cm": container[2],
                    "payload_kg": payload,
                },
                "packages": [
                    {
                        "pid": p.pid,
                        "length_cm": p.l,
                        "width_cm": p.w,
                        "height_cm": p.h,
                        "weight_kg": p.weight_kg,
                        "rotatable": p.rotatable,
                    }
                    for p in packages
                ],
            },
            f,
            indent=2,
        )


def load_dataset(folder=DATA_DIR):
    folder = Path(folder)
    with open(folder / "container.json") as f:
        c = json.load(f)
    packages = []
    with open(folder / "packages.csv") as f:
        for r in csv.DictReader(f):
            packages.append(
                Package(
                    int(r["pid"]),
                    int(r["length_cm"]),
                    int(r["width_cm"]),
                    int(r["height_cm"]),
                    int(r["weight_kg"]),
                    bool(int(r["rotatable"])),
                )
            )
    return packages, (c["length_cm"], c["width_cm"], c["height_cm"]), c["payload_kg"]


def load_dataset_json(folder=DATA_DIR):
    folder = Path(folder)
    with open(folder / "dataset.json") as f:
        d = json.load(f)
    c = d["container"]
    packages = [
        Package(
            int(p["pid"]),
            int(p["length_cm"]),
            int(p["width_cm"]),
            int(p["height_cm"]),
            int(p["weight_kg"]),
            bool(p["rotatable"]),
        )
        for p in d["packages"]
    ]
    return packages, (c["length_cm"], c["width_cm"], c["height_cm"]), c["payload_kg"]


# 3D view + top-down floor plan plot
def draw(placements, container=CONTAINER_CM, path="layout.png", elev=24, azim=-58, title=None, unpacked=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    cmap = plt.get_cmap("tab20")
    color = lambda pid: cmap(pid % 20)
    fig = plt.figure(figsize=(13, 5.6))
    ax = fig.add_subplot(121, projection="3d")
    L, W, H = container

    def faces(x, y, z, l, w, h):
        v = [
            (x, y, z), (x + l, y, z), (x + l, y + w, z), (x, y + w, z),
            (x, y, z + h), (x + l, y, z + h), (x + l, y + w, z + h), (x, y + w, z + h),
        ]
        idx = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (0, 3, 7, 4)]
        return [[v[i] for i in f] for f in idx]

    corners = [(a, b, c) for a in (0, L) for b in (0, W) for c in (0, H)]
    for p, q in itertools.combinations(corners, 2):
        if sum(p[i] != q[i] for i in range(3)) == 1:
            ax.plot3D(*zip(p, q), color="black", linewidth=1.3)

    for p in placements:
        ax.add_collection3d(
            Poly3DCollection(
                faces(p.x, p.y, p.z, p.l, p.w, p.h),
                alpha=0.55,
                facecolor=color(p.pid),
                edgecolor="k",
                linewidth=0.8,
            )
        )
    for p in placements:
        t = ax.text(
            p.x + p.l / 2, p.y + p.w / 2, p.z + p.h, str(p.pid),
            ha="center", va="center", fontsize=10, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="black", lw=0.6, alpha=0.95),
        )
        t.set_zorder(100)
    ax.set_xlim(0, L)
    ax.set_ylim(0, W)
    ax.set_zlim(0, H)
    ax.set_box_aspect(container)
    ax.set_xlabel("x length (cm)")
    ax.set_ylabel("y width (cm)")
    ax.set_zlabel("z height (cm)")
    ax.view_init(elev=elev, azim=azim)

    ax2 = fig.add_subplot(122)
    ax2.add_patch(Rectangle((0, 0), L, W, fill=False, edgecolor="black", linewidth=2))
    for p in sorted(placements, key=lambda q: q.z):
        ax2.add_patch(
            Rectangle(
                (p.x, p.y), p.l, p.w,
                facecolor=color(p.pid), edgecolor="k",
                alpha=0.55 if p.z == 0 else 0.35,
                linewidth=0.8, linestyle="-" if p.z == 0 else "--",
            )
        )
        if p.z == 0:
            ax2.text(p.x + p.l / 2, p.y + p.w / 2, str(p.pid), ha="center", va="center", fontsize=9, fontweight="bold")
        else:
            ax2.text(
                p.x + 4, p.y + p.w - 4, f"{p.pid} (z={p.z})",
                ha="left", va="top", fontsize=8, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8),
            )
    ax2.set_xlim(-5, L + 5)
    ax2.set_ylim(-5, W + 5)
    ax2.set_aspect("equal")
    ax2.set_xlabel("x length (cm)")
    ax2.set_ylabel("y width (cm)")
    ax2.set_title("Top view (white = unused floor, dashed = stacked)", fontsize=10)

    used = sum(p.volume for p in placements)
    head = title + "  |  " if title else ""
    fig.suptitle(
        f"{head}{len(placements)} packed, volume used {100 * used / container_volume(container):.1f}%, "
        f"unused {100 * (1 - used / container_volume(container)):.1f}%",
        fontsize=12,
    )
    if unpacked:
        fig.text(0.5, 0.01, "Not packed: " + ", ".join(str(i) for i in sorted(unpacked)), ha="center", fontsize=10)
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    run_hand_tests()
    run_cross_check()

    packages, payload = make_dataset(seed=42)
    save_dataset(packages, payload)
    packages, container, payload = load_dataset()
    total = sum(p.volume for p in packages)
    print(f"\ncontainer {container} cm, volume {container_volume(container):,} cm3, payload {payload} kg")
    print(
        f"{len(packages)} packages, total volume {total:,} cm3 "
        f"= {100 * total / container_volume(container):.1f}% of container"
    )
    for p in packages:
        print(f"  #{p.pid:<2} {p.l:>3} x {p.w:>3} x {p.h:>3}  {p.weight_kg:>5} kg  rotatable={p.rotatable}")

    bad = [
        Placement(1, 0, 0, 0, packages[0].l, packages[0].w, packages[0].h),
        Placement(2, 100, 0, 0, packages[1].l, packages[1].w, packages[1].h),
        Placement(3, 500, 0, 0, packages[2].l, packages[2].w, packages[2].h),
    ]
    result = score(bad, packages, container, payload)
    print("\ndeliberately bad layout:")
    print(f"  valid={result['valid']}  utilisation={result['utilisation_pct']:.2f}%")
    for v in result["violations"]:
        print("  -", v)

    eyeball_path = BASE_DIR / "outputs" / "day1" / "eyeball.png"
    eyeball_path.parent.mkdir(parents=True, exist_ok=True)
    draw(
        [Placement(1, 0, 0, 0, 100, 100, 100), Placement(2, 100, 0, 0, 100, 100, 100)],
        container,
        str(eyeball_path),
        title="Day 1 Coordinate & Flush-Face Check (2 x 100cm cubes)",
    )
    print("\nwrote datasets/medium/{packages.csv,container.json,dataset.json} and outputs/day1/eyeball.png")
