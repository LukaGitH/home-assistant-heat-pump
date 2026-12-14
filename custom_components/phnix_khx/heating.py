"""Optional heating registers. Neither option changes controller settings."""

DYNAMIC_TARGET = {
    "key": "dynamic_heating_target",
    "name": "Dynamic heating target",
    "address": 1158,
    "scale": 0.1,
    "unit": "°C",
    "signed": True,
    "precision": 1,
    "device_class": "temperature",
}

HEATING_LIMIT = {
    "key": "heating_outlet_limit",
    "name": "Heating outlet limit",
    "address": 1228,
    "scale": 0.1,
    "unit": "°C",
    "min": 20,
    "max": 85,
    "step": 1,
}


CURVE_NUMBERS = [
    {
        "key": "heating_curve_slope",
        "name": "Heating curve slope",
        "address": 1234,
        "scale": 0.1,
        "unit": None,
        "min": 0,
        "max": 3.5,
        "step": 0.1,
    },
    {
        "key": "heating_curve_offset",
        "name": "Heating curve offset at 0 °C",
        "address": 1235,
        "scale": 0.1,
        "unit": "°C",
        "min": 0,
        "max": 85,
        "step": 1,
    },
]


def valid_curve_raw(address, raw):
    if raw is None:
        return False
    if address == 1234:
        return 0 <= raw <= 35
    return address == 1235 and 0 <= raw <= 850 and raw % 10 == 0
