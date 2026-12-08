"""Shared pieces for ATS connectors.

Every connector is read-only by default. The only write is an optional note (or custom
field) carrying the score and the reason, and it happens only when the caller passes
write_back=True. The AI ranks and explains; a person decides.
"""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class AtsJob:
    id: str
    title: str
    text: str


@dataclass
class AtsApplication:
    application_id: str
    candidate_id: str
    name: str
    resume_text: str
    resume_name: str = ""
    extra: Dict[str, str] = field(default_factory=dict)


class AtsError(RuntimeError):
    pass


def _origin(url: str) -> Tuple[str, str]:
    u = urllib.parse.urlsplit(url)
    return u.scheme, u.netloc


class _Redirects(urllib.request.HTTPRedirectHandler):
    """Follow redirects, but never carry the API key to another host."""

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and _origin(new.full_url) != _origin(req.full_url):
            new.remove_header("Authorization")
        return new


class Http:
    """Tiny HTTP client on the standard library. Swappable so tests can route to a mock app."""

    timeout = 30

    def request(self, method: str, url: str, key: Optional[str] = None, params: Optional[Dict[str, Any]] = None,
                body: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, Any]] = None) -> Tuple[int, Dict[str, str], bytes]:
        if _origin(url)[0] not in ("http", "https"):
            raise AtsError("The ATS gave a file address that is not a web address.")
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        h = {"Accept": "application/json", **(headers or {})}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        if key:
            h["Authorization"] = "Basic " + base64.b64encode(f"{key}:".encode()).decode()
        req = urllib.request.Request(url, data=data, headers=h, method=method)
        try:
            with urllib.request.build_opener(_Redirects).open(req, timeout=self.timeout) as r:
                return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
        except urllib.error.HTTPError as e:
            return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()


class Connector:
    name = "base"
    default_base_url = ""
    auth = "basic"  # or "bearer"
    max_retries = 3  # on 429 (rate limited) and 502/503/504
    max_wait = 30.0  # seconds, cap on one wait
    sleep = staticmethod(time.sleep)

    def __init__(self, key: Optional[str] = None, base_url: Optional[str] = None, http: Optional[Http] = None,
                 on_behalf_of: Optional[str] = None) -> None:
        env = f"JETTY_MATCH_{self.name.upper()}_KEY"
        self.key = key or os.environ.get(env)
        if not self.key:
            raise AtsError(f"No API key. Pass one or set {env}.")
        self.base_url = (base_url or os.environ.get(f"JETTY_MATCH_{self.name.upper()}_URL")
                         or self.default_base_url).rstrip("/")
        self.http = http or Http()
        self.on_behalf_of = on_behalf_of or os.environ.get(f"JETTY_MATCH_{self.name.upper()}_USER")

    # helpers
    def _send(self, method: str, url: str, auth: bool = True, **kw: Any) -> Any:
        """One request with this connector's auth, retried with backoff when the ATS is rate limiting or busy."""
        key = None
        if auth and self.auth == "bearer":
            kw["headers"] = {**(kw.get("headers") or {}), "Authorization": f"Bearer {self.key}"}
        elif auth:
            key = self.key
        for attempt in range(self.max_retries + 1):
            status, headers, raw = self.http.request(method, url, key=key, **kw)
            if status not in (429, 502, 503, 504) or attempt == self.max_retries:
                return status, headers, raw
            try:
                wait = float(headers.get("retry-after", ""))
            except ValueError:
                wait = 2.0 ** attempt
            self.sleep(min(max(wait, 0.5), self.max_wait))
        return status, headers, raw

    def _call(self, method: str, path: str, **kw: Any) -> Any:
        url = path if path.startswith("http") else self.base_url + path
        if self._company(url) != self._company(self.base_url):
            raise AtsError(f"{self.name} gave a next page on another site. The API key was not sent there.")
        status, headers, raw = self._send(method, url, **kw)
        if status >= 400:
            raise AtsError(f"{self.name} {method} {path} returned {status}")
        return headers, raw

    @staticmethod
    def _company(url: str) -> Tuple[str, List[str]]:
        """Scheme and main domain: Workable's next page may be on another subdomain of workable.com."""
        u = urllib.parse.urlsplit(url)
        return u.scheme, (u.hostname or "").split(".")[-2:]

    def _json(self, method: str, path: str, **kw: Any) -> Any:
        headers, raw = self._call(method, path, **kw)
        return headers, json.loads(raw or b"null")

    def _download(self, url: str, auth: bool = True) -> bytes:
        status, _, raw = self._send("GET", url, auth=auth)
        if status >= 400:
            raise AtsError(f"{self.name} file download returned {status}")
        return bytes(raw)

    # interface
    def list_jobs(self) -> List[AtsJob]:
        raise NotImplementedError

    def list_applications(self, job_id: str, since: Optional[float] = None) -> List[AtsApplication]:
        """Active applications for a job; with `since` (unix seconds), only those changed after it."""
        raise NotImplementedError

    def write_back(self, app: AtsApplication, note: str) -> None:
        raise NotImplementedError


def iso(ts: float) -> str:
    import datetime as dt
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def score_band(score: float) -> str:
    """A coarse band for tags, so recruiters can filter in the ATS without exact scores."""
    return "JJ Match 80+" if score >= 80 else "JJ Match 60-79" if score >= 60 else \
        "JJ Match 40-59" if score >= 40 else "JJ Match under 40"


def format_note(score: float, why: str) -> str:
    return (f"JJ Match score: {score:g} / 100\nWhy: {why}\n"
            "This is a ranking aid. A person makes the decision.")
