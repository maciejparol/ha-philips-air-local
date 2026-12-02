"""The manifest agrees with the code."""

import json
from pathlib import Path

from custom_components.philips_air_local.const import DOMAIN

INTEGRATION = Path(__file__).parents[1] / "custom_components" / "philips_air_local"
MANIFEST = INTEGRATION / "manifest.json"


def test_manifest_matches_the_domain() -> None:
    manifest = json.loads(MANIFEST.read_text())

    assert manifest["domain"] == DOMAIN
    assert manifest["iot_class"] == "local_push"
