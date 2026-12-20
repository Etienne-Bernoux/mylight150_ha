Feature: Long-term energy counters
  MyLight150 only gives the energy of a day or of a year. The integration adds
  every finished period to a persistent counter, so that the energy dashboard
  gets an ever-growing total.

  Scenario: The first run starts counting from today
    Given a MySmartBattery account
    And it is 2026-12-18 10:00 in France
    When the integration is set up
    Then the sensor "energy_prod_from_solar" is 2.0
    And the sensor "energy_consumption" is 3.0

  Scenario: A finished day is added to the counters
    Given a MySmartBattery account
    And it is 2026-12-18 10:00 in France
    And the integration is set up
    And the solar production of 2026-12-18 is 9.0 kWh
    And the solar production of 2026-12-19 is 1.0 kWh
    When it is 2026-12-19 08:00 in France
    And the integration refreshes its data
    Then the sensor "energy_prod_from_solar" is 10.0

  Scenario: Days missed during an outage are caught up
    Given a MySmartBattery account
    And the counters were last closed on 2026-12-15
    And it is 2026-12-18 10:00 in France
    When the integration is set up
    Then the sensor "energy_prod_from_solar" is 6.0
    And the counters are closed up to 2026-12-17

  Scenario: Catch-up stops at 14 days
    Given a MySmartBattery account
    And the counters were last closed on 2026-11-01
    And it is 2026-12-18 10:00 in France
    When the integration is set up
    Then the counters are closed up to 2026-12-17
    And the API was not called on "/v3/production?aggregation=Days&count=1&date=2026-12-03"
    And the API was called on "/v3/production?aggregation=Days&count=1&date=2026-12-04"

  Scenario: A day the API cannot give is retried later
    Given a MySmartBattery account
    And the counters were last closed on 2026-12-16
    And the API fails on "/v3/production?aggregation=Days&count=1&date=2026-12-17"
    And it is 2026-12-18 10:00 in France
    When the integration is set up
    Then the counters are closed up to 2026-12-16

  Scenario: A day the API answers without figures is retried later
    Given a MySmartBattery account
    And the counters were last closed on 2026-12-16
    And the API answers "/v3/production?aggregation=Days&count=1&date=2026-12-17" with:
      """
      {"breakdown": null}
      """
    And it is 2026-12-18 10:00 in France
    When the integration is set up
    Then the counters are closed up to 2026-12-16

  Scenario Outline: A restart with an incomplete count shows no energy until the API answers
    Given a MySmartBattery account
    And the counters hold 5000.0 kWh of solar production up to 2026-12-16
    And the API fails on "<endpoint>"
    And it is 2026-12-18 10:00 in France
    When the integration is set up
    Then the sensor "energy_prod_from_solar" shows "unknown"

    Examples:
      | endpoint                                                 |
      | /v3/consumption?aggregation=Days&count=1&date=2026-12-18 |
      | /v3/production?aggregation=Days&count=1&date=2026-12-17  |

  Scenario: A restart with the yearly MyBattery figures unavailable shows no energy
    Given a MyBattery account
    And the API fails on "/v3/mb/dso/consumption/history?year=2026"
    And it is 2026-12-18 10:00 in France
    When the integration is set up
    Then the sensor "mb_energy_conso_from_grid" shows "unknown"

  Scenario: A value lowered by the API is not displayed
    Given a MySmartBattery account
    And the integration is set up
    When the API answers "/v3/production" with:
      """
      {"breakdown": {"total": 1.0, "destination": []}}
      """
    And the integration refreshes its data
    Then the sensor "energy_prod_from_solar" is 2.0

  Scenario: Production and consumption are split by destination and source
    The solar energy used at home is a destination of the production: the
    consumption sources of MyLight150 leave it out.

    Given a MySmartBattery account
    And the API answers "/v3/production" with:
      """
      {"breakdown": {"total": 6.0, "destination": [
        {"type": "selfConsumption", "measure": {"energy": 2.0}},
        {"type": "virtualBattery", "measure": {"energy": 2.5}},
        {"type": "injection", "measure": {"energy": 1.5}}]}}
      """
    And the API answers "/v3/consumption" with:
      """
      {"breakdown": {"total": {"energy": 5.0}, "sources": {"energies": [
        {"type": "virtualBattery", "measure": {"energy": 1.0}},
        {"type": "grid", "measure": {"energy": 4.0}}]}}}
      """
    When the integration is set up
    Then the sensor "energy_prod_to_msb" is 2.5
    And the sensor "energy_prod_to_grid" is 1.5
    And the sensor "energy_conso_from_solar" is 2.0
    And the sensor "energy_conso_from_msb" is 1.0
    And the sensor "energy_conso_from_grid" is 4.0

  Scenario: The MyBattery yearly counters start from this year
    Given a MyBattery account
    And it is 2026-12-18 10:00 in France
    When the integration is set up
    Then the sensor "mb_energy_charge" is 40.0
    And the sensor "mb_energy_discharge" is 30.0
    And the sensor "mb_energy_conso_from_grid" is 100.0

  Scenario: A finished year is added to the MyBattery counters
    Given a MyBattery account
    And the yearly counters were last closed in 2024
    And the API answers "/v3/mb/dso/consumption/history?year=2025" with:
      """
      {"total": 900.0}
      """
    And it is 2026-12-18 10:00 in France
    When the integration is set up
    Then the sensor "mb_energy_conso_from_grid" is 1000.0
    And the yearly counters are closed up to 2025

  Scenario: A year the API cannot give is retried later
    Given a MyBattery account
    And the yearly counters were last closed in 2024
    And the API fails on "/v3/mb/dso/injection/history?year=2025"
    And it is 2026-12-18 10:00 in France
    When the integration is set up
    Then the yearly counters are closed up to 2024

  Scenario: The counters of the per account file of an older version are kept
    Given the file of the account "first" from an older version holds 42.0 kWh of consumption
    When the account "first" loads its counters
    Then the account "first" has 42.0 kWh of consumption
    And the file of the account "first" is deleted
