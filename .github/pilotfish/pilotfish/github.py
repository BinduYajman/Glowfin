"""A small GitHub REST client, standard library only."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

API = "https://api.github.com"
_NEXT_RE = re.compile(r'<([^>]+)>;\s*rel="next"')


class GitHubError(RuntimeError):
    """A request GitHub refused; ``status`` is the HTTP status."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"GitHub returned {status}: {message}")
        self.status = status
        self.message = message


class GitHub:
    """Requests to one repository's API as the bot.

    Paths are API paths such as ``/repos/owner/name/issues/1``; ``base`` is this repository's
    prefix, so handlers write ``f"{gh.base}/issues/{number}"``.
    """

    def __init__(self, repo: str, token: str, api: str = API) -> None:
        self.repo = repo
        self.base = f"/repos/{repo}"
        self._token = token
        self._api = api.rstrip("/")

    def request(
        self,
        method: str,
        path: str,
        body: Any = None,
        params: dict[str, Any] | None = None,
    ) -> Any:
        return self._send(method, self._url(path, params), body)[0]

    def get(self, path: str, **params: Any) -> Any:
        return self.request("GET", path, params=params or None)

    def post(self, path: str, body: Any = None) -> Any:
        return self.request("POST", path, body)

    def patch(self, path: str, body: Any) -> Any:
        return self.request("PATCH", path, body)

    def put(self, path: str, body: Any = None) -> Any:
        return self.request("PUT", path, body)

    def delete(self, path: str, body: Any = None) -> Any:
        return self.request("DELETE", path, body)

    def paginate(
        self, path: str, limit: int = 3000, key: str = "items", **params: Any
    ) -> list[Any]:
        """Every item of a listing, following the ``Link`` header, up to ``limit`` items. A
        listing wrapped in an object (search results, check runs) is read from ``key``."""
        url: str | None = self._url(path, {"per_page": 100, **params})
        items: list[Any] = []
        while url and len(items) < limit:
            data, headers = self._send("GET", url, None)
            page = data.get(key, []) if isinstance(data, dict) else data
            items.extend(page or [])
            match = _NEXT_RE.search(headers.get("Link", ""))
            url = match.group(1) if match else None
        return items[:limit]

    def _url(self, path: str, params: dict[str, Any] | None) -> str:
        url = path if path.startswith("http") else f"{self._api}{path}"
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        return url

    def _send(self, method: str, url: str, body: Any) -> tuple[Any, dict[str, str]]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(
            url,
            data=data,
            method=method,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self._token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "pilotfish",
                **({"Content-Type": "application/json"} if data is not None else {}),
            },
        )
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    raw = response.read()
                    headers = dict(response.headers.items())
                return (json.loads(raw) if raw.strip() else None), headers
            except urllib.error.HTTPError as exc:
                text = exc.read().decode("utf-8", "replace")
                if exc.code in (502, 503, 504) and attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                try:
                    message = str(json.loads(text).get("message") or text)
                except (ValueError, AttributeError):
                    message = text
                raise GitHubError(exc.code, message[:500]) from None
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                # A dropped connection: try reads again, but never a write, which may have
                # reached GitHub already (a comment would be posted twice).
                if method != "GET" or attempt == 2:
                    raise
                time.sleep(2 * (attempt + 1))
        raise AssertionError("unreachable")
