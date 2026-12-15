"""Check a pack of loops for real Apple Loops tags. Standard library only.

Usage: python3 -m tools.check_apple_loops PATH [--json] [--write-report ID] [--each]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

from .apple_loops.pack import PackReport, scan, summarise

REPO_ROOT = Path(__file__).resolve().parent.parent
_ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def _is_pack(path: Path) -> bool:
    return path.is_dir() or (path.is_file() and path.suffix.lower() == ".zip")


def _report(path: Path) -> PackReport:
    return summarise(scan(path))


def _tempo_text(report: PackReport) -> str:
    t = report.tempo
    return f"{t['min']}-{t['max']}" if t else "unknown"


def _flow_list(label: str, items: list[str], width: int = 96) -> list[str]:
    """A YAML flow list, wrapped onto indented lines so each stays under the lint limit."""
    lines, line = [], f"{label}: ["
    for i, item in enumerate(items):
        piece = item + ("," if i < len(items) - 1 else "]")
        if len(line) + len(piece) + 1 > width and not line.endswith("["):
            lines.append(line)
            line = " " * (len(label) + 3) + piece
        else:
            line += ("" if line.endswith("[") else " ") + piece
    return [*lines, line]


def _yaml_lines(report: PackReport) -> list[str]:
    tempo = (
        f"{{min: {report.tempo['min']}, max: {report.tempo['max']}}}" if report.tempo else "unknown"
    )
    keys = _flow_list("keys", list(report.keys)) if report.keys else ["keys: unknown"]
    return [
        f"loops: {report.tagged}",
        f"tempo: {tempo}",
        *keys,
        f"status: {report.status}",
        f"tagged_share: {report.tagged_share}",
    ]


def _print_summary(report: PackReport) -> None:
    print(f"files scanned: {report.files_scanned}")
    print(f"Apple Loops files (AIFF/AIFC/CAF): {report.apple_files}")
    print(f"tagged: {report.tagged}")
    print(f"failed: {report.failed}")
    print(f"tagged share: {report.tagged_share}% ({report.status})")
    print()
    if report.status == "untagged":
        print("This pack does not qualify: none of its loops carry Apple Loops tags.")
        return
    print("YAML to paste into the data entry:")
    for line in _yaml_lines(report):
        print(f"  {line}")


def _each(root: Path) -> None:
    packs = sorted(
        (p for p in root.iterdir() if _is_pack(p) and not p.name.startswith(".")),
        key=lambda p: p.name.lower(),
    )
    header = ("name", "files", "apple", "tagged", "share", "status", "tempo", "failed")
    rows: list[tuple[str, ...]] = []
    for p in packs:
        try:
            r = _report(p)
        except (zipfile.BadZipFile, OSError) as e:
            msg = " ".join(str(e).split()) or type(e).__name__
            rows.append((p.name, "-", "-", "-", "-", f"error: {msg}", "-", "-"))
            continue
        rows.append(
            (
                p.name,
                str(r.files_scanned),
                str(r.apple_files),
                str(r.tagged),
                f"{r.tagged_share}%",
                r.status,
                _tempo_text(r),
                str(r.failed),
            )
        )
    table = [header, *rows]
    widths = [max(len(row[i]) for row in table) for i in range(len(header))]
    for row in table:
        print("  ".join(c.ljust(w) for c, w in zip(row, widths, strict=True)).rstrip())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="check_apple_loops", description=__doc__)
    ap.add_argument("path", metavar="PATH", help="a pack folder or .zip")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    ap.add_argument("--write-report", metavar="ID", help="write checks/ID.json")
    ap.add_argument("--each", action="store_true", help="treat each subfolder (or .zip) as a pack")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return int(e.code or 0) if isinstance(e.code, int) else 2

    if args.write_report is not None and not _ID_RE.fullmatch(args.write_report):
        print(f"error: report ID must match {_ID_RE.pattern}", file=sys.stderr)
        return 2
    path = Path(args.path)
    if args.each and (args.json or args.write_report is not None):
        print("error: --each cannot be combined with --json or --write-report", file=sys.stderr)
        return 2
    if args.each:
        if not path.is_dir():
            print(f"error: {path} is not a folder", file=sys.stderr)
            return 2
        try:
            _each(path)
        except OSError as e:
            msg = " ".join(str(e).split()) or type(e).__name__
            print(f"error: cannot list {path}: {msg}", file=sys.stderr)
            return 2
        return 0
    if not _is_pack(path):
        print(f"error: {path} does not exist or is not a folder or .zip", file=sys.stderr)
        return 2
    try:
        report = _report(path)
    except (zipfile.BadZipFile, OSError) as e:
        msg = " ".join(str(e).split()) or type(e).__name__
        print(f"error: cannot open {path}: {msg}", file=sys.stderr)
        return 2

    data = report.to_json()
    if args.write_report is not None:
        out = REPO_ROOT / "checks" / f"{args.write_report}.json"
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        except OSError as e:
            msg = " ".join(str(e).split()) or type(e).__name__
            print(f"error: cannot write {out}: {msg}", file=sys.stderr)
            return 2
    if args.json:
        print(json.dumps(data, indent=2, sort_keys=True))
    else:
        _print_summary(report)
    if args.write_report is not None:
        print(f"wrote {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
