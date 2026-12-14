import struct

import pytest

from tests.builders import CAF_META_UUID, caf
from tools.apple_loops.caf import parse_caf
from tools.apple_loops.model import FileResult, ParseError

FULL = {
    "beat count": "16",
    "key signature": "E",
    "key type": "minor",
    "time signature": "4/4",
    "genre": "Hip Hop",
    "category": "Horn/Wind",
}


def test_caf_meta_gives_key_with_scale():
    r = parse_caf(caf(frames=441000, meta=FULL))
    assert r.kind == "caf"
    assert r.tagged and r.beats == 16 and r.key == "E minor"
    assert r.tempo == pytest.approx(96.0) and r.genre == "Hip Hop"
    assert r.category == "Horn/Wind"
    assert not r.one_shot and not r.transients


def test_caf_key_without_type_is_note_only():
    r = parse_caf(caf(frames=441000, meta={"beat count": "8", "key signature": "G"}))
    assert r.tagged and r.key == "G"


def test_caf_flat_key_normalised():
    m = {"beat count": "8", "key signature": "Db", "key type": "major"}
    assert parse_caf(caf(meta=m)).key == "C# major"


def test_caf_drum_loop_without_key_is_tagged():
    r = parse_caf(caf(meta={"beat count": "8", "time signature": "4/4"}))
    assert r.tagged and r.key is None


def test_caf_junk_key_is_ignored():
    r = parse_caf(caf(meta={"beat count": "8", "key signature": "H#"}))
    assert r.tagged and r.key is None


def test_caf_keys_case_insensitive():
    r = parse_caf(
        caf(frames=441000, meta={"Beat Count": "16", "KEY SIGNATURE": "A", "Key Type": "Major"})
    )
    assert r.tagged and r.beats == 16 and r.key == "A major"


def test_caf_without_meta_uuid_is_not_tagged():
    r = parse_caf(caf())
    assert not r.tagged and r.tempo is None and r.beats is None


def test_caf_other_uuid_is_not_meta():
    other = b"\x01" * 16 + struct.pack(">I", 0)
    r = parse_caf(caf(extra_chunks=[(b"uuid", len(other), other)]))
    assert not r.tagged


def test_caf_beat_count_missing_is_not_tagged():
    assert not parse_caf(caf(meta={"key signature": "E"})).tagged
    assert not parse_caf(caf(meta={"beat count": "lots"})).tagged


def test_caf_zero_beats_is_one_shot():
    r = parse_caf(caf(meta={"beat count": "0"}))
    assert r.tagged and r.one_shot and r.tempo is None


def test_caf_transients_flag():
    assert parse_caf(caf(meta=FULL, transients=True)).transients
    assert not parse_caf(caf(meta=FULL)).transients


def test_caf_data_chunk_size_minus_one_reads_to_end():
    r = parse_caf(caf(frames=441000, meta=FULL, data_size_minus_one=True))
    assert r.tagged and r.tempo == pytest.approx(96.0)


def test_caf_aac_uses_pakt_valid_frames():
    r = parse_caf(caf(frames=10, aac=True, pakt_valid_frames=441000, meta=FULL))
    assert r.tempo == pytest.approx(96.0)


def test_caf_aac_without_pakt_has_no_tempo():
    r = parse_caf(caf(frames=441000, aac=True, meta=FULL))
    assert r.tagged and r.tempo is None


def test_caf_tempo_uses_time_signature_denominator():
    r = parse_caf(caf(frames=441000, meta={"beat count": "12", "time signature": "6/8"}))
    assert r.tempo == pytest.approx(36.0)


def test_caf_missing_or_bad_time_signature_assumes_quarter_notes():
    for ts in (
        {},
        {"time signature": "junk"},
        {"time signature": "4/0"},
        {"time signature": "4/3"},
    ):
        r = parse_caf(caf(frames=441000, meta={"beat count": "16"} | ts))
        assert r.tempo == pytest.approx(96.0)


def test_caf_zero_rate_gives_no_tempo():
    r = parse_caf(caf(rate=0.0, meta=FULL))
    assert r.tagged and r.tempo is None


def test_caf_nan_rate_gives_no_tempo():
    r = parse_caf(caf(rate=float("nan"), meta=FULL))
    assert r.tagged and r.tempo is None


def test_caf_zero_size_chunk_advances():
    r = parse_caf(caf(meta=FULL, extra_chunks=[(b"free", 0, b""), (b"free", 0, b"")]))
    assert r.tagged


def test_caf_every_truncation_only_raises_parse_error():
    full = caf(frames=441, meta=FULL, transients=True, pakt_valid_frames=441, aac=True)
    for n in range(len(full)):
        try:
            r = parse_caf(full[:n])
        except ParseError:
            continue
        assert isinstance(r, FileResult)


def test_caf_negative_size_not_on_data_raises():
    with pytest.raises(ParseError):
        parse_caf(caf(extra_chunks=[(b"free", -1, b"")]))
    with pytest.raises(ParseError):
        parse_caf(caf(extra_chunks=[(b"free", -(2**63), b"")]))


def test_caf_size_past_end_raises():
    with pytest.raises(ParseError):
        parse_caf(caf(extra_chunks=[(b"free", 2**62, b"abc")]))


@pytest.mark.parametrize(
    "bad", [b"", b"caf", b"FORM" + b"\0" * 20, b"caff" + struct.pack(">HH", 2, 0)]
)
def test_caf_not_a_caf_raises(bad):
    with pytest.raises(ParseError):
        parse_caf(bad)


def test_caf_truncated_desc_raises():
    d = b"caff" + struct.pack(">HH", 1, 0) + b"desc" + struct.pack(">q", 4) + b"\0" * 4
    with pytest.raises(ParseError):
        parse_caf(d)


def test_caf_meta_count_larger_than_payload_does_not_crash():
    body = CAF_META_UUID + struct.pack(">I", 4_000_000_000) + b"beat count\0" + b"8\0"
    r = parse_caf(caf(extra_chunks=[(b"uuid", len(body), body)]))
    assert r.tagged is False or r.beats == 8


def test_caf_meta_not_nul_terminated_does_not_crash():
    body = CAF_META_UUID + struct.pack(">I", 1) + b"beat count\0" + b"8"
    try:
        parse_caf(caf(extra_chunks=[(b"uuid", len(body), body)]))
    except ParseError:
        pass


def test_caf_huge_beat_count_does_not_crash():
    r = parse_caf(caf(meta={"beat count": "9" * 400}))
    assert isinstance(r, FileResult)


@pytest.mark.parametrize("rate", [1e308, 1e300, 1e-300, 1e-10])
def test_caf_absurd_rate_gives_no_tempo(rate):
    r = parse_caf(caf(rate=rate, frames=1, meta=FULL))
    assert r.tagged and r.tempo is None


def test_caf_unicode_digit_denominator_keeps_tags_and_default_denominator():
    r = parse_caf(caf(frames=441000, meta={"beat count": "16", "time signature": "4/\u00b2"}))
    assert r.tagged
    assert r.tempo == pytest.approx(96.0)


def test_caf_non_ascii_digit_beat_count_is_untagged_not_an_error():
    r = parse_caf(caf(meta={"beat count": "\u0661\u0666"}))
    assert not r.tagged
