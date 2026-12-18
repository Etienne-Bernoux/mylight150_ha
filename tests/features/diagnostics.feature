Feature: Diagnostics
  A diagnostics file is shared in public issues: it must not disclose
  the password nor the installation code.

  Scenario: The diagnostics hide the secrets of the account
    Given a MySmartBattery account
    And the installation code is "INST-0042-SECRET"
    And the integration is set up
    When the user downloads the diagnostics
    Then the diagnostics do not contain "INST-0042-SECRET"
    And the diagnostics do not contain "secret"
    And the diagnostics show the endpoint "v2_installation"

  Scenario: Without installation code the endpoints that need it are skipped
    Given a MySmartBattery account
    And the integration is set up
    When the user downloads the diagnostics
    Then the diagnostics report "Installation code not available" for "v2_installation"
