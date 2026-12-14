import json
import zipfile
from pathlib import Path

import pytest

from tests.builders import aiff, caf, wav
from tools.apple_loops import pack
from tools.apple_loops.model import FileResult
from tools.apple_loops.pack import classify, is_junk, iter_pack_files, scan, summarise

TAGGED = aiff(basc={})
PLAIN = aiff()


def make_folder(root: Path, files: dict[str, bytes]) -> Path:
    for name, data in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return root


def report_of(tmp_path, files):
    return summarise(scan(make_folder(tmp_path, files)))


def test_classify_is_case_insensitive():
    assert classify("LOOP.AIF") == "aiff"
    assert classify("x.CAF") == "caf"
    assert classify("a.aifc") == "aiff" and classify("a.AIFF") == "aiff"
    assert classify("a.Wav") == "wav"
    assert classify("a.rx2") == "rex" and classify("a.REX") == "rex"
    assert classify("a.txt") == "other" and classify("noext") == "other"


def test_appledouble_and_macosx_are_junk():
    assert is_junk("__MACOSX/a/._x.aif")
    assert is_junk("._x.aif")
    assert is_junk("a/.DS_Store")
    assert is_junk("Thumbs.db")
    assert not is_junk("a/x.aif")


def test_zip_with_macosx_junk_still_verified(tmp_path):
    z = tmp_path / "p.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for i in range(10):
            zf.writestr(f"Pack/l{i}.aif", TAGGED)
            zf.writestr(f"__MACOSX/Pack/._l{i}.aif", b"\0\x05\x16\x07junk")
    r = summarise(scan(z))
    assert r.status == "verified" and r.apple_files == 10 and r.failed == 0


def test_ninety_percent_boundary(tmp_path):
    r = report_of(tmp_path / "a", {f"{i}.aif": TAGGED for i in range(9)} | {"p.aif": PLAIN})
    assert r.status == "verified" and r.tagged_share == 90
    files = {f"{i}.aif": TAGGED for i in range(8)} | {"p.aif": PLAIN, "q.aif": PLAIN}
    r = report_of(tmp_path / "b", files)
    assert r.status == "partly-tagged" and r.tagged_share == 80


def test_share_is_floored(tmp_path):
    files = {f"{i}.aif": TAGGED for i in range(179)} | {f"p{i}.aif": PLAIN for i in range(21)}
    r = report_of(tmp_path, files)
    assert r.tagged_share == 89 and r.status == "partly-tagged"


def test_wav_copies_do_not_lower_share(tmp_path):
    files = {f"{i}.aif": TAGGED for i in range(5)} | {f"{i}.wav": wav() for i in range(5)}
    r = report_of(tmp_path, files)
    assert r.status == "verified" and r.wav == 5 and r.apple_files == 5


def test_acid_wav_counted(tmp_path):
    r = report_of(tmp_path, {"a.wav": wav(acid={}), "b.wav": wav(), "c.rx2": b"x"})
    assert r.wav == 2 and r.acid_wav == 1 and r.rex == 1 and r.tagged == 0


def test_no_tagged_files_is_untagged(tmp_path):
    r = report_of(tmp_path, {"a.aif": PLAIN, "b.wav": wav()})
    assert r.status == "untagged" and r.tagged_share == 0
    assert summarise([]).status == "untagged"


def test_tempo_range_ignores_one_shots(tmp_path):
    files = {
        "a.aif": aiff(basc={"beats": 8}, frames=88200),  # 8 beats in 2s = 240
        "b.aif": aiff(basc={"beats": 4}, frames=88200),  # 120
        "c.aif": aiff(basc={"beats": 0}),
    }
    r = report_of(tmp_path, files)
    assert r.tempo == {"min": 120, "max": 240}
    assert r.one_shots == 1 and r.tagged == 3
    assert report_of(tmp_path / "x", {"c.aif": aiff(basc={"beats": 0})}).tempo is None


def test_keys_genres_categories_and_transients(tmp_path):
    files = {
        "a.aif": aiff(basc={"root": 57}, cate={"genre": "House", "category": "Bass"}, trns=1),
        "b.caf": caf(meta={"beat count": "8", "key signature": "E", "genre": "Techno"}),
    }
    r = report_of(tmp_path, files)
    assert r.genres == ["House", "Techno"] and r.categories == ["Bass"]
    assert r.keys == sorted(set(r.keys)) and r.keys
    assert r.with_transients == 1
    assert sum(r.raw_scale_values.values()) == 1


def test_failed_file_counts_and_does_not_crash(tmp_path):
    files = {"a.aif": TAGGED, "bad.aif": TAGGED[:30], "bad.wav": wav()[:10]}
    results = scan(make_folder(tmp_path, files))
    bad = [r for r in results if r.error]
    assert {r.kind for r in bad} == {"aiff", "wav"}
    r = summarise(results)
    assert r.failed == 2 and r.files_scanned == 3 and r.apple_files == 2 and r.tagged == 1
    assert r.status == "partly-tagged" and r.tagged_share == 50


