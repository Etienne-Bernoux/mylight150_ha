Feature: Equipments driven by MySmartPilot
  Background:
    Given a MySmartBattery account
    And the account has MySmartPilot

  Scenario: The water heater energy comes from its own endpoint
    Given a water heater "waterHeater03" in mode "eco"
    And the water heater "waterHeater03" used 9.92 kWh on 2026-12-18
    And it is 2026-12-18 10:00 in France
    When the integration is set up
    Then the sensor "energy_option_waterheater" is 9.92
    And the sensor "waterHeater_mode" shows "eco"
    And the option "option_waterheater" is on

  Scenario: A global report that lists the equipment needs no extra request
    Given a water heater "waterHeater03" in mode "eco"
    And the water heater "waterHeater03" used 9.92 kWh on 2026-12-18
    And it is 2026-12-18 10:00 in France
    And the global report gives 4.5 kWh to the water heater
    When the integration is set up
    Then the sensor "energy_option_waterheater" is 4.5
    And the API was not called on "/v3/consumption/waterHeater03"

  Scenario: An outage of the equipment endpoint shows no energy
    Given a water heater "waterHeater03" in mode "eco"
    And the API fails on "/v3/consumption/waterHeater03"
    When the integration is set up
    Then the sensor "energy_option_waterheater" is 0

  Scenario: A day is not closed while the equipment endpoint is down
    Given a water heater "waterHeater03" in mode "eco"
    And the counters were last closed on 2026-12-16
    And the API fails on "/v3/consumption/waterHeater03"
    And it is 2026-12-18 10:00 in France
    When the integration is set up
    Then the counters are closed up to 2026-12-16

  Scenario: An equipment without links uses the global report
    Given the API answers "/v3/equipments" with:
      """
      {"equipments": [{"equipmentType": "waterHeater", "equipmentCode": "waterHeater03", "links": null}]}
      """
    And the global report gives 4.5 kWh to the water heater
    When the integration is set up
    Then the sensor "energy_option_waterheater" is 4.5

  Scenario: An equipment without consumption link uses the global report
    Given a water heater "waterHeater03" without consumption link
    And the global report gives 4.5 kWh to the water heater
    When the integration is set up
    Then the sensor "energy_option_waterheater" is 4.5
    And the API was not called on "/v3/consumption/waterHeater03"

  Scenario: An unplugged EV charger
    Given an EV charger in state "ready"
    When the integration is set up
    Then the sensor "evcharger_state" shows "ready"
    And the sensor "evcharger_charging_type" shows "unplugged"
    And the sensor "evcharger_charging_consumption" is 0

  Scenario: A charging EV charger
    Given an EV charger in state "charging" with a solar charge of 7.5 kWh
    When the integration is set up
    Then the sensor "evcharger_charging_type" shows "solar"
    And the sensor "evcharger_charging_consumption" is 7.5
    And the sensor "evcharger_charging_cost" is 1.2
    And the sensor "evcharger_charging_moneypot" is 0.8

  Scenario: A heat pump shows its mode
    Given a heat pump in mode "comfort"
    When the integration is set up
    Then the sensor "heatPump_mode" shows "comfort"
    And the option "option_heatpump" is on
    And the option "option_waterheater" is off

  Scenario: The money pot is split by equipment
    Given a water heater "waterHeater03" in mode "eco"
    And the API answers "/v3/money-pot" with:
      """
      {"profit": {"totalProfit": 12.5, "waterHeatersTotalProfit": 10.0}}
      """
    When the integration is set up
    Then the sensor "money_pot" is 12.5
    And the sensor "money_pot_waterheater" is 10.0

  Scenario: An outage of the equipment list at startup postpones the setup
    Given the API fails on "/v3/equipments"
    When the integration is set up
    Then the integration is "setup_retry"
