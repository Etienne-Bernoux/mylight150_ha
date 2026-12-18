"""Steps of the config flow and diagnostics scenarios."""

from __future__ import annotations

import json
from typing import Any

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from pytest_bdd import given, parsers, scenarios, then, when
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.mylight150.const import (
    CONF_PASSWORD,
    CONF_PRICING_TYPE,
    CONF_UPDATE_INTERVAL,
    CONF_USERNAME,
    DOMAIN,
)
from custom_components.mylight150.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.mylight150.utils.api import (
    Mylight150ApiError,
    Mylight150AuthError,
)

from .conftest import FakeApi, run

scenarios("features/config_flow.feature", "features/diagnostics.feature")

FAILURES = {
    "rejected credentials": Mylight150AuthError("Step 2 failed: 400"),
    "an unreachable server": Mylight150ApiError("Step 1 failed: 404"),
    "an unexpected error": RuntimeError("boom"),
}


@given(parsers.parse('the account has a "{pricing_type}" contract'))
def _contract(fake_api: FakeApi, pricing_type: str) -> None:
    fake_api.responses["/v3/contract/energy-pricing"] = {"current": pricing_type}
    fake_api.responses["/v3/contract"] = {
        "subscriptionPrices": {"pricingType": pricing_type}
    }


@given(parsers.parse("the login fails with {failure}"))
def _login_fails(fake_api: FakeApi, failure: str) -> None:
    fake_api.login_error = FAILURES[failure]


@given(parsers.parse('the account "{username}" is already added'))
def _added(hass: HomeAssistant, config_entry: MockConfigEntry, username: str) -> None:
    assert config_entry.unique_id == username
    config_entry.add_to_hass(hass)


@when(
    parsers.parse(
        'the user adds the account "{username}" with the password "{password}"'
    ),
    target_fixture="flow",
)
def _add(
    hass: HomeAssistant, fake_api: FakeApi, username: str, password: str
) -> dict[str, Any]:
    result = run(
        hass,
        hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER}),
    )
    return run(
        hass,
        hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_USERNAME: username, CONF_PASSWORD: password}
        ),
    )


@when(
    parsers.parse(
        "the user sets the refresh interval to {minutes:d} minutes in the form"
    ),
    target_fixture="flow",
)
def _form_interval(
    hass: HomeAssistant, flow: dict[str, Any], minutes: int
) -> dict[str, Any]:
    assert flow["step_id"] == "options"
    return run(
        hass,
        hass.config_entries.flow.async_configure(
            flow["flow_id"], {CONF_UPDATE_INTERVAL: minutes}
        ),
    )


@then(
    parsers.parse(
        'an entry "{username}" is created with the pricing type "{pricing_type}"'
    ),
    target_fixture="created",
)
def _created(
    hass: HomeAssistant, flow: dict[str, Any], username: str, pricing_type: str
):
    assert flow["type"] == "create_entry"
    entry = flow["result"]
    assert entry.title == username
    assert entry.unique_id == username.lower()
    assert entry.data[CONF_PRICING_TYPE] == pricing_type
    return entry


@then(parsers.parse("the entry refreshes every {minutes:d} minutes"))
def _entry_interval(request, config_entry: MockConfigEntry, minutes: int) -> None:
    entry = (
        request.getfixturevalue("created")
        if "created" in request.fixturenames
        else config_entry
    )
    assert entry.options[CONF_UPDATE_INTERVAL] == minutes


@then(parsers.parse('the form shows the error "{error}"'))
def _error(flow: dict[str, Any], error: str) -> None:
    assert flow["type"] == "form"
    assert flow["errors"] == {"base": error}


@then(parsers.parse('the flow stops with "{reason}"'))
def _abort(flow: dict[str, Any], reason: str) -> None:
    assert flow["type"] == "abort"
    assert flow["reason"] == reason


@when(
    parsers.parse('the user changes the password to "{password}"'),
    target_fixture="flow",
)
def _reconfigure(
    hass: HomeAssistant, fake_api: FakeApi, config_entry: MockConfigEntry, password: str
) -> dict[str, Any]:
    result = run(hass, config_entry.start_reconfigure_flow(hass))
    assert result["step_id"] == "reconfigure"
    return run(
        hass,
        hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_PASSWORD: password}
        ),
    )


@then(parsers.parse('the entry password is "{password}"'))
def _password(config_entry: MockConfigEntry, password: str) -> None:
    assert config_entry.data[CONF_PASSWORD] == password


@when(
    parsers.parse(
        "the user opens the options and sets the refresh interval to {minutes:d} minutes"
    )
)
def _options(hass: HomeAssistant, config_entry: MockConfigEntry, minutes: int) -> None:
    result = run(hass, hass.config_entries.options.async_init(config_entry.entry_id))
    assert result["step_id"] == "init"
    result = run(
        hass,
        hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_UPDATE_INTERVAL: minutes}
        ),
    )
    assert result["type"] == "create_entry"


@given(parsers.parse('the installation code is "{code}"'))
def _code(fake_api: FakeApi, code: str) -> None:
    fake_api.responses["/v2/installations/"] = {"installationCode": code}
    fake_api.responses["/v2"] = {
        "links": [{"rel": "installation", "href": f"/v2/installations/{code}/"}]
    }


@when("the user downloads the diagnostics", target_fixture="diagnostics")
def _diagnostics(hass: HomeAssistant, config_entry: MockConfigEntry) -> dict[str, Any]:
    return run(hass, async_get_config_entry_diagnostics(hass, config_entry))


@then(parsers.parse('the diagnostics do not contain "{text}"'))
def _not_in(diagnostics: dict[str, Any], text: str) -> None:
    assert text not in json.dumps(diagnostics, default=str)


@then(parsers.parse('the diagnostics show the endpoint "{key}"'))
def _shown(diagnostics: dict[str, Any], key: str) -> None:
    assert "installationCode" in diagnostics["api_endpoints"][key]


@then(parsers.parse('the diagnostics report "{error}" for "{key}"'))
def _reported(diagnostics: dict[str, Any], error: str, key: str) -> None:
    assert diagnostics["api_endpoints"][key] == {"error": error}
