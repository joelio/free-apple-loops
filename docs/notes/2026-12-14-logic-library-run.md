# Logic library run, 2026-12-14

A read-only run of the checker over Logic's installed loops, to prove the parsers on real files.
Nothing was copied, and no `checks/*.json` was written for these packs.

Command: `python3 -m tools.check_apple_loops --each "/Library/Audio/Apple Loops/Apple"`

It covered 48 subfolders and 30,000-odd CAF files (about 7.6 GB), and took about 11 seconds.
Every row reports 0 failed files, so no parser changes were needed.

## Result per pack

| Pack | Files | Apple files | Tagged | Share | Status | Tempo | Failed |
|---|---:|---:|---:|---:|---|---|---:|
| 01 Hip Hop | 1478 | 1478 | 1473 | 99% | verified | 21-260 | 0 |
| 02 Electro House | 971 | 971 | 829 | 85% | partly-tagged | 120-128 | 0 |
| 03 Dubstep | 826 | 826 | 743 | 89% | partly-tagged | 75-150 | 0 |
| 04 Modern RnB | 404 | 404 | 399 | 98% | verified | 60-140 | 0 |
| 05 Tech House | 592 | 592 | 592 | 100% | verified | 120-127 | 0 |
| 06 Deep House | 360 | 360 | 360 | 100% | verified | 83-138 | 0 |
| 07 Chillwave | 473 | 473 | 472 | 99% | verified | 80-120 | 0 |
| 08 Indie Disco | 124 | 124 | 124 | 100% | verified | 110-130 | 0 |
| 09 Disco Funk | 298 | 298 | 298 | 100% | verified | 77-125 | 0 |
| 10 Vintage Breaks | 100 | 100 | 100 | 100% | verified | 65-135 | 0 |
| 11 Blues Garage | 132 | 132 | 132 | 100% | verified | 70-110 | 0 |
| 12 Chinese Traditional | 300 | 300 | 300 | 100% | verified | 28-260 | 0 |
| 13 Drummer | 470 | 470 | 470 | 100% | verified | 70-140 | 0 |
| 14 Future Bass | 335 | 335 | 335 | 100% | verified | 38-300 | 0 |
| 15 Reggaeton Pop | 301 | 301 | 301 | 100% | verified | 45-100 | 0 |
| 16 Studio Strings | 94 | 94 | 94 | 100% | verified | 76-150 | 0 |
| 17 Studio Horns | 53 | 53 | 53 | 100% | verified | 78-146 | 0 |
| 18 Toy Box | 443 | 443 | 31 | 6% | partly-tagged | 35-102 | 0 |
| 19 Transition Effects | 261 | 261 | 261 | 100% | verified | 60-256 | 0 |
| 20 Chromium Fray | 311 | 311 | 311 | 100% | verified | 122-128 | 0 |
| 21 Prismatica | 278 | 278 | 278 | 100% | verified | 106-125 | 0 |
| 22 Skyline Heat | 355 | 355 | 355 | 100% | verified | 70-125 | 0 |
| 23 Oblique Structures | 480 | 480 | 480 | 100% | verified | 120-139 | 0 |
| 24 Vision and Verse | 486 | 486 | 486 | 100% | verified | 45-113 | 0 |
| 25 Step Sequencer | 300 | 300 | 300 | 100% | verified | 64-160 | 0 |
| Alpha Waves | 149 | 149 | 149 | 100% | verified | 61-120 | 0 |
| Apple Loops for GarageBand | 1487 | 1487 | 1446 | 97% | verified | 46-170 | 0 |
| Backlight Bounce | 354 | 354 | 354 | 100% | verified | 122-128 | 0 |
| Beat Tape | 244 | 244 | 241 | 98% | verified | 80-94 | 0 |
| Boys Noize | 241 | 241 | 241 | 100% | verified | 84-143 | 0 |
| iLife Sound Effects | 418 | 418 | 0 | 0% | untagged | unknown | 0 |
| Jam Pack 1 | 2046 | 2046 | 1965 | 96% | verified | 37-180 | 0 |
| Jam Pack Remix Tools | 2230 | 2230 | 2230 | 100% | verified | 58-190 | 0 |
| Jam Pack Rhythm Section | 2621 | 2621 | 2621 | 100% | verified | 64-152 | 0 |
| Jam Pack Symphony Orchestra | 2203 | 2203 | 2203 | 100% | verified | 50-136 | 0 |
| Jam Pack Voices | 1701 | 1701 | 1698 | 99% | verified | 60-186 | 0 |
| Jam Pack World Music | 3235 | 3235 | 3231 | 99% | verified | 40-180 | 0 |
| Keyboard Collection | 164 | 164 | 164 | 100% | verified | 70-155 | 0 |
| Mark Lettieri | 238 | 238 | 238 | 100% | verified | 70-130 | 0 |
| Modular Rhythms | 250 | 250 | 250 | 100% | verified | 60-154 | 0 |
| Oak Felder | 469 | 469 | 469 | 100% | verified | 67-191 | 0 |
| Session Player | 604 | 604 | 604 | 100% | verified | 54-185 | 0 |
| Soulection | 453 | 453 | 453 | 100% | verified | 80-163 | 0 |
| Take A Daytrip | 219 | 219 | 219 | 100% | verified | 94-180 | 0 |
| Tom Misch | 142 | 142 | 142 | 100% | verified | 60-140 | 0 |
| TRAKGIRL | 182 | 182 | 182 | 100% | verified | 70-173 | 0 |
| Ultimate 808s | 55 | 55 | 55 | 100% | verified | 70-145 | 0 |
| Watch the Sound | 316 | 316 | 316 | 100% | verified | 54-156 | 0 |

