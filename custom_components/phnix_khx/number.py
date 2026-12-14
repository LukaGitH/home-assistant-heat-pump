"""Number platform for Phnix KHX - writable numeric settings."""

from __future__ import annotations

import asyncio

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import PhnixKHXDevice
from .const import NUMBERS
from .heating import CURVE_NUMBERS, HEATING_LIMIT, valid_curve_raw
from .modbus import ModbusError


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up entities for a configured heat pump."""
    device: PhnixKHXDevice = entry.runtime_data
    numbers = NUMBERS + ([HEATING_LIMIT] if device.heating_limit else [])
    if device.curve_enabled:
        numbers += [
            s for s in CURVE_NUMBERS if s["address"] != 1235 or device.offset_enabled
        ]
    limits_lock = asyncio.Lock()
    async_add_entities(
        [
            PhnixKHXCompressorLimit(device, spec, limits_lock)
            if "paired_limit" in spec
            else PhnixKHXNumber(device, spec)
            for spec in numbers
        ]
    )


class PhnixKHXNumber(CoordinatorEntity, NumberEntity):
    """One writable holding register, scaled to engineering units."""

    _attr_has_entity_name = True
    _attr_mode = NumberMode.BOX

    def __init__(self, device: PhnixKHXDevice, spec: dict) -> None:
        super().__init__(device.coordinator)
        self._device = device
        self._spec = spec
        self._address = spec["address"]
        self._scale = spec["scale"]
        self._attr_unique_id = f"{device.host}_{spec['key']}"
        self._attr_name = spec["name"]
        self.entity_id = device.entity_id("number", spec)
        self._attr_native_unit_of_measurement = spec["unit"]
        self._attr_native_min_value = spec["min"]
        self._attr_native_max_value = spec["max"]
        self._attr_native_step = spec["step"]
        self._attr_icon = (
            "mdi:chart-line" if self._address == 1234 else "mdi:thermometer-cog"
        )
        if spec["unit"] == "°C":
            self._attr_device_class = NumberDeviceClass.TEMPERATURE
        self._attr_device_info = device.device_info

    @property
    def native_value(self) -> float | None:
        if self._address in (1234, 1235):
            raw = self._device.raw(self._address)
            return raw / 10 if valid_curve_raw(self._address, raw) else None
        # settings registers are two's-complement (a limit may be negative)
        return self._device.value(self._address, self._scale, signed=True)

    async def async_set_native_value(self, value: float) -> None:
        if self._address in (1234, 1235):
            raw = round(value * 10)
            if abs(value - raw / 10) > 1e-8 or not valid_curve_raw(self._address, raw):
                raise HomeAssistantError("Invalid curve value or step")
        if self._address == 1228 and (value % 1 or not 20 <= value <= 85):
            raise HomeAssistantError("Choose a whole number from 20 to 85 °C")
        raw = round(value / self._scale) & 0xFFFF
        try:
            await self._async_write_register(raw)
        except ModbusError as err:
            raise HomeAssistantError(f"Could not set {self.name}: {err}") from err

    async def _async_write_register(self, raw: int) -> None:
        await self._device.write_register(self._address, raw)


class PhnixKHXCompressorLimit(PhnixKHXNumber):
    """A compressor frequency limit with a live check of the other limit."""

    _attr_mode = NumberMode.SLIDER

    def __init__(
        self, device: PhnixKHXDevice, spec: dict, limits_lock: asyncio.Lock
    ) -> None:
        super().__init__(device, spec)
        self._attr_icon = "mdi:sine-wave"
        self._limits_lock = limits_lock

    async def async_set_native_value(self, value: float) -> None:
        if not self.native_min_value <= value <= self.native_max_value or value % 1:
            raise HomeAssistantError(
                f"Choose a whole number from {self.native_min_value} to "
                f"{self.native_max_value} Hz."
            )

        async with self._limits_lock:
            try:
                paired_raw = await self._device.client.read_register(
                    self._spec["paired_limit"]
                )
                paired_value = paired_raw * self._scale
                if self._spec["is_minimum"] and value > paired_value:
                    raise HomeAssistantError(
                        f"Minimum frequency cannot exceed the current maximum "
                        f"of {paired_value:g} Hz."
                    )
                if not self._spec["is_minimum"] and value < paired_value:
                    raise HomeAssistantError(
                        f"Maximum frequency cannot fall below the current minimum "
                        f"of {paired_value:g} Hz."
                    )
                await self._async_write_register(round(value / self._scale))
            except ModbusError as err:
                raise HomeAssistantError(
                    f"Could not set {self.name} to {value:g} Hz: {err}"
                ) from err
