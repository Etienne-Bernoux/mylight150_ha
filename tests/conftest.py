"""Shared fixtures and steps of the mylight150 scenarios."""

from __future__ import annotations

import json
import os
from collections.abc import Coroutine, Generator
from datetime import datetime
from typing import Any
from unittest.mock import patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_bdd import given, parsers, then, when
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.mylight150.const import (
    CONF_PASSWORD,
    CONF_PRICING_TYPE,
    CONF_USERNAME,
    DOMAIN,
)
from custom_components.mylight150.utils.api import (
    Mylight150ApiError,
    Mylight150AuthError,
)
from custom_components.mylight150.utils.persistence import STORAGE_KEY

TIME_ZONE = "Europe/Paris"
TOKENS = ".storage/mylight150_tokens_{}"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load the integration from custom_components in every test."""
    yield


@pytest.fixture(autouse=True)
async def paris_time_zone(hass: HomeAssistant) -> None:
    """The installations are in France."""
    await hass.config.async_set_time_zone(TIME_ZONE)


def run(hass: HomeAssistant, coro: Coroutine[Any, Any, Any]) -> Any:
    """Run a coroutine from a step, then let Home Assistant settle."""
    result = hass.loop.run_until_complete(coro)
    hass.loop.run_until_complete(hass.async_block_till_done())
    return result


def local_time(text: str) -> datetime:
    """A local date and time of the installation, as written in a scenario."""
    return datetime.fromisoformat(text).replace(tzinfo=dt_util.get_default_time_zone())


class FakeApi:
    """In-memory mylight150 API: endpoint prefix -> response or exception."""

    def __init__(self) -> None:
        self.responses: dict[str, Any] = {}
        self.calls: list[str] = []
        self.login_error: Exception | None = None

    def answer(self, endpoint: str) -> Any:
        self.calls.append(endpoint)
        for prefix in sorted(self.responses, key=len, reverse=True):
            if endpoint.startswith(prefix):
                response = self.responses[prefix]
                if isinstance(response, Exception):
                    raise response
                return response
        raise Mylight150ApiError(f"API error 404 on {endpoint}")


def msb_account(api: FakeApi) -> None:
    """Fill the fake API with a MySmartBattery account."""
    api.responses.update(
        {
            "/v3/contract/energy-pricing": {"current": "base", "schedule": None},
            "/v3/contract/options": {"msb": {}},
            "/v3/contract": {
                "subscriptionPrices": {
                    "pricingType": "base",
                    "energyPrice": {"inclVat": 0.2},
                }
            },
            "/v3/virtual-battery/state": {
                "status": {"state": "idle", "socInkWh": 5, "capacity": 10}
            },
            "/v3/measures": {"installation": {"productionInKw": 1.5}},
            "/v3/production": {"breakdown": {"total": 2.0, "destination": []}},
            "/v3/consumption": {
                "breakdown": {"total": {"energy": 3.0}, "sources": {"energies": []}}
            },
        }
    )


def mb_account(api: FakeApi) -> None:
    """Fill the fake API with a MyBattery account."""
    api.responses.update(
        {
            "/v3/contract/energy-pricing": {"current": "base", "schedule": None},
            "/v3/contract/options": {"mb": {}},
            "/v3/contract": {
                "subscriptionPrices": {
                    "pricingType": "base",
                    "energyPrice": {"inclVat": 0.2},
                }
            },
            "/v3/mb/dso/consumption/history": {"total": 100.0},
            "/v3/mb/dso/injection/history": {
                "performances": {"charge": 40.0, "discharge": 30.0}
            },
            "/v3/mb/dso": {"lastUpdatedAt": "2026-12-17", "stateOfCharge": 12.5},
        }
    )


@pytest.fixture
def fake_api() -> Generator[FakeApi]:
    """Replace every network call of the API client by the fake API."""
    api = FakeApi()

    async def call_api(_client, endpoint: str) -> Any:
        return api.answer(endpoint)

    async def login_test(_client) -> bool:
        if api.login_error is not None:
            raise api.login_error
        return True

    async def nothing(_client) -> None:
        return None

    client = "custom_components.mylight150.utils.api.Mylight150ApiClient"
    with (
        patch(f"{client}.async_call_api", call_api),
        patch(f"{client}.async_login_test", login_test),
        patch(f"{client}.async_load_tokens", nothing),
        patch(f"{client}.async_close", nothing),
    ):
        yield api


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """A mylight150 config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        unique_id="user@example.com",
        title="user@example.com",
        data={
            CONF_USERNAME: "user@example.com",
            CONF_PASSWORD: "secret",
            CONF_PRICING_TYPE: "base",
        },
    )


def coordinator_of(hass: HomeAssistant, entry: MockConfigEntry):
    """The coordinator of a loaded entry."""
    return hass.data[DOMAIN][entry.entry_id]


def entity_id_of(
    hass: HomeAssistant, entry: MockConfigEntry, key: str, platform: str = "sensor"
) -> str | None:
    """Entity id of an entity of the entry, found by its key."""
    return er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{DOMAIN}_{entry.entry_id}_{key}"
    )