def test_report_json_has_no_names(tmp_path):
    r = report_of(tmp_path, {"SecretName.aif": TAGGED, "Dir/Other.wav": wav()})
    j = r.to_json()
    text = json.dumps(j)
    assert "SecretName" not in text and "Other" not in text and "Dir" not in text
    assert j["checker_version"] == 1
    assert set(j) >= {
        "status",
        "tagged_share",
        "tempo",
        "tagged",
        "keys",
        "files_scanned",
        "apple_files",
        "genres",
        "categories",
        "one_shots",
        "with_transients",
        "wav",
        "acid_wav",
        "rex",
        "failed",
        "raw_scale_values",
        "raw_loop_type_values",
    }


def test_oversized_zip_member_is_an_error(monkeypatch, tmp_path):
    monkeypatch.setattr(pack, "MAX_MEMBER_BYTES", 10)
    z = tmp_path / "p.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("big.aif", TAGGED)
    [(name, data, err)] = list(iter_pack_files(z))
    assert name == "big.aif" and data is None and err
    r = summarise(scan(z))
    assert r.failed == 1 and r.apple_files == 1 and r.status == "untagged"


def test_oversized_folder_file_is_an_error(monkeypatch, tmp_path):
    monkeypatch.setattr(pack, "MAX_MEMBER_BYTES", 10)
    [(name, data, err)] = list(iter_pack_files(make_folder(tmp_path, {"big.aif": TAGGED})))
    assert data is None and err


def test_bad_zip_raises_badzipfile(tmp_path):
    z = tmp_path / "p.zip"
    z.write_bytes(b"not a zip")
    with pytest.raises(zipfile.BadZipFile):
        scan(z)


def test_corrupt_deflate_member_is_a_per_file_error(tmp_path):
    z = tmp_path / "p.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("good.aif", TAGGED)
        zf.writestr("bad.aif", bytes(range(256)) * 40)
        zf.writestr("also.aif", TAGGED)
    raw = bytearray(z.read_bytes())
    start = raw.index(b"bad.aif") + len(b"bad.aif")
    for i in range(start, start + 20):
        raw[i] ^= 0xFF
    z.write_bytes(bytes(raw))
    r = summarise(scan(z))
    assert r.failed == 1 and r.files_scanned == 3 and r.tagged == 2 and r.apple_files == 3


def test_corrupt_lzma_member_is_a_per_file_error(tmp_path):
    z = tmp_path / "p.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_LZMA) as zf:
        zf.writestr("bad.aif", bytes(range(256)) * 40)
        zf.writestr("good.aif", TAGGED)
    raw = bytearray(z.read_bytes())
    start = raw.index(b"bad.aif") + len(b"bad.aif") + 8
    for i in range(start, start + 30):
        raw[i] ^= 0xFF
    z.write_bytes(bytes(raw))
    r = summarise(scan(z))
    assert r.failed == 1 and r.tagged == 1


def test_tempo_rounds_half_up():
    # 241 beats in 2 s at 44100 Hz = 120.5 BPM exactly
    r = summarise([FileResult(kind="aiff", tagged=True, beats=241, tempo=120.5)])
    assert r.tempo == {"min": 121, "max": 121}


def test_tag_strings_are_capped_and_cleaned():
    results = [
        FileResult(
            kind="caf", tagged=True, genre="x" * 100, category="a\x00b\x1b[31m\n", key="\x07"
        ),
        FileResult(kind="caf", tagged=True, genre="  ", category="\t"),
    ]
    r = summarise(results)
    assert r.genres == ["x" * 64]
    assert r.categories == ["ab[31m"]
    assert r.keys == []


def test_folder_and_zip_give_same_report(tmp_path):
    files = {
        "A/1.aif": TAGGED,
        "A/2.caf": caf(meta={"beat count": "4"}),
        "B/3.wav": wav(acid={}),
        "B/bad.aif": TAGGED[:20],
        "B/.DS_Store": b"x",
    }
    folder = make_folder(tmp_path / "f", files)
    z = tmp_path / "p.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for n, d in files.items():
            zf.writestr(n, d)
    assert summarise(scan(folder)) == summarise(scan(z))


def test_summarise_skips_non_finite_tempo():
    good = FileResult(kind="aiff", tagged=True, beats=16, tempo=96.0)
    bad = FileResult(kind="aiff", tagged=True, beats=16, tempo=float("inf"))
    rep = summarise([good, bad])
    assert rep.tagged == 2 and rep.tempo == {"min": 96, "max": 96}


def test_folder_read_is_bounded_even_if_file_grows_after_stat(monkeypatch, tmp_path):
    folder = make_folder(tmp_path, {"big.aif": TAGGED})
    real_stat = Path.stat

    class Small:
        def __init__(self, real):
            self._real = real
            self.st_size = 1

        def __getattr__(self, name):
            return getattr(self._real, name)

    def lying_stat(self, *a, **k):
        real = real_stat(self, *a, **k)
        return Small(real) if self.name == "big.aif" else real

    monkeypatch.setattr(pack, "MAX_MEMBER_BYTES", 10)
    monkeypatch.setattr(Path, "stat", lying_stat)
    [(name, data, err)] = list(iter_pack_files(folder))
    assert data is None and err and "too large" in err
