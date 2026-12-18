Feature: Calling the MyLight150 API
  Background:
    Given the MyLight150 sign-in works

  Scenario: A call carries the token and the subscription key
    When the client calls "/v3/measures"
    Then the API received the bearer token "access-1"
    And the API received the subscription key

  Scenario: The access token is reused until it expires
    Given the client calls "/v3/measures"
    When the client calls "/v3/production"
    Then the client signed in 1 time
    And the token was refreshed 0 times

  Scenario: An expired access token is refreshed
    Given the client calls "/v3/measures"
    And 2 hours pass
    When the client calls "/v3/production"
    Then the call returns the data of "/v3/production"
    And the token was refreshed 1 time
    And the client signed in 1 time
    And the tokens are saved with the refresh token "refresh-2"

  Scenario Outline: A refresh token that no longer works leads to a full login
    Given the client calls "/v3/measures"
    And 2 hours pass
    And the refresh answers <answer>
    When the client calls "/v3/production"
    Then the call returns the data of "/v3/production"
    And the client signed in 2 times

    Examples:
      | answer                      |
      | HTTP 400                    |
      | {"error": "invalid_grant"}  |

  Scenario: A server error on refresh keeps the refresh token
    Given the client calls "/v3/measures"
    And 2 hours pass
    And the refresh answers HTTP 503
    When the client calls "/v3/production"
    Then the call fails with a server error
    And the client signed in 1 time
    When 3 minutes pass
    And the refresh answers HTTP 200
    And the client calls "/v3/production"
    Then the call returns the data of "/v3/production"
    And the client signed in 1 time

  Scenario: A token rejected by the API is renewed once
    Given the API answers HTTP 401 then HTTP 200
    When the client calls "/v3/measures"
    Then the call returns the data of "/v3/measures"
    And the token was refreshed 1 time

  Scenario: A token rejected twice is an authentication error
    Given the API answers HTTP 401 then HTTP 401
    When the client calls "/v3/measures"
    Then the call fails with an authentication error

  Scenario Outline: A temporary error is retried once after a pause
    Given the API answers HTTP <status> with Retry-After "<retry_after>" then HTTP 200
    When the client calls "/v3/measures"
    Then the call returns the data of "/v3/measures"
    And the client waited <seconds> seconds

    Examples:
      | status | retry_after | seconds |
      | 503    | 5           | 5       |
      | 429    | 600         | 10      |
      | 502    |             | 2       |
      | 504    | soon        | 2       |

  Scenario: A temporary error twice in a row fails
    Given the API answers HTTP 503 then HTTP 503
    When the client calls "/v3/measures"
    Then the call fails with a server error

  Scenario: A network failure is retried once
    Given the network fails once on the API
    When the client calls "/v3/measures"
    Then the call returns the data of "/v3/measures"

  Scenario: A missing endpoint is not retried
    Given the API answers HTTP 404 then HTTP 200
    When the client calls "/v3/measures"
    Then the call fails with a server error
    And the API was requested 1 time

  Scenario: Closing the client closes its session
    When the client is closed
    Then its session is closed
