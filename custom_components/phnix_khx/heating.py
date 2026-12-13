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
