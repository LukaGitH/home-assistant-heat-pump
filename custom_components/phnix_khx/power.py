"""Electrical input from a dedicated meter or an explicit V/I approximation."""

from __future__ import annotations

import math

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfPower
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import PhnixKHXDevice
from .const import DOMAIN

METER = "power_sensor"
FACTOR = "power_factor"


def estimate(volts: float | None, amps: float | None, factor: float) -> float | None:
    """KHX 230 V single phase or balanced 400 V line-to-line, in watts."""
    if volts is None or amps is None or amps < 0:
        return None
    if 180 <= volts <= 265:
        multiplier = 1
    elif 320 <= volts <= 480:
        multiplier = math.sqrt(3)
    else:
        return None
    return round(volts * amps * multiplier * factor, 1)


def meter_watts(state) -> float | None:
    """Missing meter values must never look like real zero consumption."""
    if state is None:
        return None
    scale = {"W": 1, "kW": 1000}.get(state.attributes.get("unit_of_measurement"))
    if not scale:
        return None
    try:
        watts = float(state.state) * scale
    except (ValueError, TypeError):
        return None
    return watts if math.isfinite(watts) else None


class ElectricalInput(CoordinatorEntity, SensorEntity):
    """Expose the selected input and an independent estimate for comparison."""

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_suggested_display_precision = 0

    def __init__(self, device: PhnixKHXDevice, options: dict, *, comparison=False):
        super().__init__(device.coordinator)
        self._device = device
        self._meter = None if comparison else options.get(METER)
        self._factor = options.get(FACTOR, 1.0)
        key = "estimated_electrical_input" if comparison else "electrical_input"
        self.entity_id = device.entity_id("sensor", {"key": key})
        self._attr_unique_id = f"{device.host}_{key}"
        self._attr_name = (
            "Estimated electrical input" if comparison else "Electrical input"
        )
        self._attr_device_info = {
            "identifiers": {(DOMAIN, device.host, device.port, device.slave)},
            "name": device.name,
        }
        self._attr_extra_state_attributes = (
            {"source": "meter", METER: self._meter}
            if self._meter
            else {"source": "estimate", FACTOR: self._factor}
        )

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        if self._meter:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, [self._meter], self._meter_updated
                )
            )

    async def _meter_updated(self, event):
        self.async_write_ha_state()

    @property
    def available(self):
        return self.native_value is not None if self._meter else super().available

    @property
    def native_value(self):
        if self._meter:
            return meter_watts(self.hass.states.get(self._meter))
        return estimate(
            self._device.value(2062), self._device.value(2057, 0.1, True), self._factor
        )
