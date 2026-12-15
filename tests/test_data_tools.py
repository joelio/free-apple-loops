import json
import subprocess
import sys
from pathlib import Path

import pytest

from tools import build_json, check_reports

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schema" / "loops.schema.json"


def pack(**over):
    p = {
        "id": "sample-co-dusty-keys-vol-1",
        "name": "Dusty Keys Vol. 1",
        "publisher": "Sample Co.",
        "url": "https://example.com/dusty",
        "licence": "Royalty-free; no redistribution",
        "email_required": True,
        "source": "publisher",
        "loops": 48,
        "tempo": {"min": 85, "max": 95},
        "keys": ["A", "D minor"],
        "genres": ["lo-fi", "keys"],
        "status": "verified",
        "tagged_share": 100,
        "checked": "2026-12-14",
    }
    p.update(over)
    return p


def to_yaml(p):
    import yaml

    return yaml.safe_dump({"packs": [p]}, sort_keys=False)


def wav(**over):
    w = {
        "id": "wav-co-free-drums",
        "name": "Free Drums",
        "publisher": "Wav Co.",
        "url": "https://example.com/wav",
        "licence": "Royalty-free",
        "email_required": False,
        "genres": ["drums"],
        "checked": "2026-12-14",
    }
    w.update(over)
    return w


def wav_yaml(w):
    import yaml

    return yaml.safe_dump({"packs": [], "wav_packs": [w]}, sort_keys=False)


def report(**over):
    r = {
        "status": "verified",
        "tagged_share": 100,
        "tagged": 48,
        "tempo": {"min": 85, "max": 95},
        "keys": ["A", "D minor"],
    }
    r.update(over)
    return r


def write_report(d, pid, r):
    (d / f"{pid}.json").write_text(json.dumps(r))


def validate(tmp_path, text):
    f = tmp_path / "loops.yaml"
    f.write_text(text)
    return subprocess.run(  # noqa: S603
        [
            str(Path(sys.executable).parent / "check-jsonschema"),
            "--schemafile",
            str(SCHEMA),
            str(f),
        ],
        capture_output=True,
        text=True,
    )


def test_build_converts_dates_and_sets_updated():
    text = (
        "packs:\n"
        "  - {id: a, name: A, checked: 2026-12-10}\n"
        "  - {id: b, name: B, checked: 2026-12-14}\n"
    )
    out = build_json.build(text)
    assert out.endswith("\n")
    data = json.loads(out)
    assert data["updated"] == "2026-12-14"
    assert data["packs"][0]["checked"] == "2026-12-10"


def test_build_empty_list():
    assert json.loads(build_json.build("packs: []\n")) == {
        "updated": None,
        "packs": [],
        "wav_packs": [],
    }


def test_check_flags_stale_json(tmp_path, capsys):
    (tmp_path / "loops.yaml").write_text("packs: []\n")
    (tmp_path / "loops.json").write_text("{}\n")
    rc = build_json.main(["--check", "--root", str(tmp_path)])
    assert rc == 1
    assert "loops.json is out of date; run python3 -m tools.build_json" in (capsys.readouterr().err)
    assert build_json.main(["--root", str(tmp_path)]) == 0
    assert build_json.main(["--check", "--root", str(tmp_path)]) == 0


@pytest.mark.parametrize("url", ["http://example.com/x", "javascript:alert(1)", "ftp://x.org"])
def test_schema_rejects_http_and_javascript_urls(tmp_path, url):
    assert validate(tmp_path, to_yaml(pack(url=url))).returncode != 0


def test_schema_accepts_valid_pack_and_yaml_date(tmp_path):
    text = to_yaml(pack(checked="2026-12-14")).replace(
        "checked: '2026-12-14'", "checked: 2026-12-14"
    )
    assert "checked: 2026-12-14" in text
    r = validate(tmp_path, text)
    assert r.returncode == 0, r.stderr


def test_schema_accepts_checker_output_forms(tmp_path):
    text = (
        "packs:\n"
        "  - id: x-y\n    name: X\n    publisher: P\n    url: https://e.com\n"
        "    licence: L\n    email_required: false\n    source: logic\n"
        "    loops: unknown\n    tempo: unknown\n    keys: unknown\n"
        "    genres: unknown\n    status: unchecked\n    checked: 2026-12-14\n"
    )
    r = validate(tmp_path, text)
    assert r.returncode == 0, r.stderr


def test_schema_rejects_bad_date(tmp_path):
    text = to_yaml(pack(checked="soon"))
    assert validate(tmp_path, text).returncode != 0


def test_schema_rejects_share_on_unchecked(tmp_path):
    p = pack(status="unchecked", tagged_share=100)
    assert validate(tmp_path, to_yaml(p)).returncode != 0


def test_schema_requires_share_when_checked(tmp_path):
    p = pack()
    del p["tagged_share"]
    assert validate(tmp_path, to_yaml(p)).returncode != 0


def test_schema_rejects_bad_key_and_extra_field(tmp_path):
    assert validate(tmp_path, to_yaml(pack(keys=["H"]))).returncode != 0
    assert validate(tmp_path, to_yaml(pack(extra=1))).returncode != 0


def test_schema_rejects_padded_genre(tmp_path):
    assert validate(tmp_path, to_yaml(pack(genres=[" House "]))).returncode != 0
    assert validate(tmp_path, to_yaml(pack(genres=["Soul, Funk"]))).returncode == 0


