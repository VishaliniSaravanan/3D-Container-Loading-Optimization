"""Unit tests for Day 4 post-hoc KPIs, bottlenecks, and experiment helpers."""
from day1_referee import Package, Placement
from day4_experiments import bottlenecks, layout_kpis, support_ratios


def test_support_ratios_and_layout_kpis():
    pk = [Package(1, 4, 4, 2, 10, False), Package(2, 4, 2, 2, 10, False)]
    placed = [
        Placement(1, 0, 0, 0, 4, 4, 2),
        Placement(2, 0, 0, 2, 4, 2, 2),
    ]
    sr = support_ratios(placed)
    assert sr[1] == 1.0 and sr[2] == 1.0
    k = layout_kpis(placed, pk, container=(10, 10, 10), payload=25)
    assert k["packed"] == 2
    assert k["weight_kg"] == 20
    assert k["floating_boxes"] == 0
    assert k["mean_support_pct"] == 100.0


def test_bottlenecks_classifies_weight_volume_and_geometry():
    pk = [
        Package(1, 5, 5, 4, 80, False),    # placed: 100 vol, 80 kg
        Package(2, 2, 2, 2, 30, False),    # weight bound (80+30 > 100)
        Package(3, 10, 10, 10, 5, False),  # volume bound (1000 > remaining 100)
        Package(4, 2, 2, 2, 5, False),     # geometry bound (fits weight & free vol)
    ]
    placed = [Placement(1, 0, 0, 0, 5, 5, 4)]
    bn = bottlenecks(placed, pk, container=(10, 5, 4), payload=100)
    assert bn == {2: "weight", 3: "volume", 4: "geometry"}
