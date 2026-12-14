import pytest

from tests.builders import _ext80, aiff, caf, chunk, wav
from tools.apple_loops.aiff import _ext80 as decode80
from tools.apple_loops.aiff import parse_aiff
from tools.apple_loops.model import ParseError, normalise_note, note_from_midi


def test_tagged_aiff_reads_basc():
    r = parse_aiff(aiff(frames=441000, basc=dict(beats=16, root=57)))  # 10 s, A
    assert r.kind == "aiff" and r.tagged and r.beats == 16
    assert r.tempo == pytest.approx(96.0)
    assert r.key == "A" and r.raw_scale == 1


def test_plain_aiff_is_not_tagged():
    r = parse_aiff(aiff())
    assert r.kind == "aiff" and not r.tagged and r.beats is None and r.tempo is None


def test_cate_gives_genre_and_category():
    r = parse_aiff(aiff(basc={}, cate=dict(genre="Hip Hop", category="Keyboards")))
    assert r.genre == "Hip Hop" and r.category == "Keyboards"


def test_basc_with_trns_and_cate_all_parse():
    r = parse_aiff(aiff(basc={}, cate=dict(genre="House", descriptors=["Dark"]), trns=3))
    assert r.tagged and r.transients and r.genre == "House"


def test_one_shot_is_tagged_with_no_tempo():
    r = parse_aiff(aiff(basc=dict(beats=0)))
    assert r.tagged and r.one_shot and r.tempo is None and r.beats == 0


def test_root_zero_means_no_key():
    assert parse_aiff(aiff(basc=dict(root=0))).key is None


def test_aifc_form_type_accepted():
    assert parse_aiff(aiff(basc={}, aifc=True)).tagged


@pytest.mark.parametrize("bad", [dict(den=0), dict(num=0), dict(den=3), dict(num=33)])
def test_bad_time_signature_is_not_tagged(bad):
    assert not parse_aiff(aiff(basc=bad)).tagged


def test_odd_length_chunk_padding_is_skipped():
    r = parse_aiff(aiff(basc={}, extra_chunks=[(b"junk", b"abc")]))
    assert r.tagged


def test_truncated_basc_raises_parse_error():
    with pytest.raises(ParseError):
        parse_aiff(aiff(extra_chunks=[(b"basc", b"\0" * 10)]))


def test_chunk_size_past_end_raises_parse_error():
    good = aiff(basc={})
    with pytest.raises(ParseError):
        parse_aiff(good + b"junk\x7f\xff\xff\xffxx")


def test_zero_size_chunk_does_not_loop():
    r = parse_aiff(aiff(basc={}, extra_chunks=[(b"zero", b"")] * 5))
    assert r.tagged


def test_every_truncation_only_raises_parse_error():
    good = aiff(basc={}, cate=dict(genre="House"), trns=3)
    for n in range(len(good)):
        try:
            parse_aiff(good[:n])
        except ParseError:
            pass


def test_not_an_aiff_raises_parse_error():
    with pytest.raises(ParseError):
        parse_aiff(b"RIFF\0\0\0\0WAVE")


def test_ext80_round_trip():
    for x in (44100.0, 48000.0, 22050.0, 96000.0, 8000.5):
        assert decode80(_ext80(x)) == x


def test_note_helpers():
    assert note_from_midi(0) is None and note_from_midi(57) == "A"
    assert normalise_note("Db") == "C#" and normalise_note("e") == "E"
    assert normalise_note("H") is None


def test_chunk_pads_and_other_builders_produce_bytes():
    assert chunk(b"abcd", b"x") == b"abcd\0\0\0\x01x\0"
    assert caf(meta={"beat count": "8"})[:4] == b"caff"
    assert caf(data_size_minus_one=True, pakt_valid_frames=5)[:4] == b"caff"
    assert wav(acid=dict(tempo=90.0))[8:12] == b"WAVE"


def test_cate_literal_bytes_at_documented_offsets():
    cate = (
        b"\x00\x00\x00\x01"
        + b"Lead".ljust(50, b"\0")
        + b"Synths".ljust(50, b"\0")
        + b"Techno".ljust(50, b"\0")
        + b"Acid".ljust(50, b"\0")
        + b"\0" * 16
        + b"\x00\x00"
    )
    assert len(cate) == 222
    comm = b"\x00\x01\x00\x00\x00\x64\x00\x10" + bytes.fromhex(
        "400EAC440000000000 00".replace(" ", "")
    )
    basc = (b"\0\0\0\1\0\0\0\x08\0\x30\0\1\0\4\0\4\0\1").ljust(84, b"\0")
    body = b"AIFF" + chunk(b"COMM", comm) + chunk(b"basc", basc) + chunk(b"cate", cate)
    r = parse_aiff(b"FORM" + len(body).to_bytes(4, "big") + body)
    assert r.tagged and r.category == "Synths" and r.genre == "Techno"


def test_builder_cate_layout():
    import struct

    body = aiff(cate=dict(genre="X", descriptors=["a", "b", "c"]))
    i = body.index(b"cate")
    size = struct.unpack(">I", body[i + 4 : i + 8])[0]
    d = body[i + 8 : i + 8 + size]
    assert size == 222 + 50 * 3
    assert struct.unpack(">I", d[:4])[0] == 1
    assert d[104:105] == b"X"
    assert struct.unpack(">h", d[220:222])[0] == 3
    assert d[222:223] == b"a"


def test_hostile_rate_only_raises_parse_error_or_returns():
    good = bytearray(aiff(basc={}))
    i = good.index(b"COMM") + 8 + 8
    good[i : i + 10] = (16383 + 63 + 1023).to_bytes(2, "big") + b"\xff" * 8
    try:
        r = parse_aiff(bytes(good))
    except ParseError:
        return
    assert r.tempo is None


def test_ext80_44100_literal():
    assert _ext80(44100.0) == bytes.fromhex("400EAC440000000000" + "00")


@pytest.mark.parametrize("rate", [1e308, 1e300, 1e-300, 1e-10])
def test_aiff_absurd_rate_gives_no_tempo(rate):
    r = parse_aiff(aiff(frames=1, rate=rate, basc={"beats": 8}))
    assert r.tagged and r.tempo is None
