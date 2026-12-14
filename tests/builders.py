"""Tiny byte-built fixtures. No audio from any real pack is ever used."""

from __future__ import annotations

import math
import struct

CAF_META_UUID = bytes.fromhex("29819273b5bf4aefb78d62d1ef90bb2c")
CAF_TRANSIENTS_UUID = bytes.fromhex("0352811b9d5d42e1882d6af61a6b330c")


def _ext80(x: float) -> bytes:
    """Encode a float as an 80-bit IEEE extended value (big-endian)."""
    if x == 0:
        return b"\0" * 10
    sign = 0x8000 if x < 0 else 0
    m, e = math.frexp(abs(x))  # abs(x) = m * 2**e, 0.5 <= m < 1
    mant = int(m * (1 << 64))
    return struct.pack(">HQ", sign | (e - 1 + 16383), mant)


def chunk(cid: bytes, body: bytes) -> bytes:
    """An AIFF chunk, padded to even length."""
    out = cid + struct.pack(">I", len(body)) + body
    return out + b"\0" if len(body) & 1 else out


def _field(s: str, n: int = 50) -> bytes:
    return s.encode("utf-8")[: n - 1].ljust(n, b"\0")


def aiff(
    *,
    frames=4410,
    rate=44100.0,
    basc: dict | None = None,
    cate: dict | None = None,
    trns: int | None = None,
    aifc=False,
    extra_chunks: list[tuple[bytes, bytes]] = (),
) -> bytes:
    comm = struct.pack(">hIh", 1, frames, 16) + _ext80(rate)
    parts = [chunk(b"COMM", comm)]
    for cid, body in extra_chunks:
        parts.append(chunk(cid, body))
    if basc is not None:
        v = dict(beats=8, root=48, scale=1, num=4, den=4, loop_type=1) | basc
        body = struct.pack(
            ">IIHHHHH", 1, v["beats"], v["root"], v["scale"], v["num"], v["den"], v["loop_type"]
        )
        parts.append(chunk(b"basc", body.ljust(84, b"\0")))
    if cate is not None:
        descs = cate.get("descriptors", [])
        body = struct.pack(">I", 1)
        for k in ("instrument", "category", "genre", "substyle"):
            body += _field(cate.get(k, ""))
        body = body.ljust(220, b"\0") + struct.pack(">h", len(descs))
        body += b"".join(_field(d) for d in descs)
        parts.append(chunk(b"cate", body))
    if trns is not None:
        parts.append(chunk(b"trns", struct.pack(">I", trns)))
    parts.append(chunk(b"SSND", struct.pack(">II", 0, 0) + b"\0" * (frames * 2)))
    payload = (b"AIFC" if aifc else b"AIFF") + b"".join(parts)
    return b"FORM" + struct.pack(">I", len(payload)) + payload


def caf(
    *,
    rate=44100.0,
    frames=4410,
    meta: dict[str, str] | None = None,
    data_size_minus_one=False,
    pakt_valid_frames: int | None = None,
    aac=False,
    transients=False,
    extra_chunks: list[tuple[bytes, int, bytes]] = (),
) -> bytes:
    """extra_chunks are (type, declared_size, body) written before data, size as given."""

    def ch(t: bytes, body: bytes) -> bytes:
        return t + struct.pack(">q", len(body)) + body

    out = b"caff" + struct.pack(">HH", 1, 0)
    if aac:
        desc = struct.pack(">d4sIIIII", rate, b"aac ", 0, 0, 1024, 2, 0)
    else:
        desc = struct.pack(">d4sIIIII", rate, b"lpcm", 0, 2, 1, 1, 16)
    out += ch(b"desc", desc)
    for t, size, body in extra_chunks:
        out += t + struct.pack(">q", size) + body
    if transients:
        out += ch(b"uuid", CAF_TRANSIENTS_UUID + struct.pack(">I", 0))
    if pakt_valid_frames is not None:
        out += ch(b"pakt", struct.pack(">qqii", 0, pakt_valid_frames, 0, 0))
    if meta is not None:
        body = CAF_META_UUID + struct.pack(">I", len(meta))
        for k, val in meta.items():
            body += k.encode() + b"\0" + val.encode() + b"\0"
        out += ch(b"uuid", body)
    audio = struct.pack(">I", 0) + b"\0" * (frames * 2)
    if data_size_minus_one:
        out += b"data" + struct.pack(">q", -1) + audio
    else:
        out += ch(b"data", audio)
    return out


def wav(*, acid: dict | None = None) -> bytes:
    fmt = struct.pack("<HHIIHH", 1, 1, 44100, 88200, 2, 16)
    parts = b"fmt " + struct.pack("<I", len(fmt)) + fmt
    if acid is not None:
        v = dict(flags=0, root=60, beats=8, den=4, num=4, tempo=120.0) | acid
        body = struct.pack(
            "<IHHfIHHf", v["flags"], v["root"], 0, 0.0, v["beats"], v["den"], v["num"], v["tempo"]
        )
        parts += b"acid" + struct.pack("<I", len(body)) + body
    audio = b"\0" * 8820
    parts += b"data" + struct.pack("<I", len(audio)) + audio
    return b"RIFF" + struct.pack("<I", 4 + len(parts)) + b"WAVE" + parts
