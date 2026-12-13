"""Climate entity for a Farho radiator."""

from typing import Any

from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MAX_TEMPERATURE, MIN_TEMPERATURE
from .coordinator import FarhoCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Create the climate entity."""
    async_add_entities([FarhoClimate(hass.data[DOMAIN][entry.entry_id], entry)])


class FarhoClimate(CoordinatorEntity[FarhoCoordinator], ClimateEntity):
    """Expose the confirmed temperature functions only."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 0.5
    _attr_min_temp = MIN_TEMPERATURE
    _attr_max_temp = MAX_TEMPERATURE
    _attr_hvac_modes = [HVACMode.HEAT]
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE

    def __init__(self, coordinator: FarhoCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_climate"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Farho / Nexho",
            model=f"UDP ({coordinator.device_id})",
        )

    @property
    def hvac_mode(self) -> HVACMode:
        """Expose a fixed mode; the real operating mode is not known."""
        return HVACMode.HEAT

    @property
    def current_temperature(self) -> float:
        return self.coordinator.data.current_temperature

    @property
    def target_temperature(self) -> float:
        return self.coordinator.data.target_temperature

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "raw_status": self.coordinator.data.raw_status,
            "raw_response": self.coordinator.data.raw_response,
            "device_id": self.coordinator.device_id,
        }

    async def async_set_temperature(self, **kwargs: Any) -> None:
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            raise HomeAssistantError("Falta la temperatura de consigna")
        try:
            temperature = float(temperature)
        except (ValueError, TypeError) as err:
            raise HomeAssistantError("La temperatura de consigna no es válida") from err
        await self.coordinator.async_set_temperature(temperature)
