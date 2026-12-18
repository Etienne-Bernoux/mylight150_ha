Feature: Virtual batteries
  Scenario Outline: The MySmartBattery power is negative while charging
    Given a MySmartBattery account
    And the API answers "/v3/virtual-battery/state" with:
      """
      {"status": {"state": "<state>", "socEvolutionInkW": 1.2, "socInkWh": 3, "capacity": 12}}
      """
    When the integration is set up
    Then the sensor "msb_power" is <power>
    And the sensor "msb_level" is 25
    And the sensor "msb_state" shows "<state>"

    Examples:
      | state       | power |
      | charging    | -1.2  |
      | discharging | 1.2   |

  Scenario: A battery without capacity shows an empty level
    Given a MySmartBattery account
    And the API answers "/v3/virtual-battery/state" with:
      """
      {"status": {"state": "idle", "socInkWh": 3, "capacity": 0}}
      """
    When the integration is set up
    Then the sensor "msb_level" is 0

  Scenario: The grid power is the import minus the export
    Given a MySmartBattery account
    And the API answers "/v3/measures" with:
      """
      {"installation": {"productionInKw": 3.0, "gridInKw": 0.5, "injectionInKw": 2.0, "consumptionInKw": 1.5}}
      """
    When the integration is set up
    Then the sensor "grid" is -1.5
    And the sensor "load" is 1.5

  Scenario: A MyBattery without update date
    Given a MyBattery account
    And the API answers "/v3/mb/dso" with:
      """
      {"stateOfCharge": 3.0}
      """
    When the integration is set up
    Then the sensor "mb_last_update" shows "unknown"
    And the sensor "mb_autonomy" is 3.0
