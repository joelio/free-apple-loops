import struct

import pytest

from tests.builders import wav
from tools.apple_loops.model import ParseError
from tools.apple_loops.wav import parse_wav


def test_wav_with_acid_is_flagged_not_tagged():
    r = parse_wav(wav(acid={}))
    assert r.kind == "wav" and r.acid is True and r.tagged is False


def test_plain_wav_not_acid():
    r = parse_wav(wav())
    assert r.kind == "wav" and r.acid is False and r.tagged is False


@pytest.mark.parametrize("cut", range(0, 60, 3))
def test_truncated_wav_never_crashes(cut):
    try:
        parse_wav(wav(acid={})[:cut])
    except ParseError:
        pass


def test_not_wav():
    with pytest.raises(ParseError):
        parse_wav(b"RIFF" + struct.pack("<I", 4) + b"AVI ")


def test_chunk_past_end_is_parse_error():
    data = b"RIFF" + struct.pack("<I", 20) + b"WAVE" + b"junk" + struct.pack("<I", 9999) + b"\0" * 4
    with pytest.raises(ParseError):
        parse_wav(data)
