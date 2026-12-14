from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


class ParseError(Exception):
    """A file could not be parsed. The only exception parsers raise."""


@dataclass(frozen=True)
class FileResult:
    kind: Literal["aiff", "caf", "wav", "rex", "other"]
    tagged: bool = False
    beats: int | None = None
    tempo: float | None = None  # BPM, only when beats > 0 and duration known
    key: str | None = None  # "E minor" | "C major" | "C" (scale unknown)
    genre: str | None = None
    category: str | None = None
    one_shot: bool = False  # tagged and beats == 0
    acid: bool = False  # WAV with an acid chunk
    transients: bool = False  # trns chunk (AIFF) or transient UUID (CAF) present
    raw_scale: int | None = None  # AIFF basc scale, unmapped
    raw_loop_type: int | None = None  # AIFF basc loop type, unmapped
    error: str | None = None


NOTES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

_FLATS = {"DB": "C#", "EB": "D#", "GB": "F#", "AB": "G#", "BB": "A#"}


def note_from_midi(n: int) -> str | None:
    """Note name for a MIDI note number; None for 0 (not set)."""
    if n == 0:
        return None
    return NOTES[n % 12]


def normalise_note(s: str) -> str | None:
    """Normalise a note name: "Db" -> "C#", "e" -> "E". Junk gives None."""
    t = s.strip().replace("♯", "#").replace("♭", "b").upper()
    if t in _FLATS:
        return _FLATS[t]
    return t if t in NOTES else None
