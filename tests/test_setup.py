"""Steps of the setup and outage scenarios."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_bdd import given, parsers, scenarios, then, when
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.mylight150.const import CONF_UPDATE_INTERVAL, DOMAIN

from .conftest import coordinator_of, run

scenarios("features/setup.feature", "features/outage.feature")


@given(parsers.parse('the user renamed the sensor "{key}" to "{entity_id}"'))
def _renamed(
    hass: HomeAssistant, config_entry: MockConfigEntry, key: str, entity_id: str
) -> None:
    config_entry.add_to_hass(hass)
    domain, object_id = entity_id.split(".")
    er.async_get(hass).async_get_or_create(
        domain,
        DOMAIN,
        f"{DOMAIN}_{config_entry.entry_id}_{key}",
        suggested_object_id=object_id,
        config_entry=config_entry,
    )


@then(parsers.parse('the entity "{entity_id}" still exists'))
def _exists(hass: HomeAssistant, entity_id: str) -> None:
    assert er.async_get(hass).async_get(entity_id) is not None


@then(parsers.parse('the entity "{entity_id}" no longer exists'))
def _removed(hass: HomeAssistant, entity_id: str) -> None:
    assert er.async_get(hass).async_get(entity_id) is None


@when(parsers.parse("the user sets the refresh interval to {minutes:d} minutes"))
def _set_interval(
    hass: HomeAssistant, config_entry: MockConfigEntry, minutes: int
) -> None:
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_UPDATE_INTERVAL: minutes}
    )
    run(hass, hass.async_block_till_done())


@then(parsers.parse("the integration refreshes every {minutes:d} minutes"))
def _interval(hass: HomeAssistant, config_entry: MockConfigEntry, minutes: int) -> None:
    coordinator = coordinator_of(hass, config_entry)
    assert coordinator.update_interval == timedelta(minutes=minutes)


@when("the integration is unloaded")
def _unload(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    assert run(hass, hass.config_entries.async_unload(config_entry.entry_id))
    assert config_entry.entry_id not in hass.data[DOMAIN]


@given("a device of an older version with no entity")
def _orphan(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    config_entry.add_to_hass(hass)
    dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={(DOMAIN, "orphan")}
    )


@given("a device of an older version with an entity")
def _old_device(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={(DOMAIN, "in_use")}
    )
    er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        "kept",
        config_entry=config_entry,
        device_id=device.id,
    )


def _identifiers(hass: HomeAssistant, entry: MockConfigEntry) -> set:
    return {
        identifier
        for device in dr.async_entries_for_config_entry(
            dr.async_get(hass), entry.entry_id
        )
        for identifier in device.identifiers
    }


@when("the integration is removed")
def _remove(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    run(hass, hass.config_entries.async_remove(config_entry.entry_id))


@then("the device without entity is removed")
def _orphan_removed(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    assert (DOMAIN, "orphan") not in _identifiers(hass, config_entry)


@then("the device with an entity is kept")
def _old_kept(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    assert (DOMAIN, "in_use") in _identifiers(hass, config_entry)
