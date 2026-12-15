"""Check loops.yaml entries are consistent with checks/<id>.json reports."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import yaml


def _tempo(value):
    return None if value == "unknown" else value


def _keys(value):
    return [] if value == "unknown" else sorted(set(value))


def problems(packs: list[dict], checks_dir: Path, wav_packs: list[dict] | None = None) -> list[str]:
    out: list[str] = []
    every = packs + (wav_packs or [])
    for pid, n in Counter(p.get("id") for p in every).items():
        if n > 1:
            out.append(f"{pid}: duplicate id")
    for p in packs:
        pid = p.get("id")
        tempo = p.get("tempo")
        if isinstance(tempo, dict) and tempo["min"] > tempo["max"]:
            out.append(f"{pid}: tempo min is above max")
        if p.get("status") not in ("verified", "partly-tagged"):
            continue
        path = checks_dir / f"{pid}.json"
        if not path.exists():
            out.append(f"{pid}: no report at checks/{pid}.json")
            continue
        try:
            r = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            out.append(f"{pid}: report is not valid JSON")
            continue
        if r.get("status") != p["status"]:
            out.append(f"{pid}: status {p['status']} but report says {r.get('status')}")
        if r.get("tagged_share") != p.get("tagged_share"):
            out.append(
                f"{pid}: tagged_share {p.get('tagged_share')} "
                f"but report says {r.get('tagged_share')}"
            )
        if r.get("tagged") != p.get("loops"):
            out.append(f"{pid}: loops {p.get('loops')} but report tagged {r.get('tagged')}")
        if r.get("tempo") != _tempo(tempo):
            out.append(f"{pid}: tempo {tempo} does not match report {r.get('tempo')}")
        if sorted(set(r.get("keys") or [])) != _keys(p.get("keys")):
            out.append(f"{pid}: keys {p.get('keys')} do not match report {r.get('keys')}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tools.check_reports")
    ap.add_argument("--root", type=Path, default=Path("."))
    args = ap.parse_args(argv)
    data = yaml.safe_load((args.root / "loops.yaml").read_text(encoding="utf-8")) or {}
    found = problems(data.get("packs") or [], args.root / "checks", data.get("wav_packs") or [])
    for line in found:
        print(line, file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
