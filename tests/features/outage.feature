Feature: MyLight150 outages
  An outage must show: the sensors become unavailable instead of keeping
  an unknown or stale value, so that automations can react.

  Background:
    Given a MySmartBattery account
    And the integration is set up

  Scenario: Every call fails
    When the API fails on every endpoint
    And the integration refreshes its data
    Then the sensor "solar_production" shows "unavailable"

  Scenario: One endpoint fails among others
    When the API fails on "/v3/virtual-battery/state"
    And the integration refreshes its data
    Then the sensor "solar_production" is 1.5

  Scenario: The sensors come back with the API
    Given the API fails on every endpoint
    And the integration refreshes its data
    When the API answers "/v3/measures" with:
      """
      {"installation": {"productionInKw": 2.5}}
      """
    And the integration refreshes its data
    Then the sensor "solar_production" is 2.5
