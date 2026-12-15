"""Build loops.json from loops.yaml (dates become ISO strings)."""

import argparse
import datetime
import json
import sys
from pathlib import Path

import yaml


def _plain(value):
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def build(yaml_text: str) -> str:
    data = yaml.safe_load(yaml_text) or {}
    packs = [_plain(p) for p in data.get("packs") or []]
    wav_packs = sorted(
        (_plain(p) for p in data.get("wav_packs") or []),
        key=lambda p: (str(p.get("name", "")).casefold(), str(p.get("id", ""))),
    )
    dates = [p["checked"] for p in packs + wav_packs if p.get("checked")]
    out = {
        "updated": max(dates) if dates else None,
        "packs": packs,
        "wav_packs": wav_packs,
    }
    return json.dumps(out, indent=2, ensure_ascii=False) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tools.build_json")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--root", type=Path, default=Path("."))
    args = ap.parse_args(argv)
    built = build((args.root / "loops.yaml").read_text(encoding="utf-8"))
    target = args.root / "loops.json"
    if args.check:
        current = target.read_text(encoding="utf-8") if target.exists() else None
        if current != built:
            print(
                "loops.json is out of date; run python3 -m tools.build_json",
                file=sys.stderr,
            )
            return 1
        return 0
    target.write_text(built, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