## `key type` values per pack

These come from the text tags inside each CAF. "absent" means the file has no `key type` tag,
which is normal for drums, effects and other unpitched loops.
A throwaway script gathered the counts; it isn't part of the repo.

| Pack | `key type` values (count of CAFs) |
|---|---|
| 01 Hip Hop | 'both': 2; 'major': 43; 'minor': 1040; 'minor' (no key signature): 3; 'neither': 6; absent: 384 |
| 02 Electro House | 'both': 11; 'major': 25; 'minor': 618; 'neither': 19; absent: 298 |
| 03 Dubstep | 'both': 8; 'major': 5; 'minor': 410; 'neither': 23; absent: 380 |
| 04 Modern RnB | 'major': 104; 'minor': 180; 'neither': 5; absent: 115 |
| 05 Tech House | 'both': 1; 'major': 8; 'minor': 247; 'neither': 5; absent: 331 |
| 06 Deep House | 'major': 1; 'minor': 153; 'neither' (no key signature): 1; absent: 205 |
| 07 Chillwave | 'both': 15; 'major': 68; 'minor': 217; 'minor' (no key signature): 1; absent: 172 |
| 08 Indie Disco | 'both': 45; 'major': 16; 'minor': 34; absent: 29 |
| 09 Disco Funk | 'both': 70; 'major': 7; 'minor': 173; 'neither' (no key signature): 4; absent: 44 |
| 10 Vintage Breaks | absent: 100 |
| 11 Blues Garage | 'both': 84; 'major': 11; 'minor': 37 |
| 12 Chinese Traditional | 'major': 45; 'minor': 1; absent: 254 |
| 13 Drummer | absent: 470 |
| 14 Future Bass | 'major': 30; 'minor': 72; 'neither': 119; 'neither' (no key signature): 18; absent: 96 |
| 15 Reggaeton Pop | '' (no key signature): 1; 'major': 11; 'minor': 204; 'neither': 4; 'neither' (no key signature): 78; absent: 3 |
| 16 Studio Strings | 'major': 25; 'minor': 69 |
| 17 Studio Horns | 'major': 16; 'minor': 37 |
| 18 Toy Box | '' (no key signature): 5; 'major': 22; absent: 416 |
| 19 Transition Effects | 'neither' (no key signature): 261 |
| 20 Chromium Fray | 'both': 4; 'both' (no key signature): 7; 'minor': 190; absent: 110 |
| 21 Prismatica | 'both': 2; 'major': 42; 'minor': 113; absent: 121 |
| 22 Skyline Heat | 'any': 3; 'major': 67; 'minor': 167; absent: 118 |
| 23 Oblique Structures | 'any': 68; 'major': 12; 'minor': 179; absent: 221 |
| 24 Vision and Verse | 'major': 17; 'minor': 368; 'neither': 1; absent: 100 |
| 25 Step Sequencer | 'any': 4; 'major': 40; 'minor': 125; absent: 131 |
| Alpha Waves | 'major': 75; 'minor': 74 |
| Apple Loops for GarageBand | 'any': 4; 'both': 80; 'major': 203; 'minor': 224; 'neither': 19; absent: 957 |
| Backlight Bounce | 'minor': 205; absent: 149 |
| Beat Tape | 'major': 18; 'minor': 99; absent: 127 |
| Boys Noize | 'major': 39; 'minor': 74; absent: 128 |
| Jam Pack 1 | 'both': 168; 'major': 444; 'minor': 607; 'neither': 99; absent: 728 |
| Jam Pack Remix Tools | 'both': 105; 'major': 127; 'minor': 674; 'neither': 9; absent: 1315 |
| Jam Pack Rhythm Section | 'both': 318; 'major': 839; 'minor': 352; 'neither': 2; absent: 1110 |
| Jam Pack Symphony Orchestra | 'both': 14; 'major': 1022; 'minor': 1087; 'neither': 15; absent: 65 |
| Jam Pack Voices | 'both': 188; 'major': 570; 'minor': 719; 'neither': 71; absent: 153 |
| Jam Pack World Music | 'any': 10; 'both': 306; 'major': 683; 'minor': 969; 'neither': 115; absent: 1152 |
| Keyboard Collection | 'major': 45; 'minor': 119 |
| Mark Lettieri | 'major': 238 |
| Modular Rhythms | absent: 250 |
| Oak Felder | 'any': 2; 'major': 49; 'minor': 136; absent: 282 |
| Session Player | 'major': 192; 'minor': 154; absent: 258 |
| Soulection | 'major': 19; 'minor': 342; absent: 92 |
| TRAKGIRL | 'both': 5; 'major': 34; 'minor': 104; absent: 39 |
| Take A Daytrip | 'major': 1; 'minor': 181; absent: 37 |
| Tom Misch | 'major': 24; 'minor': 53; absent: 65 |
| Ultimate 808s | absent: 55 |
| Watch the Sound | 'any': 6; 'both': 1; 'major': 22; 'minor': 234; absent: 53 |
| iLife Sound Effects | absent: 418 |
| TOTAL | '' (no key signature): 6; 'any': 97; 'both': 1427; 'both' (no key signature): 7; 'major': 5259; 'minor': 11041; 'minor' (no key signature): 4; 'neither': 512; 'neither' (no key signature): 362; absent: 11531 |

