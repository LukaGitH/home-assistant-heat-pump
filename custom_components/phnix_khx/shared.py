"""Use the native Modbus hub's connection and request lock."""

from __future__ import annotations

import asyncio
import logging

from homeassistant.core import HomeAssistant

from .modbus import ModbusError

_LOGGER = logging.getLogger(__name__)


class SharedHubClient:
    """Proxy single-register requests through an existing HA Modbus hub."""

    def __init__(self, hass: HomeAssistant, name: str, unit: int) -> None:
        self.hass = hass
        self.name = name
        self.unit = unit
        self._lock = asyncio.Lock()
        self._hub = None

    async def _call(self, address: int, value: int, function: str):
        try:
            if self._hub is None:
                if "modbus" not in self.hass.config.components:
                    raise ModbusError(
                        "The Home Assistant Modbus integration is unavailable"
                    )
                from homeassistant.components.modbus import get_hub

                self._hub = get_hub(self.hass, self.name)
            response = await self._hub.async_pb_call(
                self.unit, address, value, function
            )
        except (ImportError, KeyError, AttributeError, OSError, ValueError) as err:
            raise ModbusError(f"Cannot use Modbus hub {self.name}: {err}") from err
        if response is None or response.isError():
            self._hub = None
            raise ModbusError(f"{self.name} failed at register {address}")
        return response

    async def _read(self, address: int) -> int:
        response = await self._call(address, 1, "holding")
        if len(response.registers) != 1:
            raise ModbusError(f"Invalid register count at {address}")
        return response.registers[0]

    async def read_register(self, address: int) -> int:
        async with self._lock:
            return await self._read(address)

    async def read_registers(self, addresses: list[int]) -> dict[int, int]:
        # Avoid publishing a pre-write snapshot after a concurrent UI change.
        async with self._lock:
            data = {}
            failures = 0
            for address in addresses:
                try:
                    data[address] = await self._read(address)
                    failures = 0
                except ModbusError as err:
                    failures += 1
                    if failures >= 3:
                        raise
                    _LOGGER.warning("%s", err)
                await asyncio.sleep(0.1)
            if not data:
                raise ModbusError(f"No response from {self.name}")
            return data

    async def write_register(self, address: int, value: int) -> int:
        async with self._lock:
            await self._call(address, value, "write_register")
            if await self._read(address) != value:
                raise ModbusError(f"Could not confirm change at {address}")
            return value
