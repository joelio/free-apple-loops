"""The page's colour tokens meet WCAG AA, and it never uses innerHTML."""

import re
from pathlib import Path

import pytest

PAGE = Path(__file__).resolve().parent.parent / "index.html"

AA_TEXT = 4.5
AA_NON_TEXT = 3.0

TEXT_PAIRS = [
    ("text", "bg"),
    ("text", "surface"),
    ("muted", "bg"),
    ("muted", "surface"),
    ("accent-text", "bg"),
    ("on-accent", "accent"),
    ("ok", "bg"),
    ("warn", "bg"),
]

TOKENS = [
    "bg",
    "surface",
    "border",
    "text",
    "muted",
    "accent",
    "on-accent",
    "accent-text",
    "ok",
    "warn",
    "bar-track",
    "bar-fill",
]


def page_text() -> str:
    return PAGE.read_text(encoding="utf-8")


def root_tokens(html: str) -> dict[str, str]:
    root = re.search(r":root\s*\{(.*?)\}", html, re.S)
    assert root, "no :root block in index.html"
    return {
        name: value.lower()
        for name, value in re.findall(r"--([a-z-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;", root.group(1))
    }


def channel(c8: int) -> float:
    c = c8 / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_colour: str) -> float:
    r, g, b = (int(hex_colour[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_contrast_formula_matches_known_values():
    assert contrast("#000000", "#ffffff") == pytest.approx(21.0)
    assert contrast("#777777", "#ffffff") == pytest.approx(4.48, abs=0.01)
    assert contrast("#ffffff", "#ffffff") == pytest.approx(1.0)


def test_all_tokens_are_six_digit_hex():
    tokens = root_tokens(page_text())
    missing = [t for t in TOKENS if t not in tokens]
    assert not missing, f"missing tokens in :root: {missing}"


@pytest.mark.parametrize(("fg", "bg"), TEXT_PAIRS)
def test_text_pairs_meet_aa(fg, bg):
    tokens = root_tokens(page_text())
    ratio = contrast(tokens[fg], tokens[bg])
    assert ratio >= AA_TEXT, f"--{fg} on --{bg} is {ratio:.2f}:1"


def test_border_meets_non_text_contrast():
    tokens = root_tokens(page_text())
    ratio = contrast(tokens["border"], tokens["bg"])
    assert ratio >= AA_NON_TEXT, f"--border on --bg is {ratio:.2f}:1"


def test_no_inner_html_with_data():
    assert "innerHTML" not in page_text()
