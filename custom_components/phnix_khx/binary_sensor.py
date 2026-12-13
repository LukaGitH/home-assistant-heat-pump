"""Read-only controller output commands and input contacts."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .controller import CONTACTS, OUTPUTS


async def async_setup_entry(hass, entry, async_add_entities):
    device = entry.runtime_data
    async_add_entities(
        [
            Signal(device, addr, bit, name)
            for addr, table in ((2019, OUTPUTS), (2034, CONTACTS))
            for bit, name in table.items()
            if not (
                addr == 2019
                and bit == 12
                and entry.options.get("plate_heater") == "Not installed"
            )
        ]
    )


class Signal(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True

    def __init__(self, device, address, bit, name):
        super().__init__(device.coordinator)
        self.address = address
        self.mask = 1 << bit
        contact = address == 2034
        key = f"khx_{'contact' if contact else 'output'}_{bit}"
        self.entity_id = device.entity_id("binary_sensor", {"key": key})
        self._attr_unique_id = f"{device.host}_{key}"
        self._attr_name = name + (" contact" if contact else " command")
        self._attr_device_info = {
            "identifiers": {(DOMAIN, device.host, device.port, device.slave)}
        }
        if contact:
            self._attr_device_class = BinarySensorDeviceClass.OPENING
        elif bit == 10:
            self._attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def is_on(self):
        word = self.coordinator.data.get(self.address)
        return bool(word & self.mask) if word is not None else None
