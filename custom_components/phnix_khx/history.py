"""Read-only access to the performance card's rolling samples."""

import voluptuous as vol
from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import DOMAIN

# Column order follows Monitor._sample. Never expose a restricted series.
COLUMNS = (
    "water_in_temperature",
    "water_out_temperature",
    "dhw_temperature",
    "compressor_speed",
    "electrical_input",
    "khx_heating_power",
    "khx_operating_state",
)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/history",
        vol.Required("entity_id"): cv.entity_id,
    }
)
@callback
def graph_history(hass, connection, msg):
    """Resolve the pump from its operating state, including renamed entities."""
    entity = er.async_get(hass).async_get(msg["entity_id"])
    entry = (
        hass.config_entries.async_get_entry(entity.config_entry_id)
        if entity and entity.platform == DOMAIN and entity.config_entry_id
        else None
    )
    if not entry or entry.domain != DOMAIN or entry.state != ConfigEntryState.LOADED:
        connection.send_error(msg["id"], "not_found", "Heat pump unavailable")
        return
    device = entry.runtime_data
    ids = device.card_meta["overrides"]
    if ids.get(
        "sensor.khx_operating_state"
    ) != entity.entity_id or not connection.user.permissions.check_entity(
        entity.entity_id, POLICY_READ
    ):
        connection.send_error(msg["id"], "unauthorized", "Cannot read this pump")
        return
    allowed = [
        bool(eid and connection.user.permissions.check_entity(eid, POLICY_READ))
        for key in COLUMNS
        for eid in [ids.get("sensor." + key)]
    ]
    monitor = device.monitor
    end = int(dt_util.utcnow().timestamp())
    rows = [
        [row[0], *(v if ok else None for v, ok in zip(row[1:], allowed, strict=True))]
        for row in monitor.state.get("samples", [])
        if end - 86400 < row[0] <= end
    ]
    connection.send_result(
        msg["id"],
        {"end": end, "gap": max(130, 2 * monitor.interval + 30), "rows": rows},
    )
