from __future__ import annotations

import math
import struct

from .model import FileResult, ParseError, note_from_midi

_DENOMINATORS = {1, 2, 4, 8, 16, 32}


def _ext80(b: bytes) -> float:
    """Decode an 80-bit IEEE extended float (big-endian)."""
    se, mant = struct.unpack(">HQ", b)
    exp = se & 0x7FFF
    if exp == 0x7FFF:
        return 0.0  # inf or NaN: treat as unknown
    try:
        v = mant * 2.0 ** (exp - 16383 - 63)
    except OverflowError:
        return 0.0
    if not math.isfinite(v):
        return 0.0
    return -v if se & 0x8000 else v


def _cstr(b: bytes) -> str | None:
    s = b.split(b"\0", 1)[0].decode("utf-8", errors="replace").strip()
    return s or None


def parse_aiff(data: bytes) -> FileResult:
    try:
        return _parse_aiff(data)
    except ParseError:
        raise
    except (struct.error, ZeroDivisionError, OverflowError, ValueError) as e:
        raise ParseError(f"malformed AIFF: {e}") from e


def _parse_aiff(data: bytes) -> FileResult:
    if len(data) < 12 or data[:4] != b"FORM" or data[8:12] not in (b"AIFF", b"AIFC"):
        raise ParseError("not an AIFF/AIFC file")
    frames: int | None = None
    rate: float | None = None
    basc: bytes | None = None
    cate: bytes | None = None
    trns = False
    pos = 12
    end = len(data)
    while pos < end:
        if end - pos < 8:
            raise ParseError("truncated chunk header")
        cid = data[pos : pos + 4]
        (size,) = struct.unpack(">I", data[pos + 4 : pos + 8])
        body_start = pos + 8
        if body_start + size > end:
            raise ParseError(f"chunk {cid!r} runs past end of file")
        body = data[body_start : body_start + size]
        if cid == b"COMM":
            if size < 18:
                raise ParseError("truncated COMM")
            (frames,) = struct.unpack(">I", body[2:6])
            rate = _ext80(body[8:18])
        elif cid == b"basc":
            if size < 18:
                raise ParseError("truncated basc")
            basc = body
        elif cid == b"cate":
            cate = body
        elif cid == b"trns":
            trns = True
        pos = body_start + size + (size & 1)

    tagged = False
    beats = tempo = key = None
    one_shot = False
    raw_scale = raw_loop_type = None
    if basc is not None:
        _ver, b, root, scale, num, den, loop_type = struct.unpack(">IIHHHHH", basc[:18])
        if 1 <= num <= 32 and den in _DENOMINATORS:
            tagged = True
            beats = b
            key = note_from_midi(root)
            raw_scale = scale
            raw_loop_type = loop_type
            one_shot = b == 0
            if b > 0 and frames and rate and rate > 0:
                tempo = b * 60 / (frames / rate)
                if not (math.isfinite(tempo) and 1 <= tempo <= 999):
                    tempo = None

    genre = category = None
    if cate is not None:
        if len(cate) >= 154:
            category = _cstr(cate[54:104])
            genre = _cstr(cate[104:154])

    return FileResult(
        kind="aiff",
        tagged=tagged,
        beats=beats,
        tempo=tempo,
        key=key,
        genre=genre,
        category=category,
        one_shot=one_shot,
        transients=trns,
        raw_scale=raw_scale,
        raw_loop_type=raw_loop_type,
    )
