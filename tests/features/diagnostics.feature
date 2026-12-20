Feature: Diagnostics
  A diagnostics file is shared in public issues: it must not disclose
  the password, the installation code nor the personal data of the account.

  Scenario: The diagnostics hide the secrets of the account
    Given a MySmartBattery account
    And the installation code is "INST-0042-SECRET"
    And the integration is set up
    When the user downloads the diagnostics
    Then the diagnostics do not contain "INST-0042-SECRET"
    And the diagnostics do not contain "secret"
    And the diagnostics show the endpoint "v2"

  Scenario: The installation code is hidden when /v2 is down
    Given a MySmartBattery account
    And the API fails on "/v2"
    And the API answers "/v3/equipments" with:
      """
      {"equipments": [], "links": [{"rel": "self", "href": "/me/v3/installations/INST-0042-SECRET/equipments"}]}
      """
    And the integration is set up
    When the user downloads the diagnostics
    Then the diagnostics do not contain "INST-0042-SECRET"

  Scenario: The installation code is hidden when its link ends with a slash
    Given a MySmartBattery account
    And the API answers "/v2" with:
      """
      {"links": [{"rel": "installation", "href": "/me/v2/installations/INST-0042-SECRET/"}]}
      """
    And the integration is set up
    When the user downloads the diagnostics
    Then the diagnostics do not contain "INST-0042-SECRET"

  Scenario Outline: The personal data of the account are hidden
    Given a MySmartBattery account
    And the API answers "/v3/contract" with:
      """
      {"subscriptionPrices": {"pricingType": "base", "energyPrice": {"inclVat": 0.2}},
       "prm": "09876543210987", "serialNumber": "SN-ABC-123",
       "customer": {"email": "jane@example.org", "firstName": "Jane", "lastName": "Doe", "phone": "0600000000"}}
      """
    And the integration is set up
    When the user downloads the diagnostics
    Then the diagnostics do not contain "<data>"

    Examples:
      | data             |
      | 09876543210987   |
      | SN-ABC-123       |
      | jane@example.org |
      | Jane             |
      | Doe              |
      | 0600000000       |
