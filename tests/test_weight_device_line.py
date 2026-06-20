from backend.weight_device_line import WeightDeviceProductionLine


def test_line_produces_weight_devices():
    line = WeightDeviceProductionLine(target=3, seed=4)
    attempts = 0
    while line.parts_produced < 3 and attempts < 120 and line.state != "Faulted":
        line.tick()
        attempts += 1
    assert line.parts_produced == 3


def test_snapshot_contains_required_fields():
    line = WeightDeviceProductionLine(target=1, seed=1)
    snapshot = line.snapshot()
    required = [
        "parts_produced",
        "quality_yield_percent",
        "bins",
        "reject_events",
        "availability_percent",
        "state",
        "sensor_temperature",
        "calibration_error_grams",
    ]
    for field in required:
        assert field in snapshot


def test_reset_clears_counts():
    line = WeightDeviceProductionLine(target=1, seed=2)
    line.tick()
    line.reset()
    assert line.parts_produced == 0
    assert line.parts_started == 0


def test_has_at_least_four_components():
    line = WeightDeviceProductionLine()
    assert len(line.bins.keys()) >= 4