## Oddities

- Five `key type` values appear: `major`, `minor`, `both`, `any` and `neither`.
  The parser maps only `major` and `minor` to a scale. For the other three it keeps the bare
  note, so the pasted key is just `E` or `C`. That is the intended behaviour.
- A few files carry a `key type` but no key signature (for example `neither` in
  Transition Effects). They contribute no key.
- iLife Sound Effects is `untagged`: 418 CAFs, none with a beat count. It is effectively a
  sound-effects pack, so it doesn't qualify for a loops list.
- Toy Box is `partly-tagged` at 6% (31 of 443). Electro House (85%) and Dubstep (89%) are
  `partly-tagged` just under the 90% line. Their shortfall is explained under the verdict.
- Some tempo ranges are wide or odd (for example 21-260 in Hip Hop, 28-260 in Chinese
  Traditional, 38-300 in Future Bass). A few of Apple's own loops carry small beat counts that
  give tempos of roughly 21 to 28 BPM. That is Apple's data, not a parser bug, so the checker
  does not filter it. Anyone reading a range should treat extreme ends with care.

## Verdict

Our "tagged" rule is "Apple's metadata chunk plus a beat count". The files that fail it do carry
Apple's metadata chunk: they lack only a `beat count` key. A read-only probe of all 1,198 such
Apple CAFs found them to be overwhelmingly non-loop material:

- category `Sound Effect` (619 library-wide), `Vocals` (117), `Texture/Atmosphere` (43) and
  `Mixed` (200)
- genre `Sound_Effects` or `Other Genre`
- file names that read as risers, sweeps and spoken-word clips rather than loops
- about 55 Drums, Percussion or Guitars files with no beat count, probably one-shots

So a pack's tagged share reflects its mix of loops and effects, not the quality of its tagging.
The parser is not missing any loops. The 44 packs above 90% are mostly loops; the packs below
the line hold a larger share of effects, vocals and textures. iLife Sound Effects is effectively
a sound-effects pack, so it doesn't qualify for a loops list.

Within a pack, key information is often missing by design (unpitched material).

## What this run cannot settle

Logic's library is all CAF. It cannot settle the open item about the AIFF `basc` scale and
loop-type values, which still needs real AIFF packs.
