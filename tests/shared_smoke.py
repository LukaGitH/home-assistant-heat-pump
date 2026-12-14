"""Run from the repository root with PYTHONPATH=. python tests/shared_smoke.py.

Uses a temporary Home Assistant configuration and a loopback Modbus simulator.
"""

import asyncio
import os
import re
import struct
import tempfile
from pathlib import Path
from unittest.mock import Mock

import yaml
from homeassistant import bootstrap, runner
from homeassistant.exceptions import HomeAssistantError

regs = {
    2011: 1,
    2012: 1,
    2072: 50,
    2075: 0,
    2019: 17,
    2062: 390,
    2057: 40,
    1012: 1,
    2045: 381,
    1158: 460,
    1228: 460,
    1234: 6,
    1235: 450,
    1238: 770,
}
connections = 0


async def server(r, w):
    global connections
    connections += 1
    try:
        while True:
            t, p, l, u, f, a, v = struct.unpack(">HHHBBHH", await r.readexactly(12))
            assert p == 0 and l == 6 and u == 1 and f in (3, 6)
            if f == 6:
                regs[a] = v
            body = (
                struct.pack(">BBH", 3, 2, regs.get(a, 0))
                if f == 3
                else struct.pack(">BHH", 6, a, v)
            )
            w.write(struct.pack(">HHHB", t, 0, len(body) + 1, u) + body)
            await w.drain()
    except asyncio.IncompleteReadError:
        pass
    finally:
        w.close()


