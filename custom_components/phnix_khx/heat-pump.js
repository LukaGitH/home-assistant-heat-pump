// Self-contained Lovelace card. No external requests or external dependencies.
function diagram(read, estimated, thermal, animate, badge, mode) {
  const outside = read("ambient_temperature"),
    coil = read("coil_temperature");
  const watts = read("electrical_input"),
    cop = read("khx_cop");
  const heating =
    read("khx_heating_power") == null ? null : read("khx_heating_power") / 1000;
  const dual = read("khx_fan_count") === 2;
  const inlet = read("water_in_temperature"),
    outlet = read("water_out_temperature");
  const rpm = read("fan_speed"),
    hz = read("compressor_speed"),
    bits = read("output_bits");
  const running = bits !== null && (bits & 16) !== 0;
  const motion =
    animate ?? !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const hot = "#ff996e",
    cold = "#69ccff",
    mint = "#66e5c4";
  const modeColor = {
    Heating: mint,
    Cooling: cold,
    Defrosting: "#b3ebff",
    "Hot water": hot,
    Disinfection: "#ffd47a",
    Fault: "#ff8080",
  }[mode] || "#b5c8dd";
  const out = inlet != null && outlet != null && outlet < inlet ? cold : hot;
  const inc = out === hot ? cold : hot;
  const num = (x, decimals = 0) => (x == null ? "--" : x.toFixed(decimals));
  const repeat = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join("");
  const text = (
    x,
    y,
    label,
    size,
    fill = "#edf6ff",
    weight = 500,
    extra = "",
  ) =>
    `<text x="${x}" y="${y}" font-size="${size}" fill="${fill}" font-weight="${weight}" ${extra}>${label}</text>`;
  const pipe = (y, dir, color, label, temp) => {
    const path = `M350 ${y} H419 q17 0 17 ${17 * dir} v${17 * dir} q0 ${17 * dir} 17 ${17 * dir} H516`;
    const end = y + 51 * dir;
    return `<g fill="none" stroke-linecap="round">
    <path d="${path}" stroke="#060f19" stroke-width="24"/>
    <path d="${path}" stroke="${color}" stroke-width="19" opacity=".38"/>
    <path d="${path}" stroke="${color}" stroke-width="12" opacity=".53"/>
    <path d="${path}" stroke="${color}" stroke-width="6" stroke-dasharray="10 19" opacity="${running ? 1 : 0}">
      ${motion && running ? `<animate attributeName="stroke-dashoffset" from="0" to="${dir * 29}" dur=".85s" repeatCount="indefinite"/>` : ""}
    </path>
    <path d="${path}" transform="translate(0,-6)" stroke="white" opacity=".18" stroke-width="2"/>
    <rect x="381" y="${y - 15}" width="19" height="30" fill="url(#chrome)" rx="3"/>
    <path d="M512 ${end - 10} l${-dir * 12} 10 l${dir * 12} 10" stroke="${color}" stroke-width="5" stroke-linejoin="round"/>
  </g>
  ${text(547, end - 12, label, 22, color, 700, 'letter-spacing="1.5"')}
  ${text(545, end + 29, num(temp, 1) + '<tspan font-size="26"> °C</tspan>', 39, "#f3f8ff", 600)}`;
  };
  const metric = (
    x,
    title,
    value,
    unit,
    icon,
  ) => `<g transform="translate(${x},0)">
  <g transform="translate(0,359)" stroke="${mint}" stroke-width="2.6" stroke-linejoin="round" fill="none">${icon}</g>
  ${text(34, 346, title, 21, "#b5c8dd", 500)}
  ${text(34, 382, value + `<tspan font-size="20" fill="#adc3da"> ${value === "--" ? "" : unit}</tspan>`, value.length > 7 ? 24 : 32, "#f4f9ff", 600)}
</g>`;
  const flow = read("khx_estimated_flow");
  const delta = inlet == null || outlet == null ? null : outlet - inlet;
  const fan = (
    rpm,
    y,
    size,
  ) => `<g transform="translate(138 ${y}) scale(${size})">
 <circle r="93" fill="#111a24" stroke="url(#chrome)" stroke-width="4"/>
 <circle r="86" fill="#08111c" stroke="#36434d" stroke-width="4"/>
 <g>
  ${rpm > 0 && motion ? `<animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="${Math.max(0.7, 980 / rpm)}s" repeatCount="indefinite"/>` : ""}
  ${repeat(5, (i) => `<path transform="rotate(${i * 72})" d="M-9 -10 C-27 -25 -33 -52 -20 -74 Q-12 -86 15 -81 Q36 -77 38 -65 C39 -54 8 -43 9 -10Z" fill="url(#blade)" stroke="#98adb8" stroke-width="1.2"/>`)}
 </g>
 ${repeat(9, (i) => `<circle r="${22 + i * 8}" fill="none" stroke="#0a141e" stroke-width="2" opacity=".78"/>`)}
 ${repeat(8, (i) => `<path d="M0 -14V-89" transform="rotate(${i * 45})" stroke="#1b2530" stroke-width="3"/>`)}
 <circle r="18" fill="url(#case)" stroke="#101923" stroke-width="3"/><circle r="6" fill="#232f39"/>
</g>
`;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 494" width="100%" role="img" aria-label="Heat pump, ${esc(mode)}, water out ${num(outlet, 1)} °C, water in ${num(inlet, 1)} °C, fan ${num(rpm)} RPM, compressor ${num(hz)} Hz, outside ${num(outside, 1)} °C, coil ${num(coil, 1)} °C, ${estimated ? "estimated input" : "input"} ${num(watts, 0)} W, COP ${num(cop, 1)}, estimated heating ${num(heating, 2)} kW" style="display:block;font-family:Roboto,Arial,sans-serif;font-variant-numeric:tabular-nums">
<defs>
 <radialGradient id="sky" cx="25%" cy="35%" r="80%"><stop stop-color="#234057"/><stop offset="1" stop-color="#101c2c"/></radialGradient>
 <linearGradient id="case" x2=".8" y2="1"><stop stop-color="#75808a"/><stop offset=".35" stop-color="#505d69"/><stop offset="1" stop-color="#2e3743"/></linearGradient>
 <linearGradient id="side"><stop stop-color="#394451"/><stop offset="1" stop-color="#1b2530"/></linearGradient>
 <linearGradient id="blade" x2=".85" y2="1"><stop stop-color="#253441"/><stop offset=".55" stop-color="#8899a6"/><stop offset="1" stop-color="#374a57"/></linearGradient>
 <linearGradient id="chrome" x2="0" y2="1"><stop stop-color="#445461"/><stop offset=".23" stop-color="#d7e2e8"/><stop offset=".5" stop-color="#788c9a"/><stop offset="1" stop-color="#354451"/></linearGradient>
 <pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.1" fill="#ceeaff" opacity=".11"/></pattern>
</defs>
<rect width="720" height="494" fill="url(#sky)"/>
<rect width="720" height="315" fill="url(#grid)"/>
${text(29, 39, "Outside", 21, "#b5c8dd")}
${text(112, 39, num(outside, 1) + " °C", 25, "#f3f8ff", 600)}
${text(259, 39, "Coil", 21, "#b5c8dd")}
${text(309, 39, num(coil, 1) + " °C", 25, "#f3f8ff", 600)}
<circle cx="502" cy="31" r="6" fill="${modeColor}"/>
${text(519, 39, esc(mode), 24, modeColor, 600)}
${pipe(157, -1, out, "OUT", outlet)}
${pipe(199, 1, inc, "IN", inlet)}
<ellipse cx="198" cy="289" rx="177" ry="12" fill="#070e17" opacity=".65"/>
<path d="M60 271v19h41v-19M282 271v19h40v-19" fill="#0b121a" stroke="#455461" stroke-width="2"/>
<path d="M38 81L78 61H373L336 81Z" fill="#8694a0" stroke="#adbac3"/>
<path d="M336 81L373 61V256L336 279Z" fill="url(#side)" stroke="#101822"/>
${repeat(15, (i) => `<path d="M344 ${107 + i * 9}l22 -13" stroke="#101921" stroke-width="4"/>`)}
<rect x="36" y="78" width="302" height="202" rx="6" fill="url(#case)" stroke="#94a1ac" stroke-width="1.5"/>
<path d="M239 80V278" stroke="#283541" stroke-width="2"/>
<path d="M241 80V278" stroke="#aab5bf" opacity=".3"/>
${text(255, 113, esc(badge || "R290"), 18, "#e1eaf2", 800, 'letter-spacing="2"')}
<rect x="256" y="231" width="62" height="21" rx="3" fill="#1e2b37"/>
${repeat(3, (i) => `<rect x="${266 + i * 14}" y="239" width="9" height="4" rx="2" fill="${hz > 0 ? mint : "#738394"}"/>`)}
${[46, 247, 327].map((x) => [88, 269].map((y) => `<circle cx="${x}" cy="${y}" r="2" fill="#263441"/>`).join("")).join("")}
${dual ? fan(rpm, 130, 0.49) + fan(read("fan_2_speed"), 228, 0.49) : fan(rpm, 179, 1)}
${thermal === "external COP" || thermal === "heat meter"
  ? text(418, 303, "Est. flow", 21, "#b5c8dd") +
    text(547, 303, flow == null ? "--" : num(flow, 1) + " L/min", 23, mint, 600)
  : ""}
<rect y="315" width="720" height="89" fill="#0a1422" opacity=".66"/>
<path d="M0 315H720 M230 333v53 M480 333v53" stroke="#304254"/>
${metric(41, dual ? "Fans · RPM" : "Fan", dual ? num(rpm) + " / " + num(read("fan_2_speed")) : num(rpm), dual ? "" : "RPM", '<circle r="14"/><path d="M0 0Q-16 -9 -3 -12Z M0 0Q15 -11 11 2Z M0 0Q1 17 -10 8Z" fill="currentColor"/>')}
${metric(267, "Compressor", num(hz), "Hz", '<path stroke-linecap="round" d="M-17 0H-10L-5 -12L3 12L9 -4L12 0H17"/>')}
${metric(516, "ΔT  /  Out − In", num(delta, 1), "°C", '<path d="M-4 -9a4 4 0 0 1 8 0V2a7 7 0 1 1-8 0Z M0 -5V9"/>')}
<rect y="404" width="720" height="90" fill="#122538"/>
<path d="M0 404H720 M230 422v53 M480 422v53" stroke="#304254"/>
<g transform="translate(0 90)">
${metric(41, estimated ? "Est. input" : "Electric input", num(watts == null ? null : watts / 1000, 2), "kW", '<path d="M3 -15L-11 2H-1L-4 15L11 -3H1Z"/>')}
${metric(267, "COP", num(cop, 1), "", '<path d="M-14 8a15 15 0 1 1 28 0 M-2 2l10 -8"/><circle cy="3" r="2"/>')}
${metric(516, thermal === "heat meter" ? "Thermal power" : "Est. thermal", num(heating, 2), "kW", '<path stroke="#ff996e" stroke-linecap="round" d="M-10 12c-8 -10 8 -14 0 -24 M0 12c-8 -10 8 -14 0 -24 M10 12c-8 -10 8 -14 0 -24"/>')}
</g>
${[watts == null, cop == null, heating == null]
  .map((issue, i) =>
    issue
      ? `<g transform="translate(${[145, 365, 626][i]},461)"><circle r="13" stroke="#90d5ff" fill="none" stroke-width="2"/>${text(0, 7, "i", 20, "#90d5ff", 700, 'text-anchor="middle"')}</g>`
      : "",
  )
  .join("")}
</svg>`;
}
const esc = (value) =>
  String(value ?? "--").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const tabs = ["Overview", "Performance", "Settings", "Diagnostics"];
const css = `
.curveField{border-top:1px solid var(--divider-color);padding-bottom:12px}.curveFoot span{margin-right:auto;font-size:13px}.curveFoot button{font-size:13px}.curve .plot{background:#102235;border-radius:12px;padding:4px}
.curve svg{display:block;width:100%;fill:#d7e5f2;font:15px system-ui}
.curve label{display:block;font-weight:500;margin:12px 0}
.curve output{float:right;font-weight:650;font-variant-numeric:tabular-nums}
.curve input{width:100%;display:block;accent-color:var(--primary-color);height:26px;margin:2px 0}
.curveFoot,.legend{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap}
.curveFoot button{padding:7px 14px;background:var(--secondary-background-color);border-radius:16px}
.curve [hidden]{display:none}.curveFoot .apply{background:#60e6c6;color:#102235;font-weight:600}.curve .legend{font-size:12px;justify-content:flex-start;gap:14px;margin-top:8px}
.legend span:before{content:"";display:inline-block;background:#20b796;width:10px;height:10px;border-radius:50%;margin-right:5px}
.legend span+span:before{background:#ffad59}
.curve .source{margin-bottom:14px}

:host{display:block;container-type:inline-size;color:var(--primary-text-color);font:14px/1.45 var(--primary-font-family,Roboto,sans-serif)}
*{box-sizing:border-box}button{color:inherit;background:none;border:0;font:inherit;cursor:pointer;padding:0}
button:disabled{opacity:.55;cursor:default}
nav{display:flex;gap:4px;padding:4px;background:var(--secondary-background-color);border-radius:16px;border:1px solid var(--divider-color);margin-bottom:14px}
nav button{flex:1;padding:10px 4px;border-radius:12px;font-weight:550}
nav button.active{background:var(--card-background-color);box-shadow:0 1px 5px #0002;color:var(--primary-color)}
.top{display:grid;grid-template-columns:2fr 1fr;gap:16px;align-items:start}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;align-items:start}
.panel,.machine{background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:18px;overflow:hidden;min-width:0}
.panel{padding:16px}.stack{display:grid;gap:12px;min-width:0}
h2{font-size:19px;font-weight:550;margin:0 0 10px}
.row{display:flex;width:100%;text-align:left;align-items:center;justify-content:space-between;gap:8px;min-height:43px;padding:8px 0;border-top:1px solid var(--divider-color)}
.row b{font-weight:550;text-align:right;font-variant-numeric:tabular-nums}
button.row b{color:var(--primary-color)}button.row:hover{background:var(--secondary-background-color)}
.tip{color:var(--secondary-text-color);margin:8px 0 0;font-size:13px;overflow-wrap:anywhere}
.machine{background:#101c2c;color:#ecf5ff;display:block;width:100%;text-align:left}
.banner{display:flex;justify-content:space-between;padding:12px 4%;align-items:center;border-bottom:1px solid #ffffff20;background:#142639}
.banner strong{font-size:16px;font-weight:550;overflow-wrap:anywhere}.banner span{margin-left:10px;font-size:18px;color:#b6cadd}
.dot{width:10px;height:10px;border-radius:50%;display:inline-block;margin-right:8px;background:#a4aab4}
.on{background:#16c788}.alarm{background:#f45754}
.two{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.tile{border:1px solid var(--divider-color);border-radius:14px;text-align:left;background:var(--card-background-color);padding:10px 12px;min-height:56px}
.tile b{display:block;font-size:16px;font-weight:500}.tile ha-icon{margin-right:5px;--mdc-icon-size:19px;color:var(--primary-color)}
.tile[data-switch]{position:relative;padding-right:34px}
.tile[data-switch]::after{content:"";position:absolute;top:50%;right:14px;transform:translateY(-50%);width:12px;height:12px;border-radius:50%;background:var(--divider-color)}
.tile.activeSwitch{background:color-mix(in srgb,#ffc400 14%,var(--card-background-color));border-color:#e8ae18}
.tile.activeSwitch::after{background:#ffdf36;box-shadow:0 0 0 1px #e6ae12,0 0 7px #ffd329,0 0 15px #ffc400aa}
.tile.activeSwitch ha-icon{color:#ffcf24;filter:drop-shadow(0 0 3px #f6b90088)}
.signals .row{font:13px/1.35 ui-monospace,monospace;min-height:34px}.signals b{white-space:nowrap}
dialog{background:var(--card-background-color);color:inherit;border:1px solid var(--divider-color);width:min(420px,90vw);border-radius:18px;padding:22px;box-shadow:0 10px 55px #0005}dialog::backdrop{background:#0006}
dialog button{float:right;padding:8px 20px;border-radius:24px;background:#79dfcc;color:#102631}
.range,.since{grid-column:1/-1}.range{display:flex;align-items:center;gap:6px;margin-top:8px}.range strong{margin-right:auto;font-size:19px}
.range button{padding:9px 16px;border-radius:20px;background:var(--secondary-background-color)}
.range button[aria-pressed=true]{background:var(--primary-color);color:var(--text-primary-color,white)}
.since,.stamp,.trend{color:var(--secondary-text-color);font-size:13px}.stamp{text-align:right}
.trend{display:block;width:100%;touch-action:pan-y;cursor:crosshair;margin:10px 0;fill:currentColor;font:14px sans-serif}
.trendLegend{display:flex;gap:5px 14px;flex-wrap:wrap;font-size:13px;font-variant-numeric:tabular-nums}
.trendLegend .dot{margin-right:5px}.trendLegend b{font-weight:550}
#charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:12px}
@container(max-width:850px){.top{grid-template-columns:1fr}.grid{grid-template-columns:1fr 1fr}}
@container(max-width:600px){.grid,#charts{grid-template-columns:1fr}nav{gap:0}nav button{font-size:12px;padding:10px 1px}.panel{padding:13px}.top{gap:10px}.banner strong{font-size:15px}.tile{font-size:13px;padding:9px}.tile b{font-size:14px}}
@container(max-width:335px){nav{display:grid;grid-template-columns:1fr 1fr}}
`;
const valid = (s) =>
  s != null && !["unknown", "unavailable", ""].includes(s.state);
const panel = (title, body) =>
  `<section class="panel"><h2>${esc(title)}</h2>${body}</section>`;
const note = (t) => `<p class="tip">${esc(t)}</p>`;
// Display the linear WarmLink formula separately from the controller readings.
class HeatingCurve {
  constructor() {
    this.el = document.createElement("section");
    this.el.className = "panel curve";
    this.el.innerHTML = `<h2>Weather compensation</h2>
      <div class="plot"></div>
      <div class="legend"><span>Heating curve</span><span>Controller target</span></div>
      <p class="result"></p>
      <div class="curveFields"></div>
      <p class="tip source" role="status"></p><div class="actual"></div>`;
    this.fields = ["slope", "offset"].map((key) => {
      const isOffset = key === "offset";
      const field = document.createElement("div");
      field.className = "curveField";
      field.dataset.field = key;
      field.innerHTML = `<label>${isOffset ? "Offset at 0 °C" : "Slope"} <output></output>
        <input type="range" min="0" max="${isOffset ? 85 : 3.5}" step="${isOffset ? 1 : 0.1}"></label>
        <div class="curveFoot"><span>Current <b class="${isOffset ? "offset" : "liveSlope"}"></b></span>
          <button type="button" class="reset" aria-label="Reset ${key}">Reset</button>
          <button type="button" class="apply" disabled>Apply ${key}</button></div>`;
      this.el.querySelector(".curveFields").append(field);
      const f = {
        key, entity: "number.heating_curve_"+key,
        input: field.querySelector("input"), current: field.querySelector("b"),
        output: field.querySelector("output"), apply: field.querySelector(".apply"),
        reset: field.querySelector(".reset"),
        format: n => n == null ? "--" : n.toFixed(1)+(isOffset ? " °C" : ""),
      };
      f.input.oninput = () => {
        if (!f.edited) f.original = f.live ?? this.base?.[f.key];
        f.edited = Number(f.input.value) !== (f.live ?? this.base?.[f.key]);
        this.message = "";
        this.draw();
      };
      f.reset.onclick = () => {
        f.edited = false;
        this.message = "";
        this.draw();
      };
      f.apply.onclick = () => this.save(f);
      return f;
    });
  }
  async save(f) {
    if (f.apply.disabled || this.busy || (f.key === "offset" && !this.card.meta.offset_enabled)) return;
    const selected = Number(f.input.value);
    const id = this.card.id(f.entity);
    if (!id.startsWith("number.") || !this.card.meta.weather_compensation) return;
    const unit = this.card.item(f.entity)?.attributes.unit_of_measurement;
    const value = unit === "°F" ? selected * 1.8 + 32 : selected;
    this.busy = true;
    this.message = "Waiting for controller readback…";
    this.draw();
    try {
      await this.card._hass.callService("number", "set_value", {entity_id:id, value});
      f.edited = false;
      this.message = "Controller confirmed "+f.key+" "+f.format(selected)+".";
      f.confirmed = selected;
    } catch (error) {
      this.message = "Could not confirm "+f.key+". "+error.message;
    } finally {
      this.busy = false;
      this.draw();
    }
  }
  update(card,read) {
    this.card = card;
    this.air = read("ambient_temperature");
    this.limit = card.meta.heating_limit ? read("number.heating_outlet_limit") : null;
    this.actual = card.item("khx_operating_state")?.state === "Heating" ? read("target_temp_after_limit") : null;
    this.base = card.meta.curve_candidates;
    for (const f of this.fields) {
      const n = read(f.entity);
      f.live = n == null ? null : Math.round(n * 10) / 10;
      if (f.confirmed != null && f.live !== f.confirmed && !this.busy) {
        f.confirmed = null;
        this.message = "";
      }
    }
    this.el.querySelector(".actual").innerHTML = card.rows([
      ["ambient_temperature", "Outside"],
      ["target_temp_after_compensation", "Compensated target"],
      ["target_temp_after_limit", "Limited target"],
    ]);
    this.draw();
  }
  draw() {
    const stale = this.fields.find(f => f.edited && f.original !== (f.live ?? this.base?.[f.key]));
    const [slope,offset] = this.fields.map(f => {
      const current = f.live ?? this.base?.[f.key];
      f.current.textContent = f.format(current);
      if (!f.edited && current != null) f.input.value = current;
      const selected = f.edited ? Number(f.input.value) : current;
      f.output.textContent = f.format(selected);
      const preview = f.key === "offset" && !this.card.meta.offset_enabled;
      f.apply.textContent = preview ? "Preview only" : "Apply "+f.key;
      f.apply.title = preview ? "Verify register 1235 on your controller before enabling offset writes in Configure." : "";
      f.input.disabled = this.busy || current == null || !this.base;
      f.reset.disabled = this.busy || !f.edited;
      f.apply.disabled = preview || f.live == null || f.input.disabled || !!stale || !f.edited || selected === f.live;
      return selected;
    });
    this.el.querySelector(".source").textContent = this.message ||
      (stale ? "The controller changed the "+stale.key+". Reset that slider to refresh." :
       !this.base ? "Curve controls unavailable. Check the controller and model configuration." :
       !this.card.meta.offset_enabled ? "Offset moves the graph only until register 1235 is verified. Apply slope changes only the slope." :
       this.fields.some(f=>f.edited) ? "Apply each change separately. Reset discards only that slider’s change." :
       "Slope changes steepness. Offset shifts the curve up or down.");
    for(const node of this.el.querySelectorAll(".plot,.legend,.result,.curveFields"))
      node.hidden = !this.base;
    if (!this.base) return;
    const {air,limit,actual} = this;
    // The controller extends its end points horizontally beyond -30 and +20 °C.
    const raw = x => offset-slope*Math.max(-30,Math.min(20,x));
    const target = x => Math.min(limit ?? Infinity, raw(x));
    const X = x => 40+(x+40)*5.4;
    const Y = y => 256-y*2.4;
    let svg = '<svg viewBox="0 0 442 316" role="img" aria-label="Outlet water target versus outside temperature in degrees Celsius"><text x="12" y="23">Outlet water · °C</text><text x="229" y="306" text-anchor="middle">Outside · °C</text>';
    for(let y=0;y<=90;y+=10)
      svg += `<path stroke="#33485c" d="M40 ${Y(y)}H418"/><text text-anchor="end" x="30" y="${Y(y)+5}">${y}</text>`;
    for(let x=-40;x<=30;x+=10)
      svg += `<path stroke="#33485c" d="M${X(x)} 40V256"/><text x="${X(x)}" y="277" text-anchor="middle">${x}</text>`;
    if(limit!=null) {
      svg += `<text text-anchor="end" x="424" y="23" fill="#ffd47a">Limit ${limit.toFixed(1)} °C</text>
      <path stroke="#ffd47a" stroke-width="2" stroke-dasharray="6 5" d="M40 ${Y(limit)}H418"/>`;
    }
    const points = [-40,-30,20,30].map(x=>X(x)+","+Y(raw(x))).join(" ");
    svg += `<svg x="40" y="40" width="378" height="216" viewBox="40 40 378 216" overflow="hidden"><polyline points="${points}" stroke="#60e6c6" stroke-width="4" fill="none" stroke-linejoin="round"/></svg>`;
    if(air!=null && air>=-40 && air<=30) {
      svg += `<path stroke="#a4bdce" stroke-dasharray="3 4" d="M${X(air)} 40V256"/>`;
      if(raw(air)>=0 && raw(air)<=90) svg += `<circle fill="#112336" stroke="#60e6c6" stroke-width="3" r="8" cx="${X(air)}" cy="${Y(raw(air))}"/>`;
      if(actual!=null && actual>=0 && actual<=90) svg += `<circle fill="#ffb365" r="5" cx="${X(air)}" cy="${Y(actual)}"/>`;
    }
    this.el.querySelector(".plot").innerHTML = svg+"</svg>";
    this.el.querySelector(".result").textContent = air==null ? "Outside temperature unavailable" :
      `At ${air.toFixed(1)} °C outside · ${raw(air).toFixed(1)} °C curve` +
      (target(air)<raw(air) ? ` · ${target(air).toFixed(1)} °C capped` : "") +
      (actual == null ? "" : ` · ${actual.toFixed(1)} °C actual`);
  }
}
const modeColors = {
  Heating: "#18b896",
  Cooling: "#2196f3",
  Defrosting: "#91b5ff",
  "Hot water": "#ff8954",
  Disinfection: "#c784ef",
  Standby: "#8796a7",
  Off: "#616978",
  Fault: "#ee4552",
};

function showHistory(el, data, hours, zone, select) {
  const { end, gap } = data;
  const start = end - hours * 3600;
  const rows = data.rows.filter((r) => r[0] > start);
  const x = (t) => 42 + ((t - start) * 326) / (end - start);
  const clock = new Intl.DateTimeFormat("en-GB", {
    timeZone: zone,
    hour: "2-digit",
    minute: "2-digit",
  });
  const time = (t) => clock.format(t * 1000);
  el.innerHTML = `<div class="range"><strong>History</strong>${[1, 6, 24]
    .map(
      (h) =>
        `<button aria-pressed="${hours === h}" data-hours="${h}">${h} h</button>`,
    )
    .join("")}</div>`;
  for (const btn of el.querySelectorAll("button"))
    btn.onclick = () => select(Number(btn.dataset.hours));
  if (!rows.length) {
    el.insertAdjacentHTML("beforeend", note("Waiting for the first sample."));
    return;
  }
  if (rows[0][0] > start + gap)
    el.insertAdjacentHTML(
      "beforeend",
      `<div class="since">Samples from ${time(rows[0][0])} · Updated every minute</div>`,
    );
  const axes = Array.from({ length: 5 }, (_, i) => {
    const t = start + (i * (end - start)) / 4;
    return `<text x="${x(t)}" y="146" text-anchor="middle">${time(t)}</text>`;
  }).join("");
  const charts = [];
  function plot(title, unit, series) {
    const modes = !series;
    let svg = axes;
    if (modes) {
      const labels = new Set();
      for (let i = 0; i < rows.length;) {
        const t = rows[i][0],
          mode = rows[i][7];
        let last = i++;
        while (
          i < rows.length &&
          rows[i][7] === mode &&
          rows[i][0] - rows[last][0] <= gap
        )
          last = i++;
        if (!mode) continue;
        labels.add(mode);
        const until = Math.min(end, rows[last][0] + 60, rows[i]?.[0] ?? end);
        svg += `<rect x="${x(t)}" y="46" width="${Math.max(1.5, x(until) - x(t))}" height="44" fill="${modeColors[mode] || "#999"}"/>`;
      }
      series = [...labels].map((mode) => [7, mode, modeColors[mode] || "#999"]);
    } else {
      const values = rows
        .flatMap((r) => series.map(([k]) => r[k]))
        .filter(Number.isFinite);
      const low = Math.min(...values),
        high = Math.max(...values);
      const step = Math.max(1, Math.ceil((high - Math.floor(low)) / 4));
      const base = values.length ? Math.floor(low) : 0;
      const y = (v) => 124 - ((v - base) * 28) / step;
      for (let i = 0; i <= 4; i++) {
        const value = base + i * step,
          py = y(value);
        svg += `<path d="M42 ${py}H368" stroke="currentColor" opacity=".16"/><text x="36" y="${py + 4}" text-anchor="end">${value}</text>`;
      }
      for (const [k, , color] of series) {
        let path = "",
          last = null;
        for (const r of rows) {
          if (!Number.isFinite(r[k])) {
            last = null;
            continue;
          }
          const move = last === null || r[0] - last > gap;
          path +=
            (move ? "M" : "L") +
            x(r[0]).toFixed(2) +
            " " +
            y(r[k]).toFixed(2) +
            (move ? "h0" : "");
          last = r[0];
        }
        svg += `<path d="${path}" fill="none" stroke="${color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>`;
      }
    }
    const legend = series
      .map(
        ([k, label, color]) =>
          `<span><i class="dot" style="background:${color}"></i>${esc(label)} ${modes ? "" : `<b data-k="${k}"></b>`}</span>`,
      )
      .join("");
    el.insertAdjacentHTML(
      "beforeend",
      panel(
        title,
        `<div class="trendLegend">${legend}</div><svg class="trend" viewBox="0 0 390 154" role="img" aria-label="${title}">${svg}<line y1="8" y2="125" stroke="currentColor" opacity=".5" stroke-dasharray="3 3"/></svg><div class="stamp"></div>`,
      ),
    );
    const box = el.lastElementChild,
      graph = box.querySelector("svg");
    charts.push((row, t) => {
      const cursor = graph.querySelector("line");
      cursor.setAttribute("x1", x(t));
      cursor.setAttribute("x2", x(t));
      for (const b of box.querySelectorAll("[data-k]")) {
        const v = row?.[b.dataset.k];
        b.textContent = v == null ? "—" : v + " " + unit;
      }
      box.querySelector(".stamp").textContent =
        time(t) +
        (row ? (modes ? " · " + (row[7] || "—") : "") : " · No sample");
    });
    graph.onpointerdown = graph.onpointermove = (event) => {
      const pt = new DOMPoint(event.clientX, event.clientY).matrixTransform(
        graph.getScreenCTM().inverse(),
      );
      const t =
        start + Math.min(1, Math.max(0, (pt.x - 42) / 326)) * (end - start);
      const nearest = rows.reduce((a, b) =>
        Math.abs(a[0] - t) < Math.abs(b[0] - t) ? a : b,
      );
      inspect(
        Math.abs(nearest[0] - t) <= Math.max(60, gap / 2) ? nearest : null,
        t,
      );
    };
    graph.onpointerleave = (e) => {
      if (e.pointerType === "mouse") inspect(rows.at(-1));
    };
  }
  function inspect(row, t) {
    charts.forEach((update) => update(row, row?.[0] ?? t));
  }
  plot("Water", "°C", [
    [1, "Return", "#279dea"],
    [2, "Supply", "#f47a44"],
    [3, "Hot water", "#b282eb"],
  ]);
  plot("Compressor", "Hz", [[4, "Frequency", "#17b897"]]);
  plot("Power", "W", [
    [5, "Electric", "#279dea"],
    [6, "Thermal", "#f47a44"],
  ]);
  plot("Operating state");
  inspect(rows.at(-1));
}

class PhnixCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.tab = 0;
    this.shadowRoot.innerHTML = `<style>${css}</style><nav></nav><main></main><div id="charts"></div><dialog></dialog>`;
    this.shadowRoot.addEventListener("click", (e) => this.clickAction(e));
  }
  static getStubConfig(hass) {
    const entity = Object.keys(hass.states).find(
      (k) => k.endsWith("khx_operating_state") && valid(hass.states[k]),
    );
    return entity ? { entity } : {};
  }
  setConfig(config) {
    this.config = config;
    this.signature = null;
    this.render();
  }
  getCardSize() {
    return 9;
  }
  getGridOptions() {
    return { columns: "full", rows: "auto" };
  }
  set hass(hass) {
    this._hass = hass;
    this.render();
  }
  id(key) {
    const name = key.includes(".") ? key : "sensor." + key;
    const [domain, suffix] = name.split(".");
    return this.meta?.overrides
      ? this.meta.overrides[name] || ""
      : domain + "." + this.entityPrefix + suffix;
  }
  item(key) {
    return this._hass.states[this.id(key)];
  }
  display(key) {
    const s = this.item(key);
    if (!valid(s)) return "--";
    const unit = s.attributes.unit_of_measurement || "";
    const v =
      s.state.trim() !== "" && Number.isFinite(+s.state)
        ? Number((+s.state).toFixed(2))
        : s.state;
    return esc(v) + (unit ? " " + esc(unit) : "");
  }
  row(key, label) {
    return `<button class="row" data-info="${esc(key)}" ${this.item(key) ? "" : "disabled"}><span>${esc(label)}</span><b>${this.display(key)}</b></button>`;
  }
  rows(list) {
    return list.map(([k, label]) => this.row(k, label)).join("");
  }
  render() {
    if (!this.config || !this._hass) return;
    const h = this._hass;
    const id =
      this.config.entity ||
      this.autoEntity ||
      PhnixCard.getStubConfig(h).entity;
    if (id) this.autoEntity = id;
    const status = h.states[id];
    const main = this.shadowRoot.querySelector("main");
    if (!valid(status) || !("prefix" in status.attributes)) {
      this.shadowRoot.querySelector("#charts").replaceChildren();
      this.chartKey = null;
      main.innerHTML = panel(
        "WarmLink 644 heat pump",
        note(
          "Waiting for the operating state. Check the integration and the card entity.",
        ),
      );
      this.signature = null;
      return;
    }
    this.meta = status.attributes;
    this.entityPrefix = this.meta.prefix;
    const ids = Object.values(this.meta.overrides || {});
    const signature = [
      this.tab,
      id,
      status,
      ...ids.map((k) => h.states[k]),
      h.states[this.config.daily_entity],
    ];
    if (
      this.signature &&
      ids.length &&
      this.signature.length === signature.length &&
      signature.every((v, i) => v === this.signature[i])
    )
      return;
    this.signature = signature;
    this.shadowRoot.querySelector("nav").innerHTML = tabs
      .map(
        (name, i) =>
          `<button class="${i === this.tab ? "active" : ""}" aria-pressed="${i === this.tab}" data-tab="${i}">${name}</button>`,
      )
      .join("");
    const read = (key) => {
      const s = this.item(key);
      if (!valid(s) || !Number.isFinite(+s.state)) return null;
      const unit = s.attributes.unit_of_measurement;
      if (unit === "°F") return ((+s.state - 32) * 5) / 9;
      return +s.state * (unit === "kW" ? 1000 : 1);
    };
    const mode = status.state;
    const src = this.item("khx_thermal_source")?.state;
    const power = this.item("electrical_input")?.attributes || {};
    const sampledEnergy = this.item("khx_electricity_today");
    const estimatedDay =
      (sampledEnergy?.attributes?.source ?? power.source) === "estimate";
    const fault = this.item("khx_fault_status");
    const active = fault?.attributes?.active || [];
    const row = (k, n) => this.row(k, n);
    const modes = [
      ["select.heat_pump_operating_mode", "Mode"],
      this.meta.weather_compensation
        ? ["dynamic_heating_target", "Heating target · Auto"]
        : ["number.heating_target_temperature", "Heating"],
      ...(this.meta.heating_limit
        ? [["number.heating_outlet_limit", "Heating limit"]]
        : []),
      ["number.dhw_target_temperature", "Hot water"],
      ["number.cooling_target_temperature", "Cooling"],
    ];
    const controls = panel("Operating settings", this.rows(modes));
    const switches = [
      ["switch.power_on_off", "Power", "power"],
      ["switch.silent_mode", "Silent mode", "volume-low"],
    ]
      .map(([key, title, icon]) => {
        const s = this.item(key);
        return `<button class="tile ${s?.state === "on" ? "activeSwitch" : ""}" data-switch="${key}" ${valid(s) ? "" : "disabled"}><ha-icon icon="mdi:${icon}"></ha-icon>${title}<b>${s?.state === "on" ? "On" : s?.state === "off" ? "Off" : "--"}</b></button>`;
      })
      .join("");
    const alerts =
      active.length || mode === "Fault" || fault?.state === "Incomplete"
        ? `<button class="row" data-tab="3"><span>Controller diagnostics</span><b>${esc(active[0] || (mode === "Fault" ? "Alarm output active" : fault?.state))}</b></button>`
        : "";
    const flowHelp =
      src === "unconfigured"
        ? "Choose a thermal power sensor, measured water flow or external COP in Configure. Temperature difference alone cannot determine heat output."
        : src === "external COP"
          ? `Estimated heating uses electrical input minus ${this.meta.aux_watts} W for auxiliary loads, multiplied by your external COP. This is not an independent heat measurement.`
          : src === "water flow"
            ? "Thermal output uses measured water flow and the difference between supply and return temperatures for plain water."
            : "COP uses thermal power from the heat meter divided by electrical input.";
    const showFlow = src === "external COP" || src === "heat meter";
    const flowAttrs = this.item("khx_estimated_flow")?.attributes;
    const flowNote = showFlow
      ? (flowAttrs?.reason || "Estimated flow uses thermal power and the supply-return temperature difference for plain water. Rolling median over " + (flowAttrs?.window_seconds ?? 180) + " seconds.")
      : "";
    this.help = [
      power.source === "estimate"
        ? `Estimated input uses voltage and current with a factor of ${power.power_factor}. Standby loads may be missed.`
        : `Power meter · ${power.power_sensor || "unavailable"}`,
      flowHelp,
      ...(showFlow ? [flowNote] : []),
    ];
    if (read("electrical_input") == null)
      this.help.push(
        "Electric input unavailable. Check your selected meter or the pump voltage and current readings.",
      );
    if (read("khx_cop") == null && src !== "unconfigured")
      this.help.push(
        "COP unavailable. Check the configured source and units. A calculated COP needs positive electrical input.",
      );
    if (this.tab === 0) {
      const daily = this.config.daily_entity;
      const energy = daily ? h.states[daily] : sampledEnergy;
      const estimated = daily && daily !== this.id("khx_electricity_today")
        ? energy?.attributes?.source === "estimate"
        : estimatedDay;
      const energyLabel = estimated ? "Est. electricity today" : "Electricity today";
      const shown =
        valid(energy) && Number.isFinite(+energy.state)
          ? (+energy.state).toFixed(1) +
            " " +
            esc(energy.attributes.unit_of_measurement || "")
          : "--";
      const nameplate = [this.meta.brand === "Unspecified" ? "" : this.meta.brand, this.meta.model].filter(Boolean).join(" ");
      const machine = `<button class="machine" data-help><div class="banner"><strong>${esc(nameplate || "WarmLink 644")}</strong><span aria-hidden="true">ⓘ</span></div>${diagram(read, power.source === "estimate", src, this.config.animate, this.meta.badge, mode)}</button>`;
      main.innerHTML = `<div class="top"><div>${machine}${alerts}</div><div class="stack"><div class="two"><button class="tile" data-info="dhw_temperature">Hot water<b>${this.display("dhw_temperature")}</b></button><button class="tile" data-energy>${energyLabel}<b>${shown}</b></button></div>${controls}<div class="two">${switches}</div></div></div>`;
    } else if (this.tab === 1) {
      main.innerHTML = `<div class="grid">${panel(
        "Power and efficiency",
        this.rows([
          ["electrical_input", power.source === "estimate" ? "Estimated electrical input" : "Electrical input"],
          ["khx_heating_power", "Thermal power"],
          ...(showFlow ? [["khx_estimated_flow", "Estimated water flow"]] : []),
          ["khx_cop", "COP"],
          ["khx_thermal_source", "Thermal source"],
        ]) + note(flowHelp) + (showFlow ? note(flowNote) : ""),
      )}
      ${panel(
        "Energy and cost",
        this.rows([
          ["khx_electricity_today", estimatedDay ? "Est. electricity today" : "Sampled electricity today"],
          ["khx_heat_today", "Thermal energy today"],
          ["khx_cop_today", "Energy ratio today"],
          ["khx_cop_month", "Energy ratio this month"],
          ["khx_cost_today", "Electricity cost today"],
        ]) +
          note(
            "Totals cover observed intervals only. Configure a price per kWh to estimate cost.",
          ),
      )}</div>`;
    } else if (this.tab === 2) {
      const settings = this.meta.settings || [];
      if (!main.querySelector(".settingsGrid")) {
        main.innerHTML = '<div class="grid settingsGrid"><div class="stack"><div class="curveSlot"></div><div class="controls"></div><div class="limits"></div></div><div class="advanced"></div></div>';
      }
      const slot = main.querySelector(".curveSlot");
      slot.hidden = !this.meta.weather_compensation;
      if (!slot.hidden) {
        if (!this.curve || this.curveId !== id) {
          this.curve = new HeatingCurve();
          this.curveId = id;
        }
        if (!slot.contains(this.curve.el)) slot.replaceChildren(this.curve.el);
        this.curve.update(this, read);
      }
      main.querySelector(".controls").innerHTML = controls;
      main.querySelector(".limits").innerHTML = panel(
        "Compressor limits",
        this.rows([
          ["number.minimum_compressor_frequency", "Minimum"],
          ["number.maximum_compressor_frequency", "Maximum"],
        ]) + note("Changes apply to the heat pump immediately."),
      );
      main.querySelector(".advanced").innerHTML = panel("Advanced settings", this.rows(settings) + note("Use the integration’s Configure dialog to select the model, meters and tariff."));
    } else {
      const history = (fault?.attributes?.history || []).map(note).join("");
      const missing = fault?.attributes?.missing_registers || [];
      const signals = (inputs) =>
        Object.entries(this.meta[inputs ? "contacts" : "outputs"] || {})
          .map(([bit, label]) => {
            const item = this.item(
              "binary_sensor.khx_" +
                (inputs ? "contact" : "output") +
                "_" +
                bit,
            );
            const absent =
              !inputs &&
              bit === "12" &&
              this.meta.plate_heater === "Not installed";
            const on = valid(item) && item.state === "on";
            const mark = absent
              ? "Not installed"
              : !valid(item)
                ? "--"
                : inputs
                  ? on
                    ? "Open"
                    : "Closed"
                  : on
                    ? "ON"
                    : "OFF";
            return {
              rank: absent ? 2 : !inputs && on ? 0 : 1,
              html: `<div class="row"><span>${esc(label)}</span><b>${absent ? "" : `<i class="dot ${valid(item) && (inputs ? !on : on) ? (!inputs && bit === "10" ? "alarm" : "on") : ""}"></i>`}${mark}</b></div>`,
            };
          })
          .sort((a, b) => a.rank - b.rank)
          .map((x) => x.html)
          .join("");
      main.innerHTML = `<div class="grid"><div class="stack">${panel("Controller diagnostics", row("khx_fault_status", "Status") + active.map(note).join("") + (missing.length ? note("Missing registers: " + missing.join(", ")) : "") + note("Recent changes") + (history || note("No recorded changes.")))}
      ${panel(
        "Cycles today",
        this.rows([
          ["khx_starts_today", "Compressor starts"],
          ["khx_runtime_today", "Compressor runtime"],
          ["khx_average_run", "Mean completed cycle"],
          ["khx_minimum_today", "At minimum frequency"],
          ["khx_defrosts_today", "Defrost starts"],
          ["khx_defrost_minutes_today", "Defrost time"],
        ]),
      )}
      ${panel(
        "Equipment",
        this.rows([
          ["fan_speed", "Fan 1"],
          ["fan_2_speed", "Fan 2"],
          ["compressor_speed", "Compressor"],
          ["coil_temperature", "Coil"],
          ["exhaust_temperature", "Exhaust"],
          ["low_pressure", "Low pressure"],
          ["ac_input_current", "Input current"],
          ["ac_input_voltage", "Input voltage"],
          ["dc_bus_voltage", "DC bus"],
          ["target_temp_after_limit", "Limited target"],
          ["target_temp_after_compensation", "Compensated target"],
        ]),
      )}</div>
      <div class="stack signals">${panel("Controller outputs", signals(false) + note("Commands do not confirm physical operation."))}${panel("Switch inputs", signals(true))}</div></div>`;
    }
    this.updateCharts(id);
  }
  async updateCharts(id) {
    const el = this.shadowRoot.querySelector("#charts");
    if (this.tab !== 1) {
      this.chartKey = null;
      el.replaceChildren();
      return;
    }
    const key = id + "-" + this.meta.graph_revision;
    if (this.chartKey === key) return;
    this.chartKey = key;
    if (el.dataset.entity !== id || !el.childElementCount) {
      el.dataset.entity = id;
      el.innerHTML = note("Loading history…");
    }
    try {
      const data = await this._hass.callWS({
        type: "phnix_khx/history",
        entity_id: id,
      });
      if (this.chartKey !== key) return;
      const draw = (hours) => {
        this.hours = hours;
        showHistory(el, data, hours, this._hass.config?.time_zone, draw);
      };
      draw(this.hours || 24);
    } catch (error) {
      if (this.chartKey !== key) return;
      el.innerHTML = note("History unavailable. Retrying on the next sample.");
      console.warn("Heat pump history", error);
    }
  }
  async clickAction(event) {
    const btn = event.target.closest("button");
    if (!btn) return;
    const d = btn.dataset;
    if (d.tab !== undefined) {
      this.tab = Number(d.tab);
      this.render();
      return;
    }
    const dialog = this.shadowRoot.querySelector("dialog");
    if (d.close !== undefined) {
      dialog.close();
      return;
    }
    const message = (title, lines) => {
      dialog.innerHTML =
        "<h2>" +
        esc(title) +
        "</h2>" +
        lines.map(note).join("") +
        "<br><button data-close>Close</button>";
      dialog.showModal();
    };
    if (d.help !== undefined) {
      message("Heat pump readings", this.help);
      return;
    }
    if (d.switch) {
      const id = this.id(d.switch),
        current = this._hass.states[id];
      if (!valid(current) || !id.startsWith("switch.")) return;
      const next = current.state === "on" ? "turn_off" : "turn_on";
      if (
        d.switch === "switch.power_on_off" &&
        !window.confirm(
          "Turn heat pump " + (next === "turn_on" ? "on" : "off") + "?",
        )
      )
        return;
      try {
        await this._hass.callService("switch", next, { entity_id: id });
      } catch (err) {
        message("Unable to change setting", [err.message]);
      }
      return;
    }
    const entityId = d.info
      ? this.id(d.info)
      : d.energy !== undefined
        ? this.config.daily_entity || this.id("khx_electricity_today")
        : null;
    if (entityId && valid(this._hass.states[entityId]))
      this.dispatchEvent(
        new CustomEvent("hass-more-info", {
          detail: { entityId },
          bubbles: true,
          composed: true,
        }),
      );
    else if (entityId)
      message("Missing reading", [
        entityId +
          " has no current value. Check the sensor and its configuration.",
      ]);
  }
}
if (!customElements.get("phnix-khx-card")) {
  customElements.define("phnix-khx-card", PhnixCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "phnix-khx-card",
    name: "WarmLink 644 Heat Pump",
    description: "Heat pump controls, performance and diagnostics.",
  });
}
