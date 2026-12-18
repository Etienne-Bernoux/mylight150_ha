"""Long-term counters kept between restarts."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from custom_components.mylight150.utils.persistence import PersistentTotals


async def test_each_account_keeps_its_own_counters(hass: HomeAssistant) -> None:
    first = PersistentTotals(hass, "entry_a")
    await first.async_load()
    first.append_values({"energy_consumption": 12.0}, ["energy_consumption"])
    await first.async_save()

    second = PersistentTotals(hass, "entry_b")
    await second.async_load()

    assert second.get("energy_consumption") == 0.0


async def test_counters_of_the_shared_file_move_to_the_first_account(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    hass_storage["mylight150_past_energies"] = {
        "version": 1,
        "minor_version": 1,
        "key": "mylight150_past_energies",
        "data": {
            "energy_consumption": 42.0,
            "_last_closed_day_msb_energies": "2026-12-17",
        },
    }

    totals = PersistentTotals(hass, "entry_a")
    await totals.async_load()
    await hass.async_block_till_done()

    assert totals.get("energy_consumption") == 42.0
    assert str(totals.last_closed_day_msb_energies) == "2026-12-17"
    assert "mylight150_past_energies" not in hass_storage
