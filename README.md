# Home Assistant heat pump integration and dashboard

**WarmLink 644 Heat Pump** connects compatible air-to-water heat pumps to Home Assistant over local Modbus TCP. Install it through HACS to monitor water temperatures, compressor frequency and fan speed, adjust heating and hot water settings, and switch silent mode. With the right sensors, the dashboard also shows electricity use and heating efficiency (COP).

Tested on **Cooper & Hunter EcoPower** using the **KAISAI KHX** register map. If your heat pump is sold under a different brand, use the guide below to compare your controller's Modbus registers.

[Check your model](#which-heat-pumps-are-compatible) · [Install with HACS](#install-a-published-version-with-hacs) · [Ask about or report another model](https://github.com/LukaGitH/home-assistant-heat-pump/issues/new?template=compatibility.md)

![WarmLink dashboard showing a Cooper & Hunter CH-HP15UIMPZM in heating mode, water temperatures, fan speed, power, COP and controls](docs/dashboard.png)

## Which heat pumps are compatible?

Look for the model number on your heat pump's nameplate. **644** is a product code used inside the WarmLink app. You can check compatibility without finding that number on your unit.

| Brand and series | Nameplate model | Evidence |
| --- | --- | --- |
| [Cooper & Hunter EcoPower](https://www.cooperandhunter.com/rks/catalog/ecopower-heat-pump/) (C&H) | **CH-HP15UIMPZM** | **Field-tested** with live Modbus readings |
| C&H EcoPower | **CH-HP09UIMPZK** | [Matching documented readings](https://cooperandhunter.ua/split/files/docs/support_20250424153717540.pdf#page=65). Field test pending. |
| C&H EcoPower | **CH-HP22UIMPZM** | [Matching documented readings](https://cooperandhunter.ua/split/files/docs/support_20250424153717540.pdf#page=65). Field test pending. |
| KAISAI KHX | **KHX-09PY1** | [Reference model](https://kaisai.com/ua/files/page_files/445/kaisair290en-2.pdf#page=11). Field test pending. |
| KAISAI KHX | **KHX-14PY3** | [Reference model](https://kaisai.com/ua/files/page_files/445/kaisair290en-2.pdf#page=11). Field test pending. |
| KAISAI KHX | **KHX-16PY3** | [Reference model](https://kaisai.com/ua/files/page_files/445/kaisair290en-2.pdf#page=11). Field test pending. |

The [C&H register table](https://cooperandhunter.ua/split/files/docs/support_20250424153717540.pdf#page=65) documents water inlet (2045), water outlet (2046), outdoor temperature (2048), compressor frequency (2072) and fan speed (2074). These matches do not establish that every control works across models.

**CH-HP15UIMPZK** remains unverified. Check the last letter on your nameplate. The tested **CH-HP15UIMPZM** ends in M.

### How to check an unverified model or another brand

If you use **WarmLink** or are looking for **PHNIX GreenTherm** support, check your controller's Modbus manual. Several product families use WarmLink. The [GreenTherm catalogue](https://www.phnix-e.com/upfiles/202404/28/1714295922_30b.pdf#page=16) lists similar units, but compatibility is unverified.

You need a Modbus TCP connection through a gateway or an existing Home Assistant Modbus hub. A WarmLink account alone won't connect the integration.

Compare these holding registers with your manual. The integration uses zero-based addresses and reads signed temperatures in tenths of a degree Celsius.

| Reading | Address | Example raw value | Display |
| --- | ---: | ---: | ---: |
| Water inlet | 2045 | 318 | 31.8 °C |
| Water outlet | 2046 | 352 | 35.2 °C |
| Outdoor air | 2048 | -25 | -2.5 °C |
| Coil | 2049 | -48 | -4.8 °C |

If these match, compare the [register map](custom_components/phnix_khx/const.py) with your manual and check live readings against the controller display. Verify each control's address, scaling and allowed values before using it. A successful connection only confirms that the controller answered a read request.

For a matching unit, choose **Other compatible brand or model** during setup or under **Configure**. Enter the retail brand and model, then choose automatic fan detection or a single or dual fan layout. These options change the display only. All profiles use the same register map.

The GitHub repository was renamed from `phnix-khx` to `home-assistant-heat-pump`. Existing installations keep the integration domain `phnix_khx`, card type and entity IDs.

## Animated dashboard

Version 1.4 includes the **WarmLink 644 Heat Pump** Lovelace card. Restart Home Assistant after upgrading, reload the browser or reopen the mobile app, and use **Edit dashboard → Add card → WarmLink 644 Heat Pump**. Use a full-width section for the desktop layout. No other custom card is required. The card does not modify existing dashboards.

For manual setup, add a Manual card. Choose the operating state sensor from your integration, particularly if you have multiple pumps. Shared mode normally uses the following configuration.

```yaml
type: custom:phnix-khx-card
entity: sensor.phnix_khx_shared_khx_operating_state
```

For direct mode use `sensor.khx_operating_state`. The card uses the device's entity registry mappings. Optional `daily_entity` points to an existing daily energy meter. Without it, the card uses sampled electricity since local midnight or installation. **Est. electricity today** means the total includes estimates from heat pump voltage and current. If a meter is added partway through the day, the sampled total keeps this label until midnight. Optional `animate: true` or `false` overrides the browser's motion preference.

- **Overview** shows the actual controller mode, fan RPM, temperatures, compressor frequency and operating controls. Tap a value in Operating settings to edit it in Home Assistant. The pipes indicate the circulation pump command. Animation speed is illustrative.
- **Performance** compares electrical sources, thermal power, COP, daily energy and cost, with rolling 24-hour graphs.
- **Settings** opens the heat pump controls through the standard Home Assistant dialogs. The model, meter and energy options are under the integration's **Configure** button.
- **Diagnostics** shows compressor cycles, defrost time, controller commands, physical contacts, active flags and up to 25 recent fault changes. Active diagnostic flags include warnings. A fault state follows the alarm output. An incomplete read is shown separately. Outputs are commands, not proof of installed equipment. Each output and contact has a binary sensor. The plate heater command is omitted if marked absent.

## Weather compensation and heating limit

Set these options under **Configure** to match your controller. Both are off by default. Changing the options leaves the heat pump settings untouched.

- **Weather compensation is active on the controller** shows the dynamic heating target (1158) as a read-only sensor on Overview. The integration keeps the existing number entity for compatibility and rejects attempts to write it. Settings shows the outdoor temperature, compensated target (2014) and limited target (2013). Update the option if you switch modes on the controller. Separate Modbus YAML and other clients remain independent.
- **Enable heating outlet limit (R42)** adds an adjustable heating ceiling to Overview and Settings. Enable this only on controllers where 1228 is confirmed as R42 in tenths of a degree Celsius. The card accepts whole degrees from 20 to 85 °C, checks the overall maximum and reads back each change. The **Overall outlet maximum** (R62, 1238) remains in Advanced settings.

Open **Settings → Weather compensation** to preview a linear heating curve in °C. Slope controls how much the water target rises for each degree the outdoor temperature falls. Offset is the target at 0 °C outside. The graph follows the CH-HP15UIMPZM display. Its green line flattens below −30 °C and above 20 °C outdoors. The dashed yellow line shows the separate R42 ceiling. During heating the orange marker shows the controller's limited target. Reset discards slider changes.

With the **CH-HP15UIMPZM** profile and weather compensation selected, move **Selected slope** and press **Apply slope**. Moving the slider alone sends nothing. The integration checks the current slope, writes register 1234 in tenths and verifies the result by reading it back. A change at the controller from 0.6 to 0.7 was observed as 6 to 7 on this model. Automations can use the Heating curve slope number directly.

Use **Offset at 0 °C** to move the curve up or down in 1 °C steps. By default this changes the graph only. Register 1235 matched the 45 °C display value on one CH-HP15UIMPZM. Before enabling writes, verify that changing only the offset on the physical controller changes the corresponding reading in Home Assistant by the same amount. Allow at least one minute for polling.

Once verified, select **Enable verified offset control (1235)** in Configure. **Apply offset** sends only the selected offset and checks the controller readback. Each slider has its own Reset button. Applying slope leaves offset unchanged and vice versa. Both controls require the CH-HP15UIMPZM profile and weather compensation option. The heating ceiling is separate.

## Thermal power and COP

In setup or **Configure**, choose at most one thermal source. Leave all three blank when none is available. Electrical input, temperatures and compressor statistics still work. The KHX map has a flow switch, but no verified flow-rate register.

| Source | Thermal power | COP |
| --- | --- | --- |
| Heat meter | Instantaneous thermal W or kW | Thermal power divided by positive electrical input |
| Water flow | 1.163 × m³/h × (outlet °C − inlet °C) in kW | Calculated from thermal and electric power |
| Existing COP sensor | Estimated from COP × (electrical input − auxiliary watts), with input floored at zero | Supplied directly by the external sensor |
| None | Unknown | Unknown |

### Estimated water flow

With an external COP or heat meter, Overview and Performance show **Est. flow** in L/min during space heating. The estimate divides thermal watts by 69.78 times the outlet-minus-inlet temperature difference in °C, assuming plain water. The calculation uses the existing thermal power estimate, including any configured auxiliary deduction. The result is never fed back into power or COP. A COP derived from an assumed flow cannot independently verify that flow.

The rolling median uses three minutes of readings (or three polling intervals if longer). It requires at least one minute and three samples with the compressor and circulation pump running and a temperature difference of at least 1 °C. Missing inputs, long gaps, defrost and other operating modes restart collection. Tap the heat pump to see why a reading is missing. A configured flow sensor already supplies flow, so the card omits the estimate in that mode.

Use measured flow of plain water in m³/h, L/min, L/h or L/s. Glycol mixtures need a suitable heat meter. Negative water-side output represents heat removed from water, for example during defrost. The external COP method is an estimate. Leave the auxiliary allowance at zero unless the supplied COP excludes those loads. A preset COP or rated flow does not measure live output.

Daily and monthly ratios divide accumulated thermal energy by electrical energy over matching observations. Negative thermal samples count against heating. These are sampled figures, not billing data. Gaps, sensor lag and configuration changes affect totals. Counts start with observed transitions, and the mean cycle only includes fully observed runs. Statistics use local calendar days. Counters and fault history are checkpointed every few minutes and saved on unload. A fixed price per kWh enables a daily cost estimate in the configured currency.

## Fan selection and polling

The [KHX model catalog](https://kaisai.com/ua/files/page_files/445/kaisair290en-2.pdf#page=11) shows one fan for KHX-09PY1 and KHX-14PY3 and two for KHX-16PY3. Auto starts with a single fan and remembers two after two consecutive plausible, nonzero readings of fan 2. Stopped fans alone cannot establish the model. Select the model explicitly to override detection.

New entries default to a 10-second delay between live polling batches. Existing intervals are retained. The next eligible batch checks setpoints, frequency limits and diagnostics after 60 seconds, and infrequently changed settings after 300 seconds. A change in the alarm output triggers a diagnostic read. The controller words are 2081–2083 and 2085–2090. The integration reads each register separately. Heat pump setting writes are read back before being displayed.

## Electrical input

Choose a dedicated active power sensor in W or kW during setup or open **Settings → Devices & services → WarmLink 644 Heat Pump → Configure**. Select the heat pump circuit only. Clear the selection to use the pump estimate. A selected meter that stops reporting makes the input unavailable until it recovers.

- **Electrical input** follows the selected meter in watts or uses the estimate when the field is empty. The `source` attribute identifies the source.
- Performance shows one electrical input reading. Without a meter it is labeled **Estimated electrical input**. The separate comparison sensor remains available in Home Assistant for custom dashboards and automations.

The controller reports AC voltage and current. For 180–265 V the estimate uses V × A. For 320–480 V it assumes balanced three-phase line-to-line voltage and uses √3 × V × A. Other voltages give an unknown reading. Both formulas multiply by the configured power factor. The default 1.0 assumes unity power factor, so the numerical estimate equals apparent power in VA. The pump does not report a measured power factor. An approximate multiplier can be inferred from simultaneous meter readings during steady operation, but it can vary with load. Standby and auxiliary consumption can be missed. Use the meter for energy accounting.

## Alternative dashboard with standard cards and existing Modbus YAML

1. Back up your HA configuration. For a manual installation, copy the folder `custom_components/phnix_khx` into your HA configuration's `custom_components` directory. Keep your native Modbus YAML enabled. Restart HA. Do not run a direct connection to the same gateway.
2. Open **Settings → Devices & services → Add integration → WarmLink 644 Heat Pump → Share an existing Home Assistant Modbus hub**. Enter the hub name from the YAML (default `waveshare1`), slave address (default `1`) and polling interval (default 10 seconds).
3. Under **Settings → Dashboards**, create a new empty dashboard. Open that dashboard, edit it and use the three-dot menu to open the raw configuration editor. Paste the contents of [heat-pump.yaml](dashboards/heat-pump.yaml) and save. Use a new dashboard to avoid replacing an existing one.
4. Compare the readings with the original dashboard before changing settings. Both control paths write to the same equipment. The hub queues requests, but an automation can still overwrite a setting. The new controls read back each change. If confirmation fails, check the actual value before retrying.

The dashboard uses standard cards and assumes the default shared IDs for one pump. Shared mode reads 21 live registers per refresh and up to 51 including settings and diagnostics and uses IDs such as `sensor.phnix_khx_shared_water_in_temperature`. If polling slows down, increase the interval under the integration's options. If the gateway becomes unreliable, disable the shared entry. Your original YAML stays in place. The separate YAML dashboard uses standard history cards and requires Recorder to include these new IDs.

This temporary mode uses HA's native Modbus hub. Tested with HA Core 2026.2.3 and a simulated TCP device. Newer HA versions may warn about the deprecated [get_hub API](https://github.com/home-assistant/core/blob/master/homeassistant/components/modbus/__init__.py). If the hub is unavailable, setup fails without opening a second connection.

## Install a published version with HACS

1. In HACS, open **Integrations** and choose **Custom repositories** from the menu.
2. Add `https://github.com/LukaGitH/home-assistant-heat-pump` with category **Integration**.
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

## Performance graphs

The built-in card shows water temperatures, compressor frequency, electrical and thermal power, and operating state. Select **1 h**, **6 h** or **24 h** and tap or hover over a graph to inspect the same time across all four panels.

The integration keeps the first successful poll of each minute for up to 24 hours per pump in Home Assistant local storage. Collection continues with the dashboard closed and starts when this version is installed. The graphs do not import earlier Recorder data. Missing readings leave gaps and short events between samples may be missed. Samples are saved every few minutes and on normal shutdown or integration unload. Removing the integration entry deletes its samples. Recorder settings are independent.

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
