"""Warcraft Logs v2 client: OAuth client-credentials token plus a GraphQL helper."""

from __future__ import annotations

import logging
from typing import Any

import requests

log = logging.getLogger(__name__)


class Throttled(Exception):
    """WCL refused the request for lack of points. `reset_in` is seconds, when known."""

    def __init__(self, reset_in: float | None = None):
        super().__init__("Warcraft Logs has no database points remaining")
        self.reset_in = reset_in


class WclError(RuntimeError):
    pass


class WclClient:
    def __init__(
        self,
        host: str,
        client_id: str,
        client_secret: str,
        session: requests.Session | None = None,
    ):
        self.host = host
        self._client_id = client_id
        self._client_secret = client_secret
        self._session = session or requests.Session()
        self._token: str | None = None

    def token(self) -> str:
        if self._token is None:
            r = self._session.post(
                f"https://{self.host}/oauth/token",
                data={"grant_type": "client_credentials"},
                auth=(self._client_id, self._client_secret),
                timeout=30,
            )
            r.raise_for_status()
            self._token = r.json()["access_token"]
        return self._token

    def _send(self, query: str, variables: dict[str, Any] | None = None) -> requests.Response:
        return self._session.post(
            f"https://{self.host}/api/v2/client",
            json={"query": query, "variables": variables or {}},
            headers={"Authorization": f"Bearer {self.token()}"},
            timeout=60,
        )

    def post(self, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        r = self._send(query, variables)
        if r.status_code == 429:
            raise Throttled(self._reset_in())
        r.raise_for_status()
        return r.json()

    def gql(self, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        body = self.post(query, variables)
        if "errors" in body:
            # Refused requests still cost points, so stop instead of retrying. This
            # can happen with hourly points left over.
            if "no database points" in str(body["errors"]):
                raise Throttled(self._reset_in())
            raise WclError(body["errors"])
        return body["data"]

    def _reset_in(self) -> float | None:
        try:
            # _send, not post: a refused lookup must not recurse into another one.
            r = self._send("{ rateLimitData{ pointsResetIn } }")
            r.raise_for_status()
            return float(r.json()["data"]["rateLimitData"]["pointsResetIn"])
        except Exception:  # best effort: the run is stopping either way
            return None
