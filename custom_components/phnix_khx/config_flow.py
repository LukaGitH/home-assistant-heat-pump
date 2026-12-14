"""Config flow for Phnix KHX heat pumps."""

from __future__ import annotations

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.config_entries import OptionsFlowWithReload
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)

from .const import (
    CONF_SCAN_INTERVAL,
    CONF_SLAVE,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLAVE,
    DOMAIN,
)
from .modbus import ModbusClient, ModbusError
from .models import MODEL_LABELS
from .performance import FLOW_UNITS
from .power import FACTOR, METER
from .shared import SharedHubClient

THERMAL = ("heat_sensor", "flow_sensor", "cop_sensor")
EXTRA = (
    *THERMAL,
    "model",
    "brand_name",
    "model_name",
    "fan_layout",
    "weather_compensation",
    "verified_offset",
    "heating_limit",
    "plate_heater",
    "aux_watts",
    "tariff",
)


def _power_fields(current):
    fields = {
        vol.Required("model", default=current.get("model", "Auto")): vol.In(
            MODEL_LABELS
        ),
        vol.Optional(
            "brand_name",
            description={"suggested_value": current["brand_name"]}
            if current.get("brand_name")
            else {},
        ): vol.All(cv.string, vol.Length(max=60)),
        vol.Optional(
            "model_name",
            description={"suggested_value": current["model_name"]}
            if current.get("model_name")
            else {},
        ): vol.All(cv.string, vol.Length(max=60)),
        vol.Required("fan_layout", default=current.get("fan_layout", "Auto")): vol.In(
            ["Auto", "Single", "Dual"]
        ),
        vol.Required(
            "weather_compensation", default=current.get("weather_compensation", False)
        ): bool,
        vol.Required(
            "verified_offset", default=current.get("verified_offset", False)
        ): bool,
        vol.Required(
            "heating_limit", default=current.get("heating_limit", False)
        ): bool,
        vol.Required(
            "plate_heater", default=current.get("plate_heater", "Unspecified")
        ): vol.In(["Unspecified", "Installed", "Not installed"]),
        vol.Required("aux_watts", default=current.get("aux_watts", 0)): vol.All(
            vol.Coerce(float), vol.Range(min=0, max=5000)
        ),
        vol.Required("tariff", default=current.get("tariff", 0)): vol.All(
            vol.Coerce(float), vol.Range(min=0, max=10000)
        ),
    }
    for key in THERMAL:
        fields[
            vol.Optional(
                key,
                description={"suggested_value": current[key]}
                if current.get(key)
                else {},
            )
        ] = EntitySelector(EntitySelectorConfig(domain="sensor"))

    return {
        **fields,
        vol.Optional(
            METER,
            description={"suggested_value": current[METER]}
            if current.get(METER)
            else {},
        ): EntitySelector(EntitySelectorConfig(domain="sensor", device_class="power")),
        vol.Required(FACTOR, default=current.get(FACTOR, 1.0)): NumberSelector(
            NumberSelectorConfig(
                min=0.01, max=1, step=0.01, mode=NumberSelectorMode.BOX
            )
        ),
    }


def _invalid_meter(hass, values):
    chosen = [values[key] for key in THERMAL if values.get(key)]
    if len(chosen) > 1 or values.get(METER) in chosen:
        return True
    for sensor in chosen:
        entry = er.async_get(hass).async_get(sensor)
        if entry and entry.platform == DOMAIN:
            return True
        state = hass.states.get(sensor)
        if state and state.state not in ("unknown", "unavailable"):
            unit = str(state.attributes.get("unit_of_measurement") or "").lower()
            if values.get("flow_sensor") and unit not in FLOW_UNITS:
                return True
            if values.get("heat_sensor") and unit not in ("w", "kw"):
                return True
            if values.get("cop_sensor") and unit not in (
                "",
                "cop",
                "w/w",
                "1",
                "ratio",
            ):
                return True
    meter = values.get(METER)
    if not meter:
        return False
    entry = er.async_get(hass).async_get(meter)
    if entry and entry.platform == DOMAIN:
        return True
    state = hass.states.get(meter)
    return (
        state is not None
        and state.attributes.get("unit_of_measurement") not in ("W", "kW")
        and state.state not in ("unavailable", "unknown")
    )


def _power_options(values):
    opts = {FACTOR: values.pop(FACTOR, 1.0)}
    if meter := values.pop(METER, None):
        opts[METER] = meter
    opts.update({key: values.pop(key) for key in EXTRA if key in values})
    return opts


def _schema(defaults: dict | None = None) -> vol.Schema:
    """Build the connection form schema."""
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)
            ): cv.string,
            **_power_fields(defaults),
            vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): cv.string,
            vol.Required(
                CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)
            ): cv.port,
            vol.Required(
                CONF_SLAVE,
                default=defaults.get(CONF_SLAVE, DEFAULT_SLAVE),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=1,
                    max=247,
                    step=1,
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_SCAN_INTERVAL,
                default=defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): vol.All(cv.positive_int, vol.Range(min=1, max=3600)),
        }
    )


