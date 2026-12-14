"""Weekly link check: polite HEAD/GET of every pack URL in loops.json."""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit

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


def _request(url: str, method: str, timeout: float) -> int:
    """Return the final HTTP status; raise OSError-family errors on failure."""
    req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return resp.status
    except urllib.error.HTTPError as err:
        return err.code


def _robots_for(origin: str, throttle: _Throttle, host: str, timeout: float):
    parser = urllib.robotparser.RobotFileParser()
    throttle.wait(host)
    req = urllib.request.Request(origin + "/robots.txt", headers={"User-Agent": USER_AGENT})  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            parser.parse(resp.read(512 * 1024).decode("utf-8", "replace").splitlines())
    except (OSError, ValueError):
        return None  # missing or unreachable robots.txt: allowed
    return parser


def _classify(status: int) -> tuple[Outcome, str]:
    if 200 <= status < 400:
        return "ok", str(status)
    if status in (403, 429):
        return "blocked", str(status)
    return "dead", str(status)


def _describe(err: BaseException) -> str:
    text = str(getattr(err, "reason", err))
    return "timeout" if "timed out" in text else (text or type(err).__name__)


def _check_one(url: str, throttle: _Throttle, timeout: float) -> LinkResult:
    host = urlsplit(url).netloc
    status: int | None = None
    detail = "error"
    for _attempt in range(2):  # one retry on timeout or connection error
        try:
            throttle.wait(host)
            status = _request(url, "HEAD", timeout)
            if status in (405, 501):
                throttle.wait(host)
                status = _request(url, "GET", timeout)
            break
        except (OSError, ValueError) as err:
            detail = _describe(err)
            status = None
    if status is None:
        return LinkResult(url, "dead", detail)
    outcome, detail = _classify(status)
    return LinkResult(url, outcome, detail)


def check_links(
    urls: Iterable[str], *, delay: float = 3.0, timeout: float = 20.0
) -> list[LinkResult]:
    throttle = _Throttle(delay)
    robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
    results: list[LinkResult] = []
    seen: set[str] = set()
    for url in urls:
        if url in seen:
            continue
        seen.add(url)
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            results.append(LinkResult(url, "dead", "unsupported URL"))
            continue
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in robots:
            robots[origin] = _robots_for(origin, throttle, parts.netloc, timeout)
        parser = robots[origin]
        if parser is not None and not parser.can_fetch(USER_AGENT, url):
            results.append(LinkResult(url, "robots", "disallowed by robots.txt"))
            continue
        results.append(_check_one(url, throttle, timeout))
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

    with open(args.data, encoding="utf-8") as fh:
        packs = json.load(fh).get("packs", [])
    results = check_links((p["url"] for p in packs), delay=args.delay, timeout=args.timeout)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(render_report(results, packs))
    return 1 if any(r.outcome == "dead" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
