Feature: Adding and changing an account
  Scenario: A new account is added
    Given a MySmartBattery account
    And the account has a "hphc" contract
    When the user adds the account "User@Example.com" with the password "secret"
    And the user sets the refresh interval to 15 minutes in the form
    Then an entry "User@Example.com" is created with the pricing type "hphc"
    And the entry refreshes every 15 minutes

  Scenario Outline: A failed login is explained to the user
    Given the login fails with <failure>
    When the user adds the account "user@example.com" with the password "wrong"
    Then the form shows the error "<error>"

    Examples:
      | failure                 | error               |
      | rejected credentials    | invalid_credentials |
      | an unreachable server   | cannot_connect      |
      | an unexpected error     | unexpected          |

  Scenario: The same account cannot be added twice
    Given the account "user@example.com" is already added
    When the user adds the account "USER@example.com" with the password "secret"
    Then the flow stops with "already_configured"

  Scenario: The user changes the password
    Given a MySmartBattery account
    And the account "user@example.com" is already added
    And the integration has saved tokens
    When the user changes the password to "new-secret"
    Then the flow stops with "reconfigure_successful"
    And the entry password is "new-secret"
    And the saved tokens are deleted

  Scenario: A wrong new password is refused
    Given the account "user@example.com" is already added
    And the login fails with rejected credentials
    When the user changes the password to "wrong"
    Then the form shows the error "invalid_credentials"

  Scenario: The refresh interval is changed in the options
    Given a MySmartBattery account
    And the integration is set up
    When the user opens the options and sets the refresh interval to 25 minutes
    Then the entry refreshes every 25 minutes
