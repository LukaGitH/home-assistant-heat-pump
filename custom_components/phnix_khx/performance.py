"""Sampled statistics. No invented flow rates or nominal COP substitutions."""

from __future__ import annotations

import math

from .controller import FAULTS, faults, operating_state
from .models import profile
from .power import estimate, meter_watts

FLOW_UNITS = {"m³/h": 1, "m3/h": 1, "l/min": 0.06, "l/h": 0.001, "l/s": 3.6}


def number(state):
    try:
        n = float(state.state)
    except (TypeError, AttributeError, ValueError):
        return None
    return n if math.isfinite(n) else None


def performance(data, opts, get):
    """Return input W, output W, COP, source. Never combine independent methods."""
    if opts.get("power_sensor"):
        watts = meter_watts(get(opts["power_sensor"]))
    else:
        amps = data.get(2057)
        watts = estimate(
            data.get(2062),
            amps / 10 if amps is not None and amps < 32768 else None,
            opts.get("power_factor", 1),
        )
    heat = cop = None
    source = "unconfigured"
    if opts.get("heat_sensor"):
        source = "heat meter"
        heat = meter_watts(get(opts["heat_sensor"]))
    elif opts.get("flow_sensor"):
        source = "water flow"
        sensor = get(opts["flow_sensor"])
        flow = number(sensor)
        unit = (
            str(sensor.attributes.get("unit_of_measurement") or "").lower()
            if sensor
            else ""
        )
        scale = FLOW_UNITS.get(unit)
        if scale and flow is not None and flow >= 0 and 2045 in data and 2046 in data:
            from .modbus import signed16

            delta = (signed16(data[2046]) - signed16(data[2045])) / 10
            heat = 1163 * flow * scale * delta
    elif opts.get("cop_sensor"):
        source = "external COP"
        cop = number(get(opts["cop_sensor"]))
        if watts is not None and cop is not None:
            heat = max(0, watts - opts.get("aux_watts", 0)) * cop
    if (
        heat is not None
        and watts is not None
        and watts > 0
        and source != "external COP"
    ):
        cop = heat / watts
    return watts, heat, cop, source


class Monitor:
    def __init__(self, state, options, interval):
        self.state = state or {}
        self.options = options
        self.interval = interval
        self.last = None
        self.second = 0
        self.values = {}
        self.cycle = None

    def update(self, data, now, get):
        state = self.state
        mode = operating_state(data)
        rpm = data.get(2075, 0)
        self.second = self.second + 1 if 0 < rpm < 4000 else 0
        if self.second >= 2:
            state["dual"] = True
        fans = profile(self.options).fans or (2 if state.get("dual") else 1)
        watts, heat, cop, source = performance(data, self.options, get)
        active = faults(data)
        if all(a in data for a in FAULTS):
            previous = state.get("active", [])
            for label in sorted(set(previous) ^ set(active)):
                history = state.setdefault("history", [])
                history.insert(
                    0,
                    f"{now:%Y-%m-%d %H:%M} · {'Active' if label in active else 'Cleared'} · {label}",
                )
                del history[25:]
            state["active"] = active
        day = now.date().isoformat()
        month = day[:7]
        if state.get("month") != month:
            state.update(month=month, monthly={})
        if state.get("day") != day:
            state.update(day=day, today={})
        today = state["today"]
        hz = data.get(2072)
        run = hz > 0 if hz is not None else None
        defrost = mode == "Defrosting" if mode else None
        if self.last:
            prev, was_run, was_defrost, old_w, old_heat, old_min = self.last
            dt = now.timestamp() - prev.timestamp()
            if 0 < dt <= max(90, self.interval * 2 + 30):
                if prev.date() != now.date():
                    dt = min(
                        dt,
                        (
                            now - now.replace(hour=0, minute=0, second=0, microsecond=0)
                        ).total_seconds(),
                    )
                if was_run is False and run:
                    self.cycle = now.timestamp()
                if self.cycle and was_run and run is False:
                    today["completed"] = today.get("completed", 0) + 1
                    today["completed_seconds"] = (
                        today.get("completed_seconds", 0) + now.timestamp() - self.cycle
                    )
                    self.cycle = None
                for key, old, new in [
                    ("runs", was_run, run),
                    ("defrosts", was_defrost, defrost),
                ]:
                    if old is False and new:
                        today[key] = today.get(key, 0) + 1
                if was_run:
                    today["runtime"] = today.get("runtime", 0) + dt
                    if old_min:
                        today["minimum"] = today.get("minimum", 0) + dt
                if was_defrost:
                    today["defrost_time"] = today.get("defrost_time", 0) + dt
                if old_w is not None and not self.options.get("power_sensor"):
                    today["estimated_input"] = True
                for bucket in [today, state["monthly"]]:
                    if old_w is not None:
                        bucket["input"] = bucket.get("input", 0) + old_w * dt / 3600000
                    if old_heat is not None:
                        bucket["heat"] = bucket.get("heat", 0) + old_heat * dt / 3600000
                        if old_w is not None:
                            bucket["paired_heat"] = (
                                bucket.get("paired_heat", 0) + old_heat * dt
                            )
                            bucket["paired_input"] = (
                                bucket.get("paired_input", 0) + old_w * dt
                            )
            else:
                self.cycle = None
        if run is None:
            self.cycle = None
        self.last = now, run, defrost, watts, heat, bool(run and hz == data.get(1219))

        def ratio(bucket):
            return (
                bucket.get("paired_heat", 0) / bucket["paired_input"]
                if bucket.get("paired_input", 0) > 0
                else None
            )

        def minutes(key):
            return round(today.get(key, 0) / 60, 1)

        self.values = {
            "operating_state": mode,
            "fan_count": fans,
            "fault_status": (f"{len(active)} active" if active else "Clear")
            if all(a in data for a in FAULTS)
            else (f"{len(active)} active (partial)" if active else "Incomplete"),
            "heating_power": heat,
            "cop": cop,
            "thermal_source": source,
            "average_run": today["completed_seconds"] / 60 / today["completed"]
            if today.get("completed")
            else None,
            "starts_today": today.get("runs", 0),
            "runtime_today": minutes("runtime"),
            "minimum_today": minutes("minimum"),
            "defrosts_today": today.get("defrosts", 0),
            "defrost_minutes_today": minutes("defrost_time"),
            "electricity_today": today.get("input"),
            "heat_today": today.get("heat"),
            "cop_today": ratio(today),
            "cop_month": ratio(state["monthly"]),
            "cost_today": today["input"] * self.options["tariff"]
            if "input" in today and self.options.get("tariff")
            else None,
        }
        self.active = active
