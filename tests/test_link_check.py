import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from tools import link_check
from tools.link_check import USER_AGENT, LinkResult, check_links, render_report


class _Handler(BaseHTTPRequestHandler):
    def _respond(self, head):
        ua = self.headers.get("User-Agent")
        self.server.seen.append((self.command, self.path, ua))
        path = self.path
        if path == "/robots.txt":
            body = b"User-agent: *\nDisallow: /private\n"
            status = 200
        elif path in ("/ok", "/private"):
            body, status = b"hi", 200
        elif path == "/gone":
            body, status = b"", 404
        elif path == "/blocked":
            body, status = b"", 403
        elif path == "/nohead":
            if head:
                body, status = b"", 405
            else:
                body, status = b"hi", 200
        else:
            body, status = b"", 404
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def do_HEAD(self):
        self._respond(True)

    def do_GET(self):
        self._respond(False)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    httpd.seen = []
    thread = threading.Thread(
        target=httpd.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    )
    thread.start()
    httpd.base = f"http://127.0.0.1:{httpd.server_address[1]}"
    yield httpd
    httpd.shutdown()
    httpd.server_close()


def test_outcomes(server):
    b = server.base
    results = check_links([f"{b}/ok", f"{b}/gone", f"{b}/blocked", f"{b}/nohead"], delay=0)
    assert results == [
        LinkResult(f"{b}/ok", "ok", "200"),
        LinkResult(f"{b}/gone", "dead", "404"),
        LinkResult(f"{b}/blocked", "blocked", "403"),
        LinkResult(f"{b}/nohead", "ok", "200"),
    ]
    assert ("GET", "/nohead", USER_AGENT) in server.seen


def test_robots_disallow_is_not_fetched(server):
    url = f"{server.base}/private"
    results = check_links([url], delay=0)
    assert [r.outcome for r in results] == ["robots"]
    assert not [s for s in server.seen if s[1] == "/private"]


def test_urls_are_deduplicated(server):
    url = f"{server.base}/ok"
    results = check_links([url, url, url], delay=0)
    assert len(results) == 1
    assert len([s for s in server.seen if s[1] == "/ok"]) == 1


def test_sends_user_agent(server):
    check_links([f"{server.base}/ok"], delay=0)
    assert server.seen
    assert all(ua == USER_AGENT for _, _, ua in server.seen)


def test_delay_spaces_requests_per_host(server):
    b = server.base
    start = time.monotonic()
    check_links([f"{b}/ok", f"{b}/gone", f"{b}/blocked"], delay=0.2)
    assert time.monotonic() - start >= 0.4


def test_unreachable_host_is_dead_after_retry():
    results = check_links(["http://127.0.0.1:9/x"], delay=0, timeout=1)
    assert results[0].outcome == "dead"


def test_exit_code_and_report(tmp_path, server):
    data = tmp_path / "loops.json"
    data.write_text(
        json.dumps(
            {
                "updated": None,
                "packs": [
                    {"id": "a", "name": "Alive Pack", "publisher": "p", "url": f"{server.base}/ok"},
                    {
                        "id": "b",
                        "name": "Dead Pack",
                        "publisher": "p",
                        "url": f"{server.base}/gone",
                    },
                    {
                        "id": "c",
                        "name": "Dead Twin",
                        "publisher": "p",
                        "url": f"{server.base}/gone",
                    },
                    {
                        "id": "d",
                        "name": "Blocked Pack",
                        "publisher": "p",
                        "url": f"{server.base}/blocked",
                    },
                ],
            }
        )
    )
    out = tmp_path / "report.md"
    code = link_check.main(["--data", str(data), "--out", str(out), "--delay", "0"])
    assert code == 1
    report = out.read_text()
    assert "Dead Pack" in report and "Dead Twin" in report
    assert "404" in report
    assert "Blocked Pack" in report
    assert "Alive Pack" not in report


def test_all_ok_exits_zero(tmp_path, server):
    data = tmp_path / "loops.json"
    data.write_text(
        json.dumps(
            {
                "updated": None,
                "packs": [{"id": "a", "name": "A", "publisher": "p", "url": f"{server.base}/ok"}],
            }
        )
    )
    out = tmp_path / "report.md"
    assert link_check.main(["--data", str(data), "--out", str(out), "--delay", "0"]) == 0


def test_report_escapes_table_cells():
    results = [LinkResult("https://x.example/a", "dead", "404")]
    packs = [{"name": "Bad|Name\nline", "url": "https://x.example/a"}]
    report = render_report(results, packs)
    assert "Bad\\|Name line" in report
