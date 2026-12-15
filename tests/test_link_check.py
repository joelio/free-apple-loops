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
        redirect = getattr(self.server, "robots_redirect", None)
        if path == "/robots.txt" and redirect:
            body, status = b"", 301
        elif path == "/rules.txt":
            body, status = b"User-agent: *\nDisallow: /private\n", 200
        elif path == "/robots.txt":
            body = b"User-agent: *\nDisallow: /private\n"
            status = getattr(self.server, "robots_status", 200)
        elif path in ("/ok", "/private"):
            body, status = b"hi", 200
        elif path == "/gone":
            body, status = b"", 404
        elif path == "/redir":
            body, status = b"", 302
        elif path == "/redir404":
            body, status = b"", 302
        elif path == "/loop":
            body, status = b"", 302
        elif path == "/flaky":
            body, status = b"", 500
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
        if path == "/redir":
            self.send_header("Location", "/ok")
        elif path == "/redir404":
            self.send_header("Location", "/gone")
        elif path == "/loop":
            self.send_header("Location", "/loop")
        elif path == "/robots.txt" and redirect:
            self.send_header("Location", redirect)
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


def test_redirect_is_followed_and_throttled(server):
    start = time.monotonic()
    results = check_links([f"{server.base}/redir"], delay=0.2)
    assert results[0].outcome == "ok"
    assert time.monotonic() - start >= 0.4  # robots, /redir, /ok each take a slot
    assert [s[1] for s in server.seen] == ["/robots.txt", "/redir", "/ok"]


def test_redirect_to_404_is_dead(server):
    results = check_links([f"{server.base}/redir404"], delay=0)
    assert (results[0].outcome, results[0].detail) == ("dead", "404")


def test_redirect_loop_is_dead(server):
    results = check_links([f"{server.base}/loop"], delay=0)
    assert (results[0].outcome, results[0].detail) == ("dead", "redirect loop")


def test_5xx_is_retried_once_then_dead(server):
    results = check_links([f"{server.base}/flaky"], delay=0)
    assert (results[0].outcome, results[0].detail) == ("dead", "500")
    assert len([s for s in server.seen if s[1] == "/flaky"]) == 2


def test_robots_5xx_disallows(server):
    server.robots_status = 503
    results = check_links([f"{server.base}/ok"], delay=0)
    assert results[0].outcome == "robots"
    assert not [s for s in server.seen if s[1] == "/ok"]


def test_robots_404_allows(server):
    server.robots_status = 404
    assert check_links([f"{server.base}/private"], delay=0)[0].outcome == "ok"


def test_bad_data_file_exits_2(tmp_path, capsys):
    out = tmp_path / "r.md"
    assert link_check.main(["--data", str(tmp_path / "nope.json"), "--out", str(out)]) == 2
    assert "link_check" in capsys.readouterr().err
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert link_check.main(["--data", str(bad), "--out", str(out)]) == 2
    bad.write_text('{"packs": [{"name": "x"}]}')
    assert link_check.main(["--data", str(bad), "--out", str(out)]) == 2


@pytest.fixture
def raw_server():
    """A server that answers every request with a non-HTTP line."""
    import socket

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(8)
    sock.settimeout(0.05)
    stop = threading.Event()

    def run():
        while not stop.is_set():
            try:
                conn, _ = sock.accept()
            except OSError:
                continue
            try:
                conn.settimeout(1)
                conn.recv(4096)
                conn.sendall(b"NOTHTTP\r\n\r\n")
            except OSError:
                pass
            finally:
                conn.close()

    t = threading.Thread(target=run, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{sock.getsockname()[1]}"
    stop.set()
    t.join()
    sock.close()


def test_bad_http_response_is_dead_and_run_continues(raw_server, server):
    results = check_links([f"{raw_server}/x", f"{server.base}/ok"], delay=0, timeout=2)
    assert results[0].outcome == "dead"
    assert results[0].detail == "bad HTTP response"
    assert results[1].outcome == "ok"


def test_robots_redirect_is_followed_and_applied_to_original_origin(server):
    server.robots_redirect = "/rules.txt"
    results = check_links([f"{server.base}/private"], delay=0)
    assert results[0].outcome == "robots"
    assert not [s for s in server.seen if s[1] == "/private"]
    assert [s[1] for s in server.seen] == ["/robots.txt", "/rules.txt"]


def test_robots_redirect_loop_is_treated_as_unreachable(server):
    server.robots_redirect = "/robots.txt"
    assert check_links([f"{server.base}/private"], delay=0)[0].outcome == "ok"


def test_wav_pack_urls_are_checked_and_reported(tmp_path, server):
    data = tmp_path / "loops.json"
    data.write_text(
        json.dumps(
            {
                "updated": None,
                "packs": [
                    {"id": "a", "name": "Alive", "publisher": "p", "url": f"{server.base}/ok"}
                ],
                "wav_packs": [
                    {
                        "id": "w",
                        "name": "Gone Wav",
                        "publisher": "p",
                        "url": f"{server.base}/missing",
                    }
                ],
            }
        )
    )
    out = tmp_path / "report.md"
    assert link_check.main(["--data", str(data), "--out", str(out), "--delay", "0"]) == 1
    report = out.read_text()
    assert "Gone Wav" in report and "404" in report


def test_data_without_wav_packs_still_works(tmp_path, server):
    data = tmp_path / "loops.json"
    data.write_text(
        json.dumps(
            {"packs": [{"id": "a", "name": "A", "publisher": "p", "url": f"{server.base}/ok"}]}
        )
    )
    out = tmp_path / "report.md"
    assert link_check.main(["--data", str(data), "--out", str(out), "--delay", "0"]) == 0
