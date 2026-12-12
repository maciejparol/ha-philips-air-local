"""Adding a device: by address, or found on the network by DHCP."""

from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, CONF_MAC
from homeassistant.core import callback
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
import probatio

from aiophilipsair import DeviceInfo, PhilipsAirClient, PhilipsAirError

from .const import CONF_REQUEST_STATUS, DEFAULT_REQUEST_STATUS, DOMAIN

USER_SCHEMA = probatio.Schema({probatio.Required(CONF_HOST): str})


async def identify(host: str) -> DeviceInfo:
    """Ask the device at ``host`` who it is."""
    async with PhilipsAirClient(host) as client:
        return await client.async_get_info()


def title_for(info: DeviceInfo) -> str:
    """Name an entry after the device's own name, or its model."""
    return info.name or info.model or info.device_id


class PhilipsAirConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a Philips air purifier or humidifier."""

    VERSION = 1
    # 2: a purifier's filter cleaning is no longer named a pre-filter's.
    MINOR_VERSION = 2

    def __init__(self) -> None:
        """Start with nothing found."""
        self._host: str | None = None
        self._mac: str | None = None
        self._info: DeviceInfo | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> PhilipsAirOptionsFlow:
        """Change how the integration treats the device."""
        return PhilipsAirOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the address of the device."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                info = await identify(host)
            except PhilipsAirError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(info.device_id)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self.async_create_entry(
                    title=title_for(info), data={CONF_HOST: host}
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_dhcp(
        self, discovery_info: DhcpServiceInfo
    ) -> ConfigFlowResult:
        """Check a device found on the network, then offer to add it.

        Its MAC address is kept, a device added by its address included: on
        the device page it lets Home Assistant find the device again at any
        new address, whatever names or prefixes the manifest matches.
        """
        host, mac = discovery_info.ip, format_mac(discovery_info.macaddress)
        try:
            info = await identify(host)
        except PhilipsAirError:
            return self.async_abort(reason="not_philips_air")
        await self.async_set_unique_id(info.device_id)
        self._abort_if_unique_id_configured(updates={CONF_HOST: host, CONF_MAC: mac})
        self._host, self._mac, self._info = host, mac, info
        self.context["title_placeholders"] = {"name": title_for(info)}
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm a discovered device."""
        assert self._host is not None  # noqa: S101 - set by the discovery step
        assert self._info is not None  # noqa: S101
        if user_input is not None:
            return self.async_create_entry(
                title=title_for(self._info),
                data={CONF_HOST: self._host, CONF_MAC: self._mac},
            )
        self._set_confirm_only()
        return self.async_show_form(
            step_id="confirm",
            description_placeholders={
                "name": title_for(self._info),
                "model": self._info.model,
                "host": self._host,
            },
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address of a device already added."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                info = await identify(host)
            except PhilipsAirError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(info.device_id)
                self._abort_if_unique_id_mismatch(reason="other_device")
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_HOST: host}
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                USER_SCHEMA, user_input or entry.data
            ),
            errors=errors,
        )


class PhilipsAirOptionsFlow(OptionsFlowWithReload):
    """Options of one device."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose whether to ask a silent device for its status."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        schema = probatio.Schema(
            {
                probatio.Required(
                    CONF_REQUEST_STATUS,
                    default=self.config_entry.options.get(
                        CONF_REQUEST_STATUS, DEFAULT_REQUEST_STATUS
                    ),
                ): bool
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
