# Contributing

Thanks for helping. This site is a link-only list. It never hosts or mirrors loops, and it never will.

## What qualifies

- The pack is free to download.
- It holds real Apple Loops: AIFF or CAF files that carry Apple's tags, so they follow the project tempo and key in Logic. "Tagged" means an AIFF with Apple's `basc` chunk, or a CAF with Apple's metadata chunk and a beat count.
- The link goes to the publisher's own page. No mirrors, no re-uploads, no file hosts.
- Plain WAV and ACID WAV packs do not qualify.
- A pack that is mostly sound effects (no beat counts) will not reach "verified", because it will not have enough tagged files.

## How to add a pack

1. Add an entry to `loops.yaml`. Set `status: unchecked` and leave out `tagged_share`. Use `unknown` for `loops`, `tempo`, `keys` or `genres` if you don't know them.
2. Run `python3 -m tools.build_json` to regenerate `loops.json`, and commit both files.
3. Run `pre-commit run --all-files` and fix anything it reports.
4. Open a pull request.

Here is a complete entry (the pack is made up, so don't copy the details):

```yaml
packs:
  - id: example-pack
    name: Example Pack
    publisher: Example Audio
    url: https://example.com/free-loops
    licence: Royalty-free, personal and commercial use
    email_required: false
    source: publisher
    loops: unknown
    tempo: unknown
    keys: unknown
    genres: [house, techno]
    status: unchecked
    checked: 2026-12-14
```

Notes on the fields:

- `id` is lower case words joined by hyphens, and must be unique.
- `url` must start with `https://`.
- `source` is `publisher` (the publisher's own site) or `logic` (Logic's own sound library).
- `tempo` is `{min: 90, max: 128}` when known. `keys` is a list such as `[C major, A minor]`.
- `kind` is optional: `pack` (the default) or `demo`. Use `kind: demo` for a free demo kit of a paid pack. The page tags it "Demo", and the "Full packs only" switch hides it.
- `email_required` is `true` if the publisher asks for an email address before the download.
- `checked` is the date you looked at the page.

The full rules are in `schema/loops.schema.json`.

## WAV-only packs

Free packs that are plain WAV files do not qualify for the main list, but we link them in a separate "Also free" section at the bottom of the page. Add them to a top-level `wav_packs` list in `loops.yaml`, next to `packs`. Every field below is required, and `id` must be unique across both lists. There is no status, and nothing is checked for tags. Then regenerate `loops.json` as usual.

```yaml
wav_packs:
  - id: example-wav-drums
    name: Example WAV Drums
    publisher: Example Audio
    url: https://example.com/free-wav-drums
    licence: Royalty-free, personal and commercial use
    email_required: false
    genres: [drums]
    checked: 2026-12-14
```

## Verified packs

Only a maintainer marks a pack `verified`. They download the pack and run:

```sh
python3 -m tools.check_apple_loops <folder-or-zip> --write-report <id>
```

This prints the YAML lines to paste into the entry and writes `checks/<id>.json`. The report holds counts and ranges only, never file names or audio. Use `--json` to see the report as JSON, or `--each` to check every subfolder or zip in a folder as its own pack.

Commit `checks/<id>.json` in the same commit as the `loops.yaml` and `loops.json` changes, because CI rejects a `verified` or `partly-tagged` entry without it.

A pack is `verified` when at least 90% of its AIFF and CAF files are tagged. Some tagged but fewer than 90% is `partly-tagged`. A pack with no tagged files is not listed.

CI rejects a `verified` or `partly-tagged` entry that has no matching report, or whose figures differ from the report.

## Dead links

A weekly check opens or updates a "Dead links" issue. It never edits the list. A person fixes or removes the entry.

## Local setup

You need Python 3.12 or newer, and Deno for the page tests.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install pre-commit pytest pyyaml check-jsonschema
pre-commit install
```

Later commands assume the virtual environment is active (`source .venv/bin/activate` in each new shell). `pyyaml` is needed by `python3 -m tools.build_json`.

(`uv venv` and `uv pip install` work too.) The pre-commit hooks check the data against the schema, check that `loops.json` is up to date (they do not rewrite it, so run `python3 -m tools.build_json` yourself), check the reports, and run the tests. To run everything by hand:

```sh
pre-commit run --all-files
pytest -q
deno test site/
```
