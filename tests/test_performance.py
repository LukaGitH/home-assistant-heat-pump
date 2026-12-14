import unittest
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

from custom_components.phnix_khx.const import NUMBERS, SELECTS, SENSORS, SWITCHES
from custom_components.phnix_khx.controller import (
    FAULTS,
    PollPlan,
    faults,
    operating_state,
)
from custom_components.phnix_khx.modbus import ModbusError
from custom_components.phnix_khx.performance import Monitor, performance


def reading(value, unit=""):
    return SimpleNamespace(state=str(value), attributes={"unit_of_measurement": unit})


class TestMonitor(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.data = {
            **dict.fromkeys(FAULTS, 0),
            2011: 1,
            2012: 1,
            2019: 4117,
            2045: 400,
            2046: 440,
            2072: 50,
            1219: 50,
        }
        self.inputs = {
            "w": reading(2, "kW"),
            "q": reading(8, "kW"),
            "flow": reading(25, "L/min"),
            "cop": reading(3),
        }
        self.opts = {"power_sensor": "w"}
        self.time = datetime(2026, 1, 1, 12, tzinfo=UTC)

    def test_rolling_samples(self):
        monitor = Monitor({}, self.opts, 10)
        for seconds in (0, 15, 59, 60):
            monitor.update(
                self.data, self.time + timedelta(seconds=seconds), self.inputs.get
            )
        rows = monitor.state["samples"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][1:7], [40, 44, None, 50, 2000, None])
        restored = Monitor(monitor.state, self.opts, 10)
        restored.update(self.data, self.time + timedelta(seconds=70), self.inputs.get)
        self.assertEqual(len(restored.state["samples"]), 2)
        restored.update(self.data, self.time + timedelta(days=1), self.inputs.get)
        self.assertEqual(restored.state["samples"][0], rows[1])
        restored.update(self.data, self.time + timedelta(days=3), self.inputs.get)
        self.assertEqual(len(restored.state["samples"]), 1)

    def test_estimated_input_survives_meter_change_until_midnight(self):
        monitor = Monitor({}, {}, 10)
        data = self.data | {2062: 230, 2057: 40}
        for seconds in (0, 10):
            monitor.update(
                data, self.time + timedelta(seconds=seconds), self.inputs.get
            )
        self.assertTrue(monitor.state["today"]["estimated_input"])
        meter = Monitor(monitor.state, self.opts, 10)
        for seconds in (20, 30):
            meter.update(data, self.time + timedelta(seconds=seconds), self.inputs.get)
        self.assertTrue(meter.state["today"]["estimated_input"])
        for seconds in (0, 10):
            meter.update(
                data, self.time + timedelta(days=1, seconds=seconds), self.inputs.get
            )
        self.assertNotIn("estimated_input", meter.state["today"])
        self.assertGreater(meter.values["electricity_today"], 0)

    def test_heat(self):
        def calc(**options):
            return performance(self.data, self.opts | options, self.inputs.get)

        self.assertEqual(calc()[1:3], (None, None))
        self.assertEqual(calc(heat_sensor="q")[1:3], (8000, 4))
        self.assertEqual(calc(flow_sensor="flow")[1:3], (6978, 3.489))
        self.assertEqual(calc(cop_sensor="cop", aux_watts=170)[1:3], (5490, 3))
        self.inputs["w"] = reading(0, "W")
        self.assertIsNone(calc(heat_sensor="q")[2])
        self.assertIsNone(calc(flow_sensor="missing")[1])
        self.inputs["flow"] = reading(1, "RPM")
        self.assertIsNone(calc(flow_sensor="flow")[1])

    def test_modes(self):
        self.assertEqual(operating_state(self.data), "Heating")
        for a, b in [
            (0, "Cooling"),
            (2, "Defrosting"),
            (3, "Disinfection"),
            (4, "Hot water"),
        ]:
            self.assertEqual(operating_state(self.data | {2012: a}), b)
        self.assertEqual(operating_state({2011: 0}), "Off")
        self.assertEqual(operating_state(self.data | {2072: 0}), "Standby")
        self.assertEqual(operating_state({2019: 1024}), "Fault")
        for address, table in FAULTS.items():
            for bit, label in table.items():
                self.assertEqual(
                    faults({address: 1 << bit}), [f"{address}.{bit} · {label}"]
                )

    def test_flow_from_independent_cop(self):
        monitor = Monitor({}, self.opts | {"cop_sensor": "cop", "aux_watts": 170}, 10)
        self.inputs.update(w=reading(2380, "W"), cop=reading(3.4))

        def sample(t, extra):
            monitor.update(
                self.data | {2045: 415, 2046: 444} | extra,
                self.time + timedelta(seconds=t),
                self.inputs.get,
            )
            return monitor.values["estimated_flow"]

        for t in range(0, 60, 10):
            self.assertIsNone(sample(t, {}))
        self.assertEqual(sample(60, {}), 37.1)
        self.assertEqual(sample(70, {2046: 430}), 37.1)
        self.assertEqual(monitor.values["cop"], 3.4)
        self.assertEqual(monitor.values["heating_power"], 7514)
        self.assertIsNone(sample(80, {2012: 2}))
        self.assertIsNone(sample(90, {}))
        for t in range(100, 160, 10):
            result = sample(t, {2046: 445})
        self.assertEqual(result, 35.9)
        self.assertIsNone(sample(300, {}))

    def test_flow_inputs_and_modes(self):
        for invalid in [
            {2012: 0},
            {2012: 4},
            {2072: 0},
            {2019: 1},
            {2046: 408},
            {2046: 399},
            {2045: None},
        ]:
            monitor = Monitor({}, {"heat_sensor": "q"}, 30)
            for t in (0, 30, 60):
                monitor.update(
                    self.data, self.time + timedelta(seconds=t), self.inputs.get
                )
            self.assertEqual(monitor.values["estimated_flow"], 28.7)
            data = {k: v for k, v in (self.data | invalid).items() if v is not None}
            monitor.update(data, self.time + timedelta(seconds=90), self.inputs.get)
            self.assertIsNone(monitor.values["estimated_flow"])
            self.assertTrue(monitor.flow.reason)
        for opts in ({}, {"flow_sensor": "flow"}, {"heat_sensor": "missing"}):
            monitor = Monitor({}, opts, 30)
            for t in (0, 30, 60):
                monitor.update(
                    self.data, self.time + timedelta(seconds=t), self.inputs.get
                )
            self.assertIsNone(monitor.values["estimated_flow"])

    def test_tracking(self):
        m = Monitor({}, self.opts | {"heat_sensor": "q", "tariff": 0.2}, 30)

        def tick(sec, extra):
            m.update(
                self.data | extra, self.time + timedelta(seconds=sec), self.inputs.get
            )
            return m.values

        tick(0, {2072: 0})
        self.assertEqual(tick(30, {2075: 600, 2085: 256})["fan_count"], 1)
        self.assertEqual(tick(60, {2075: 602, 2012: 2})["fan_count"], 2)
        r = tick(90, {2072: 0, 2075: 0})
        self.assertEqual(r["fan_count"], 2)
        self.assertEqual(r["runtime_today"], 1)
        self.assertEqual(r["minimum_today"], 1)
        self.assertEqual(r["average_run"], 1)
        self.assertEqual(r["starts_today"], 1)
        self.assertEqual(r["defrosts_today"], 1)
        self.assertEqual(r["defrost_minutes_today"], 0.5)
        self.assertAlmostEqual(r["cost_today"], 0.01)
        self.assertEqual(r["cop_today"], 4)
        self.assertEqual(len(m.state["history"]), 2)
        self.assertEqual(tick(86400, {})["starts_today"], 0)
        self.assertEqual(m.values["cop_month"], 4)
        self.assertIsNone(tick(86400 * 32, {})["cop_month"])
        m.options["model"] = "KHX-14PY3"
        self.assertEqual(tick(86400 * 32 + 30, {})["fan_count"], 1)

    def test_brand_profiles(self):
        from custom_components.phnix_khx.models import profile

        ch = profile({"model": "CH-HP15UIMPZM"})
        self.assertEqual((ch.brand, ch.fans), ("Cooper & Hunter", 1))
        self.assertEqual(profile({"model": "KHX-14PY3"}).brand, "KAISAI")
        self.assertEqual(profile({"model": "KHX-16PY3"}).fans, 2)
        self.assertIsNone(profile({}).fans)
        other = profile(
            {
                "model": "Other",
                "brand_name": "Example",
                "model_name": "AB",
                "fan_layout": "Dual",
            }
        )
        self.assertEqual((other.brand, other.model, other.fans), ("Example", "AB", 2))

    async def test_polling(self):
        plan = PollPlan(SENSORS, NUMBERS, SWITCHES, SELECTS)
        client = AsyncMock()

        async def read(ids):
            if 2081 in ids:
                raise ModbusError("unsupported")
            return dict.fromkeys(ids, 1)

        client.read_registers.side_effect = read
        data = await plan.poll(client, 0)
        self.assertIn(2045, data)
        self.assertEqual(plan.missing, set(FAULTS))
        data[1158] = 455
        self.assertEqual((await plan.poll(client, 10))[1158], 455)
        self.assertNotIn(1158, client.read_registers.call_args.args[0])
        self.assertEqual((await plan.poll(client, 60))[1158], 1)
        self.assertNotIn(1107, client.read_registers.call_args_list[-2].args[0])
        await plan.poll(client, 301)
        self.assertIn(1107, client.read_registers.call_args_list[-2].args[0])
