"""Serving the dashboard strategy."""

import hashlib
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import HomeAssistant
import pytest

from custom_components.philips_air_local import frontend

URL = "/philips_air_local/philips-air-local.js"


async def test_served_and_loaded_on_every_page(
    hass: HomeAssistant, tmp_path: Path
) -> None:
    module = tmp_path / "module.js"
    module.write_text("customElements.define('x', class extends HTMLElement {});")
    hass.http = MagicMock(async_register_static_paths=AsyncMock())
    hass.config.components.add("frontend")

    with (
        patch.object(frontend, "MODULE_PATH", module),
        patch("homeassistant.components.frontend.add_extra_js_url") as add_js,
    ):
        await frontend.async_register_frontend(hass)

    (paths,) = hass.http.async_register_static_paths.call_args.args
    assert paths[0].url_path == URL
    assert paths[0].path == str(module)
    assert paths[0].cache_headers
    digest = hashlib.sha256(module.read_bytes()).hexdigest()[:16]
    assert add_js.call_args.args[1] == f"{URL}?v={digest}"


async def test_a_new_build_gets_a_new_url(hass: HomeAssistant, tmp_path: Path) -> None:
    module = tmp_path / "module.js"
    hass.http = MagicMock(async_register_static_paths=AsyncMock())
    hass.config.components.add("frontend")
    urls = []
    for content in ("console.log(1);", "console.log(2);"):
        module.write_text(content)
        with (
            patch.object(frontend, "MODULE_PATH", module),
            patch("homeassistant.components.frontend.add_extra_js_url") as add_js,
        ):
            await frontend.async_register_frontend(hass)
        urls.append(add_js.call_args.args[1])

    assert urls[0] != urls[1]


async def test_nothing_to_serve_without_a_build(
    hass: HomeAssistant, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    hass.http = MagicMock(async_register_static_paths=AsyncMock())

    with patch.object(frontend, "MODULE_PATH", tmp_path / "missing.js"):
        await frontend.async_register_frontend(hass)

    hass.http.async_register_static_paths.assert_not_called()
    assert "The dashboard was not built" in caplog.text
