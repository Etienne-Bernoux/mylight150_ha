Feature: Electricity pricing
  The current price follows the peak and off-peak schedule of the contract.

  Background:
    Given a MySmartBattery account
    And the contract has peak and off-peak hours:
      | start | end   | type    |
      | 22h00 | 06h00 | offpeak |
      | 06h00 | 22h00 | peak    |

  Scenario Outline: The current price follows the schedule
    Given it is 2026-12-18 <time> in France
    When the integration is set up
    Then the sensor "pricing_mode" shows "<mode>"
    And the sensor "current_pricing" is <price>

    Examples:
      | time  | mode    | price |
      | 03:00 | offpeak | 0.15  |
      | 12:00 | peak    | 0.25  |
      | 23:30 | offpeak | 0.15  |

  Scenario: The price changes when the off-peak hours start
    Given it is 2026-12-18 21:58 in France
    And the integration is set up
    When it is 2026-12-18 22:01 in France
    And a minute passes
    Then the sensor "current_pricing" is 0.15

  Scenario: A schedule ending at midnight
    Given the contract has peak and off-peak hours:
      | start | end   | type    |
      | 06h00 | 00h00 | peak    |
      | 00h00 | 06h00 | offpeak |
    And it is 2026-12-18 23:30 in France
    When the integration is set up
    Then the sensor "pricing_mode" shows "peak"

  Scenario Outline: A season replaces the default hours
    Given from 2026-11-01 to 2027-03-31 the contract has peak and off-peak hours:
      | start | end   | type    |
      | 12h00 | 14h00 | offpeak |
      | 14h00 | 12h00 | peak    |
    And it is <day> 12:30 in France
    When the integration is set up
    Then the sensor "pricing_mode" shows "<mode>"

    Examples:
      | day        | mode    |
      | 2026-12-18 | offpeak |
      | 2026-10-15 | peak    |

  Scenario: Without schedule the peak price applies
    Given the contract has no schedule
    When the integration is set up
    Then the sensor "current_pricing" is 0.25
    And the sensor "pricing_mode" shows "hphc"

  Scenario: The integration follows a change of pricing type
    When the integration is set up
    Then the stored pricing type is "hphc"
    And the sensor "current_pricing" has the attribute "tarif_offpeak" set to 0.15

  Scenario: Missing prices are retried at the next refresh
    Given the API answers "/v3/contract" with:
      """
      {}
      """
    And it is 2026-12-18 12:00 in France
    And the integration is set up
    When the API answers "/v3/contract" with:
      """
      {"subscriptionPrices": {"pricingType": "base", "energyPrice": {"inclVat": 0.2}}}
      """
    And the integration refreshes its data
    Then the sensor "current_pricing" is 0.2

  Scenario: A base contract has a single price
    Given the API answers "/v3/contract" with:
      """
      {"subscriptionPrices": {"pricingType": "base", "subscribedPower": 6, "energyPrice": {"inclVat": 0.2}}}
      """
    When the integration is set up
    Then the sensor "pricing_mode" shows "base"
    And the sensor "current_pricing" is 0.2
    And the sensor "subscription_power" is 6
    And the sensor "current_pricing" has the attribute "tarif_base" set to 0.2
