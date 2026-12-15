"""Weekly link check: polite HEAD/GET of every pack URL in loops.json."""

from __future__ import annotations

import argparse
import http.client
import json
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urljoin, urlsplit

USER_AGENT = "free-apple-loops-linkcheck/1.0 (+https://github.com/joelio/free-apple-loops)"

Outcome = Literal["ok", "dead", "blocked", "robots"]


@dataclass(frozen=True)
class LinkResult:
    url: str
    outcome: Outcome
    detail: str


class _Throttle:
    """At most one request per host per `delay` seconds."""

    def __init__(self, delay: float) -> None:
        self.delay = delay
        self._last: dict[str, float] = {}

    def wait(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            remaining = last + self.delay - time.monotonic()
            if remaining > 0:
                time.sleep(remaining)
        self._last[host] = time.monotonic()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow redirects inside urllib; check_links follows them itself."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)
MAX_HOPS = 5


def _request(url: str, method: str, timeout: float) -> tuple[int, str | None]:
    """Return (status, Location header); raise OSError-family errors on failure."""
    req = urllib.request.Request(  # noqa: S310
        url, method=method, headers={"User-Agent": USER_AGENT}
    )
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            return resp.status, resp.headers.get("Location")
    except urllib.error.HTTPError as err:
        return err.code, err.headers.get("Location") if err.headers else None


def _describe(err: BaseException) -> str:
    text = str(getattr(err, "reason", err))
    return "timeout" if "timed out" in text else (text or type(err).__name__)


class _Checker:
    def __init__(self, delay: float, timeout: float) -> None:
        self.throttle = _Throttle(delay)
        self.timeout = timeout
        self.robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    def _robots_for(self, parts) -> urllib.robotparser.RobotFileParser | None:
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin in self.robots:
            return self.robots[origin]
        parser: urllib.robotparser.RobotFileParser | None = urllib.robotparser.RobotFileParser()
        try:
            text = self._fetch_robots(origin + "/robots.txt")
            parser.parse(text.splitlines())
        except urllib.error.HTTPError as err:
            if err.code >= 500:
                parser.disallow_all = True  # RFC 9309: server error means do not crawl
            else:
                parser = None  # 3xx/4xx: allowed
        except (OSError, ValueError, http.client.HTTPException):
            parser = None  # unreachable, or too many redirects: allowed
        self.robots[origin] = parser
        return parser

    def _fetch_robots(self, url: str) -> str:
        """GET robots.txt, following a bounded, throttled http(s) redirect chain."""
        visited = {url}
        for _hop in range(MAX_HOPS + 1):
            parts = urlsplit(url)
            if parts.scheme not in ("http", "https") or not parts.netloc:
                raise ValueError("unsupported robots.txt redirect")
            self.throttle.wait(parts.netloc)
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
            try:
                with _OPENER.open(req, timeout=self.timeout) as resp:
                    return resp.read(512 * 1024).decode("utf-8", "replace")
            except urllib.error.HTTPError as err:
                location = err.headers.get("Location") if err.headers else None
                if not (300 <= err.code < 400 and location):
                    raise
                url = urljoin(url, location)
                if url in visited:
                    raise ValueError("robots.txt redirect loop") from err
                visited.add(url)
        raise ValueError("too many robots.txt redirects")

    def _fetch(self, url: str, host: str) -> tuple[int | None, str | None, str]:
        """HEAD (GET on 405/501), retrying once on error or 5xx."""
        status: int | None = None
        location: str | None = None
        detail = "error"
        for _attempt in range(2):
            try:
                self.throttle.wait(host)
                status, location = _request(url, "HEAD", self.timeout)
                if status in (405, 501):
                    self.throttle.wait(host)
                    status, location = _request(url, "GET", self.timeout)
            except http.client.HTTPException:
                detail = "bad HTTP response"
                status = None
                continue
            except (OSError, ValueError) as err:
                detail = _describe(err)
                status = None
                continue
            if status < 500:
                break
        return status, location, detail

    def check(self, url: str) -> LinkResult:
        current = url
        visited = {current}
        for hop in range(MAX_HOPS + 1):
            parts = urlsplit(current)
            if parts.scheme not in ("http", "https") or not parts.netloc:
                return LinkResult(url, "dead", "unsupported URL")
            parser = self._robots_for(parts)
            if parser is not None and not parser.can_fetch(USER_AGENT, current):
                return LinkResult(url, "robots", "disallowed by robots.txt")
            status, location, detail = self._fetch(current, parts.netloc)
            if status is None:
                return LinkResult(url, "dead", detail)
            if 300 <= status < 400 and location:
                if hop == MAX_HOPS:
                    return LinkResult(url, "dead", "too many redirects")
                current = urljoin(current, location)
                if current in visited:
                    return LinkResult(url, "dead", "redirect loop")
                visited.add(current)
                continue
            if 300 <= status < 400:
                return LinkResult(url, "dead", f"{status} without Location")
            outcome, detail = _classify(status)
            return LinkResult(url, outcome, detail)
        return LinkResult(url, "dead", "too many redirects")


def _classify(status: int) -> tuple[Outcome, str]:
    if 200 <= status < 300:
        return "ok", str(status)
    if status in (403, 429):
        return "blocked", str(status)
    return "dead", str(status)


def check_links(
    urls: Iterable[str], *, delay: float = 3.0, timeout: float = 20.0
) -> list[LinkResult]:
    checker = _Checker(delay, timeout)
    results: list[LinkResult] = []
    seen: set[str] = set()
    for url in urls:
        if url in seen:
            continue
        seen.add(url)
        results.append(checker.check(url))
    return results


def _cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def render_report(results: list[LinkResult], packs: list[dict]) -> str:
    names_by_url: dict[str, list[str]] = {}
    for pack in packs:
        names_by_url.setdefault(pack.get("url", ""), []).append(str(pack.get("name", "")))

    dead = [r for r in results if r.outcome == "dead"]
    blocked = [r for r in results if r.outcome in ("blocked", "robots")]
    lines = ["# Link check", ""]
    if dead:
        lines += ["## Dead links", "", "| Pack | URL | Detail |", "| --- | --- | --- |"]
        for r in dead:
            for name in names_by_url.get(r.url, [""]):
                lines.append(f"| {_cell(name)} | {_cell(r.url)} | {_cell(r.detail)} |")
        lines.append("")
    else:
        lines += ["No dead links.", ""]
    if blocked:
        lines += ["## Blocked (check by hand)", ""]
        for r in blocked:
            names = ", ".join(_cell(n) for n in names_by_url.get(r.url, [])) or "unknown pack"
            lines.append(f"- {names}: {_cell(r.url)} ({_cell(r.detail)})")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Check every pack URL in loops.json.")
    ap.add_argument("--data", default="loops.json")
    ap.add_argument("--out", default="report.md")
    ap.add_argument("--delay", type=float, default=3.0)
    ap.add_argument("--timeout", type=float, default=20.0)
    args = ap.parse_args(argv)

    try:
        with open(args.data, encoding="utf-8") as fh:
            data = json.load(fh)
        packs = data["packs"] + (data.get("wav_packs") or [])
        urls = [p["url"] for p in packs]
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as err:
        print(f"link_check: cannot read {args.data}: {err!r}", file=sys.stderr)
        return 2
    results = check_links(urls, delay=args.delay, timeout=args.timeout)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(render_report(results, packs))
    return 1 if any(r.outcome == "dead" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
