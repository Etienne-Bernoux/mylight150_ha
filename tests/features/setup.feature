Feature: Setting up the integration
  The integration creates the sensors that match the options of the account,
  and never loses the user's entities when MyLight150 answers badly.

  Scenario: A MySmartBattery account gets its live and battery sensors
    Given a MySmartBattery account
    When the integration is set up
    Then the integration is "loaded"
    And the sensor "solar_production" is 1.5
    And the sensor "msb_level" is 50
    And the option "option_msb" is on
    And the option "option_mb" is off
    And there is no sensor "mb_autonomy"

  Scenario: A MyBattery account gets its yearly counters and no live sensor
    Given a MyBattery account
    When the integration is set up
    Then the sensor "mb_autonomy" is 12.5
    And the sensor "mb_last_update" shows "2026-12-17"
    And there is no sensor "solar_production"

  Scenario: An outage of the options at startup keeps the renamed sensors
    Given a MySmartBattery account
    And the user renamed the sensor "solar_production" to "sensor.my_solar_production"
    And the API fails on "/v3/contract/options"
    When the integration is set up
    Then the integration is "setup_retry"
    And the entity "sensor.my_solar_production" still exists

  Scenario: A sensor of an option the account lost is removed
    Given a MySmartBattery account
    And the user renamed the sensor "mb_autonomy" to "sensor.old_battery"
    When the integration is set up
    Then the entity "sensor.old_battery" no longer exists

  Scenario: Changing the options reloads the integration
    Given a MySmartBattery account
    And the integration is set up
    When the user sets the refresh interval to 20 minutes
    Then the integration is "loaded"
    And the integration refreshes every 20 minutes

  Scenario: Unloading the integration forgets its coordinator
    Given a MySmartBattery account
    And the integration is set up
    When the integration is unloaded
    Then the integration is "not_loaded"

  Scenario: Removing the integration deletes its saved tokens
    Given a MySmartBattery account
    And the integration is set up
    And the integration has saved tokens
    When the integration is removed
    Then the saved tokens are deleted

  Scenario: A device of an older version without entities is removed
    Given a MySmartBattery account
    And a device of an older version with no entity
    And a device of an older version with an entity
    When the integration is set up
    Then the device without entity is removed
    And the device with an entity is kept