async def main(d):
    srv = await asyncio.start_server(server, "127.0.0.1", 0)
    try:
        os.symlink(os.path.abspath("custom_components"), d + "/custom_components")
        await asyncio.to_thread(
            Path(d, "configuration.yaml").write_text,
            f"""http:
  server_host: 127.0.0.1
  server_port: 18147
modbus:
  - name: waveshare1
    host: 127.0.0.1
    type: tcp
    port: {srv.sockets[0].getsockname()[1]}
    sensors:
      - name: Water IN Temperature
        slave: 1
        address: 2045
        scale: 0.1
        precision: 1
        scan_interval: 5
""",
        )
        hass = await bootstrap.async_setup_hass(
            runner.RuntimeConfig(config_dir=d, skip_pip=True)
        )
        await hass.async_start()
        await asyncio.sleep(1)
        flow = hass.config_entries.flow
        step = await flow.async_init("phnix_khx", context={"source": "user"})

        step = await flow.async_configure(step["flow_id"], {"next_step_id": "shared"})

        step = await flow.async_configure(
            step["flow_id"],
            {"name": "Phnix KHX", "hub": "waveshare1", "slave": 1, "scan_interval": 30},
        )

        await hass.async_block_till_done()
        ids = set(hass.states.async_entity_ids())

        import aiohttp

        async with (
            aiohttp.ClientSession() as session,
            session.get("http://127.0.0.1:18147/phnix_khx/heat-pump.js") as response,
        ):
            assert response.status == 200, response.status
            assert "phnix-khx-card" in await response.text()
        mode = hass.states.get("sensor.phnix_khx_shared_khx_operating_state")
        assert mode.state == "Heating"
        from custom_components.phnix_khx.history import graph_history

        connection = Mock()
        connection.user.permissions.check_entity.side_effect = (
            lambda eid, policy: not eid.endswith("compressor_speed")
        )
        graph_history(hass, connection, {"id": 1, "entity_id": mode.entity_id})
        connection.send_result.assert_called_once()
        row = connection.send_result.call_args.args[1]["rows"][-1]
        assert row[0] == mode.attributes["graph_revision"]
        assert row[1] == 38.1 and row[4] is None and row[7] == "Heating", row
        assert (
            mode.attributes["overrides"]["switch.power_on_off"]
            == "switch.phnix_khx_shared_power_on_off"
        )
        assert (
            hass.states.get("sensor.phnix_khx_shared_khx_fault_status").state == "Clear"
        )
        assert (
            hass.states.get("binary_sensor.phnix_khx_shared_khx_output_4").state == "on"
        )
        assert hass.states.get("sensor.phnix_khx_shared_khx_cop").state == "unknown"

        dashboard = yaml.safe_load(
            await asyncio.to_thread(Path("dashboards/heat-pump.yaml").read_text)
        )
        refs = set(re.findall(r"[a-z]+\.phnix_khx_shared_\w+", str(dashboard)))
        print("Dashboard refs", len(refs), "missing", refs - ids)
        assert refs and refs <= ids
        assert len([x for x in ids if ".phnix_khx_shared_" in x]) == 86
        for x in (
            "sensor.water_in_temperature",
            "sensor.phnix_khx_shared_water_in_temperature",
        ):
            assert float(hass.states.get(x).state) == 38.1
        for domain, action, key, args, addr, val in [
            (
                "number",
                "set_value",
                "heating_target_temperature",
                {"value": 44.5},
                1158,
                445,
            ),
            (
                "select",
                "select_option",
                "heat_pump_operating_mode",
                {"option": "Cooling"},
                1012,
                2,
            ),
            ("switch", "turn_off", "silent_mode", {}, 1016, 0),
        ]:
            await hass.services.async_call(
                domain,
                action,
                dict(entity_id=domain + ".phnix_khx_shared_" + key, **args),
                blocking=True,
            )
            assert regs[addr] == val
        assert hass.states.get("sensor.phnix_khx_shared_operating_mode").state == "2"
        flow_est = hass.states.get("sensor.phnix_khx_shared_khx_estimated_flow")
        assert flow_est.state == "unknown"
        assert flow_est.attributes["unit_of_measurement"] == "L/min"
        selected = "sensor.phnix_khx_shared_electrical_input"
        comparison = "sensor.phnix_khx_shared_estimated_electrical_input"
        assert float(hass.states.get(selected).state) == 2702.0
        assert hass.states.get(selected).attributes["source"] == "estimate"
        meter = "sensor.test_meter"
        hass.states.async_set(
            meter, "2.3", {"unit_of_measurement": "kW", "device_class": "power"}
        )
        options = hass.config_entries.options
        entry = hass.config_entries.async_entries("phnix_khx")[0]

        async def change(values):
            form = await options.async_init(entry.entry_id)
            result = await options.async_configure(
                form["flow_id"], {"scan_interval": 30, "power_factor": 0.91, **values}
            )
            assert result["type"] == "create_entry", result
            await hass.async_block_till_done()

        hass.states.async_set("sensor.test_cop", "3.4", {})
        await change(
            {
                "power_sensor": meter,
                "cop_sensor": "sensor.test_cop",
                "aux_watts": 170,
                "model": "KHX-16PY3",
            }
        )
        assert hass.states.get("sensor.phnix_khx_shared_khx_fan_count").state == "2"
        assert (
            float(hass.states.get("sensor.phnix_khx_shared_khx_heating_power").state)
            == 7242
        )
        assert float(hass.states.get(selected).state) == 2300
        assert float(hass.states.get(comparison).state) == 2458.8
        hass.states.async_set(meter, "0", {"unit_of_measurement": "W"})
        await hass.async_block_till_done()
        assert float(hass.states.get(selected).state) == 0
        hass.states.async_remove(meter)
        await hass.async_block_till_done()
        assert hass.states.get(selected).state == "unavailable"
        await change({"model": "CH-HP15UIMPZM", "plate_heater": "Not installed"})
        identity = hass.states.get(
            "sensor.phnix_khx_shared_khx_operating_state"
        ).attributes
        assert identity["brand"] == "Cooper & Hunter"
        assert identity["model"] == "CH-HP15UIMPZM"
        assert hass.states.get("sensor.phnix_khx_shared_khx_fan_count").state == "1"
        assert (
            hass.states.get("binary_sensor.phnix_khx_shared_khx_output_12") is None
            or hass.states.get("binary_sensor.phnix_khx_shared_khx_output_12").state
            == "unavailable"
        )
        assert float(hass.states.get(selected).state) == 2458.8
        await change(
            {
                "weather_compensation": True,
                "heating_limit": True,
                "model": "CH-HP15UIMPZM",
            }
        )
        target = "number.phnix_khx_shared_heating_target_temperature"
        ceiling = "number.phnix_khx_shared_heating_outlet_limit"
        dynamic = "sensor.phnix_khx_shared_dynamic_heating_target"
        assert float(hass.states.get(dynamic).state) == 44.5
        assert float(hass.states.get(ceiling).state) == 46
        meta = hass.states.get("sensor.phnix_khx_shared_khx_operating_state").attributes
        assert meta["curve_candidates"] == {"slope": 0.6, "offset": 45}
        assert meta["weather_compensation"] and meta["heating_limit"]
        assert meta["overrides"]["sensor.dynamic_heating_target"] == dynamic
        assert meta["overrides"]["number.heating_outlet_limit"] == ceiling

        async def set_number(entity_id, value):
            await hass.services.async_call(
                "number",
                "set_value",
                {"entity_id": entity_id, "value": value},
                blocking=True,
            )

        slope = "number.phnix_khx_shared_heating_curve_slope"
        assert meta["overrides"]["number.heating_curve_slope"] == slope
        assert float(hass.states.get(slope).state) == 0.6
        for temp in (0.7, 0.6):
            await set_number(slope, temp)
            assert regs[1234] == round(temp * 10)
            assert float(hass.states.get(slope).state) == temp
            assert regs[1235] == 450 and regs[1228] == 460
        offset = "number.phnix_khx_shared_heating_curve_offset"
        assert not meta["offset_enabled"]
        assert hass.states.get(offset) is None
        from custom_components.phnix_khx.modbus import ModbusError

        try:
            await entry.runtime_data.write_register(1235, 440)
        except ModbusError:
            pass
        else:
            raise AssertionError("Offset write was allowed without verification")
        assert regs[1235] == 450
        await change(
            {
                "weather_compensation": True,
                "heating_limit": True,
                "verified_offset": True,
                "model": "CH-HP15UIMPZM",
            }
        )
        meta = hass.states.get("sensor.phnix_khx_shared_khx_operating_state").attributes
        assert meta["offset_enabled"]
        assert meta["overrides"]["number.heating_curve_offset"] == offset
        assert float(hass.states.get(offset).state) == 45
        for temp in (44, 45):
            await set_number(offset, temp)
            assert regs[1235] == temp * 10
            assert float(hass.states.get(offset).state) == temp
            assert regs[1234] == 6 and regs[1228] == 460
        regs[1234] = 8  # changed on controller since last poll
        for entity, value in [
            (target, 41),
            (ceiling, 80),
            (ceiling, 46.5),
            (slope, 0.7),
            (slope, 0.65),
            (offset, 44.5),
        ]:
            try:
                await set_number(entity, value)
            except HomeAssistantError:
                pass
            else:
                raise AssertionError(f"Unexpected write to {entity}")
        assert regs[1234] == 8 and regs[1235] == 450
        assert regs[1158] == 445 and regs[1228] == 460
        for temp in (45, 46):
            await set_number(ceiling, temp)
            assert regs[1228] == temp * 10
            assert float(hass.states.get(ceiling).state) == temp
            assert regs[1238] == 770 and regs[1158] == 445
        await change({"weather_compensation": False, "heating_limit": False})
        await set_number(target, 46)
        assert regs[1158] == 460
        assert connections == 1, connections
        print("PASSED single connection and writes")
        await hass.async_stop()
    finally:
        srv.close()
        await srv.wait_closed()


if __name__ == "__main__":

    async def run():
        config = tempfile.TemporaryDirectory()
        try:
            await main(config.name)
        finally:
            await asyncio.to_thread(config.cleanup)

    asyncio.run(run())
