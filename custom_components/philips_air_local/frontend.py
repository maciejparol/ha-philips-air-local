"""Serve the dashboard strategy bundled with the integration."""

import hashlib
import logging
from pathlib import Path
from typing import Final

from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import DOMAIN

MODULE_FILENAME: Final = "philips-air-local.js"
MODULE_PATH: Final = Path(__file__).parent / "www" / MODULE_FILENAME
MODULE_URL: Final = f"/{DOMAIN}/{MODULE_FILENAME}"

_LOGGER = logging.getLogger(__name__)


def _module_digest() -> str | None:
    try:
        return hashlib.sha256(MODULE_PATH.read_bytes()).hexdigest()[:16]
    except FileNotFoundError:
        return None


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Serve the dashboard strategy and load it on every page, no resource needed.

    The file is served with a month-long cache lifetime under a URL that
    carries a hash of its content, so browsers keep it until it changes and
    fetch the new one right after an update.
    """
    digest = await hass.async_add_executor_job(_module_digest)
    if digest is None:
        _LOGGER.warning(
            "The dashboard was not built, so it cannot be added: %s does not exist",
            MODULE_PATH,
        )
        return
    await hass.http.async_register_static_paths(
        [StaticPathConfig(MODULE_URL, str(MODULE_PATH), cache_headers=True)]
    )
    if "frontend" in hass.config.components:
        from homeassistant.components.frontend import (  # noqa: PLC0415
            add_extra_js_url,
        )

        add_extra_js_url(hass, f"{MODULE_URL}?v={digest}")
