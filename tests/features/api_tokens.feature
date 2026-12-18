Feature: Keeping the tokens between restarts
  The tokens are saved in a file, so that a restart of Home Assistant
  does not need a new sign-in.

  Background:
    Given the MyLight150 sign-in works

  Scenario: Valid saved tokens avoid any sign-in
    Given saved tokens valid for 1 hour
    When the client restores its tokens
    And the client calls "/v3/measures"
    Then the tokens were restored
    And the client signed in 0 times
    And the token was refreshed 0 times
    And the API received the bearer token "saved-access"

  Scenario: An expired saved access token is refreshed
    Given saved tokens whose access token expired
    When the client restores its tokens
    And the client calls "/v3/measures"
    Then the token was refreshed 1 time
    And the client signed in 0 times

  Scenario Outline: An unusable token file leads to a sign-in
    Given the token file holds <content>
    When the client restores its tokens
    And the client calls "/v3/measures"
    Then the tokens were not restored
    And the client signed in 1 time

    Examples:
      | content                                     |
      | nothing                                     |
      | not json                                    |
      | ["a", "list"]                               |
      | {"version": 99, "refresh_token": "x"}       |
      | {"version": 1}                              |

  Scenario: Without token file path nothing is saved
    Given the client keeps no token file
    When the client restores its tokens
    And the client calls "/v3/measures"
    Then the tokens were not restored
    And no token file exists

  Scenario: Clearing the tokens deletes the file and forces a sign-in
    Given the client calls "/v3/measures"
    When the client clears its tokens
    Then no token file exists
    When the client calls "/v3/production"
    Then the client signed in 2 times

  Scenario: A token file that cannot be written does not stop the client
    Given the token file cannot be written
    When the client calls "/v3/measures"
    Then the call returns the data of "/v3/measures"
    And the log warns about "Could not save the token file"
