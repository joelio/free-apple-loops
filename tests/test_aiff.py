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
