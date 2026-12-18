"""Shared fixtures for the mylight150 tests."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.mylight150.const import (
    CONF_PASSWORD,
    CONF_PRICING_TYPE,
    CONF_USERNAME,
    DOMAIN,
)
from custom_components.mylight150.utils.api import Mylight150ApiError


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load the integration from custom_components in every test."""
    yield


class FakeApi:
    """In-memory mylight150 API: endpoint prefix -> response or exception."""

    def __init__(self) -> None:
        self.responses: dict[str, Any] = {}
        self.calls: list[str] = []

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
            "/v3/contract/energy-schedule": {"breakdown": []},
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


@pytest.fixture
def fake_api() -> Generator[FakeApi]:
    """Replace every network call of the API client by the fake API."""
    api = FakeApi()

    async def call_api(_client, endpoint: str) -> Any:
        return api.answer(endpoint)

    async def nothing(_client) -> None:
        return None

    with (
        patch(
            "custom_components.mylight150.utils.api.Mylight150ApiClient.async_call_api",
            call_api,
        ),
        patch(
            "custom_components.mylight150.utils.api.Mylight150ApiClient.async_load_tokens",
            nothing,
        ),
        patch(
            "custom_components.mylight150.utils.api.Mylight150ApiClient.async_close",
            nothing,
        ),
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
