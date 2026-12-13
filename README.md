# Phnix KHX Heat Pump for Home Assistant

A local Modbus TCP integration for Phnix KHX heat pumps. It provides sensor, number, switch, and select entities.

## Electrical input

Choose a dedicated active power sensor in W or kW during setup or open **Settings → Devices & services → Phnix KHX Heat Pump → Configure**. Select the heat pump circuit only. Clear the selection to use the KHX estimate. A selected meter that stops reporting makes the input unavailable until it recovers.

- **Electrical input** follows the selected meter in watts or uses the estimate when the field is empty. The `source` attribute identifies the source.
- **Estimated electrical input** always shows the estimate for comparison. No extra Modbus reads are needed.

The KHX reports AC voltage and current. For 180–265 V the estimate uses V × A. For 320–480 V it assumes balanced three-phase line-to-line voltage and uses √3 × V × A. Other voltages give an unknown reading. Both formulas multiply by the configured power factor. The default 1.0 assumes unity power factor, so the numerical estimate equals apparent power in VA. The pump does not report a measured power factor. An approximate multiplier can be inferred from simultaneous meter readings during steady operation, but it can vary with load. Standby and auxiliary consumption can be missed. Use the meter for energy accounting.

## Try the shared dashboard with existing Modbus YAML

1. Back up your HA configuration. For a manual installation, copy the folder `custom_components/phnix_khx` into your HA configuration's `custom_components` directory. Keep your native Modbus YAML enabled. Restart HA. Do not run a direct Phnix connection to the same gateway.
2. Open **Settings → Devices & services → Add integration → Phnix KHX Heat Pump → Share an existing Home Assistant Modbus hub**. Enter the hub name from the YAML (default `waveshare1`), slave address (default `1`) and polling interval (default 30 seconds).
3. Under **Settings → Dashboards**, create a new empty dashboard. Open that dashboard, edit it and use the three-dot menu to open the raw configuration editor. Paste the contents of [heat-pump.yaml](dashboards/heat-pump.yaml) and save. Use a new dashboard to avoid replacing an existing one.
4. Compare the readings with the original dashboard before changing settings. Both control paths write to the same equipment. The hub queues requests, but an automation can still overwrite a setting. The new controls read back each change. If confirmation fails, check the actual value before retrying.

The dashboard uses standard cards and assumes the default shared IDs for one pump. Shared mode adds 42 individual register reads per refresh and uses IDs such as `sensor.phnix_khx_shared_water_in_temperature`. If polling slows down, increase the interval under the integration's options. If the gateway becomes unreliable, disable the shared entry. Your original YAML stays in place. History graphs require Recorder to include these new IDs.

This temporary mode uses HA's native Modbus hub. Tested with HA Core 2026.2.3 and a simulated TCP device. Newer HA versions may warn about the deprecated [get_hub API](https://github.com/home-assistant/core/blob/master/homeassistant/components/modbus/__init__.py). If the hub is unavailable, setup fails without opening a second connection.

## Install a published version with HACS

1. In HACS, open **Integrations** and choose **Custom repositories** from the menu.
2. Add `https://github.com/LukaGitH/phnix-khx` with category **Integration**.
3. Install **Phnix KHX Heat Pump**, then restart Home Assistant.

## Direct connection after retiring the old YAML

After restarting, open **Settings → Devices & services → Add integration**, select **Phnix KHX Heat Pump → Connect directly to a TCP gateway** and enter the connection details.

- A name for this heat pump
- The IP address or hostname of its Modbus TCP gateway
- Modbus TCP port (usually `502`)
- Numeric unit ID / slave address (`1`–`247`, usually `1`)
- Polling interval in seconds (default `10`)

The integration checks the connection with a read-only register request before saving the device. The polling interval can be changed later from the integration's options.

## Moving from Modbus YAML

In direct mode, new entities request the original YAML IDs, including `sensor.water_in_temperature`, `switch.power_on_off` and `select.heat_pump_operating_mode`. The numeric `sensor.operating_mode` shares register 1012 with the dropdown. Existing integration entities keep their registered IDs.

1. Back up Home Assistant and record any manually renamed entity IDs. Check automations for device references and direct Modbus calls.
2. Disable the old heat pump polling and related template controls, then restart Home Assistant. Leave unrelated Modbus devices in place.
3. Check **Settings → Devices & services → Entities** for IDs still held by the old configuration. An unavailable entity can still reserve its ID. Only release confirmed obsolete entries after reviewing their references.
4. Add the integration and verify the resulting IDs before enabling automations. If an ID was taken, Home Assistant may append `_2`. Once the original ID is free, rename the new entity to match. Verify readings and history separately. Older YAML may label compressor frequency as RPM. The integration reports Hz.

## Keep test data out of History

Direct mode uses unprefixed IDs. Shared mode uses the phnix_khx_shared_ prefix. To exclude test entities from Recorder, list their actual IDs under the existing `recorder.exclude.entities` setting and restart Home Assistant. For example, to exclude just the two water temperatures, use

```yaml
recorder:
  exclude:
    entities:
      - sensor.water_in_temperature
      - sensor.water_out_temperature
```

Remove the exclusions when testing ends. Existing history is unaffected.

## Manual install

Copy `custom_components/phnix_khx` from this repository into the `custom_components` directory in your Home Assistant configuration, then restart Home Assistant.
