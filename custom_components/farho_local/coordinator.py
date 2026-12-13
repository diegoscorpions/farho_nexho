"""Polling and commands for a Farho radiator."""

import asyncio
from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, SCAN_INTERVAL
from .protocol import FarhoProtocolError, FarhoStatus, encode_temperature, get_status, send_command

_LOGGER = logging.getLogger(__name__)


class FarhoCoordinator(DataUpdateCoordinator[FarhoStatus]):
    """Coordinate polling and serialize commands for one configured channel."""

    def __init__(self, hass: HomeAssistant, host: str, port: int, device_id: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{host}_{port}_{device_id}",
            update_interval=timedelta(seconds=SCAN_INTERVAL),
        )
        self.host = host
        self.port = port
        self.device_id = device_id
        self._lock = asyncio.Lock()

    async def _async_update_data(self) -> FarhoStatus:
        try:
            async with self._lock:
                return await get_status(self.host, self.port, self.device_id)
        except (TimeoutError, OSError, FarhoProtocolError) as err:
            raise UpdateFailed(f"Error consultando Farho {self.host}:{self.port}: {err}") from err

    async def async_set_temperature(self, temperature: float) -> None:
        """Set a temperature, then request the actual state from the device."""
        try:
            code = encode_temperature(temperature)
            async with self._lock:
                response = await send_command(
                    self.host, self.port, f"D#{self.device_id}*T{code}/"
                )
            if response.upper() != "OK":
                raise FarhoProtocolError(f"Respuesta de escritura inesperada: {response!r}")
        except (TimeoutError, OSError, FarhoProtocolError) as err:
            raise HomeAssistantError(f"No se pudo fijar la temperatura Farho: {err}") from err
        await self.async_request_refresh()
