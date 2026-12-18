"""Energy of the equipments driven by MySmartPilot."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.mylight150.const import CONF_ENERGY_OPTION_WATERHEATER, DOMAIN

from .conftest import msb_account


async def test_water_heater_energy_comes_from_its_own_endpoint(
    hass: HomeAssistant, fake_api, config_entry
) -> None:
    msb_account(fake_api)
    today = dt_util.now().date().isoformat()
    fake_api.responses.update(
        {
            "/v3/contract/options": {"msb": {}, "msp": {}},
            "/v3/equipments": {
                "equipments": [
                    {
                        "equipmentType": "waterHeater",
                        "equipmentCode": "waterHeater03",
                        "currentMode": "eco",
                        "links": [
                            {
                                "rel": "consumption",
                                "href": "/v3/consumption/waterHeater03",
                            }
                        ],
                    }
                ]
            },
            "/v3/consumption/waterHeater03": {
                "breakdown": {
                    "series": [{"date": today, "value": {"total": {"energy": 9.92}}}]
                }
            },
            "/v3/money-pot": {"profit": {}},
        }
    )
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    assert coordinator.data[CONF_ENERGY_OPTION_WATERHEATER] == 9.92
