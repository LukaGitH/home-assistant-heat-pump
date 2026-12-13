"""Electrical input calculations."""

import unittest
from types import SimpleNamespace

from custom_components.phnix_khx.power import estimate, meter_watts


class PowerTest(unittest.TestCase):
    def test_voltage_bands(self):
        self.assertEqual(estimate(230, 4, 1), 920)
        self.assertEqual(estimate(400, 4, 0.91), 2521.9)
        self.assertEqual(estimate(400, 0, 1), 0)
        for v, a in [(None, 4), (400, None), (290, 3), (230, -1)]:
            self.assertIsNone(estimate(v, a, 1))

    def test_meter(self):
        for raw, unit, expected in [
            ("2.45", "kW", 2450),
            ("0", "W", 0),
            ("42", "kWh", None),
            ("unknown", "W", None),
            ("nan", "W", None),
            ("unavailable", "W", None),
        ]:
            self.assertEqual(
                meter_watts(
                    SimpleNamespace(state=raw, attributes={"unit_of_measurement": unit})
                ),
                expected,
            )
        self.assertIsNone(meter_watts(None))
