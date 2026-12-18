"""Setup of the mylight150 integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.mylight150.const import DOMAIN
from custom_components.mylight150.utils.api import Mylight150ApiError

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


async def test_options_outage_at_startup_keeps_renamed_sensors(
    hass: HomeAssistant, fake_api, config_entry
) -> None:
    msb_account(fake_api)
    fake_api.responses["/v3/contract/options"] = Mylight150ApiError("API error 503")
    config_entry.add_to_hass(hass)
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{DOMAIN}_{config_entry.entry_id}_solar_production",
        config_entry=config_entry,
        suggested_object_id="my_solar_production",
    )

    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert registry.async_get("sensor.my_solar_production") is not None


async def test_api_outage_makes_sensors_unavailable(
    hass: HomeAssistant, fake_api, config_entry
) -> None:
    msb_account(fake_api)
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    coordinator = hass.data[DOMAIN][config_entry.entry_id]

    for endpoint in fake_api.responses:
        fake_api.responses[endpoint] = Mylight150ApiError("API error 503")
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get("sensor.mylight150_solar_production").state == "unavailable"


async def test_one_failing_endpoint_keeps_sensors_available(
    hass: HomeAssistant, fake_api, config_entry
) -> None:
    msb_account(fake_api)
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    coordinator = hass.data[DOMAIN][config_entry.entry_id]

    fake_api.responses["/v3/virtual-battery/state"] = Mylight150ApiError(
        "API error 503"
    )
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get("sensor.mylight150_solar_production").state == "1.5"
