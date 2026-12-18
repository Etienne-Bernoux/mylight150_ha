"""Setup of the mylight150 integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .conftest import msb_account


async def test_setup_creates_battery_sensors(
    hass: HomeAssistant, fake_api, config_entry
) -> None:
    msb_account(fake_api)
    config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.mylight150_solar_production").state == "1.5"
