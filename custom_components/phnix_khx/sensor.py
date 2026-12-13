"""Sensor platform for Phnix KHX - read-only telemetry, state and bitfields."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import PhnixKHXDevice
from .const import DOMAIN, SENSORS
from .power import ElectricalInput

_DEVICE_CLASS = {
    "temperature": SensorDeviceClass.TEMPERATURE,
    "voltage": SensorDeviceClass.VOLTAGE,
    "current": SensorDeviceClass.CURRENT,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up entities for a configured heat pump."""
    device: PhnixKHXDevice = entry.runtime_data
    async_add_entities(
        [
            *(PhnixKHXSensor(device, spec) for spec in SENSORS),
            ElectricalInput(device, entry.options),
            ElectricalInput(device, entry.options, comparison=True),
            *(Metric(device, key, hass.config.currency) for key in METRICS),
        ]
    )


class PhnixKHXSensor(CoordinatorEntity, SensorEntity):
    """One read-only holding register."""

    _attr_has_entity_name = True

    def __init__(self, device: PhnixKHXDevice, spec: dict) -> None:
        super().__init__(device.coordinator)
        self._device = device
        self._address = spec["address"]
        self._scale = spec["scale"]
        self._signed = spec["signed"]
        self._attr_unique_id = f"{device.host}_{spec['key']}"
        self._attr_name = spec["name"]
        self.entity_id = device.entity_id("sensor", spec)
        self._attr_native_unit_of_measurement = spec["unit"]
        self._attr_suggested_display_precision = spec["precision"]
        if spec["device_class"]:
            self._attr_device_class = _DEVICE_CLASS.get(spec["device_class"])
        self._attr_device_info = {
            "identifiers": {(DOMAIN, device.host, device.port, device.slave)},
            "name": device.name,
            "manufacturer": "Phnix",
            "model": "KHX R290 (WarmLink 644)",
        }

    @property
    def native_value(self) -> float | None:
        return self._device.value(self._address, self._scale, self._signed)


# State names are stable across card layouts and renamed device labels.
METRICS = {
    "operating_state": ("Operating state", None),
    "fan_count": ("Fans displayed", None),
    "fault_status": ("Controller diagnostics", None),
    "thermal_source": ("Thermal source", None),
    "heating_power": ("Thermal power", "W"),
    "cop": ("COP", None),
    "starts_today": ("Compressor starts today", None),
    "average_run": ("Average completed cycle", "min"),
    "runtime_today": ("Compressor runtime today", "min"),
    "minimum_today": ("At minimum frequency today", "min"),
    "defrosts_today": ("Defrost starts today", None),
    "defrost_minutes_today": ("Defrost today", "min"),
    "electricity_today": ("Sampled electricity today", "kWh"),
    "heat_today": ("Thermal energy today", "kWh"),
    "cop_today": ("Daily energy ratio", None),
    "cop_month": ("Monthly energy ratio", None),
    "cost_today": ("Electricity cost today", None),
}


class Metric(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, device, key, currency):
        super().__init__(device.coordinator)
        self.device = device
        self.key = key
        self._attr_name, unit = METRICS[key]
        self.entity_id = device.entity_id("sensor", {"key": "khx_" + key})
        self._attr_unique_id = f"{device.host}_khx_{key}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, device.host, device.port, device.slave)}
        }
        self._attr_native_unit_of_measurement = (
            currency if key == "cost_today" else unit
        )
        if key == "heating_power":
            self._attr_device_class = SensorDeviceClass.POWER

    @property
    def native_value(self):
        value = self.device.monitor.values.get(self.key)
        return round(value, 3) if isinstance(value, float) else value

    @property
    def extra_state_attributes(self):
        monitor = self.device.monitor
        if self.key == "fault_status":
            return {
                "active": monitor.active,
                "history": monitor.state.get("history", []),
                "missing_registers": sorted(self.device.plan.missing),
            }
        if self.key == "operating_state":
            return {
                **self.device.card_meta,
                "model": monitor.options.get("model", "Auto"),
                "plate_heater": monitor.options.get("plate_heater", "Unspecified"),
                "aux_watts": monitor.options.get("aux_watts", 0),
                "prefix": self.device.entity_id("sensor", {"key": "x"})[7:-1],
            }
        return None
