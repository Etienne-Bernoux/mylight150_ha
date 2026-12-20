"""Steps of the pricing and equipments scenarios."""

from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_bdd import given, parsers, scenarios, then, when
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.mylight150.const import CONF_PRICING_TYPE

from .conftest import FakeApi, run, state_of

scenarios("features/pricing.feature", "features/equipments.feature")


@given("the contract has peak and off-peak hours:")
def _schedule(fake_api: FakeApi, datatable: list[list[str]]) -> None:
    header, *rows = datatable
    fake_api.responses["/v3/contract/energy-pricing"] = {
        "current": "hphc",
        "schedule": {"periods": [dict(zip(header, row, strict=True)) for row in rows]},
    }
    fake_api.responses["/v3/contract"] = {
        "subscriptionPrices": {
            "pricingType": "hphc",
            "energyPriceHc": {"inclVat": 0.15},
            "energyPriceHp": {"inclVat": 0.25},
        }
    }


@given(
    parsers.parse("from {start} to {end} the contract has peak and off-peak hours:")
)
def _season(
    fake_api: FakeApi, start: str, end: str, datatable: list[list[str]]
) -> None:
    header, *rows = datatable
    schedule = fake_api.responses["/v3/contract/energy-pricing"]["schedule"]
    schedule.setdefault("seasons", []).append(
        {
            "start": start,
            "end": end,
            "periods": [dict(zip(header, row, strict=True)) for row in rows],
        }
    )


@given("the contract has no schedule")
def _no_schedule(fake_api: FakeApi) -> None:
    fake_api.responses["/v3/contract/energy-pricing"] = {
        "current": "hphc",
        "schedule": None,
    }


@when("a minute passes")
def _minute(hass: HomeAssistant) -> None:
    async_fire_time_changed(hass, dt_util.utcnow())
    run(hass, hass.async_block_till_done())


@then(parsers.parse('the stored pricing type is "{pricing_type}"'))
def _stored(config_entry: MockConfigEntry, pricing_type: str) -> None:
    assert config_entry.data[CONF_PRICING_TYPE] == pricing_type


@then(parsers.parse('the sensor "{key}" has the attribute "{name}" set to {value:g}'))
def _attribute(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    key: str,
    name: str,
    value: float,
) -> None:
    assert state_of(hass, config_entry, key).attributes[name] == pytest.approx(value)


def _equipment(fake_api: FakeApi, equipment: dict) -> None:
    fake_api.responses.setdefault("/v3/equipments", {"equipments": []})[
        "equipments"
    ].append(equipment)


@given("the account has MySmartPilot")
def _msp(fake_api: FakeApi) -> None:
    fake_api.responses["/v3/contract/options"] = {"msb": {}, "msp": {}}
    fake_api.responses["/v3/equipments"] = {"equipments": []}
    fake_api.responses["/v3/money-pot"] = {"profit": {}}


@given(parsers.parse('a water heater "{code}" in mode "{mode}"'))
def _water_heater(fake_api: FakeApi, code: str, mode: str) -> None:
    _equipment(
        fake_api,
        {
            "equipmentType": "waterHeater",
            "equipmentCode": code,
            "currentMode": mode,
            "links": [{"rel": "consumption", "href": f"/v3/consumption/{code}"}],
        },
    )


@given(parsers.parse('a water heater "{code}" without consumption link'))
def _water_heater_no_link(fake_api: FakeApi, code: str) -> None:
    _equipment(
        fake_api,
        {"equipmentType": "waterHeater", "equipmentCode": code, "links": []},
    )


@given(parsers.parse('the water heater "{code}" used {energy:g} kWh on {day}'))
def _water_heater_energy(fake_api: FakeApi, code: str, energy: float, day: str) -> None:
    fake_api.responses[f"/v3/consumption/{code}"] = {
        "breakdown": {
            "series": [
                {"date": "2026-12-14", "value": {"total": {"energy": 1.0}}},
                {"date": day, "value": {"total": {"energy": energy}}},
            ]
        }
    }


@given(parsers.parse("the global report gives {energy:g} kWh to the water heater"))
def _global_report(fake_api: FakeApi, energy: float) -> None:
    fake_api.responses["/v3/consumption?"] = {
        "breakdown": {
            "total": {"energy": 3.0},
            "sources": {"energies": []},
            "equipments": {
                "energies": [{"type": "waterHeater", "measure": {"energy": energy}}]
            },
        }
    }


@given(parsers.parse('an EV charger in state "{state}"'))
def _ev_charger(fake_api: FakeApi, state: str) -> None:
    _equipment(fake_api, {"equipmentType": "evCharger", "state": state})


@given(
    parsers.parse(
        'an EV charger in state "{state}" with a solar charge of {energy:g} kWh'
    )
)
def _ev_charging(fake_api: FakeApi, state: str, energy: float) -> None:
    _equipment(
        fake_api,
        {
            "equipmentType": "evCharger",
            "state": state,
            "currentCharge": {
                "type": "solar",
                "consumption": {"value": energy},
                "cost": 1.2,
                "moneyPot": 0.8,
            },
        },
    )


@given(parsers.parse('a heat pump in mode "{mode}"'))
def _heat_pump(fake_api: FakeApi, mode: str) -> None:
    _equipment(fake_api, {"equipmentType": "heatPump", "currentMode": mode})
