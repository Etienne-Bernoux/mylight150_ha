Feature: Logging in to MyLight150
  The client signs in through the Azure B2C pages of MyLight150 (OAuth2 with
  PKCE) in four steps: authorize, credentials, confirmation, token.

  Scenario: A successful login
    Given the MyLight150 sign-in works
    When the client calls "/v3/measures"
    Then the call returns the data of "/v3/measures"
    And the sign-in received the username and the password
    And the client signed in 1 time
    And the tokens are saved with the refresh token "refresh-1"

  Scenario: The connection test of the config flow
    Given the MyLight150 sign-in works
    When the client tests the login
    Then the login test succeeds

  Scenario Outline: A step answering an error stops the login
    Given the MyLight150 sign-in works
    And the <step> step answers HTTP <status>
    When the client calls "/v3/measures"
    Then the call fails with <error>

    Examples:
      | step         | status | error                    |
      | authorize    | 404    | a server error           |
      | authorize    | 503    | a server error           |
      | credentials  | 400    | an authentication error  |
      | credentials  | 429    | a server error           |
      | confirmation | 200    | an authentication error  |
      | token        | 401    | an authentication error  |
      | token        | 502    | a server error           |

  Scenario: The authorize page sets no session cookie
    Given the MyLight150 sign-in works
    And the authorize page sets no cookie
    When the client calls "/v3/measures"
    Then the call fails with a server error

  Scenario Outline: The confirmation redirect is checked
    Given the MyLight150 sign-in works
    And the confirmation redirects to "<redirect>"
    When the client calls "/v3/measures"
    Then the call <outcome>

    Examples:
      | redirect                                        | outcome                           |
      | https://client.example/                         | fails with a server error         |
      | https://client.example/#code=abc&state=forged   | fails with a server error         |
      | https://client.example/#error=access_denied&state={state} | fails with an authentication error |
      | https://client.example/#error=server_error&state={state}  | fails with a server error |
      | https://client.example/#state={state}           | fails with an authentication error |
      | https://client.example/#code=abc                | returns the data of "/v3/measures" |

  Scenario Outline: The token response must hold an access token
    Given the MyLight150 sign-in works
    And the token step answers <body>
    When the client calls "/v3/measures"
    Then the call fails with an authentication error

    Examples:
      | body                                  |
      | {"error": "invalid_grant"}            |
      | {"refresh_token": "refresh-1"}        |
      | not json                              |

  Scenario: A network failure hides the query string of the URL
    Given the MyLight150 sign-in works
    And the network fails on the authorize page
    When the client calls "/v3/measures"
    Then the call fails with a server error
    And the error hides the query string of the URL

  Scenario: After a failed login the client waits before trying again
    Given the MyLight150 sign-in works
    And the credentials step answers HTTP 400
    And the client calls "/v3/measures"
    When the client calls "/v3/measures"
    Then the call fails with an authentication error
    And the client signed in 1 time
    When 3 minutes pass
    And the credentials step answers HTTP 200
    And the client calls "/v3/measures"
    Then the call returns the data of "/v3/measures"
    And the client signed in 2 times

  Scenario: A server clock out of time is reported
    Given the MyLight150 sign-in works
    And the server clock is 5 minutes ahead
    When the client calls "/v3/measures"
    Then the call returns the data of "/v3/measures"
    And the log warns about "Clock offset detected"
