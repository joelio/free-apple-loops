import json
import zipfile

import pytest

from tests.builders import aiff
from tools import check_apple_loops as cli

TAGGED = aiff(frames=441000, basc={})  # 10 s, 8 beats: 48 BPM, in band


def make_pack(root, n=2, name_fmt="l{}.aif", data=TAGGED):
    root.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        (root / name_fmt.format(i)).write_bytes(data)
    return root


def test_json_output(tmp_path, capsys):
    pack = make_pack(tmp_path / "p")
    assert cli.main([str(pack), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "verified"
    assert out["apple_files"] == 2 and out["tagged"] == 2


def test_human_summary_has_yaml_lines(tmp_path, capsys):
    pack = make_pack(tmp_path / "p")
    assert cli.main([str(pack)]) == 0
    out = capsys.readouterr().out
    assert "loops: 2" in out
    assert "status: verified" in out
    assert "tagged_share: 100" in out
    assert "tempo: {min: " in out
    assert "keys: " in out


def test_untagged_pack_prints_not_qualifying(tmp_path, capsys):
    pack = make_pack(tmp_path / "p", data=aiff())
    assert cli.main([str(pack)]) == 0
    out = capsys.readouterr().out
    assert "does not qualify" in out
    assert "status:" not in out


def test_write_report_creates_checks_file(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "REPO_ROOT", tmp_path)
    pack = make_pack(tmp_path / "p")
    assert cli.main([str(pack), "--write-report", "my-pack"]) == 0
    text = (tmp_path / "checks" / "my-pack.json").read_text()
    assert text.endswith("}\n")
    assert json.loads(text)["status"] == "verified"
    assert text.startswith('{\n  "acid_wav"')


@pytest.mark.parametrize("bad", ["../evil", "Has Caps", "a--b", "-x", "", "x\n"])
def test_bad_report_id_exits_2(tmp_path, bad, monkeypatch):
    monkeypatch.setattr(cli, "REPO_ROOT", tmp_path)
    pack = make_pack(tmp_path / "p")
    assert cli.main([str(pack), "--write-report", bad]) == 2
    assert not (tmp_path / "checks").exists()


def test_missing_path_exits_2(tmp_path, capsys):
    assert cli.main([str(tmp_path / "nope")]) == 2
    assert capsys.readouterr().err


def test_non_zip_file_exits_2(tmp_path):
    f = tmp_path / "x.txt"
    f.write_text("hi")
    assert cli.main([str(f)]) == 2


def test_corrupt_zip_exits_2_with_one_line_error(tmp_path, capsys):
    z = tmp_path / "bad.zip"
    z.write_bytes(b"not a zip at all")
    assert cli.main([str(z)]) == 2
    err = capsys.readouterr().err.strip()
    assert err and "\n" not in err


def test_each_prints_a_row_per_subfolder(tmp_path, capsys):
    make_pack(tmp_path / "Alpha")
    make_pack(tmp_path / "Beta", n=3)
    (tmp_path / "stray.txt").write_text("x")
    assert cli.main([str(tmp_path), "--each"]) == 0
    out = capsys.readouterr().out
    assert "Alpha" in out and "Beta" in out
    assert "stray" not in out
    assert "verified" in out


def test_each_survives_a_corrupt_zip(tmp_path, capsys):
    root = tmp_path / "root"
    make_pack(root / "Good")
    root.joinpath("Bad.zip").write_bytes(b"junk")
    with zipfile.ZipFile(root / "Fine.zip", "w") as zf:
        zf.writestr("a.aif", TAGGED)
    assert cli.main([str(root), "--each"]) == 0
    out = capsys.readouterr().out
    assert "Good" in out and "Bad" in out and "Fine" in out
    assert "error" in out.lower()


@pytest.mark.parametrize("extra", [["--json"], ["--write-report", "ok"]])
def test_each_rejects_json_and_write_report(tmp_path, extra, monkeypatch, capsys):
    monkeypatch.setattr(cli, "REPO_ROOT", tmp_path / "repo")
    make_pack(tmp_path / "root" / "A")
    assert cli.main([str(tmp_path / "root"), "--each", *extra]) == 2
    err = capsys.readouterr().err.strip()
    assert err and "\n" not in err
    assert not (tmp_path / "repo").exists()


def test_unwritable_report_exits_2(tmp_path, monkeypatch, capsys):
    blocker = tmp_path / "repo"
    blocker.write_text("a file, so checks/ cannot be created under it")
    monkeypatch.setattr(cli, "REPO_ROOT", blocker)
    pack = make_pack(tmp_path / "p")
    assert cli.main([str(pack), "--write-report", "ok"]) == 2
    err = capsys.readouterr().err.strip()
    assert err and "\n" not in err


def test_absurd_sample_rates_do_not_crash_the_run(tmp_path, capsys):
    pack = make_pack(tmp_path / "p", n=0)
    (pack / "good.aif").write_bytes(aiff(frames=441000, basc={"beats": 16}))
    (pack / "huge.aif").write_bytes(aiff(frames=1, rate=1e308, basc={"beats": 8}))
    (pack / "tiny.aif").write_bytes(aiff(frames=1, rate=1e-300, basc={"beats": 8}))
    assert cli.main([str(pack), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["apple_files"] == 3 and out["tagged"] == 3
    assert out["tempo"] == {"min": 96, "max": 96}


def test_each_on_unlistable_directory_exits_2(tmp_path, monkeypatch, capsys):
    root = tmp_path / "root"
    root.mkdir()

    def boom(self):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(type(root), "iterdir", boom)
    assert cli.main([str(root), "--each"]) == 2
    err = capsys.readouterr().err
    assert err.count("\n") == 1 and "error" in err


def test_yaml_lines_wrap_long_key_lists():
    from types import SimpleNamespace

    import yaml

    notes = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    keys = [f"{n} {s}" for n in notes for s in ("major", "minor")]
    rep = SimpleNamespace(
        tagged=9, tempo={"min": 80, "max": 120}, keys=keys, status="verified", tagged_share=100
    )
    lines = cli._yaml_lines(rep)
    assert all(len(line) <= 100 for line in lines)
    # pasted under an entry at any indent, the lines still parse to the same values
    entry = "\n".join("    " + line for line in lines)
    assert yaml.safe_load(entry)["keys"] == keys