@pytest.mark.parametrize("key", ["E# major", "B#", "Cb", "Fb minor"])
def test_schema_rejects_unemitted_key_spellings(tmp_path, key):
    assert validate(tmp_path, to_yaml(pack(keys=[key]))).returncode != 0


def test_verified_without_report_is_a_problem(tmp_path):
    probs = check_reports.problems([pack()], tmp_path)
    assert any("sample-co-dusty-keys-vol-1" in p for p in probs)


def test_report_mismatch_is_a_problem(tmp_path):
    write_report(tmp_path, pack()["id"], report(tagged=47))
    probs = check_reports.problems([pack()], tmp_path)
    assert probs and "loops" in probs[0]


def test_duplicate_ids_are_a_problem(tmp_path):
    write_report(tmp_path, pack()["id"], report())
    probs = check_reports.problems([pack(), pack()], tmp_path)
    assert any("duplicate" in p for p in probs)


def test_tempo_min_above_max_is_a_problem(tmp_path):
    p = pack(tempo={"min": 100, "max": 90})
    assert any("tempo" in x for x in check_reports.problems([p], tmp_path))


def test_matching_report_passes(tmp_path):
    write_report(tmp_path, pack()["id"], report())
    assert check_reports.problems([pack()], tmp_path) == []


def test_unknown_fields_match_null_and_empty(tmp_path):
    p = pack(tempo="unknown", keys="unknown")
    write_report(tmp_path, p["id"], report(tempo=None, keys=[]))
    assert check_reports.problems([p], tmp_path) == []


def test_keys_compared_as_sets(tmp_path):
    p = pack(keys=["D minor", "A"])
    write_report(tmp_path, p["id"], report())
    assert check_reports.problems([p], tmp_path) == []


def test_unchecked_needs_no_report(tmp_path):
    p = pack(status="unchecked")
    del p["tagged_share"]
    assert check_reports.problems([p], tmp_path) == []


@pytest.mark.parametrize("tempo, ok", [(1, True), (999, True), (0, False), (1000, False)])
def test_schema_tempo_bounds_match_parser_band(tmp_path, tempo, ok):
    text = to_yaml(pack(tempo={"min": tempo, "max": tempo}))
    assert (validate(tmp_path, text).returncode == 0) is ok


def test_schema_accepts_kind_demo_and_pack(tmp_path):
    for kind in ("demo", "pack"):
        r = validate(tmp_path, to_yaml(pack(kind=kind)))
        assert r.returncode == 0, r.stderr


def test_schema_rejects_other_kind(tmp_path):
    assert validate(tmp_path, to_yaml(pack(kind="other"))).returncode != 0


def test_build_passes_kind_through():
    out = json.loads(build_json.build(to_yaml(pack(kind="demo"))))
    assert out["packs"][0]["kind"] == "demo"


def test_build_sorts_wav_packs_by_name_and_counts_their_dates():
    import yaml

    text = yaml.safe_dump(
        {
            "packs": [],
            "wav_packs": [
                wav(id="b", name="beta"),
                wav(id="a", name="Alpha", checked="2026-12-20"),
            ],
        }
    )
    data = json.loads(build_json.build(text))
    assert [w["name"] for w in data["wav_packs"]] == ["Alpha", "beta"]
    assert data["wav_packs"][0]["checked"] == "2026-12-20"
    assert data["updated"] == "2026-12-20"


def test_schema_accepts_wav_packs(tmp_path):
    assert validate(tmp_path, wav_yaml(wav())).returncode == 0
    assert validate(tmp_path, wav_yaml(wav(genres="unknown"))).returncode == 0


@pytest.mark.parametrize(
    "over",
    [
        {"url": "http://example.com/x"},
        {"id": "Bad Id"},
        {"checked": "yesterday"},
        {"genres": [" House "]},
        {"extra": 1},
        {"loops": 3},
    ],
)
def test_schema_rejects_bad_wav_packs(tmp_path, over):
    assert validate(tmp_path, wav_yaml(wav(**over))).returncode != 0


@pytest.mark.parametrize(
    "missing", ["id", "name", "publisher", "url", "licence", "email_required", "genres", "checked"]
)
def test_schema_requires_every_wav_field(tmp_path, missing):
    w = wav()
    del w[missing]
    assert validate(tmp_path, wav_yaml(w)).returncode != 0


def test_id_shared_between_packs_and_wav_packs_is_a_problem(tmp_path):
    write_report(tmp_path, pack()["id"], report())
    probs = check_reports.problems([pack()], tmp_path, [wav(id=pack()["id"])])
    assert any("duplicate" in p for p in probs)


def test_duplicate_wav_ids_are_a_problem(tmp_path):
    probs = check_reports.problems([], tmp_path, [wav(), wav()])
    assert any("duplicate" in p for p in probs)


def test_distinct_wav_ids_are_fine(tmp_path):
    assert check_reports.problems([], tmp_path, [wav(), wav(id="other")]) == []


def test_check_reports_main_reads_wav_packs(tmp_path, capsys):
    import yaml

    (tmp_path / "loops.yaml").write_text(
        yaml.safe_dump(
            {
                "packs": [pack(status="unchecked", tagged_share=None)],
                "wav_packs": [wav(id=pack()["id"])],
            }
        )
    )
    assert check_reports.main(["--root", str(tmp_path)]) == 1
    assert "duplicate" in capsys.readouterr().err
