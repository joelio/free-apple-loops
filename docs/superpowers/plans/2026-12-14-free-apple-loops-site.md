# Free Apple Loops site and checker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the repo's tooling, data format, checker, "Studio dark" page and link check, so seeding research can start adding packs.

**Architecture:** `loops.yaml` is the source of truth. A pre-commit hook turns it into `loops.json`, and one static `index.html` fetches that file and filters it in the browser. A standard-library Python checker reads Apple Loops tags from AIFF and CAF files and writes count-only reports to `checks/<id>.json`, and CI checks the entries against those reports. The page's pure logic lives in `site/filters.js`, an ES module imported by `index.html`. That way it can be tested with `deno test` with no npm. This is the one departure from "inline JS", and it's the builder's call.

**Tech Stack:**

- Python 3.12+: standard library for the checker and link check, PyYAML for the data tools only
- pytest
- Deno, for the JS tests only
- pre-commit
- GitHub Actions

**Spec:** `docs/superpowers/specs/2026-12-14-free-apple-loops-design.md`

## Global Constraints

- **Link only.** Never host or mirror loops. No audio file from any pack is ever committed, and that includes test fixtures.
- **Python:** `requires-python = ">=3.12"`. The checker (`tools/apple_loops/`, `tools/check_apple_loops.py`) and `tools/link_check.py` use the standard library only. `aifc` is gone in 3.13, so parse with `struct`.
- **No npm and no Node.** The owner's Homebrew Node is broken. Page JS uses no libraries, and its tests run with Deno.
- **The page:**
  - one `index.html` plus `site/filters.js`
  - no web fonts, no trackers, no third-party requests
  - always dark, and every text/background pair meets WCAG AA (4.5:1)
- **Copy:**
  - British English throughout (licence, colour, catalogue).
  - Strapline: "Free packs that really are tagged, so they follow your tempo and key in Logic."
  - Footer must include "Not affiliated with Apple. Apple Loops and Logic Pro are trademarks of Apple Inc."
- **No Apple look:** no Apple logos or icons, and nothing styled to copy Logic's real interface.
- **Tempo bar scale:** 60–180 BPM.
- **Verified:** at least 90% of a pack's AIFF/AIFC/CAF files are tagged, compared with integer arithmetic: `tagged * 10 >= apple_files * 9`. Some but fewer tagged means `partly-tagged`. None tagged means `untagged`, which is never listed.
- **Reports (`checks/*.json`):** hold counts and ranges only. Never file names, paths or audio.
- **Run commands from the repo root:**
  - modules: `python3 -m tools.<name>`
  - tests: `pytest`
  - JS tests: `deno test site/`
- **Pins:** pre-commit hook revs come from `pre-commit autoupdate`, never typed from memory. GitHub Actions are pinned to full commit SHAs, with the tag in a trailing comment.
- **Do not create the GitHub repo, push, or enable Pages.** The owner must OK each of these.

## Review Focus