async def _test_connection(hass: HomeAssistant, data: dict) -> bool:
    """Check connectivity with a read-only request before creating the entry."""
    client = ModbusClient(data[CONF_HOST], data[CONF_PORT], data[CONF_SLAVE])
    try:
        await client.read_register(1012, repeats=1)
    except ModbusError:
        return False
    return True


class PhnixKHXConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle setup from the Home Assistant UI."""

    VERSION = 1

    async def async_step_user(self, user_input: dict | None = None) -> dict:
        return self.async_show_menu(step_id="user", menu_options=["shared", "direct"])

    async def async_step_shared(self, user_input: dict | None = None) -> dict:
        """Check the existing hub without opening a separate TCP connection."""
        errors = {}
        if user_input is not None and _invalid_meter(self.hass, user_input):
            errors[METER] = "invalid_meter"
        elif user_input is not None:
            hub = user_input["hub"].strip()
            slave = user_input[CONF_SLAVE]
            identity = f"hub:{hub}:{slave}"
            await self.async_set_unique_id(identity)
            self._abort_if_unique_id_configured()
            try:
                await SharedHubClient(self.hass, hub, slave).read_register(1012)
            except ModbusError:
                errors["base"] = "hub_unavailable"
            else:
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    options=_power_options(user_input),
                    data={
                        "hub": hub,
                        CONF_HOST: identity,
                        CONF_SLAVE: slave,
                        CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL],
                    },
                )
        defaults = user_input or {}
        return self.async_show_form(
            step_id="shared",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)
                    ): cv.string,
                    **_power_fields(defaults),
                    vol.Required(
                        "hub", default=defaults.get("hub", "waveshare1")
                    ): cv.string,
                    vol.Required(
                        CONF_SLAVE, default=defaults.get(CONF_SLAVE, 1)
                    ): vol.All(cv.positive_int, vol.Range(min=1, max=247)),
                    vol.Required(
                        CONF_SCAN_INTERVAL, default=defaults.get(CONF_SCAN_INTERVAL, 10)
                    ): vol.All(cv.positive_int, vol.Range(min=1, max=3600)),
                }
            ),
            errors=errors,
        )

    async def async_step_direct(self, user_input: dict | None = None) -> dict:
        """Ask for the name and Modbus TCP connection details."""
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_HOST] = user_input[CONF_HOST].strip()
            if not float(user_input[CONF_SLAVE]).is_integer():
                errors[CONF_SLAVE] = "invalid_slave"
            else:
                user_input[CONF_SLAVE] = int(user_input[CONF_SLAVE])
            if _invalid_meter(self.hass, user_input):
                errors[METER] = "invalid_meter"
            if not errors and await _test_connection(self.hass, user_input):
                unique_id = (
                    f"{user_input[CONF_HOST].lower()}:"
                    f"{user_input[CONF_PORT]}:{user_input[CONF_SLAVE]}"
                )
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input.pop(CONF_NAME),
                    options=_power_options(user_input),
                    data=user_input,
                )
            if not errors:
                errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="direct",
            data_schema=_schema(user_input),
            errors=errors,
        )

    async def async_step_import(self, import_config: dict) -> dict:
        """Create an entry from an existing YAML configuration."""
        host = import_config[CONF_HOST].strip()
        port = import_config.get(CONF_PORT, DEFAULT_PORT)
        slave = import_config.get(CONF_SLAVE, DEFAULT_SLAVE)
        await self.async_set_unique_id(f"{host.lower()}:{port}:{slave}")
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=import_config.get(CONF_NAME, DEFAULT_NAME),
            data={
                CONF_HOST: host,
                CONF_PORT: port,
                CONF_SLAVE: slave,
                CONF_SCAN_INTERVAL: import_config.get(
                    CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                ),
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        """Return the options flow for an existing entry."""
        return PhnixKHXOptionsFlow()


class PhnixKHXOptionsFlow(OptionsFlowWithReload):
    """Configure polling and the source of electrical readings."""

    async def async_step_init(self, user_input: dict | None = None) -> dict:
        """Clearing the optional meter selects the fallback."""
        errors = {}
        if user_input is not None:
            if not _invalid_meter(self.hass, user_input):
                return self.async_create_entry(title="", data=user_input)
            errors[METER] = "invalid_meter"
        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL,
            self.config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )
        return self.async_show_form(
            step_id="init",
            errors=errors,
            data_schema=vol.Schema(
                {
                    **_power_fields(user_input or self.config_entry.options),
                    vol.Required(CONF_SCAN_INTERVAL, default=current): vol.All(
                        cv.positive_int, vol.Range(min=1, max=3600)
                    ),
                }
            ),
        )
