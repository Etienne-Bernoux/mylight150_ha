"""Steps of the energy counters and battery scenarios."""

from __future__ import annotations

from datetime import date
from typing import Any

from homeassistant.core import HomeAssistant
from pytest_bdd import given, parsers, scenarios, then, when

from custom_components.mylight150.const import CONF_ENERGY_CONSUMPTION
from custom_components.mylight150.utils.persistence import (
    STORAGE_KEY,
    PersistentTotals,
)

from .conftest import FakeApi, run

scenarios("features/energy.feature", "features/battery.feature")

LAST_DAY = "_last_closed_day_msb_energies"
LAST_YEAR = "_last_closed_year_mb_energies"


def _store(hass_storage: dict[str, Any], key: str) -> dict[str, Any]:
    return hass_storage.setdefault(
        key, {"version": 1, "minor_version": 1, "key": key, "data": {}}
    )["data"]


def _entry_store(hass_storage: dict[str, Any], config_entry) -> dict[str, Any]:
    return _store(hass_storage, f"{STORAGE_KEY}_{config_entry.entry_id}")


@given(parsers.parse("the solar production of {day} is {energy:g} kWh"))
def _production(fake_api: FakeApi, day: str, energy: float) -> None:
    fake_api.responses[f"/v3/production?aggregation=Days&count=1&date={day}"] = {
        "breakdown": {"total": energy, "destination": []}
    }


@given(parsers.parse("the counters were last closed on {day}"))
def _last_closed_day(hass_storage: dict[str, Any], config_entry, day: str) -> None:
    _entry_store(hass_storage, config_entry)[LAST_DAY] = day


@then(parsers.parse("the counters are closed up to {day}"))
def _closed_up_to(hass_storage: dict[str, Any], config_entry, day: str) -> None:
    assert _entry_store(hass_storage, config_entry)[LAST_DAY] == day


@given(parsers.parse("the yearly counters were last closed in {year:d}"))
def _last_closed_year(hass_storage: dict[str, Any], config_entry, year: int) -> None:
    _entry_store(hass_storage, config_entry)[LAST_YEAR] = year


@then(parsers.parse("the yearly counters are closed up to {year:d}"))
def _year_closed_up_to(hass_storage: dict[str, Any], config_entry, year: int) -> None:
    assert _entry_store(hass_storage, config_entry)[LAST_YEAR] == year


@given(parsers.parse('the account "{account}" counted {energy:g} kWh of consumption'))
def _counted(hass: HomeAssistant, account: str, energy: float) -> None:
    totals = PersistentTotals(hass, account)
    run(hass, totals.async_load())
    totals.append_values({CONF_ENERGY_CONSUMPTION: energy}, [CONF_ENERGY_CONSUMPTION])
    run(hass, totals.async_save())


@given(
    parsers.parse(
        "the shared file of an older version holds {energy:g} kWh of consumption"
    )
)
def _legacy(hass_storage: dict[str, Any], energy: float) -> None:
    store = _store(hass_storage, STORAGE_KEY)
    store[CONF_ENERGY_CONSUMPTION] = energy
    store[LAST_DAY] = date(2026, 12, 17).isoformat()


@when(
    parsers.parse('the account "{account}" loads its counters'), target_fixture="totals"
)
def _load(hass: HomeAssistant, account: str) -> PersistentTotals:
    totals = PersistentTotals(hass, account)
    run(hass, totals.async_load())
    return totals


@then(parsers.parse('the account "{account}" has {energy:g} kWh of consumption'))
def _has(totals: PersistentTotals, energy: float) -> None:
    assert totals.get(CONF_ENERGY_CONSUMPTION) == energy


@then("the shared file is deleted")
def _legacy_deleted(hass_storage: dict[str, Any], totals: PersistentTotals) -> None:
    assert STORAGE_KEY not in hass_storage
    assert str(totals.last_closed_day_msb_energies) == "2026-12-17"
