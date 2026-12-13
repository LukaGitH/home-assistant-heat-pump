"""Check the Modbus YAML migration without connecting to a gateway."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from custom_components.phnix_khx import (
    PhnixKHXDevice,
    all_addresses,
    number,
    select,
    sensor,
    switch,
)


class EntityIdsTest(unittest.IsolatedAsyncioTestCase):
    async def test_yaml_compatibility(self):
        coordinator = Mock(data={1012: 3})
        device = PhnixKHXDevice("Phnix KHX", "localhost", 502, 1, Mock(), coordinator)
        entities = []
        for platform in (sensor, number, switch, select):
            await platform.async_setup_entry(
                Mock(),
                SimpleNamespace(runtime_data=device, options={}),
                entities.extend,
            )
        by_id = {entity.entity_id: entity for entity in entities}
        self.assertEqual(len(by_id), len(entities))
        expected = {
            "sensor.ac_input_voltage": 2062,
            "sensor.ac_input_current": 2057,
            "sensor.dc_bus_voltage": 2043,
            "sensor.water_in_temperature": 2045,
            "sensor.water_out_temperature": 2046,
            "sensor.dhw_temperature": 2047,
            "sensor.ambient_temperature": 2048,
            "sensor.coil_temperature": 2049,
            "sensor.exhaust_temperature": 2053,
            "sensor.compressor_speed": 2072,
            "sensor.fan_speed": 2074,
            "sensor.fan_2_speed": 2075,
            "sensor.low_pressure": 2069,
            "sensor.operating_mode": 1012,
            "sensor.power_state": 2011,
            "sensor.run_mode_state": 2012,
            "sensor.target_temp_after_limit": 2013,
            "sensor.target_temp_after_compensation": 2014,
            "sensor.output_bits": 2019,
            "sensor.switch_bits": 2034,
            "number.dhw_target_temperature": 1157,
            "number.heating_target_temperature": 1158,
            "number.cooling_target_temperature": 1159,
            "number.power_on_diff_heating": 1160,
            "number.standby_diff_heating": 1161,
            "number.power_on_diff_cooling": 1174,
            "number.standby_diff_cooling": 1175,
            "number.power_on_diff_dhw": 1195,
            "number.standby_diff_dhw": 1196,
            "number.defrost_interval_time": 1107,
            "number.max_defrosting_time": 1124,
            "number.force_switch_mode_time": 1045,
            "number.max_outlet_water_temperature": 1238,
            "switch.power_on_off": 1011,
            "switch.silent_mode": 1016,
            "switch.manual_pump_control": 1202,
            "select.heat_pump_operating_mode": 1012,
            "select.circulation_pump_mode": 1197,
            "select.dhw_pump_mode": 1201,
            "select.electric_heater_location": 1173,
            "select.dhw_temp_sourcing": 1129,
            "number.minimum_compressor_frequency": 1219,
            "number.maximum_compressor_frequency": 1220,
        }
        self.assertEqual(
            {e.entity_id: e._address for e in entities if hasattr(e, "_address")},
            expected,
        )
        self.assertEqual(all_addresses(), sorted(set(expected.values())))
        self.assertEqual(by_id["sensor.operating_mode"].native_value, 3)
        self.assertEqual(
            by_id["select.heat_pump_operating_mode"].current_option,
            "Hot water + heating",
        )
        self.assertEqual(by_id["switch.power_on_off"].unique_id, "localhost_power")
