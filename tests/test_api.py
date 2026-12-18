"""Steps of the API client scenarios, against a fake MyLight150 server."""

from __future__ import annotations

import asyncio
import json
import re
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest
import requests
import requests_mock
from homeassistant.core import HomeAssistant
from pytest_bdd import given, parsers, scenarios, then, when

from custom_components.mylight150.utils import api
from custom_components.mylight150.utils.api import (
    Mylight150ApiClient,
    Mylight150ApiError,
    Mylight150AuthError,
)

from .conftest import run

scenarios(
    "features/api_login.feature",
    "features/api_calls.feature",
    "features/api_tokens.feature",
)

USERNAME = "user@example.com"
PASSWORD = "secret"
SUBSCRIPTION_KEY = "test-subscription-key"


class CookieSession(requests.Session):
    """A session that keeps the cookies set by requests_mock responses."""

    def send(self, request: requests.PreparedRequest, **kwargs: Any) -> Any:
        response = super().send(request, **kwargs)
        self.cookies.update(response.cookies)
        return response


class FakeMyLight150:
    """The Azure B2C sign-in pages and the API, as requests_mock callbacks."""

    def __init__(self, mocker: requests_mock.Mocker) -> None:
        self.statuses: dict[str, int] = {}
        self.bodies: dict[str, str] = {}
        self.redirect = "https://client.example/#code=abc&state={state}"
        self.cookies = True
        self.authorize_down = False
        self.clock_offset: timedelta | None = None
        self.state = ""
        self.sign_ins = 0
        self.refreshes = 0
        self.issued = 0
        self.credentials: dict[str, list[str]] = {}
        self.api_answers: list[dict[str, Any]] = []
        self.api_requests: list[Any] = []
        oauth = re.escape(api.OAUTH_URL)
        mocker.get(re.compile(f"{oauth}/oauth2/v2.0/authorize"), text=self._authorize)
        mocker.post(re.compile(f"{oauth}/SelfAsserted"), text=self._credentials)
        mocker.get(
            re.compile(f"{oauth}/api/CombinedSigninAndSignup/confirmed"),
            text=self._confirm,
        )
        mocker.post(re.compile(f"{oauth}/oauth2/v2.0/token"), text=self._token)
        mocker.get(re.compile(re.escape(api.API_URL)), text=self._api)

    def _authorize(self, request: Any, context: Any) -> str:
        self.sign_ins += 1
        self.state = parse_qs(urlsplit(request.url).query)["state"][0]
        if self.authorize_down:
            raise requests.ConnectionError(
                f"Max retries exceeded with url: {request.url}"
            )
        context.status_code = self.statuses.get("authorize", 200)
        if self.cookies:
            context.cookies.set("x-ms-cpim-csrf", "csrf")
            context.cookies.set("x-ms-cpim-trans", "trans")
        return "<html></html>"

    def _credentials(self, request: Any, context: Any) -> str:
        self.credentials = parse_qs(request.text)
        context.status_code = self.statuses.get("credentials", 200)
        return "{}"

    def _confirm(self, request: Any, context: Any) -> str:
        context.status_code = self.statuses.get("confirmation", 302)
        context.headers["Location"] = self.redirect.replace("{state}", self.state)
        return ""

    def _token(self, request: Any, context: Any) -> str:
        grant = parse_qs(request.text)["grant_type"][0]
        step = "token" if grant == "authorization_code" else "refresh"
        if step == "refresh":
            self.refreshes += 1
        status = self.statuses.get(step, 200)
        context.status_code = status
        if self.clock_offset is not None:
            context.headers["Date"] = format_datetime(
                datetime.now(UTC) + self.clock_offset, usegmt=True
            )
        if step in self.bodies:
            return self.bodies[step]
        if status != 200:
            return '{"error": "rejected"}'
        self.issued += 1
        return json.dumps(
            {
                "access_token": f"access-{self.issued}",
                "refresh_token": f"refresh-{self.issued}",
                "expires_in": 3600,
            }
        )

    def _api(self, request: Any, context: Any) -> str:
        self.api_requests.append(request)
        answer = self.api_answers.pop(0) if self.api_answers else {}
        if answer.get("network"):
            raise requests.ConnectionError("Connection reset by peer")
        context.status_code = answer.get("status", 200)
        if answer.get("retry_after"):
            context.headers["Retry-After"] = answer["retry_after"]
        return json.dumps({"endpoint": request.url[len(api.API_URL) :]})


