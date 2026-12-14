"""Phnix KHX heat pump integration."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import timedelta
from pathlib import Path

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_HOST,
    CONF_NAME,
    CONF_PORT,
    CONF_SCAN_INTERVAL,
    CONF_SLAVE,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLAVE,
    DOMAIN,
    NUMBERS,
    SELECTS,
    SENSORS,
    SWITCHES,
)
from .controller import CONTACTS, FAULTS, OUTPUTS, PollPlan
from .heating import CURVE_NUMBERS, DYNAMIC_TARGET, HEATING_LIMIT, valid_curve_raw
from .modbus import ModbusClient, ModbusError
from .models import profile
from .shared import SharedHubClient

_LOGGER = logging.getLogger(__name__)
PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.NUMBER,
    Platform.SWITCH,
    Platform.SELECT,
    Platform.BINARY_SENSOR,
]

_DEVICE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): cv.string,
        vol.Optional(CONF_NAME, default=DEFAULT_NAME): cv.string,
        vol.Optional(CONF_PORT, default=DEFAULT_PORT): cv.port,
        vol.Optional(CONF_SLAVE, default=DEFAULT_SLAVE): cv.positive_int,
        vol.Optional(
            CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
        ): cv.positive_int,
    }
)
CONFIG_SCHEMA = vol.Schema(
    {DOMAIN: vol.All(cv.ensure_list, [_DEVICE_SCHEMA])},
    extra=vol.ALLOW_EXTRA,
)


class PhnixKHXDevice:
    """Runtime objects shared by the entities for one heat pump."""

    def __init__(
        self,
        name: str,
        host: str,
        port: int,
        slave: int,
        client: ModbusClient | SharedHubClient,
        coordinator: DataUpdateCoordinator[dict[int, int]],
    ) -> None:
        self.profile = profile({})
        self.curve_enabled = False
        self.offset_enabled = False
        self.weather_compensation = False
        self.heating_limit = False
        self.name = name
        self.host = host
        self.port = port
        self.slave = slave
        self.client = client
        self.coordinator = coordinator

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, self.host, self.port, self.slave)},
            "name": self.name,
            "manufacturer": self.profile.brand,
            "model": self.profile.model,
        }

    def entity_id(self, domain: str, spec: dict) -> str:
        """Keep shared controls separate from the existing YAML entities."""
        prefix = "phnix_khx_shared_" if isinstance(self.client, SharedHubClient) else ""
        return f"{domain}.{prefix}{spec.get('object_id', spec['key'])}"

    async def write_register(self, address, value):
        """Keep verified UI writes ordered with the entire polling cycle."""
        async with self.io_lock:
            if address == 1158 and self.weather_compensation:
                raise ModbusError("Weather compensation controls the heating target")
            if address in (1234, 1235):
                if (
                    not self.curve_enabled
                    or (address == 1235 and not self.offset_enabled)
                    or not any(spec["address"] == address for spec in CURVE_NUMBERS)
                    or not valid_curve_raw(address, value)
                ):
                    raise ModbusError("Invalid or unsupported curve setting")
                current = await self.client.read_register(address)
                if not valid_curve_raw(address, current) or current != self.raw(
                    address
                ):
                    raise ModbusError(
                        "Curve changed or unavailable. Wait for refresh and reset the preview."
                    )
            if address == 1228:
                if not self.heating_limit or value % 10 or not 200 <= value <= 850:
                    raise ModbusError("Invalid or disabled heating outlet limit")
                current = await self.client.read_register(1228)
                maximum = await self.client.read_register(1238)
                if not 200 <= current <= 850 or not 400 <= maximum <= 950:
                    raise ModbusError("Cannot verify outlet limits")
                if value > maximum:
                    raise ModbusError(
                        "Heating limit exceeds the overall outlet maximum"
                    )
            await self.client.write_register(address, value)
            if (
                isinstance(self.client, ModbusClient)
                and await self.client.read_register(address) != value
            ):
                raise ModbusError(f"Readback failed at {address}")
            self.coordinator.data[address] = value
            self.coordinator.async_update_listeners()

    def raw(self, address: int) -> int | None:
        """Return a raw register value."""
        return self.coordinator.data.get(address)

    def value(
        self, address: int, scale: float = 1.0, signed: bool = False
    ) -> float | None:
        """Return a scaled register value."""
        from .modbus import signed16

        raw = self.coordinator.data.get(address)
        if raw is None:
            return None
        return (signed16(raw) if signed else raw) * scale


def all_addresses() -> list[int]:
    """Return all registers used by this integration."""
    return sorted({item["address"] for item in SENSORS + NUMBERS + SWITCHES + SELECTS})


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Import any legacy YAML entries into the UI-managed config-entry system."""
    from homeassistant.components import websocket_api

    from .history import graph_history

    websocket_api.async_register_command(hass, graph_history)
    if "frontend" in hass.config.components:
        from homeassistant.components.frontend import add_extra_js_url
        from homeassistant.components.http import StaticPathConfig

        url = "/phnix_khx/heat-pump.js"
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    url, str(Path(__file__).with_name("heat-pump.js")), False
                )
            ]
        )
        add_extra_js_url(hass, url + "?v=1.9.0")
    for device_config in config.get(DOMAIN, []):
        hass.async_create_task(
            hass.config_entries.flow.async_init(
                DOMAIN,
                context={"source": "import"},
                data=device_config,
            )
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a configured heat pump."""
    entry_values = {**entry.data, **entry.options}
    values = {
        CONF_NAME: entry.title or DEFAULT_NAME,
        CONF_HOST: entry_values[CONF_HOST],
        CONF_PORT: entry_values.get(CONF_PORT, DEFAULT_PORT),
        CONF_SLAVE: entry_values.get(CONF_SLAVE, DEFAULT_SLAVE),
        CONF_SCAN_INTERVAL: entry_values.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
    }
    client: ModbusClient | SharedHubClient
    if "hub" in entry_values:
        client = SharedHubClient(hass, entry_values["hub"], values[CONF_SLAVE])
    else:
        client = ModbusClient(values[CONF_HOST], values[CONF_PORT], values[CONF_SLAVE])

    from .performance import Monitor

    store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
    monitor = Monitor(
        await store.async_load(), entry.options, values[CONF_SCAN_INTERVAL]
    )
    weather = entry.options.get("weather_compensation", False)
    limit = entry.options.get("heating_limit", False)
    sensors = SENSORS + ([DYNAMIC_TARGET] if weather else [])
    numbers = NUMBERS + ([HEATING_LIMIT] if limit else [])
    plan = PollPlan(sensors, numbers, SWITCHES, SELECTS)
    curve = weather and entry.options.get("model") == "CH-HP15UIMPZM"
    if curve:
        plan.controls.update({1234, 1235})
    last_save = 0.0
    io_lock = asyncio.Lock()

    async def _update() -> dict[int, int]:
        try:
            nonlocal last_save
            now = time.monotonic()
            async with io_lock:
                data = await plan.poll(client, now)
            monitor.update(data, dt_util.now(), hass.states.get)
            if now - last_save >= 180:
                store.async_delay_save(lambda: monitor.state, 15)
                last_save = now
            return data
        except ModbusError as err:
            raise UpdateFailed(str(err)) from err

    coordinator: DataUpdateCoordinator[dict[int, int]] = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name=f"phnix_khx_{values[CONF_NAME]}",
        update_method=_update,
        update_interval=timedelta(seconds=values[CONF_SCAN_INTERVAL]),
    )
    try:
        await coordinator.async_config_entry_first_refresh()
    except (ModbusError, UpdateFailed) as err:
        raise ConfigEntryNotReady(
            f"Unable to read registers from {values[CONF_HOST]}"
        ) from err

    device = PhnixKHXDevice(
        name=values[CONF_NAME],
        host=values[CONF_HOST],
        port=values[CONF_PORT],
        slave=values[CONF_SLAVE],
        client=client,
        coordinator=coordinator,
    )
    device.profile = profile(entry.options)
    device.curve_enabled = curve
    device.offset_enabled = curve and entry.options.get("verified_offset", False)
    device.weather_compensation = weather
    device.heating_limit = limit
    device.io_lock = io_lock
    device.card_meta = {}
    device.monitor = monitor
    device.store = store

    async def save_on_stop(event):
        await store.async_save(monitor.state)

    entry.async_on_unload(
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, save_on_stop)
    )
    device.plan = plan
    entry.runtime_data = device
    _LOGGER.info(
        "WarmLink 644 %s (%s) ready: %d/%d registers readable",
        device.name,
        device.host,
        len(coordinator.data),
        len(plan.live | plan.controls | plan.slow | set(FAULTS)),
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Resolve actual registry IDs so existing, renamed and additional devices
    # never send controls to another pump with the default ID.
    def refresh_map():
        ids = {}
        registry = er.async_get(hass)
        names = {
            (domain, s["key"]): s.get("object_id", s["key"])
            for domain, group in [
                ("switch", SWITCHES),
                ("sensor", SENSORS),
                ("select", SELECTS),
                ("number", NUMBERS),
            ]
            for s in group
        }
        for item in er.async_entries_for_config_entry(registry, entry.entry_id):
            domain = item.entity_id.split(".")[0]
            key = item.unique_id.removeprefix(device.host + "_")
            ids[f"{domain}.{names.get((domain, key), key)}"] = item.entity_id
        settings = []
        for domain, group in [
            ("number", NUMBERS),
            ("select", SELECTS),
            ("switch", SWITCHES),
        ]:
            for spec in group:
                if spec["address"] not in {
                    1011,
                    1012,
                    1016,
                    1157,
                    1158,
                    1159,
                    1219,
                    1220,
                    1129,
                }:
                    settings.append(
                        [
                            f"{domain}.{spec.get('object_id', spec['key'])}",
                            "Overall outlet maximum"
                            if spec["address"] == 1238
                            else spec["name"],
                        ]
                    )
        device.card_meta = {
            "weather_compensation": weather,
            "offset_enabled": device.offset_enabled,
            "heating_limit": limit,
            "overrides": ids,
            "outputs": {str(bit): label for bit, label in OUTPUTS.items()},
            "contacts": {str(bit): label for bit, label in CONTACTS.items()},
            "settings": settings,
        }
        coordinator.async_update_listeners()

    refresh_map()

    async def registry_changed(event):
        if event.data.get("action") == "update" and "entity_id" in event.data.get(
            "changes", {}
        ):
            refresh_map()

    entry.async_on_unload(
        hass.bus.async_listen("entity_registry_updated", registry_changed)
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the config entry and its platforms."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.store.async_save(entry.runtime_data.monitor.state)
    return unloaded


async def async_remove_entry(hass, entry):
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
