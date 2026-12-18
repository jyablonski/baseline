import pytest
import requests

from wcl import Throttled, WclClient, WclError


class Resp:
    def __init__(self, body=None, status=200):
        self.body, self.status_code = body, status

    def json(self):
        return self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


class Session:
    """Returns queued responses: first the token, then one per GraphQL call."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def post(self, url, **kw):
        self.calls.append((url, kw))
        return self.responses.pop(0)


TOKEN = Resp({"access_token": "tok"})
RESET = Resp({"data": {"rateLimitData": {"pointsResetIn": 1200}}})


def client(*responses):
    s = Session(TOKEN, *responses)
    return WclClient("h.example", "cid", "csecret", s), s


def test_gql_returns_data_and_reuses_token():
    c, s = client(Resp({"data": {"a": 1}}), Resp({"data": {"b": 2}}))
    assert c.gql("{ a }") == {"a": 1}
    assert c.gql("{ b }", {"x": 1}) == {"b": 2}
    token_url, token_kw = s.calls[0]
    assert token_url == "https://h.example/oauth/token"
    assert token_kw["auth"] == ("cid", "csecret")
    assert [u for u, _ in s.calls[1:]] == ["https://h.example/api/v2/client"] * 2
    assert s.calls[2][1]["headers"] == {"Authorization": "Bearer tok"}
    assert s.calls[2][1]["json"] == {"query": "{ b }", "variables": {"x": 1}}


def test_no_points_raises_throttled_with_reset():
    c, _ = client(Resp({"errors": [{"message": "There are no database points remaining."}]}), RESET)
    with pytest.raises(Throttled) as exc:
        c.gql("{ a }")
    assert exc.value.reset_in == 1200


def test_http_429_raises_throttled_without_recursing():
    c, s = client(Resp(status=429), Resp(status=429))
    with pytest.raises(Throttled) as exc:
        c.gql("{ a }")
    assert exc.value.reset_in is None
    assert len(s.calls) == 3


def test_other_graphql_errors_raise():
    c, _ = client(Resp({"errors": [{"message": "Unknown field"}]}))
    with pytest.raises(WclError, match="Unknown field"):
        c.gql("{ a }")


def test_http_errors_raise():
    c, _ = client(Resp(status=500))
    with pytest.raises(requests.HTTPError):
        c.gql("{ a }")


def test_default_session():
    assert isinstance(WclClient("h", "a", "b")._session, requests.Session)
