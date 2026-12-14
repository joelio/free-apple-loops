from __future__ import annotations

import struct

from .model import FileResult, ParseError


def parse_wav(data: bytes) -> FileResult:
    """Detect an ACID chunk in a WAV. A WAV is never an Apple Loop, so never tagged."""
    try:
        return _parse_wav(data)
    except ParseError:
        raise
    except (struct.error, ZeroDivisionError, OverflowError, ValueError) as e:
        raise ParseError(f"malformed WAV: {e}") from e


def _parse_wav(data: bytes) -> FileResult:
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ParseError("not a WAV file")
    acid = False
    pos = 12
    end = len(data)
    while pos < end:
        if end - pos < 8:
            raise ParseError("truncated chunk header")
        cid = data[pos : pos + 4]
        (size,) = struct.unpack("<I", data[pos + 4 : pos + 8])
        body_start = pos + 8
        if size > end - body_start:
            raise ParseError(f"chunk {cid!r} runs past end of file")
        if cid == b"acid":
            acid = True
        pos = body_start + size + (size & 1)  # advances by at least 8 each time
    return FileResult(kind="wav", acid=acid)
