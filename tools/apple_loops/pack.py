from __future__ import annotations

import lzma
import math
import unicodedata
import zipfile
import zlib
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal

from .aiff import parse_aiff
from .caf import parse_caf
from .model import FileResult, ParseError
from .wav import parse_wav

MAX_MEMBER_BYTES = 200 * 1024 * 1024
CHECKER_VERSION = 1

_EXTENSIONS = {
    ".aif": "aiff",
    ".aiff": "aiff",
    ".aifc": "aiff",
    ".caf": "caf",
    ".wav": "wav",
    ".rx2": "rex",
    ".rex": "rex",
}
_JUNK_NAMES = {".ds_store", "thumbs.db"}


def is_junk(name: str) -> bool:
    parts = PurePosixPath(name.replace("\\", "/")).parts
    if not parts:
        return False
    return "__MACOSX" in parts or parts[-1].startswith("._") or parts[-1].lower() in _JUNK_NAMES


def classify(name: str) -> str:
    return _EXTENSIONS.get(PurePosixPath(name.replace("\\", "/")).suffix.lower(), "other")


def _too_big(n: int) -> str:
    return f"file too large ({n} bytes, limit {MAX_MEMBER_BYTES})"


def iter_pack_files(path: Path) -> Iterator[tuple[str, bytes | None, str | None]]:
    """Yield (relative name, bytes or None, error or None). Never writes to disk.

    Raises zipfile.BadZipFile (or OSError) if the pack itself cannot be opened, for example a
    corrupt zip central directory. Problems with single members become per-file errors.
    """
    path = Path(path)
    if path.is_dir():
        entries = sorted(
            (p.relative_to(path).as_posix(), p) for p in path.rglob("*") if not p.is_symlink()
        )
        for name, p in entries:
            if not p.is_file() or is_junk(name):
                continue
            try:
                size = p.stat().st_size
                if size > MAX_MEMBER_BYTES:
                    yield name, None, _too_big(size)
                    continue
                with p.open("rb") as fh:
                    data = fh.read(MAX_MEMBER_BYTES + 1)  # the file may have grown since stat
                if len(data) > MAX_MEMBER_BYTES:
                    yield name, None, _too_big(len(data))
                else:
                    yield name, data, None
            except OSError as e:
                yield name, None, f"unreadable: {e.strerror or e}"
        return
    with zipfile.ZipFile(path) as zf:
        for info in zf.infolist():
            name = info.filename
            if info.is_dir() or is_junk(name):
                continue
            if info.file_size > MAX_MEMBER_BYTES:
                yield name, None, _too_big(info.file_size)
                continue
            try:
                with zf.open(info) as f:
                    data = f.read(MAX_MEMBER_BYTES + 1)  # do not trust the declared size
            except (
                zipfile.BadZipFile,
                zlib.error,
                lzma.LZMAError,
                EOFError,
                OSError,
                NotImplementedError,
                RuntimeError,
            ) as e:
                yield name, None, f"unreadable member: {e}"
                continue
            if len(data) > MAX_MEMBER_BYTES:
                yield name, None, _too_big(len(data))
            else:
                yield name, data, None


_PARSERS = {"aiff": parse_aiff, "caf": parse_caf, "wav": parse_wav}


def scan(path: Path) -> list[FileResult]:
    results: list[FileResult] = []
    for name, data, error in iter_pack_files(path):
        kind = classify(name)
        if error is not None or data is None:
            results.append(FileResult(kind=kind, error=error or "unreadable"))
            continue
        parser = _PARSERS.get(kind)
        if parser is None:
            results.append(FileResult(kind=kind))
            continue
        try:
            results.append(parser(data))
        except ParseError as e:
            results.append(FileResult(kind=kind, error=str(e)))
    return results


@dataclass(frozen=True)
class PackReport:
    files_scanned: int
    apple_files: int
    tagged: int
    tagged_share: int  # floor percent
    status: Literal["verified", "partly-tagged", "untagged"]
    tempo: dict | None  # {"min": int, "max": int}
    keys: list[str]
    genres: list[str]
    categories: list[str]
    one_shots: int
    with_transients: int
    wav: int
    acid_wav: int
    rex: int
    failed: int
    raw_scale_values: dict[str, int]
    raw_loop_type_values: dict[str, int]

    def to_json(self) -> dict:
        """Counts and ranges only: no file names or paths."""
        return {
            "checker_version": CHECKER_VERSION,
            "status": self.status,
            "files_scanned": self.files_scanned,
            "apple_files": self.apple_files,
            "tagged": self.tagged,
            "tagged_share": self.tagged_share,
            "tempo": dict(self.tempo) if self.tempo else None,
            "keys": list(self.keys),
            "genres": list(self.genres),
            "categories": list(self.categories),
            "one_shots": self.one_shots,
            "with_transients": self.with_transients,
            "wav": self.wav,
            "acid_wav": self.acid_wav,
            "rex": self.rex,
            "failed": self.failed,
            "raw_scale_values": dict(self.raw_scale_values),
            "raw_loop_type_values": dict(self.raw_loop_type_values),
        }


MAX_TAG_CHARS = 64


def _clean(values) -> list[str]:
    """Sorted unique tag strings: control characters removed, capped, empties dropped."""
    out = set()
    for v in values:
        if not v:
            continue
        t = "".join(c for c in v if unicodedata.category(c) != "Cc").strip()[:MAX_TAG_CHARS]
        t = t.strip()
        if t:
            out.add(t)
    return sorted(out)


def summarise(results: list[FileResult]) -> PackReport:
    apple = [r for r in results if r.kind in ("aiff", "caf")]
    tagged = sum(1 for r in apple if r.tagged and r.error is None)
    if apple and tagged * 10 >= len(apple) * 9:
        status = "verified"
    elif tagged:
        status = "partly-tagged"
    else:
        status = "untagged"
    tempos = [
        math.floor(r.tempo + 0.5)
        for r in results
        if r.tempo is not None and math.isfinite(r.tempo) and (r.beats or 0) > 0
    ]
    return PackReport(
        files_scanned=len(results),
        apple_files=len(apple),
        tagged=tagged,
        tagged_share=tagged * 100 // len(apple) if apple else 0,
        status=status,
        tempo={"min": min(tempos), "max": max(tempos)} if tempos else None,
        keys=_clean(r.key for r in results),
        genres=_clean(r.genre for r in results),
        categories=_clean(r.category for r in results),
        one_shots=sum(1 for r in results if r.one_shot),
        with_transients=sum(1 for r in results if r.transients),
        wav=sum(1 for r in results if r.kind == "wav"),
        acid_wav=sum(1 for r in results if r.kind == "wav" and r.acid),
        rex=sum(1 for r in results if r.kind == "rex"),
        failed=sum(1 for r in results if r.error is not None),
        raw_scale_values=dict(
            sorted(Counter(str(r.raw_scale) for r in results if r.raw_scale is not None).items())
        ),
        raw_loop_type_values=dict(
            sorted(
                Counter(
                    str(r.raw_loop_type) for r in results if r.raw_loop_type is not None
                ).items()
            )
        ),
    )
