from __future__ import annotations

import math
import struct

from .model import FileResult, ParseError, normalise_note

META_UUID = bytes.fromhex("29819273b5bf4aefb78d62d1ef90bb2c")
TRANSIENTS_UUID = bytes.fromhex("0352811b9d5d42e1882d6af61a6b330c")

_DENOMINATORS = {1, 2, 4, 8, 16, 32}
_MAX_BEATS = 1_000_000


def parse_caf(data: bytes) -> FileResult:
    try:
        return _parse_caf(data)
    except ParseError:
        raise
    except (struct.error, ZeroDivisionError, OverflowError, ValueError) as e:
        raise ParseError(f"malformed CAF: {e}") from e


def _read_meta(payload: bytes) -> dict[str, str]:
    """Key/value pairs from the metadata UUID payload (after the UUID), keys lower-cased."""
    if len(payload) < 4:
        raise ParseError("truncated metadata")
    (count,) = struct.unpack(">I", payload[:4])
    pos = 4
    out: dict[str, str] = {}
    # Each pair needs at least two bytes, so a lying count cannot loop for long.
    for _ in range(min(count, len(payload) // 2)):
        pair: list[str] = []
        for _part in range(2):
            nul = payload.find(b"\0", pos)
            if nul < 0:
                return out  # unterminated: ignore the remainder
            pair.append(payload[pos:nul].decode("utf-8", errors="replace"))
            pos = nul + 1
        out.setdefault(pair[0].strip().lower(), pair[1].strip())
    return out


def _parse_caf(data: bytes) -> FileResult:
    if len(data) < 8 or data[:4] != b"caff":
        raise ParseError("not a CAF file")
    version, _flags = struct.unpack(">HH", data[4:8])
    if version != 1:
        raise ParseError(f"unsupported CAF version {version}")

    rate: float | None = None
    fmt = b""
    bytes_per_packet = frames_per_packet = 0
    valid_frames: int | None = None
    data_size: int | None = None
    meta: dict[str, str] | None = None
    transients = False

    pos = 8
    end = len(data)
    while pos < end:
        if end - pos < 12:
            raise ParseError("truncated chunk header")
        cid = data[pos : pos + 4]
        (size,) = struct.unpack(">q", data[pos + 4 : pos + 12])
        body_start = pos + 12
        if size == -1 and cid == b"data":
            size = end - body_start
        elif size < 0:
            raise ParseError(f"chunk {cid!r} has a negative size")
        if size > end - body_start:
            raise ParseError(f"chunk {cid!r} runs past end of file")

        if cid == b"desc":
            if size < 32:
                raise ParseError("truncated desc")
            rate, fmt, _flags, bytes_per_packet, frames_per_packet = struct.unpack(
                ">d4sIII", data[body_start : body_start + 24]
            )
        elif cid == b"pakt":
            if size < 16:
                raise ParseError("truncated pakt")
            (vf,) = struct.unpack(">q", data[body_start + 8 : body_start + 16])
            valid_frames = vf if vf > 0 else None
        elif cid == b"data":
            data_size = size
        elif cid == b"uuid" and size >= 16:
            uid = data[body_start : body_start + 16]
            if uid == META_UUID:
                meta = _read_meta(data[body_start + 16 : body_start + size])
            elif uid == TRANSIENTS_UUID:
                transients = True
        pos = body_start + size

    frames: int | None = valid_frames
    if frames is None and fmt == b"lpcm" and data_size is not None:
        if bytes_per_packet > 0 and frames_per_packet > 0 and data_size >= 4:
            frames = (data_size - 4) // bytes_per_packet * frames_per_packet
    if frames is not None and frames <= 0:
        frames = None
    if rate is None or not math.isfinite(rate) or rate <= 0:
        rate = None

    tagged = False
    beats = tempo = key = genre = category = None
    one_shot = False
    if meta is not None:
        beat_text = meta.get("beat count", "")
        try:
            b = int(beat_text) if beat_text.isascii() else -1
        except ValueError:
            b = -1
        if 0 <= b <= _MAX_BEATS:
            tagged = True
            beats = b
            one_shot = b == 0
            note = normalise_note(meta.get("key signature", ""))
            if note:
                scale = meta.get("key type", "").strip().lower()
                key = f"{note} {scale}" if scale in ("major", "minor") else note
            genre = meta.get("genre") or None
            category = meta.get("category") or None
            if b > 0 and frames and rate:
                den = 4
                _num, _, den_s = meta.get("time signature", "").partition("/")
                try:
                    parsed_den = int(den_s) if den_s.isascii() else 0
                except ValueError:
                    parsed_den = 0
                if parsed_den in _DENOMINATORS:
                    den = parsed_den
                tempo = b * 240 / den / (frames / rate)
                if not (math.isfinite(tempo) and 1 <= tempo <= 999):
                    tempo = None

    return FileResult(
        kind="caf",
        tagged=tagged,
        beats=beats,
        tempo=tempo,
        key=key,
        genre=genre,
        category=category,
        one_shot=one_shot,
        transients=transients,
    )