class Bench:
    """The client under test, its fake server and the outcome of the last call."""

    def __init__(self, hass: HomeAssistant, server: FakeMyLight150, path: Path) -> None:
        self.hass = hass
        self.server = server
        self.tokens_path: str | None = str(path)
        self.waits: list[float] = []
        self.result: Any = None
        self.error: Exception | None = None
        self.restored: bool | None = None
        self._client: Mylight150ApiClient | None = None

    @property
    def client(self) -> Mylight150ApiClient:
        if self._client is None:
            self._client = Mylight150ApiClient(
                self.hass, USERNAME, PASSWORD, self.tokens_path
            )
        return self._client

    def call(self, coro: Any) -> None:
        try:
            self.result, self.error = run(self.hass, coro), None
        except (Mylight150ApiError, Mylight150AuthError) as err:
            self.result, self.error = None, err


@pytest.fixture
def bench(
    hass: HomeAssistant, freezer: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Any:
    """Freeze the clock, serve the fake MyLight150 and record the retry pauses."""
    bench_ref: list[Bench] = []

    async def no_sleep(delay: float) -> None:
        bench_ref[0].waits.append(delay)

    monkeypatch.setattr(
        api, "asyncio", SimpleNamespace(Lock=asyncio.Lock, sleep=no_sleep)
    )
    monkeypatch.setattr(api, "API_SUBSCRIPTION_KEY", SUBSCRIPTION_KEY)
    monkeypatch.setattr(
        Mylight150ApiClient,
        "_new_oauth_session",
        staticmethod(CookieSession),
    )
    with requests_mock.Mocker() as mocker:
        bench_ref.append(
            Bench(hass, FakeMyLight150(mocker), tmp_path / ".storage" / "tokens")
        )
        yield bench_ref[0]


def _tokens(bench: Bench) -> dict[str, Any]:
    assert bench.tokens_path
    return json.loads(Path(bench.tokens_path).read_text(encoding="utf-8"))


@given("the MyLight150 sign-in works")
def _sign_in_works(bench: Bench) -> None:
    assert bench.server.sign_ins == 0


@given(parsers.parse('the client calls "{endpoint}"'))
@when(parsers.parse('the client calls "{endpoint}"'))
def _call(bench: Bench, endpoint: str) -> None:
    bench.call(bench.client.async_call_api(endpoint))


@when("the client tests the login")
def _login_test(bench: Bench) -> None:
    bench.call(bench.client.async_login_test())


@then("the login test succeeds")
def _login_test_ok(bench: Bench) -> None:
    assert bench.error is None
    assert bench.result is True


@then(parsers.parse('the call returns the data of "{endpoint}"'))
def _returns(bench: Bench, endpoint: str) -> None:
    assert bench.error is None, bench.error
    assert bench.result == {"endpoint": endpoint}


@then("the call fails with a server error")
def _server_error(bench: Bench) -> None:
    assert isinstance(bench.error, Mylight150ApiError), bench.error


@then("the call fails with an authentication error")
def _auth_error(bench: Bench) -> None:
    assert isinstance(bench.error, Mylight150AuthError), bench.error


@then("the error hides the query string of the URL")
def _error_redacted(bench: Bench) -> None:
    message = str(bench.error)
    assert "?<redacted>" in message
    assert bench.server.state not in message


@then("the sign-in received the username and the password")
def _credentials_sent(bench: Bench) -> None:
    assert bench.server.credentials["signInName"] == [USERNAME]
    assert bench.server.credentials["password"] == [PASSWORD]


@then(parsers.re(r"the client signed in (?P<count>\d+) times?"))
def _sign_ins(bench: Bench, count: str) -> None:
    assert bench.server.sign_ins == int(count)


@then(parsers.re(r"the token was refreshed (?P<count>\d+) times?"))
def _refreshes(bench: Bench, count: str) -> None:
    assert bench.server.refreshes == int(count)


@then(parsers.re(r"the API was requested (?P<count>\d+) times?"))
def _api_requests(bench: Bench, count: str) -> None:
    assert len(bench.server.api_requests) == int(count)


@then(parsers.parse('the tokens are saved with the refresh token "{token}"'))
def _saved(bench: Bench, token: str) -> None:
    saved = _tokens(bench)
    assert saved["version"] == api.TOKENS_FILE_VERSION
    assert saved["refresh_token"] == token


@given(parsers.parse("the {step} step answers HTTP {status:d}"))
@when(parsers.parse("the {step} step answers HTTP {status:d}"))
def _step_status(bench: Bench, step: str, status: int) -> None:
    bench.server.statuses[step] = status


@given(parsers.parse("the token step answers {body}"))
def _token_body(bench: Bench, body: str) -> None:
    bench.server.bodies["token"] = body


@given("the authorize page sets no cookie")
def _no_cookie(bench: Bench) -> None:
    bench.server.cookies = False


@given(parsers.parse('the confirmation redirects to "{redirect}"'))
def _redirect(bench: Bench, redirect: str) -> None:
    bench.server.redirect = redirect


@given("the network fails on the authorize page")
def _authorize_down(bench: Bench) -> None:
    bench.server.authorize_down = True


@given(parsers.parse("the server clock is {minutes:d} minutes ahead"))
def _clock(bench: Bench, minutes: int) -> None:
    bench.server.clock_offset = timedelta(minutes=minutes)


@then(parsers.parse('the log warns about "{text}"'))
def _log(caplog: pytest.LogCaptureFixture, text: str) -> None:
    assert any(
        record.levelname == "WARNING" and text in record.getMessage()
        for record in caplog.records
    )


@given(parsers.parse("{count:d} {unit} pass"))
@when(parsers.parse("{count:d} {unit} pass"))
def _time_passes(freezer: Any, count: int, unit: str) -> None:
    freezer.tick(timedelta(**{unit: count}))


@given(parsers.re(r"the refresh answers HTTP (?P<status>\d+)"))
@when(parsers.re(r"the refresh answers HTTP (?P<status>\d+)"))
def _refresh_status(bench: Bench, status: str) -> None:
    bench.server.statuses["refresh"] = int(status)


@given(parsers.re(r"the refresh answers (?P<body>\{.*\})"))
def _refresh_body(bench: Bench, body: str) -> None:
    bench.server.bodies["refresh"] = body


@then(parsers.parse('the API received the bearer token "{token}"'))
def _bearer(bench: Bench, token: str) -> None:
    assert bench.server.api_requests[-1].headers["Authorization"] == f"Bearer {token}"


@then("the API received the subscription key")
def _subscription_key(bench: Bench) -> None:
    headers = bench.server.api_requests[-1].headers
    assert headers["Ocp-Apim-Subscription-Key"] == SUBSCRIPTION_KEY


@given(parsers.parse("the API answers HTTP {first:d} then HTTP {second:d}"))
def _answers(bench: Bench, first: int, second: int) -> None:
    bench.server.api_answers = [{"status": first}, {"status": second}]


@given(
    parsers.re(
        r'the API answers HTTP (?P<status>\d+) with Retry-After "(?P<retry_after>[^"]*)"'
        r" then HTTP 200"
    )
)
def _answers_retry_after(bench: Bench, status: str, retry_after: str) -> None:
    bench.server.api_answers = [
        {"status": int(status), "retry_after": retry_after},
        {"status": 200},
    ]


@given("the network fails once on the API")
def _network_once(bench: Bench) -> None:
    bench.server.api_answers = [{"network": True}]


@then(parsers.parse("the client waited {seconds:g} seconds"))
def _waited(bench: Bench, seconds: float) -> None:
    assert bench.waits == [seconds]


@when("the client is closed")
def _close(bench: Bench) -> None:
    session = bench.client._session
    session.close = Mock(wraps=session.close)  # type: ignore[method-assign]
    run(bench.hass, bench.client.async_close())


@then("its session is closed")
def _closed(bench: Bench) -> None:
    bench.client._session.close.assert_called_once()  # type: ignore[attr-defined]


def _write_tokens(bench: Bench, content: str) -> None:
    assert bench.tokens_path
    path = Path(bench.tokens_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _saved_tokens(bench: Bench, access_lifetime: float) -> None:
    now = datetime.now(UTC).timestamp()
    _write_tokens(
        bench,
        json.dumps(
            {
                "version": api.TOKENS_FILE_VERSION,
                "access_token": "saved-access",
                "refresh_token": "saved-refresh",
                "token_expires_at": now + access_lifetime,
                "refresh_token_expires_at": now + 86400,
                "time_offset": 0,
            }
        ),
    )


@given("saved tokens valid for 1 hour")
def _valid_tokens(bench: Bench) -> None:
    _saved_tokens(bench, 3600)


@given("saved tokens whose access token expired")
def _expired_tokens(bench: Bench) -> None:
    _saved_tokens(bench, -60)


@given(parsers.parse("the token file holds {content}"))
def _token_file(bench: Bench, content: str) -> None:
    if content != "nothing":
        _write_tokens(bench, content)


@given("the client keeps no token file")
def _no_token_file(bench: Bench) -> None:
    bench.tokens_path = None


@given("the token file cannot be written")
def _unwritable(bench: Bench, tmp_path: Path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("", encoding="utf-8")
    bench.tokens_path = str(blocker / "tokens")


@when("the client restores its tokens")
def _restore(bench: Bench) -> None:
    bench.restored = run(bench.hass, bench.client.async_load_tokens())


@then("the tokens were restored")
def _restored(bench: Bench) -> None:
    assert bench.restored is True


@then("the tokens were not restored")
def _not_restored(bench: Bench) -> None:
    assert bench.restored is False


@when("the client clears its tokens")
def _clear(bench: Bench) -> None:
    run(bench.hass, bench.client.async_clear_tokens())


@then("no token file exists")
def _no_file(bench: Bench, tmp_path: Path) -> None:
    assert not (tmp_path / ".storage" / "tokens").exists()
