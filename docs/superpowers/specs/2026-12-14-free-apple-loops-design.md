# Free Apple Loops — design

Status: approach chosen by the owner (2026-12-14). Walked through with the owner part by part on 2026-12-14 and checked by a builder review; approved by the owner on 2026-12-14. Where the owner said "whatever you think", the choice is marked **(builder's call)**.

## Intent

A small public site listing every free pack that ships as **real Apple Loops**: files tagged with tempo, key and genre, so in Logic Pro they follow the project's tempo and key and show up in the Loop Browser. The owner's reason: "they load and have metadata and all that — just work better."

This gap is open. Free WAV packs are already well listed (MusicTech, LANDR, FiftySounds, SoundPacks.com, SampleRadar, Looperman). Nobody lists only the free packs that really are tagged Apple Loops. Apple stopped making the Apple Loops Utility years ago, so tagged packs are now scarce and worth finding.

## Goals

- A filterable list: pack, publisher, link to the publisher's own page, licence, whether an email sign-up is needed, number of loops, tempo and key range where known, genres, and the date last checked.
- A **verified** badge, given only when the checker script below has confirmed the files carry Apple Loops tags.
- Easy to add to: one YAML entry per pack, added by pull request.
- Logic's own free Sound Library packs are included too, because many users never browse them.
- Looks good and is pleasant to use: clean, light on weight, accessible (owner's ask).

## Non-goals

- Hosting or mirroring any loops. We only link to them, because most pack licences forbid redistribution.
- Listing plain WAV or REX packs, including WAV packs with ACID tags.
- Paid packs, deal tracking or affiliate links.

## Anti-goals (failure even if it works)

- Linking to pirated or re-uploaded packs, or to unofficial mirrors.
- Calling a pack "Apple Loops" without checking. An unverified entry is labelled as such.
- Getting past a CAPTCHA, bot check or login wall to sign up. If a form has one, the owner does that pack by hand.
- Anything that could pass for an Apple site: no Apple logos, no copies of Logic's real interface, and a clear non-affiliation line.

## Approaches

1. **Chosen by the owner:** a `loops.yaml` data file in the repo and one static HTML page on GitHub Pages that filters it in the browser. No build step and no npm packages to keep updated.
2. Not chosen: a static site generator (Astro or 11ty). It needs a build step and packages to maintain, which is too much for a small site.
3. Not chosen: a plain README list. It can't be filtered and doesn't feel like a site.

## Data: `loops.yaml` → `loops.json`

- One entry per pack. Field names are the builder's call; the fields are: name, publisher, url (the publisher's own page, never a direct file or mirror), licence (short text), email_required, source (`publisher` or `logic` for "built into Logic"), loops, tempo range, keys, genres, status, checked (date).
- Loops, tempo, keys and genres may be the value `unknown`, so the page can tell "not checked" from "the publisher didn't say" **(builder's call)**.
- Status is one of `unchecked`, `partly-tagged` (with the share tagged, e.g. 62%) or `verified`. Only checker output may set `partly-tagged` or `verified`. Until then, figures are the publisher's claims and the page says so.
- `schema/loops.schema.json` checks every entry.
- The page reads `loops.json`, not YAML. A pre-commit hook writes `loops.json` from `loops.yaml`, both are committed, and CI fails if they disagree. This keeps a YAML parser out of the browser without adding a publish-time build **(builder's call)**.
- **Logic's Sound Library:** one entry per Logic pack, `source: logic`, each linking to Apple's support page on downloading Sound Library content, because packs can't be linked one at a time. Owner agreed to the builder's suggestion.
  - Only packs that contain loops are listed; instrument-only and Drummer-kit packs are left out **(builder's call)**.
  - They go through the checker like any other pack. Logic is installed on the owner's Mac with its loop library at `/Library/Audio/Apple Loops` (7.6 GB on 2026-12-14), so the checker runs over the installed packs locally. A Logic pack not installed there stays unchecked until it is **(builder's call)**.
- **How verified is enforced:** an entry may be `verified` or `partly-tagged` only if a checker report for it is committed at `checks/<entry-id>.json`, and CI checks that the entry's status and figures match its report. Contributors add packs as unchecked; the owner (or Claude on the owner's machine) runs the checker and commits the report. Reports hold only counts and ranges, never file names or audio **(builder's call)**.

## The page (owner's pick: "Studio dark")

A single `index.html` with inline CSS and JS. No libraries, no web fonts and no trackers.

```text
Free Apple Loops                                    41 packs · 12 verified
Free packs that really are tagged, so they follow your tempo and key in Logic.
[ search packs, publishers…                                    ]
[All][Hip hop][House][Ambient][Drums][Keys][Bass][Synth]…        ← genres
[No email needed][Verified only][Built into Logic]  Key: [Any ▾]
───────────────────────────────────────────────────────────────────────────
PACK                         LOOPS  TEMPO              KEYS
Dusty Keys Vol. 1  ↗           48   ▕──███────▏ 85–95  A D      ✓ Verified
  Sample Co. · free, email
Night Bus Drums  ↗             32   ▕─────█───▏ 120–126  —      Not checked
```

- Always dark, whatever the system setting. Every text colour meets WCAG AA contrast.
- **Filters:**
  - genre buttons toggle, and choosing several shows packs matching any of them
  - switches for "No email needed", "Verified only" and "Built into Logic"
  - a key dropdown
  - a search box matching pack and publisher names
  - all of these kept in the URL, so a filtered view can be shared
- **Table:** sortable by clicking any column header. The default order is verified first, then by name.
- **Tempo bar:** each pack's tempo range drawn as a small bar on a 60–180 BPM scale, the site's "nice touch".
- **Rows:** clicking a pack opens the publisher's page in a new tab. Each row shows the licence and whether email is needed. "Not checked" and "Partly tagged" are shown, never hidden.
- **Phones:** the button grid wraps onto more lines, rows stack into blocks, and the tempo bar stays.
- **Accessibility:** works fully with a keyboard and a screen reader. Filters are real buttons and checkboxes with visible focus, and a live region announces the count of matching packs.
- **Footer:** the date the list was last checked, how to suggest a pack (link to `CONTRIBUTING.md`), and "Not affiliated with Apple. Apple Loops and Logic Pro are trademarks of Apple Inc."
- **Keys:** CAF files state the scale as text (`key type`: "minor"/"major", seen in Logic's own loops on 2026-12-14), so CAF keys show in full ("Em"). AIFF keys show the note only ("A") until the `basc` scale values are confirmed (see Open items).
- British English throughout.

## The checker: `tools/check_apple_loops.py`

Run it on a downloaded folder or a .zip. A zip is read in memory with `zipfile`, never unpacked to disk. It prints a summary and the figures to paste into the pack's YAML entry (or `--json`).

- **AIFF/AIFC:** big-endian chunks, padded to even length.
  - `basc` (84 bytes): u32 version, u32 beats, u16 root note (MIDI), u16 scale, u16 time-signature numerator, u16 denominator, u16 loop type.
  - `cate`: four 50-byte strings (instrument, category, style/genre, substyle), then a descriptor count at offset 220 and 50-byte descriptors.
  - `trns`: transients.
  - `COMM` gives frame count and sample rate.
  - Tempo is not stored: beats × 60 ÷ (frames ÷ sample rate).
- **CAF:** big-endian, 64-bit chunk sizes.
  - Metadata is in the `uuid` chunk `29819273-B5BF-4AEF-B78D-62D1EF90BB2C`: a u32 count, then NUL-terminated key and value pairs (`beat count`, `key signature`, `key type`, `time signature`, `category`, `subcategory`, `genre`, `descriptors`). Match keys ignoring case.
  - Transients are in `0352811B-9D5D-42E1-882D-6AF61A6B330C`.
  - Tempo from the beat count, time signature, sample rate and valid frames (the `pakt` chunk for AAC).
- **A file counts as tagged** if it is an AIFF with a parseable `basc` that has a sensible time signature, or a CAF with the metadata UUID and a beat count. It is key-following only if it also has a root note or key signature; drum loops often have none, and that is fine. `cate` and `trns` are reported, not required.
- **Pack status:** the share is counted over the pack's AIFF, AIFC and CAF files only, so a zip that also carries WAV or REX copies of the same loops is not penalised; WAV and REX files are counted and reported separately. At least 90% of those files tagged → `verified`; some but fewer → `partly-tagged` with the share; none → not listed. Where a publisher offers separate downloads per format, the entry's url points at the Apple Loops one **(builder's call)**.
- **One-shots:** a file with a valid `basc` counts as tagged even if it is a one-shot or has zero beats, since Logic still indexes it as an Apple Loop. Tempo figures come only from files with beats > 0 **(builder's call)**.
- **WAV with an `acid` chunk** is reported as "ACID-tagged" and never counts as tagged.
- **Report contents:**
  - files scanned
  - files tagged and the share tagged
  - tempo range
  - key notes found
  - genres and categories
  - one-shot count
  - files that failed to parse
- **Robustness:** files from publishers are untrusted. Every length is bounds-checked before reading. A bad file is reported and skipped, never a crash.
- Python 3.12+, standard library only (`aifc` is gone in 3.13, so chunks are parsed with `struct`).
- **Tests:** pytest with tiny fixtures built byte by byte in the tests:
  - good AIFF and CAF with known values
  - `basc` only, and `basc` + `cate` + `trns`
  - a plain AIFF
  - a truncated `basc`, a wrong chunk size and odd-length padding
  - a WAV with `acid`
  - a one-shot
  - a zip containing a mix

  Never files from packs.
- **Uncertain mappings:** the source parsers disagree on what the `basc` scale values (major or minor) and loop-type values (loop or one-shot) mean. The checker records the raw values and does not publish major/minor until they are confirmed (see Open items). Root note is read as MIDI note mod 12.
- **Local sanity run:** before trusting the parser, run it over the installed Logic loop library (read only, nothing copied into the repo) and check it parses cleanly. If Apple's own loops make the scale and loop-type values clear, for example from loop names or the CAF files' text tags, that may settle the open item without the owner's reference loops.
- **Reference parsers (for reading, not copying):**
  - libsndfile `aiff.c`
  - JUCE `juce_AiffAudioFormat.cpp`
  - hed0rah/acidcat docs
  - jhorology/apple-loops-meta-reader
  - fileformats.org AIFF and CAF chunk pages

  go-audio's `basc` reader reads the wrong offset for loop type.

## Checks and CI

- **Pre-commit from day one, all Python, no npm:**
  - yamllint
  - check-jsonschema
  - ruff (lint and format)
  - pytest
  - pymarkdown, in place of markdownlint, which needs Node
  - gitleaks
  - the `loops.json` sync check
- **CI:** GitHub Actions runs `pre-commit run --all-files` on each push and pull request. Actions are pinned to commit SHAs.
- **Weekly link check (scheduled Action, small Python script):**
  - at most one request every few seconds per domain
  - honours robots.txt
  - sends a generic user agent
  - keeps a single "Dead links" issue up to date
  - never edits the list
- **Pages:** served from `main` at the repo root, no build.
- `CONTRIBUTING.md` explains how to add a pack, that it starts unchecked, and that only checker output can mark it verified.

## Constraints

- Research is done lawfully and fetches politely. Each source is the publisher's own page. Never get past logins, paywalls or bot blocks.
- No paid API spend. Use the Claude Code subscription only.
- Public repo `joelio/free-apple-loops`. The name is free as of 2026-12-14. Create it, and turn on Pages, only with the owner's OK.
- The owner's Homebrew Node is currently broken; nothing here depends on Node.

## Seeding research (first job after the plan)

A research pass that downloads nothing finds candidates:

- Logic's free Sound Library packs.
- Publishers offering free packs in Apple Loops format, such as Loopmasters freebies, Producer Loops, Prime Loops, ModeAudio and SampleRadar items that come in Apple Loops format.
- Community packs with clear licences.

Every candidate starts unchecked.

## Automated sign-ups

Designed separately and kept off the public repo (owner's decision, 2026-12-14). Gets its own later plan.

## Open items

- **Reference loops (parked by the owner, 2026-12-14):** the owner to make four tiny loops in Logic with "Add to Apple Loops Library": one major-key, one minor-key, one drum loop with no key, and one one-shot. These are the owner's own files, so they can be test fixtures. They settle the AIFF `basc` scale and loop-type values. Until then AIFF keys show the note only. Logic's own loops are all CAF, so they cannot settle it.

## Left to the builder

- Exact schema field names.
- The page's exact styling, within the direction above.
- The CI workflow details.