def state_of(
    hass: HomeAssistant, entry: MockConfigEntry, key: str, platform: str = "sensor"
):
    """State of an entity of the entry, found by its key."""
    entity_id = entity_id_of(hass, entry, key, platform)
    assert entity_id, f"no {platform} entity for {key}"
    return hass.states.get(entity_id)


def number(text: str) -> float:
    return float(text)


# Shared steps


@given("a MySmartBattery account")
def _msb_account(fake_api: FakeApi) -> None:
    msb_account(fake_api)


@given("a MyBattery account")
def _mb_account(fake_api: FakeApi) -> None:
    mb_account(fake_api)


@given(parsers.parse("it is {moment} in France"))
@when(parsers.parse("it is {moment} in France"))
def _now(freezer: FrozenDateTimeFactory, moment: str) -> None:
    freezer.move_to(local_time(moment))


@given(parsers.parse('the API answers "{endpoint}" with:'))
@when(parsers.parse('the API answers "{endpoint}" with:'))
def _answers(fake_api: FakeApi, endpoint: str, docstring: str) -> None:
    fake_api.responses[endpoint] = json.loads(docstring)


@given(parsers.parse('the API fails on "{endpoint}"'))
@when(parsers.parse('the API fails on "{endpoint}"'))
def _fails(fake_api: FakeApi, endpoint: str) -> None:
    fake_api.responses[endpoint] = Mylight150ApiError(f"API error 503 on {endpoint}")


@given("the API fails on every endpoint")
@when("the API fails on every endpoint")
def _all_fail(fake_api: FakeApi) -> None:
    for endpoint in fake_api.responses:
        fake_api.responses[endpoint] = Mylight150ApiError("API error 503")


@given("the API rejects the token on every endpoint")
def _all_auth_fail(fake_api: FakeApi) -> None:
    for endpoint in fake_api.responses:
        fake_api.responses[endpoint] = Mylight150AuthError("token rejected")


@given("the integration is set up")
@when("the integration is set up")
def _setup(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    if config_entry.entry_id not in hass.config_entries.async_entry_ids():
        config_entry.add_to_hass(hass)
    run(hass, hass.config_entries.async_setup(config_entry.entry_id))


@when("the integration refreshes its data")
@given("the integration refreshes its data")
def _refresh(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    run(hass, coordinator_of(hass, config_entry).async_refresh())


@then(parsers.parse('the integration is "{state}"'))
def _entry_state(config_entry: MockConfigEntry, state: str) -> None:
    assert config_entry.state.value == state


@then(parsers.parse('the sensor "{key}" shows "{value}"'))
def _sensor_shows(
    hass: HomeAssistant, config_entry: MockConfigEntry, key: str, value: str
) -> None:
    assert state_of(hass, config_entry, key).state == value


@then(parsers.parse('the sensor "{key}" is {value:g}'))
def _sensor_is(
    hass: HomeAssistant, config_entry: MockConfigEntry, key: str, value: float
) -> None:
    assert float(state_of(hass, config_entry, key).state) == pytest.approx(value)


@then(parsers.parse('there is no sensor "{key}"'))
def _no_sensor(hass: HomeAssistant, config_entry: MockConfigEntry, key: str) -> None:
    assert entity_id_of(hass, config_entry, key) is None


@then(parsers.parse('the option "{key}" is {value}'))
def _option_is(
    hass: HomeAssistant, config_entry: MockConfigEntry, key: str, value: str
) -> None:
    assert state_of(hass, config_entry, key, "binary_sensor").state == value


@then(parsers.parse('the API was called on "{endpoint}"'))
def _called(fake_api: FakeApi, endpoint: str) -> None:
    assert endpoint in fake_api.calls, fake_api.calls


@then(parsers.parse('the API was not called on "{prefix}"'))
def _not_called(fake_api: FakeApi, prefix: str) -> None:
    assert not [call for call in fake_api.calls if call.startswith(prefix)]


def _past_energies(hass_storage: dict[str, Any]) -> dict[str, Any]:
    return hass_storage.setdefault(
        STORAGE_KEY,
        {"version": 1, "minor_version": 1, "key": STORAGE_KEY, "data": {}},
    )["data"]


@given(parsers.parse("the counters were last closed on {day}"))
def _last_closed_day(hass_storage: dict[str, Any], day: str) -> None:
    _past_energies(hass_storage)["_last_closed_day_msb_energies"] = day


@then(parsers.parse("the counters are closed up to {day}"))
def _closed_up_to(hass_storage: dict[str, Any], day: str) -> None:
    assert _past_energies(hass_storage)["_last_closed_day_msb_energies"] == day


@given("the integration has saved tokens")
def _saved_tokens(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    path = hass.config.path(TOKENS.format(config_entry.entry_id))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        file.write("{}")


@then("the saved tokens are deleted")
def _tokens_deleted(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    assert not os.path.exists(hass.config.path(TOKENS.format(config_entry.entry_id)))
