"""The recorded statuses are what the protocol work starts from."""

import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures" / "status"


@pytest.mark.parametrize(
    ("fixture", "model"),
    [
        ("ac0951_13.json", "AC0951/13"),
        ("ac2210_10.json", "AC2210/10"),
        ("ac3220_10.json", "AC3220/10"),
        ("ac4220_12.json", "AC4220/12"),
        ("ac4221_11.json", "AC4221/11"),
        ("hu1509_00.json", "HU1509/00"),
        ("hu4209_00.json", "HU4209/00"),
        ("hu5710_00.json", "HU5710/00"),
    ],
)
def test_recorded_status_names_its_model(fixture: str, model: str) -> None:
    status = json.loads((FIXTURES / fixture).read_text())

    assert status["D01S05"] == model
    assert status["WifiVersion"].startswith("AWS_Philips_AIR")
