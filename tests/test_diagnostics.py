"""Diagnostics shared by users in public issues."""

from __future__ import annotations

import json

from homeassistant.core import HomeAssistant

from custom_components.mylight150.diagnostics import async_get_config_entry_diagnostics

from .conftest import msb_account

CODE = "INST-0042-SECRET"


async def test_diagnostics_hide_the_installation_code(
    hass: HomeAssistant, fake_api, config_entry
) -> None:
    msb_account(fake_api)
    fake_api.responses["/v2/installations/"] = {"installationCode": CODE}
    fake_api.responses["/v2"] = {
        "links": [{"rel": "installation", "href": f"/v2/installations/{CODE}/"}]
    }
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    report = await async_get_config_entry_diagnostics(hass, config_entry)

    assert any(CODE in call for call in fake_api.calls)
    assert CODE not in json.dumps(report, default=str)