1. **Hostile or odd audio files:** a chunk size bigger than the file, a zero-size chunk, a CAF `data` chunk with size `-1` (meaning "to end of file", which Apple's real loops use), or truncation at any byte. Expected: `ParseError` or a result, never another exception and never an infinite loop. Tested in Tasks 2 and 3.
2. **Mac-made zips:** `__MACOSX/` folders and `._name.aif` AppleDouble files. Expected: skipped as junk, so they don't count as failed AIFFs and pull a pack below 90%. Tested in Task 4.
3. **Entries with `unknown` fields:**
   - Expected: the page shows "—" with no tempo bar.
   - Tempos outside 60–180 are clamped on the bar, not drawn outside it.
   - A pack with unknown genres never matches a genre filter, but still shows when no genre is chosen.

   Tested in Task 7.
4. **Untrusted text from pull requests:** pack names and publishers are rendered with `textContent` only, and the schema accepts only `https://` URLs. Tested in Tasks 6 and 8.
5. **Junk in a shared URL:** an unknown genre, a bad sort key or a garbage key. Expected: ignored, so the page shows defaults rather than an empty or broken list. Tested in Task 7.

---

## File structure

```text
.gitignore                      ignore .superpowers/, __pycache__, .pytest_cache, *.egg-info
.pre-commit-config.yaml         all hooks
.yamllint.yaml                  yamllint config (truthy check-keys: false for GH `on:`)
.pymarkdown.json                disable md013 (line length)
pyproject.toml                  project metadata, ruff + pytest config (pythonpath = ["."])
.github/workflows/ci.yml        pre-commit on push / PR
.github/workflows/link-check.yml weekly link check → "Dead links" issue
tools/__init__.py
tools/apple_loops/__init__.py
tools/apple_loops/model.py      FileResult, ParseError, pitch helpers
tools/apple_loops/aiff.py       parse_aiff
tools/apple_loops/caf.py        parse_caf
tools/apple_loops/wav.py        parse_wav (ACID detection only)
tools/apple_loops/pack.py       iter_pack_files, classify, summarise → PackReport
tools/check_apple_loops.py      CLI
tools/build_json.py             loops.yaml → loops.json (+ --check)
tools/check_reports.py          entries ↔ checks/*.json consistency
tools/link_check.py             link checker
schema/loops.schema.json
loops.yaml / loops.json
checks/.gitkeep
site/filters.js                 pure page logic
site/filters_test.js            deno tests
index.html                      markup, CSS, rendering
tests/builders.py               byte-level fixture builders
tests/test_aiff.py tests/test_caf.py tests/test_wav.py tests/test_pack.py
tests/test_cli.py tests/test_data_tools.py tests/test_page_contrast.py tests/test_link_check.py
docs/notes/2026-12-14-logic-library-run.md
CONTRIBUTING.md README.md
```

---

### Task 1: Scaffolding, pre-commit and CI

**Files:**

- Create: `pyproject.toml`, `.pre-commit-config.yaml`, `.yamllint.yaml`, `.pymarkdown.json`, `.github/workflows/ci.yml`, `tools/__init__.py`, `README.md`
- Modify: `.gitignore`

**Interfaces:**

- Produces: `pre-commit run --all-files` as the single gate. Later tasks add local hooks to `.pre-commit-config.yaml`.

- [ ] **Step 1: Write `pyproject.toml`**
  - `[project] name = "free-apple-loops"`, `requires-python = ">=3.12"`, no runtime dependencies
  - `[tool.ruff] target-version = "py312"`, `line-length = 100`
  - `[tool.ruff.lint] select = ["E","F","W","I","B","UP","S"]`, with `S101` ignored under `tests/`
  - `[tool.pytest.ini_options] pythonpath = ["."]`, `testpaths = ["tests"]`

- [ ] **Step 2: Write `.pre-commit-config.yaml`**
  - pre-commit-hooks: `check-yaml`, `check-json`, `end-of-file-fixer`, `trailing-whitespace`, `check-added-large-files` (`--maxkb=500`, so audio can't sneak in)
  - yamllint, ruff (`ruff-check --fix`, `ruff-format`), pymarkdown (`scan`), gitleaks (`gitleaks`)
  - `check-jsonschema`'s `check-github-workflows` hook
  - Then run `pre-commit autoupdate` to pin the revs.

- [ ] **Step 3: Write the config files**
  - `.yamllint.yaml`: extends default, `truthy: {check-keys: false}`, `line-length: {max: 120}`, `document-start: disable`
  - `.pymarkdown.json`: disables `md013`
  - `.gitignore`: add the entries listed in the file structure
  - `README.md`: two-line description plus a link to `CONTRIBUTING.md` (which Task 10 creates)

- [ ] **Step 4: Write `.github/workflows/ci.yml`**
  - triggers: `push`, `pull_request`
  - `permissions: contents: read`
  - steps:
    - `actions/checkout`
    - `actions/setup-python` (3.12)
    - `denoland/setup-deno` (v2.x)
    - `pip install pre-commit`
    - `pre-commit run --all-files --show-diff-on-failure`
  - Resolve each action's SHA with `gh api repos/<owner>/<repo>/git/ref/tags/<tag> --jq .object.sha` (dereference annotated tags), and keep `# vX.Y.Z` as a trailing comment.

- [ ] **Step 5: Run the gate**

  Run: `pre-commit install && pre-commit run --all-files`
  Expected: every hook passes. Fix any lint in the existing docs rather than disabling rules beyond md013.

- [ ] **Step 6: Commit**

  ```bash
  git add -A && git commit -m "chore: scaffolding, pre-commit and CI"
  ```

---

### Task 2: Fixture builders, the model and the AIFF parser

**Files:**

- Create: `tools/apple_loops/__init__.py`, `tools/apple_loops/model.py`, `tools/apple_loops/aiff.py`, `tests/builders.py`, `tests/test_aiff.py`
- Modify: `.pre-commit-config.yaml`, adding a local `pytest` hook:
  - `language: python`
  - `additional_dependencies: [pytest, pyyaml]`
  - `pass_filenames: false`
  - `types: [python]`

**Interfaces:**

- Produces, in `model.py`:

  ```python
  class ParseError(Exception): ...

  @dataclass(frozen=True)
  class FileResult:
      kind: Literal["aiff", "caf", "wav", "rex", "other"]
      tagged: bool = False
      beats: int | None = None
      tempo: float | None = None          # BPM, only when beats > 0 and duration known
      key: str | None = None              # "E minor" | "C major" | "C" (scale unknown)
      genre: str | None = None
      category: str | None = None
      one_shot: bool = False              # tagged and beats == 0
      acid: bool = False                  # WAV with an acid chunk
      transients: bool = False            # trns chunk (AIFF) or transient UUID (CAF) present
      raw_scale: int | None = None        # AIFF basc scale, unmapped
      raw_loop_type: int | None = None    # AIFF basc loop type, unmapped
      error: str | None = None

  NOTES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
  def note_from_midi(n: int) -> str | None   # None for 0 (not set); else NOTES[n % 12]
  def normalise_note(s: str) -> str | None   # "Db" -> "C#", "e" -> "E", junk -> None
  ```

- Produces: `aiff.parse_aiff(data: bytes) -> FileResult`, which raises only `ParseError`.
- Produces, in `tests/builders.py`:

  ```python
  def aiff(*, frames=4410, rate=44100.0, basc: dict | None = None, cate: dict | None = None,
           trns: int | None = None, aifc=False, extra_chunks: list[tuple[bytes, bytes]] = ()) -> bytes
  # basc keys: beats, root, scale, num, den, loop_type (defaults 8, 48, 1, 4, 4, 1)
  # cate keys: instrument, category, genre, substyle, descriptors: list[str]
  def caf(*, rate=44100.0, frames=4410, meta: dict[str, str] | None = None,
          data_size_minus_one=False, pakt_valid_frames: int | None = None) -> bytes
  def wav(*, acid: dict | None = None) -> bytes
  def chunk(cid: bytes, body: bytes) -> bytes   # AIFF chunk, even-padded
  ```

  Use the spec's layouts. COMM's sample rate is an 80-bit IEEE extended float, so write a small `_ext80(x: float) -> bytes` encoder in the builders.

- [ ] **Step 1: Write the failing tests in `tests/test_aiff.py`**

  ```python
  def test_tagged_aiff_reads_basc():
      r = parse_aiff(aiff(frames=441000, basc=dict(beats=16, root=57)))  # 10 s, A
      assert r.kind == "aiff" and r.tagged and r.beats == 16
      assert r.tempo == pytest.approx(96.0)            # 16 * 60 / 10
      assert r.key == "A" and r.raw_scale == 1         # AIFF scale is never mapped
  def test_plain_aiff_is_not_tagged():                 # no basc
  def test_cate_gives_genre_and_category():            # genre="Hip Hop", category="Keyboards"
  def test_basc_with_trns_and_cate_all_parse():       # transients True
  def test_one_shot_is_tagged_with_no_tempo():         # beats=0 -> tagged, one_shot, tempo None
  def test_root_zero_means_no_key():
  def test_aifc_form_type_accepted():
  def test_bad_time_signature_is_not_tagged():         # den=0 or num=0 -> tagged False
  def test_odd_length_chunk_padding_is_skipped():      # odd-size extra chunk before basc
  def test_truncated_basc_raises_parse_error():
  def test_chunk_size_past_end_raises_parse_error():
  def test_zero_size_chunk_does_not_loop():            # must terminate
  def test_every_truncation_only_raises_parse_error():
      good = aiff(basc={}, cate=dict(genre="House"), trns=3)
      for n in range(len(good)):
          try: parse_aiff(good[:n])
          except ParseError: pass
  def test_not_an_aiff_raises_parse_error():           # b"RIFF...."
  ```

- [ ] **Step 2: Run them and check they fail**

  Run: `pytest tests/test_aiff.py -q`
  Expected: errors on import (`tools.apple_loops.aiff` doesn't exist yet).

- [ ] **Step 3: Implement `model.py` and `parse_aiff`**
  - Walk the chunks after `FORM`/size/`AIFF|AIFC`, always bounds-checking against `len(data)`.
  - Read `COMM` for frames (u32 at offset 2) and sample rate (80-bit at offset 8). Decode the 80-bit value by hand.
  - **Tagged** means `basc` is present and at least 18 bytes long, with `1 <= num <= 32` and `den in {1, 2, 4, 8, 16, 32}`.
  - Tempo: `beats * 60 / (frames / rate)`, only when beats > 0, frames > 0 and rate > 0.
  - `cate`: decode the NUL-terminated 50-byte fields as UTF-8 with `errors="replace"`.

- [ ] **Step 4: Run the tests and check they pass**

  Run: `pytest tests/test_aiff.py -q`
  Expected: all pass.

- [ ] **Step 5: Commit**

  ```bash
  git add tools tests .pre-commit-config.yaml && git commit -m "feat: AIFF Apple Loops parser"
  ```

---

### Task 3: The CAF parser

**Files:**

- Create: `tools/apple_loops/caf.py`, `tests/test_caf.py`
- Modify: `tests/builders.py`, only if `caf()` needs more options

**Interfaces:**

- Consumes: `FileResult`, `ParseError`, `normalise_note` from Task 2.
- Produces: `caf.parse_caf(data: bytes) -> FileResult`, which raises only `ParseError`.
- Metadata UUID: `29819273b5bf4aefb78d62d1ef90bb2c`. Payload: u32 count, then count pairs of NUL-terminated UTF-8 key and value strings. Keys are compared case-insensitively.

- [ ] **Step 1: Write the failing tests**

  ```python
  def test_caf_meta_gives_key_with_scale():
      r = parse_caf(caf(frames=441000, meta={"beat count": "16", "key signature": "E",
                        "key type": "minor", "time signature": "4/4", "genre": "Hip Hop",
                        "category": "Horn/Wind"}))
      assert r.tagged and r.beats == 16 and r.key == "E minor"
      assert r.tempo == pytest.approx(96.0) and r.genre == "Hip Hop"
  def test_caf_key_without_type_is_note_only():
  def test_caf_flat_key_normalised():                  # "Db" + major -> "C# major"
  def test_caf_keys_case_insensitive():                # "Beat Count"
  def test_caf_without_meta_uuid_is_not_tagged():
  def test_caf_beat_count_missing_is_not_tagged():
  def test_caf_data_chunk_size_minus_one_reads_to_end():  # data_size_minus_one=True
  def test_caf_aac_uses_pakt_valid_frames():           # pakt_valid_frames=441000, beats 16 -> 96.0
  def test_caf_tempo_uses_time_signature_denominator(): # "6/8", beats 12, 10 s -> 12*240/8/10 = 36.0
  def test_caf_every_truncation_only_raises_parse_error():
  def test_caf_negative_size_not_on_data_raises():
  ```

- [ ] **Step 2: Run them and check they fail**

  Run: `pytest tests/test_caf.py -q`
  Expected: errors on import.

- [ ] **Step 3: Implement `parse_caf`**
  - Header is `caff`, u16 version 1, u16 flags. Then chunks: 4-byte type and i64 size.
  - A size of `-1` is allowed only for `data`, and runs to the end of the file. Any other negative size, or a size past the end, raises `ParseError`.
  - `desc` gives the sample rate (f64), bytes per packet and frames per packet. Find frames by trying these in order:
    1. `pakt`'s `numberValidFrames` (i64 at offset 8)
    2. for PCM, `(data_size - 4) / bytes_per_packet * frames_per_packet`
    3. otherwise unknown, so no tempo
  - Tempo: `beats * 240 / den / (frames / rate)`.

- [ ] **Step 4: Run the tests and check they pass**

  Run: `pytest tests/test_caf.py -q`
  Expected: all pass.

- [ ] **Step 5: Commit**

  ```bash
  git add tools tests && git commit -m "feat: CAF Apple Loops parser"
  ```

---

### Task 4: WAV detection, pack scanning and the summary

**Files:**

- Create: `tools/apple_loops/wav.py`, `tools/apple_loops/pack.py`, `tests/test_wav.py`, `tests/test_pack.py`

**Interfaces:**

- Consumes: `parse_aiff`, `parse_caf`, `FileResult`.
- Produces:

  ```python
  # wav.py
  def parse_wav(data: bytes) -> FileResult      # kind="wav", acid=True if an acid chunk exists; never tagged

  # pack.py
  MAX_MEMBER_BYTES = 200 * 1024 * 1024
  def is_junk(name: str) -> bool                # __MACOSX/, ._*, .DS_Store, Thumbs.db
  def classify(name: str) -> str                # by lowercased extension: .aif/.aiff/.aifc -> "aiff",
                                                # .caf -> "caf", .wav -> "wav", .rx2/.rex -> "rex", else "other"
  def iter_pack_files(path: Path) -> Iterator[tuple[str, bytes | None, str | None]]
      # (relative name, bytes or None, error or None); folder (recursive, sorted) or .zip (read in memory,
      # members over MAX_MEMBER_BYTES yield an error instead of bytes); junk skipped; never extracts to disk
  def scan(path: Path) -> list[FileResult]      # parse errors become FileResult(kind=..., error=str)

  @dataclass(frozen=True)
  class PackReport:
      files_scanned: int; apple_files: int; tagged: int; tagged_share: int   # floor percent
      status: Literal["verified", "partly-tagged", "untagged"]
      tempo: dict | None            # {"min": int, "max": int}, rounded BPM, beats > 0 files only
      keys: list[str]               # sorted unique FileResult.key values
      genres: list[str]; categories: list[str]
      one_shots: int; with_transients: int; wav: int; acid_wav: int; rex: int; failed: int
      raw_scale_values: dict[str, int]; raw_loop_type_values: dict[str, int]   # value -> count
      def to_json(self) -> dict     # includes "checker_version": 1; no names or paths
  def summarise(results: list[FileResult]) -> PackReport
  ```

- [ ] **Step 1: Write the failing tests**

  ```python
  def test_wav_with_acid_is_flagged_not_tagged():
  def test_plain_wav_not_acid():
  def test_classify_is_case_insensitive():             # "LOOP.AIF" -> "aiff", "x.CAF" -> "caf"
  def test_appledouble_and_macosx_are_junk():          # "__MACOSX/a/._x.aif", "._x.aif", ".DS_Store"
  def test_zip_with_macosx_junk_still_verified(tmp_path):
      # 10 tagged AIFFs + 10 AppleDouble twins under __MACOSX -> verified, apple_files == 10, failed == 0
  def test_ninety_percent_boundary():                  # 9 of 10 -> verified; 8 of 10 -> partly-tagged, share 80
  def test_share_is_floored():                         # 179 of 200 -> 89 and partly-tagged
  def test_wav_copies_do_not_lower_share(tmp_path):    # 5 tagged AIFF + 5 WAV -> verified, wav == 5
  def test_no_tagged_files_is_untagged():
  def test_tempo_range_ignores_one_shots():
  def test_failed_file_counts_and_does_not_crash(tmp_path):   # a truncated .aif in the folder
  def test_report_json_has_no_names(tmp_path):         # json.dumps(report.to_json()) has no file names
  def test_oversized_zip_member_is_an_error(monkeypatch, tmp_path):  # monkeypatch MAX_MEMBER_BYTES small
  def test_folder_and_zip_give_same_report(tmp_path):
  ```

- [ ] **Step 2: Run them and check they fail**

  Run: `pytest tests/test_wav.py tests/test_pack.py -q`
  Expected: errors on import.

- [ ] **Step 3: Implement `wav.py` and `pack.py`**
  - Status uses integer arithmetic, as in Global Constraints.
  - `tempo` rounds each file's tempo to the nearest integer before taking the min and max.
  - Failed files count in `files_scanned`, and in `apple_files` when their extension is AIFF or CAF. A broken AIFF is still meant to be an Apple Loop, so it counts against the share.

- [ ] **Step 4: Run the tests and check they pass**

  Run: `pytest -q`
  Expected: all pass.

- [ ] **Step 5: Commit**

  ```bash
  git add tools tests && git commit -m "feat: pack scanning and summary"
  ```

---

### Task 5: The checker CLI and the local run over Logic's library

**Files:**

- Create: `tools/check_apple_loops.py`, `tests/test_cli.py`, `checks/.gitkeep`, `docs/notes/2026-12-14-logic-library-run.md`

**Interfaces:**

- Consumes: `scan`, `summarise`, `PackReport.to_json`.
- Produces: `python3 -m tools.check_apple_loops PATH [--json] [--write-report ID] [--each]`, with `main(argv: list[str]) -> int`.
  - Default output is a human summary: the counts, then the share and status, then the YAML lines to paste (`loops`, `tempo`, `keys`, `status`, `tagged_share`).
  - `--json` prints `to_json()`.
  - `--write-report ID` writes `checks/ID.json`, resolved from the repo root, with `indent=2`, sorted keys and a trailing newline. `ID` must match `^[a-z0-9]+(-[a-z0-9]+)*$`, or the CLI exits 2.
  - `--each` treats every direct subfolder of PATH as a pack and prints one table row per pack: name, files, apple files, tagged, share, status, tempo, failed.
  - Exit codes: 0 when the run completes; 2 when PATH doesn't exist or isn't a folder or `.zip`.

- [ ] **Step 1: Write the failing tests**

  ```python
  def test_json_output(tmp_path, capsys):              # folder of 2 tagged AIFFs -> json status "verified"
  def test_write_report_creates_checks_file(tmp_path, monkeypatch):  # monkeypatch repo root to tmp_path
  def test_bad_report_id_exits_2():                    # "../evil", "Has Caps"
  def test_missing_path_exits_2():
  def test_each_prints_a_row_per_subfolder(tmp_path, capsys):
  ```

- [ ] **Step 2: Run them and check they fail**

  Run: `pytest tests/test_cli.py -q`
  Expected: errors on import.

- [ ] **Step 3: Implement `tools/check_apple_loops.py`**

  Use `argparse`. Hold the repo root in a module constant, `REPO_ROOT = Path(__file__).resolve().parent.parent`, so the test can patch it.

- [ ] **Step 4: Run the tests and check they pass**

  Run: `pytest -q`
  Expected: all pass.

- [ ] **Step 5: Run the checker over the installed Logic library**

  This only reads the files. Nothing is copied.

  Run: `python3 -m tools.check_apple_loops --each "/Library/Audio/Apple Loops/Apple"`
  Expected: 48 rows and `failed` 0 on every row.

  If any file fails:
  1. Inspect its chunk layout with a throwaway script in the scratchpad.
  2. Reproduce the structure in `tests/builders.py` as a new synthetic test, which must fail first.
  3. Fix the parser, then rerun.

  Never copy Apple's bytes into a test.

- [ ] **Step 6: Write `docs/notes/2026-12-14-logic-library-run.md`**
  - The `--each` table.
  - Each pack's distribution of `key type` values from the CAF files' text tags, with any oddities.
  - A one-line verdict on whether Logic's loops are uniformly tagged.
  - That Logic's library is all CAF, so it can't settle the AIFF `basc` scale and loop-type open item.

  Don't write any `checks/*.json` yet; seeding does that alongside the entries.

- [ ] **Step 7: Commit**

  ```bash
  git add tools tests checks docs/notes && git commit -m "feat: checker CLI; notes from a run over Logic's loop library"
  ```

---

### Task 6: Data, schema, JSON build and report consistency

**Files:**

- Create: `schema/loops.schema.json`, `loops.yaml`, `loops.json`, `tools/build_json.py`, `tools/check_reports.py`, `tests/test_data_tools.py`
- Modify: `.pre-commit-config.yaml`, adding:
  - a `check-jsonschema` hook on `^loops\.yaml$` with `--schemafile schema/loops.schema.json`
  - local hook `build-json`: `python3 -m tools.build_json --check`, language python, `additional_dependencies: [pyyaml]`, files `^(loops\.(yaml|json))$`
  - local hook `check-reports`: `python3 -m tools.check_reports`, language python, pyyaml, files `^(loops\.yaml|checks/.*)$`

**Interfaces:**

- **Entry shape (YAML):** `loops.yaml` is `{packs: [...]}`, starting as `packs: []`. Each pack:

  ```yaml
  id: sample-co-dusty-keys-vol-1     # ^[a-z0-9]+(-[a-z0-9]+)*$, unique; matches checks/<id>.json
  name: Dusty Keys Vol. 1
  publisher: Sample Co.
  url: https://…                     # ^https://, format uri
  licence: Royalty-free; no redistribution
  email_required: true
  source: publisher                  # publisher | logic
  loops: 48                          # integer >= 1, or "unknown"
  tempo: {min: 85, max: 95}          # integers 20..999, min <= max is checked in check_reports; or "unknown"
  keys: [A, D minor]                 # array of ^[A-G]#?( major| minor)?$, or "unknown"
  genres: [lo-fi, keys]              # non-empty strings, or "unknown"
  status: unchecked                  # unchecked | partly-tagged | verified
  tagged_share: 100                  # 0..100; required when status != unchecked, forbidden otherwise
  checked: 2026-12-14                # date
  ```

  No `additionalProperties`. The schema is JSON Schema 2020-12.
- **JSON shape (`loops.json`):** `{"updated": "<max checked date or null>", "packs": [...]}`, with the same pack objects, dates as ISO strings, `indent=2`, `ensure_ascii=False` and a trailing newline.
- `build_json.build(yaml_text: str) -> str` and `main(argv) -> int`. `--check` exits 1 with "loops.json is out of date; run python3 -m tools.build_json" when the file differs.
- `check_reports.problems(packs: list[dict], checks_dir: Path) -> list[str]` and `main(argv) -> int`. Its rules:
  - ids are unique
  - `tempo.min <= tempo.max`
  - every `verified` or `partly-tagged` pack has `checks/<id>.json`
  - that report's `status`, `tagged_share` and `tempo` equal the entry's, `tagged` equals `loops`, and `keys` equal the entry's

- [ ] **Step 1: Write the failing tests**

  ```python
  def test_build_converts_dates_and_sets_updated():
  def test_build_empty_list():                         # {"updated": null, "packs": []}
  def test_check_flags_stale_json(tmp_path):
  def test_schema_rejects_http_and_javascript_urls(tmp_path):  # check-jsonschema CLI on a tmp YAML
  def test_schema_rejects_share_on_unchecked():
  def test_verified_without_report_is_a_problem(tmp_path):
  def test_report_mismatch_is_a_problem(tmp_path):     # report tagged 47, entry loops 48
  def test_duplicate_ids_are_a_problem():
  def test_matching_report_passes(tmp_path):
  ```

  For the schema tests, add `check-jsonschema` to the pytest hook's `additional_dependencies` and call it through `subprocess`, so the tests use the same validator as pre-commit.

- [ ] **Step 2: Run them and check they fail**

  Run: `pytest tests/test_data_tools.py -q`
  Expected: errors on import.

- [ ] **Step 3: Implement the schema, both tools, the empty `loops.yaml`, and a generated `loops.json`**

- [ ] **Step 4: Run the tests and the hooks**

  Run: `pytest -q && pre-commit run --all-files`
  Expected: all pass.

- [ ] **Step 5: Commit**

  ```bash
  git add -A && git commit -m "feat: loops data schema, JSON build and report checks"
  ```

---

### Task 7: Page logic (`site/filters.js`)

**Files:**

- Create: `site/filters.js`, `site/filters_test.js`
- Modify: `.pre-commit-config.yaml`, adding local hook `deno-test`: `deno test site/`, `language: system`, files `^site/`, `pass_filenames: false`

**Interfaces:**

- Consumes: the pack objects from `loops.json` (Task 6).
- Produces (ES module):

  ```js
  export const TEMPO_MIN = 60, TEMPO_MAX = 180;
  export const SORTS = ["status", "name", "loops", "tempo", "keys"];
  // State: {q: string, genres: string[], noEmail: boolean, verified: boolean, logic: boolean,
  //         key: "" | one of NOTES, sort: SORTS[number], dir: "asc" | "desc"}
  export function defaultState()
  export function parseState(search, knownGenres)  // drops unknown genres/keys/sorts; never throws
  export function stateToSearch(state)             // "" for defaults; params q, g (comma list), noemail=1,
                                                   // verified=1, logic=1, key, sort, dir
  export function allGenres(packs)                 // sorted, unique case-insensitively, first spelling kept
  export function filterPacks(packs, state)
  export function sortPacks(packs, sort, dir)      // "status": verified < partly-tagged < unchecked, then name
  export function tempoBar(tempo)                  // {left, width} in % on 60–180, clamped; null if "unknown"
  export function keyLabel(key)                    // "E minor" -> "Em", "C major" -> "C", "C" -> "C"
  export function keyNote(key)                     // "E minor" -> "E"
  ```

  - **Search:** case-insensitive and accent-insensitive (NFD, combining marks stripped), over name and publisher.
  - **Genres:** the pack matches if any chosen genre is among its genres, compared case-insensitively.
  - **Key:** the pack matches if any `keyNote(k) === state.key`.
  - **"unknown" values:** never match a genre or key filter. When sorting, they go last in either direction.

- [ ] **Step 1: Write the failing tests** (in `Deno.test`, using `assertEquals` from `jsr:@std/assert`)

  ```js
  "parseState ignores unknown genre, sort and key"   // ?g=nope&sort=evil&key=H -> defaultState()
  "state round-trips through the URL"
  "defaults serialise to empty string"
  "search is case and accent insensitive"            // "beyonce" matches publisher "Beyoncé Loops"
  "multiple genres match any"
  "unknown genres never match a genre filter but show unfiltered"
  "key filter matches note regardless of scale"      // key=E matches "E minor" and "E"
  "default sort puts verified first then name"
  "unknown tempo sorts last both directions"
  "tempoBar maps 90–120 to left 25 width 25"
  "tempoBar clamps 40–200 to 0 and 100"
  "tempoBar is null for unknown"
  "keyLabel formats minor, major and bare notes"
  ```

- [ ] **Step 2: Run them and check they fail**

  Run: `deno test site/`
  Expected: the module isn't found.

- [ ] **Step 3: Implement `site/filters.js`**

- [ ] **Step 4: Run the tests and check they pass**

  Run: `deno test site/ && pre-commit run --all-files`
  Expected: all pass.

- [ ] **Step 5: Commit**

  ```bash
  git add site .pre-commit-config.yaml && git commit -m "feat: page filter and sort logic"
  ```

---

### Task 8: The page (`index.html`, "Studio dark")

**Files:**

- Create: `index.html`, `tests/test_page_contrast.py`

**Interfaces:**

- Consumes: everything `site/filters.js` exports. The page fetches `loops.json` (same origin, relative path).
- **Colour tokens:** CSS custom properties in `:root`:
  - `--bg`, `--surface`, `--border`, `--text`, `--muted`
  - `--accent`, `--on-accent`, `--accent-text`
  - `--ok`, `--warn`, `--bar-track`, `--bar-fill`
  - All are 6-digit hex.

- [ ] **Step 1: Write the failing contrast test**

  `test_text_pairs_meet_aa`: parse the `:root { --name: #rrggbb; }` declarations from `index.html`. Assert a WCAG contrast of at least 4.5 for each of these pairs:
  - `(text, bg)`, `(text, surface)`
  - `(muted, bg)`, `(muted, surface)`
  - `(accent-text, bg)`, `(on-accent, accent)`
  - `(ok, bg)`, `(warn, bg)`

  Assert at least 3.0 for `(border, bg)`, which also serves as the focus outline. Write the relative-luminance formula yourself (sRGB linearisation). Also add `test_no_inner_html_with_data`: `index.html` must not contain `innerHTML`.

- [ ] **Step 2: Run it and check it fails**

  Run: `pytest tests/test_page_contrast.py -q`
  Expected: `index.html` isn't found.

- [ ] **Step 3: Build `index.html`**
  - **Head:** `lang="en-GB"`, a meta viewport, `<title>Free Apple Loops</title>`, a meta description, and an inline SVG data-URI favicon (a simple loop arrow, not an Apple icon). Set `<meta name="color-scheme" content="dark">`.
  - **Fonts:** the system font stack. Figures use `font-variant-numeric: tabular-nums`.
  - **Header:** an `h1` reading "Free Apple Loops", the strapline, and a count line "N packs · M verified".
  - **"What counts as verified?":** a `<details>` with this exact copy: "We run every pack through our checker. Verified means at least 9 in 10 of its Apple Loops files carry the tags Logic reads. Not checked means we haven't downloaded it yet, so the figures are the publisher's."
  - **Filters:**
    - a labelled search `<input type="search">`
    - genre `<button aria-pressed>` items in a wrapping grid, with "All" clearing them
    - three `<input type="checkbox">` switches, labelled "No email needed", "Verified only" and "Built into Logic"
    - a key `<select>` with "Any key" plus the 12 notes
    - Each change updates the URL with `history.replaceState`, using `stateToSearch`.
  - **Table:**
    - Column headers are `<button>`s inside `<th aria-sort>`, and clicking toggles the sort direction.
    - Cells: pack name as a link (`target="_blank" rel="noopener noreferrer"`, with a visually hidden "(opens publisher's site)"); then "publisher · licence · email needed / no email" in muted text; loops; the tempo bar (a `div` with `role="img"` and an `aria-label` such as "85 to 95 BPM") plus its text; keys via `keyLabel`, joined with spaces; status.
    - Status labels: "✓ Verified", "Partly tagged (62%)", "Not checked".
    - `source: logic` rows show "Built into Logic" in place of the publisher.
    - Unknown values render as "—".
  - **Rendering:** build every row with `document.createElement` and `textContent` only.
  - **Live region:** `aria-live="polite"` announcing "Showing X of N packs".
  - **Empty result:** "No packs match these filters." with a "Clear filters" button.
  - **Load failure:** "Couldn't load the list. Try reloading the page."
  - **Phones (`max-width: 640px`):** the genre grid wraps, and each row becomes a block, with name, then publisher line, then figures in one line, then the badge.
  - **Focus:** a visible focus style (`:focus-visible` outline of 2px `--accent`).
  - **Footer:**
    - "List last checked {updated as 14 December 2026}."
    - "Know a free pack in Apple Loops format? [Suggest it on GitHub](https://github.com/joelio/free-apple-loops/blob/main/CONTRIBUTING.md)."
    - "Not affiliated with Apple. Apple Loops and Logic Pro are trademarks of Apple Inc."
  - **Look:** a dark charcoal background, as in the owner's chosen mockup A ("Studio dark"), with a single blue accent. Keep it as its own design, not a copy of Logic's real interface.

- [ ] **Step 4: Run the tests and check they pass**

  Run: `pytest tests/test_page_contrast.py -q && pre-commit run --all-files`
  Expected: all pass.

- [ ] **Step 5: Check it in a browser** (use the agent-browser skill)

  1. Copy `index.html`, `site/` and a sample `loops.json` (8 invented packs covering verified, partly-tagged, unchecked, logic, unknown tempo and unknown genres) into a scratchpad folder. Never commit invented packs.
  2. Serve it with `python3 -m http.server`.
  3. Screenshot at 1280×800 and at 390×844.
  4. Check these: filters change the URL, and reloading restores them; a key filter and a genre filter combine; sorting by tempo works; Tab reaches every control with a visible focus ring; the link opens a new tab.
  5. Fix any problems, then rerun step 4.

- [ ] **Step 6: Commit**

  ```bash
  git add index.html tests/test_page_contrast.py && git commit -m "feat: Studio dark page"
  ```

---

### Task 9: The weekly link check

**Files:**

- Create: `tools/link_check.py`, `tests/test_link_check.py`, `.github/workflows/link-check.yml`

**Interfaces:**

- Consumes: `loops.json` (Task 6).
- Produces:

  ```python
  USER_AGENT = "free-apple-loops-linkcheck/1.0 (+https://github.com/joelio/free-apple-loops)"
  @dataclass(frozen=True)
  class LinkResult:
      url: str
      outcome: Literal["ok", "dead", "blocked", "robots"]
      detail: str          # e.g. "404", "timeout", "403"
  def check_links(urls: Iterable[str], *, delay: float = 3.0, timeout: float = 20.0) -> list[LinkResult]
      # de-duplicated, in first-seen order; robots.txt fetched once per host (unreachable -> allowed);
      # HEAD first, GET on 405/501; one retry on timeout or connection error;
      # 2xx/3xx -> ok; 403/429 -> blocked; other 4xx/5xx or failure after retry -> dead;
      # at most one request per host per `delay` seconds
  def render_report(results: list[LinkResult], packs: list[dict]) -> str
      # markdown: dead links table (pack name, url, detail), then blocked list ("check by hand")
  def main(argv: list[str]) -> int   # --data loops.json --out report.md; exit 1 if any dead, else 0
  ```

- [ ] **Step 1: Write the failing tests**

  Use a local stdlib `ThreadingHTTPServer` fixture on `127.0.0.1` with these routes:
  - `/ok` returns 200
  - `/gone` returns 404
  - `/blocked` returns 403
  - `/nohead` returns 405 to HEAD and 200 to GET
  - `/robots.txt` disallows `/private`

  ```python
  def test_outcomes(server):          # ok, dead 404, blocked 403, ok via GET fallback
  def test_robots_disallow_is_not_fetched(server):   # outcome "robots"; server saw no /private request
  def test_urls_are_deduplicated(server):            # same url twice -> one request
  def test_sends_user_agent(server):
  def test_delay_spaces_requests_per_host(server):   # delay=0.2, 3 urls -> elapsed >= 0.4
  def test_exit_code_and_report(tmp_path, server):   # dead -> exit 1, report names the pack
  ```

  The test server must be reachable over `http`. Pass the URLs straight to `check_links`; the https-only rule lives in the schema, not here.

- [ ] **Step 2: Run them and check they fail**

  Run: `pytest tests/test_link_check.py -q`
  Expected: errors on import.

- [ ] **Step 3: Implement `tools/link_check.py`**

  Use `urllib.request` and `urllib.robotparser`.

- [ ] **Step 4: Write `.github/workflows/link-check.yml`**
  - Triggers: `schedule: cron "0 6 * * 1"` and `workflow_dispatch`.
  - Permissions: `contents: read`, `issues: write`.
  - Steps: SHA-pinned checkout and setup-python, then run `python3 -m tools.link_check --data loops.json --out report.md`.
  - Then a `gh` step using `GH_TOKEN: ${{ github.token }}`. It finds the open issue labelled `link-check` and titled "Dead links":
    - if the check exited 1, it creates or edits that issue with the report as the body (creating the label if it's missing)
    - if the check exited 0 and the issue is open, it closes it with a comment "All links OK on today's date (YYYY-MM-DD)"
  - The workflow itself never commits.

- [ ] **Step 5: Run the tests and the gate**

  Run: `pytest -q && pre-commit run --all-files`
  Expected: all pass, with `check-github-workflows` accepting both workflows.

- [ ] **Step 6: Commit**

  ```bash
  git add tools tests .github && git commit -m "feat: weekly link check"
  ```

---

### Task 10: CONTRIBUTING and the final gate

**Files:**

- Create: `CONTRIBUTING.md`
- Modify: `README.md`

- [ ] **Step 1: Write `CONTRIBUTING.md`** (British English, plain)
  - **What qualifies:** free; real Apple Loops (AIFF or CAF with tags); a link to the publisher's own page; no mirrors or re-uploads; no plain or ACID WAV packs.
  - **How to add a pack:** an entry in `loops.yaml` with `status: unchecked` and no `tagged_share`. Then run `pre-commit run --all-files`, which regenerates `loops.json`. Then open a pull request.
  - **Verified:** only a maintainer marks a pack verified. They download it, run `python3 -m tools.check_apple_loops <pack> --write-report <id>`, and copy the figures in. CI rejects a verified entry without a matching report.
  - **Local setup:** Python 3.12+, `pip install pre-commit`, `pre-commit install`, and Deno for the page tests.

- [ ] **Step 2: Update `README.md`**

  A short "what this is", a link to the site (to be filled in when Pages is on), how to run the checker, and the non-affiliation line.

- [ ] **Step 3: Run the final gate**

  Run: `pre-commit run --all-files && pytest -q && deno test site/`
  Expected: everything passes.

- [ ] **Step 4: Commit and log**

  ```bash
  git add -A && git commit -m "docs: contributing guide and README"
  python3 ~/.claude/boards/boards.py log "free-apple-loops: site, checker and CI built locally; ready for seeding"
  ```
