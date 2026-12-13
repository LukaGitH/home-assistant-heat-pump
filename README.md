# WarmLink 644 Heat Pump for Home Assistant

Local Modbus TCP monitoring and controls for heat pumps using the WarmLink product 644 register layout.

## Which heat pumps are compatible?

- **Cooper & Hunter EcoPower CH-HP15UIMPZM** is the field-tested installation. [Product specifications](https://www.cooperandhunter.com/gb/product/ch-hp15uimpzm-en)
- **KAISAI KHX-09PY1, KHX-14PY3 and KHX-16PY3** are the reference models from the technical manual. The KHX manual and live checks on the Cooper & Hunter unit formed the basis for the register map.
- **Other compatible units** can use a custom retail brand, nameplate model and fan layout. Choose **Other compatible brand or model** in setup or Configure. Automatic fan detection also works without entering a brand.

The [PHNIX GreenTherm catalog](https://www.phnix-e.com/upfiles/202404/28/1714295922_30b.pdf#page=16) lists units with similar ratings. A shared app or similar specifications do not establish an OEM relationship or identical firmware. Verify the register layout, scaling and write limits for your controller before connecting. Model selection changes the device label and fan display only.

Existing installations retain the repository name, integration domain `phnix_khx`, card type and entity IDs. No reinstall is required.

## Animated dashboard

Version 1.4 includes the **WarmLink 644 Heat Pump** Lovelace card. Restart Home Assistant after upgrading, reload the browser or reopen the mobile app, and use **Edit dashboard → Add card → WarmLink 644 Heat Pump**. Use a full-width section for the desktop layout. No other custom card is required. The card does not modify existing dashboards.

For manual setup, add a Manual card. Choose the operating state sensor from your integration, particularly if you have multiple pumps. Shared mode normally uses the following configuration.

```yaml
type: custom:phnix-khx-card
entity: sensor.phnix_khx_shared_khx_operating_state
```

For direct mode use `sensor.khx_operating_state`. The card uses the device's entity registry mappings. Optional `daily_entity` points to an existing daily energy meter. Without it, the card uses sampled electricity since local midnight or installation. Optional `animate: true` or `false` overrides the browser's motion preference.

- **Overview** shows the actual controller mode, fan RPM, temperatures, compressor frequency and operating controls. Tap a value in Operating settings to edit it in Home Assistant. The pipes indicate the circulation pump command. Animation speed is illustrative.
- **Performance** compares electrical sources, thermal power, COP, daily energy and cost, with history graphs when Recorder is enabled.
- **Settings** opens the heat pump controls through the standard Home Assistant dialogs. The model, meter and energy options are under the integration's **Configure** button.
- **Diagnostics** shows compressor cycles, defrost time, controller commands, physical contacts, active flags and up to 25 recent fault changes. Active diagnostic flags include warnings. A fault state follows the alarm output. An incomplete read is shown separately. Outputs are commands, not proof of installed equipment. Each output and contact has a binary sensor. The plate heater command is omitted if marked absent.

## Thermal power and COP

In setup or **Configure**, choose at most one thermal source. Leave all three blank when none is available. Electrical input, temperatures and compressor statistics still work. The KHX map has a flow switch, but no verified flow-rate register.

| Source | Thermal power | COP |
| --- | --- | --- |
| Heat meter | Instantaneous thermal W or kW | Thermal power divided by positive electrical input |
| Water flow | 1.163 × m³/h × (outlet °C − inlet °C) in kW | Calculated from thermal and electric power |
| Existing COP sensor | Estimated from COP × (electrical input − auxiliary watts), with input floored at zero | Supplied directly by the external sensor |
| None | Unknown | Unknown |

Use measured flow of plain water in m³/h, L/min, L/h or L/s. Glycol mixtures need a suitable heat meter. Negative water-side output represents heat removed from water, for example during defrost. The external COP method is an estimate. Leave the auxiliary allowance at zero unless the supplied COP excludes those loads. A preset COP or rated flow does not measure live output.

Daily and monthly ratios divide accumulated thermal energy by electrical energy over matching observations. Negative thermal samples count against heating. These are sampled figures, not billing data. Gaps, sensor lag and configuration changes affect totals. Counts start with observed transitions, and the mean cycle only includes fully observed runs. Statistics use local calendar days. Counters and fault history are checkpointed every few minutes and saved on unload. A fixed price per kWh enables a daily cost estimate in the configured currency.

## Fan selection and polling

The [KHX model catalog](https://kaisai.com/ua/files/page_files/445/kaisair290en-2.pdf#page=11) shows one fan for KHX-09PY1 and KHX-14PY3 and two for KHX-16PY3. Auto starts with a single fan and remembers two after two consecutive plausible, nonzero readings of fan 2. Stopped fans alone cannot establish the model. Select the model explicitly to override detection.

New entries default to a 10-second delay between live polling batches. Existing intervals are retained. The next eligible batch checks setpoints, frequency limits and diagnostics after 60 seconds, and infrequently changed settings after 300 seconds. A change in the alarm output triggers a diagnostic read. The controller words are 2081–2083 and 2085–2090. The integration reads each register separately. Heat pump setting writes are read back before being displayed.

## Electrical input

Choose a dedicated active power sensor in W or kW during setup or open **Settings → Devices & services → WarmLink 644 Heat Pump → Configure**. Select the heat pump circuit only. Clear the selection to use the pump estimate. A selected meter that stops reporting makes the input unavailable until it recovers.

- **Electrical input** follows the selected meter in watts or uses the estimate when the field is empty. The `source` attribute identifies the source.
- **Estimated electrical input** always shows the estimate for comparison. No extra Modbus reads are needed.

The controller reports AC voltage and current. For 180–265 V the estimate uses V × A. For 320–480 V it assumes balanced three-phase line-to-line voltage and uses √3 × V × A. Other voltages give an unknown reading. Both formulas multiply by the configured power factor. The default 1.0 assumes unity power factor, so the numerical estimate equals apparent power in VA. The pump does not report a measured power factor. An approximate multiplier can be inferred from simultaneous meter readings during steady operation, but it can vary with load. Standby and auxiliary consumption can be missed. Use the meter for energy accounting.

## Alternative dashboard with standard cards and existing Modbus YAML

1. Back up your HA configuration. For a manual installation, copy the folder `custom_components/phnix_khx` into your HA configuration's `custom_components` directory. Keep your native Modbus YAML enabled. Restart HA. Do not run a direct connection to the same gateway.
2. Open **Settings → Devices & services → Add integration → WarmLink 644 Heat Pump → Share an existing Home Assistant Modbus hub**. Enter the hub name from the YAML (default `waveshare1`), slave address (default `1`) and polling interval (default 10 seconds).
3. Under **Settings → Dashboards**, create a new empty dashboard. Open that dashboard, edit it and use the three-dot menu to open the raw configuration editor. Paste the contents of [heat-pump.yaml](dashboards/heat-pump.yaml) and save. Use a new dashboard to avoid replacing an existing one.
4. Compare the readings with the original dashboard before changing settings. Both control paths write to the same equipment. The hub queues requests, but an automation can still overwrite a setting. The new controls read back each change. If confirmation fails, check the actual value before retrying.

The dashboard uses standard cards and assumes the default shared IDs for one pump. Shared mode reads 21 live registers per refresh and up to 51 including settings and diagnostics and uses IDs such as `sensor.phnix_khx_shared_water_in_temperature`. If polling slows down, increase the interval under the integration's options. If the gateway becomes unreliable, disable the shared entry. Your original YAML stays in place. History graphs require Recorder to include these new IDs.

This temporary mode uses HA's native Modbus hub. Tested with HA Core 2026.2.3 and a simulated TCP device. Newer HA versions may warn about the deprecated [get_hub API](https://github.com/home-assistant/core/blob/master/homeassistant/components/modbus/__init__.py). If the hub is unavailable, setup fails without opening a second connection.

## Install a published version with HACS

1. In HACS, open **Integrations** and choose **Custom repositories** from the menu.
2. Add `https://github.com/LukaGitH/phnix-khx` with category **Integration**.
3. Install **WarmLink 644 Heat Pump**, then restart Home Assistant.

## Direct connection after retiring the old YAML

After restarting, open **Settings → Devices & services → Add integration**, select **WarmLink 644 Heat Pump → Connect directly to a TCP gateway** and enter the connection details.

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
