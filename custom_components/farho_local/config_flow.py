"""UI configuration for Farho Local."""

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT

from .const import CONF_DEVICE_ID, DEFAULT_DEVICE_ID, DEFAULT_PORT, DOMAIN
from .protocol import FarhoProtocolError, get_status, validate_device_id

SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME, default="Radiador Farho"): vol.All(str, vol.Strip, vol.Length(min=1)),
        vol.Required(CONF_HOST): vol.All(str, vol.Strip, vol.Length(min=1)),
        vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
        vol.Required(CONF_DEVICE_ID, default=DEFAULT_DEVICE_ID): vol.All(str, vol.Strip),
    }
)


class FarhoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Configure one radiator channel."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip().lower()
            port = user_input[CONF_PORT]
            device_id = user_input[CONF_DEVICE_ID].strip()
            try:
                validate_device_id(device_id)
            except FarhoProtocolError:
                errors["device_id"] = "invalid_device_id"
            if not errors:
                await self.async_set_unique_id(f"{host}:{port}/{device_id}")
                self._abort_if_unique_id_configured()
                try:
                    await get_status(host, port, device_id)
                except (TimeoutError, OSError):
                    errors["base"] = "cannot_connect"
                except FarhoProtocolError:
                    errors["base"] = "invalid_response"
            if not errors:
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data={CONF_HOST: host, CONF_PORT: port, CONF_DEVICE_ID: device_id},
                )
        return self.async_show_form(step_id="user", data_schema=SCHEMA, errors=errors)
