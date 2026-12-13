"""Nameplate profiles for the WarmLink 644 register layout.

A profile describes the retail label and fan layout only. Never infer a
different register map or safe write ranges from a retail model name.
"""

from typing import NamedTuple


class Profile(NamedTuple):
    brand: str
    model: str
    fans: int | None
    badge: str


PROFILES = {
    "Auto": Profile("Unspecified", "WarmLink 644", None, "R290"),
    "CH-HP15UIMPZM": Profile("Cooper & Hunter", "CH-HP15UIMPZM", 1, "C&H"),
    "KHX-09PY1": Profile("KAISAI", "KHX-09PY1", 1, "KHX"),
    "KHX-14PY3": Profile("KAISAI", "KHX-14PY3", 1, "KHX"),
    "KHX-16PY3": Profile("KAISAI", "KHX-16PY3", 2, "KHX"),
    "Other": Profile("Unspecified", "WarmLink 644", None, "R290"),
}

MODEL_LABELS = {
    "Auto": "Automatic fan detection",
    "CH-HP15UIMPZM": "Cooper & Hunter EcoPower CH-HP15UIMPZM",
    **{key: f"KAISAI {key}" for key in PROFILES if key.startswith("KHX-")},
    "Other": "Other compatible brand or model",
}


def profile(options):
    key = options.get("model", "Auto")
    if key != "Other":
        return PROFILES.get(key, PROFILES["Auto"])
    return Profile(
        (options.get("brand_name") or "").strip() or "Unspecified",
        (options.get("model_name") or "").strip() or "WarmLink 644",
        {"Single": 1, "Dual": 2}.get(options.get("fan_layout")),
        "R290",
    )
