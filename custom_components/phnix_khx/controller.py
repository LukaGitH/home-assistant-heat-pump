"""KHX controller status and faults (R290 manual, PDF pages 62–70)."""

from __future__ import annotations

MODES = {0: "Cooling", 1: "Heating", 2: "Defrosting", 3: "Disinfection", 4: "Hot water"}
OUTPUTS = {
    0: "Compressor",
    2: "Fan high speed",
    3: "Fan low speed",
    4: "Main circulation pump",
    5: "DHW pump",
    6: "Four-way valve",
    7: "Electric heater stage 1",
    8: "Electric heater stage 2",
    9: "Hot water 3-way valve",
    10: "Alarm",
    11: "Crankcase heater",
    12: "Bottom plate heater",
    13: "Air conditioning pump",
    14: "Hydraulic module heater",
    15: "Water tank heater",
}
CONTACTS = {
    0: "High pressure",
    1: "Low pressure",
    2: "Water flow",
    3: "Heater overload",
    4: "Remote input",
    5: "Air conditioning mode",
    6: "Hot water mode",
    9: "Air conditioning",
}
FAULTS = {
    2081: dict(
        enumerate(
            [
                "IPM overcurrent",
                "Compressor drive",
                "Compressor overcurrent",
                "Missing input phase",
                "IPM current sensor",
                "Drive board overtemperature",
                "Precharge",
                "DC bus high voltage",
                "DC bus low voltage",
                "AC undervoltage",
                "AC overcurrent shutdown",
                "Input voltage sensor",
                "DSP to PFC link",
                "Drive board temperature sensor",
                "DSP to communications board link",
                "Main board link",
            ]
        )
    ),
    2082: {
        0: "IPM overheating",
        1: "Missing compressor phase",
        3: "Input current sensor",
        6: "EEPROM",
        7: "AC overvoltage",
        15: "Compressor overspeed",
    },
    2083: {
        0: "Current-limited compressor",
        1: "Compressor field weakening",
        2: "Power module temperature warning",
        4: "Input current limiting",
        5: "EEPROM warning",
        7: "E2 startup inhibited",
    },
    2085: {
        2: "Heating return sensor",
        3: "Heating outlet sensor",
        4: "High pressure",
        6: "Low pressure",
        8: "Water flow protection",
        9: "Heater overload",
        10: "Frost protection stage 1",
        11: "Frost protection stage 2",
        12: "System frost protection",
        14: "Room temperature sensor",
    },
    2086: {
        0: "Discharge overtemperature",
        3: "Fan 1 speed limited",
        4: "Fan 2 speed limited",
        5: "Excessive water temperature difference",
        6: "Outlet too hot",
        7: "Mixer outlet sensor",
        8: "DHW return sensor",
        9: "DHW outlet sensor",
    },
    2087: {
        4: "Repeated high pressure",
        6: "Repeated low pressure",
        8: "Repeated water flow protection",
        9: "Repeated heater overtemperature",
        12: "Repeated frost protection",
    },
    2088: {
        0: "Repeated discharge overtemperature",
        2: "Repeated excessive water temperature difference",
        3: "Repeated low outlet temperature",
        4: "Repeated high outlet temperature",
    },
    2089: {
        0: "Water inlet sensor",
        1: "Water outlet sensor",
        2: "Coil sensor",
        3: "Ambient sensor",
        4: "Return air sensor",
        5: "Frost sensor",
        6: "Outlet coil sensor",
        9: "EVI inlet sensor",
        10: "EVI outlet sensor",
        11: "Discharge sensor",
        13: "Pressure sensor",
        14: "Low ambient protection",
        15: "Low outlet protection",
    },
    2090: {
        8: "Tank temperature sensor",
        11: "Fan 1 failure",
        12: "Fan 2 failure",
        13: "Fan 1 communication (E081)",
        14: "Hydraulic module communication",
        15: "Fan 2 communication (E082)",
    },
}


def faults(data):
    return [
        f"{address}.{bit} · {name}"
        for address, table in FAULTS.items()
        for bit, name in table.items()
        if data.get(address, 0) & (1 << bit)
    ]


def operating_state(data):
    if data.get(2019, 0) & (1 << 10):
        return "Fault"
    if data.get(2011) == 0:
        return "Off"
    if data.get(2011) != 1:
        return None
    if data.get(2012) == 2:
        return "Defrosting"
    if data.get(2072) == 0 and not data.get(2019, 0) & (
        (1 << 7) | (1 << 8) | (1 << 14) | (1 << 15)
    ):
        return "Standby"
    return MODES.get(data.get(2012))


class PollPlan:
    """One serialized batch per coordinator refresh. Do not retain a failed read."""

    def __init__(self, sensors, numbers, switches, selects):
        self.live = {s["address"] for s in sensors} | {1011, 1016}
        self.live.discard(1012)
        self.controls = {
            s["address"]
            for s in switches + selects + numbers
            if s["address"] in {1012, 1157, 1158, 1159, 1219, 1220, 1228} - self.live
        }
        self.slow = (
            {s["address"] for s in switches + selects + numbers}
            - self.live
            - self.controls
        )
        self.cache = {}
        self.last = {}
        self.missing = set()
        self.alarm = False

    async def poll(self, client, now):
        due = set(self.live)
        groups = [
            ("controls", 60, self.controls),
            ("settings", 300, self.slow),
            ("faults", 60, set(FAULTS)),
        ]
        pending = []
        for key, period, addresses in groups:
            if now - self.last.get(key, -10000) >= period:
                pending.append(key)
                due.update(addresses)
        # Some firmware omits entire fault words. A failed optional read should
        # not invalidate a good batch of temperatures.
        values = await client.read_registers(sorted(due - set(FAULTS)))
        if not self.live.intersection(values):
            from .modbus import ModbusError

            raise ModbusError("No live telemetry returned")
        alarm = bool(values.get(2019, 0) & 1024)
        if alarm != self.alarm and "faults" not in pending:
            pending.append("faults")
            due.update(FAULTS)
        self.alarm = alarm
        if "faults" in pending:
            from .modbus import ModbusError

            try:
                values.update(await client.read_registers(sorted(FAULTS)))
            except ModbusError:
                pass
        for key in pending:
            self.last[key] = now
        for address in due:
            self.cache.pop(address, None)
        self.cache.update(values)
        self.missing = set(FAULTS) - self.cache.keys()
        return self.cache
