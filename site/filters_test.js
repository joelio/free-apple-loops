import { assertEquals } from "jsr:@std/assert@1.0.19";
import {
  allGenres,
  defaultState,
  filterPacks,
  filterWavPacks,
  keyFullLabel,
  keyLabel,
  keyNote,
  keySummary,
  parseState,
  sortPacks,
  stateToSearch,
  tempoBar,
  wavLine,
} from "./filters.js";

const pack = (o) => ({
  id: o.name,
  publisher: "Pub",
  email_required: false,
  source: "publisher",
  loops: 10,
  tempo: { min: 90, max: 120 },
  keys: ["C major"],
  genres: ["House"],
  status: "unchecked",
  ...o,
});

Deno.test("parseState ignores unknown genre, sort and key", () => {
  assertEquals(
    parseState("?g=nope&sort=evil&key=H", ["House"]),
    defaultState(),
  );
});

Deno.test("parseState never throws on junk", () => {
  assertEquals(parseState("%E0%A4%A", ["House"]), defaultState());
  assertEquals(parseState("?dir=sideways&q=", []), defaultState());
});

Deno.test("state round-trips through the URL", () => {
  const state = {
    q: "drum kit",
    genres: ["House", "Techno"],
    noEmail: true,
    verified: true,
    logic: true,
    fullOnly: true,
    key: "E",
    sort: "tempo",
    dir: "desc",
  };
  const search = stateToSearch(state);
  assertEquals(parseState(search, ["House", "Techno"]), state);
});

Deno.test("genres containing commas round-trip as repeated g params", () => {
  const known = ["Soul, Funk", "House"];
  const state = { ...defaultState(), genres: ["Soul, Funk", "House"] };
  const search = stateToSearch(state);
  assertEquals(search, "?g=Soul%2C+Funk&g=House");
  assertEquals(parseState(search, known), state);
});

Deno.test("old comma-separated g URLs still parse", () => {
  const known = ["House", "Techno", "Soul, Funk"];
  assertEquals(parseState("?g=house,techno", known).genres, [
    "House",
    "Techno",
  ]);
  assertEquals(parseState("?g=Soul%2C+Funk", known).genres, ["Soul, Funk"]);
});

Deno.test("defaults serialise to empty string", () => {
  assertEquals(stateToSearch(defaultState()), "");
});

Deno.test("search is case and accent insensitive", () => {
  const packs = [
    pack({ name: "Alpha", publisher: "Beyoncé Loops" }),
    pack({ name: "Other" }),
  ];
  const r = filterPacks(packs, { ...defaultState(), q: "BEYONCE" });
  assertEquals(r.map((p) => p.name), ["Alpha"]);
});

Deno.test("multiple genres match any", () => {
  const packs = [
    pack({ name: "a", genres: ["House"] }),
    pack({ name: "b", genres: ["techno"] }),
    pack({ name: "c", genres: ["Jazz"] }),
  ];
  const r = filterPacks(packs, {
    ...defaultState(),
    genres: ["Techno", "house"],
  });
  assertEquals(r.map((p) => p.name), ["a", "b"]);
});

Deno.test("unknown genres never match a genre filter but show unfiltered", () => {
  const packs = [pack({ name: "a", genres: "unknown" })];
  assertEquals(
    filterPacks(packs, { ...defaultState(), genres: ["House"] }).length,
    0,
  );
  assertEquals(filterPacks(packs, defaultState()).length, 1);
});

Deno.test("key filter matches note regardless of scale", () => {
  const packs = [
    pack({ name: "a", keys: ["E minor"] }),
    pack({ name: "b", keys: ["E"] }),
    pack({ name: "c", keys: ["F major"] }),
    pack({ name: "d", keys: "unknown" }),
  ];
  const r = filterPacks(packs, { ...defaultState(), key: "E" });
  assertEquals(r.map((p) => p.name), ["a", "b"]);
});

Deno.test("toggle filters", () => {
  const packs = [
    pack({ name: "a", email_required: true, status: "verified" }),
    pack({ name: "b", source: "logic", status: "partly-tagged" }),
  ];
  const f = (o) =>
    filterPacks(packs, { ...defaultState(), ...o }).map((p) => p.name);
  assertEquals(f({ noEmail: true }), ["b"]);
  assertEquals(f({ verified: true }), ["a"]);
  assertEquals(f({ logic: true }), ["b"]);
});

Deno.test("fullOnly hides demo kits and keeps packs with no kind", () => {
  const packs = [
    pack({ name: "a" }),
    pack({ name: "b", kind: "pack" }),
    pack({ name: "c", kind: "demo" }),
  ];
  const f = (o) =>
    filterPacks(packs, { ...defaultState(), ...o }).map((p) => p.name);
  assertEquals(f({}), ["a", "b", "c"]);
  assertEquals(f({ fullOnly: true }), ["a", "b"]);
});

Deno.test("fullOnly is full=1 in the URL and off by default", () => {
  assertEquals(defaultState().fullOnly, false);
  assertEquals(stateToSearch({ ...defaultState(), fullOnly: true }), "?full=1");
  assertEquals(parseState("?full=1").fullOnly, true);
  assertEquals(parseState("?full=0").fullOnly, false);
});

Deno.test("allGenres is sorted and unique case-insensitively", () => {
  const packs = [
    pack({ genres: ["house", "Techno"] }),
    pack({ genres: ["House", "ambient"] }),
    pack({ genres: "unknown" }),
  ];
  assertEquals(allGenres(packs), ["ambient", "house", "Techno"]);
});

Deno.test("default sort puts verified first then name", () => {
  const packs = [
    pack({ name: "Zed", status: "verified" }),
    pack({ name: "Bee", status: "unchecked" }),
    pack({ name: "Cat", status: "partly-tagged" }),
    pack({ name: "Abe", status: "verified" }),
  ];
  assertEquals(
    sortPacks(packs, "status", "asc").map((p) => p.name),
    ["Abe", "Zed", "Cat", "Bee"],
  );
});

Deno.test("unknown tempo sorts last both directions", () => {
  const packs = [
    pack({ name: "u", tempo: "unknown" }),
    pack({ name: "slow", tempo: { min: 70, max: 80 } }),
    pack({ name: "fast", tempo: { min: 120, max: 140 } }),
  ];
  assertEquals(sortPacks(packs, "tempo", "asc").map((p) => p.name), [
    "slow",
    "fast",
    "u",
  ]);
  assertEquals(sortPacks(packs, "tempo", "desc").map((p) => p.name), [
    "fast",
    "slow",
    "u",
  ]);
});

Deno.test("sort does not mutate and handles loops and keys", () => {
  const packs = [
    pack({ name: "a", loops: "unknown", keys: ["D"] }),
    pack({ name: "b", loops: 5, keys: ["C minor"] }),
    pack({ name: "c", loops: 9, keys: "unknown" }),
  ];
  assertEquals(sortPacks(packs, "loops", "desc").map((p) => p.name), [
    "c",
    "b",
    "a",
  ]);
  assertEquals(sortPacks(packs, "keys", "asc").map((p) => p.name), [
    "b",
    "a",
    "c",
  ]);
  assertEquals(sortPacks(packs, "keys", "desc").map((p) => p.name), [
    "a",
    "b",
    "c",
  ]);
  assertEquals(packs.map((p) => p.name), ["a", "b", "c"]);
});

Deno.test("tempoBar maps 90–120 to left 25 width 25", () => {
  assertEquals(tempoBar({ min: 90, max: 120 }), { left: 25, width: 25 });
});

Deno.test("tempoBar clamps 40–200 to 0 and 100", () => {
  assertEquals(tempoBar({ min: 40, max: 200 }), { left: 0, width: 100 });
});

Deno.test("tempoBar is null for unknown", () => {
  assertEquals(tempoBar("unknown"), null);
});

Deno.test("keyLabel formats minor, major and bare notes", () => {
  assertEquals(keyLabel("E minor"), "Em");
  assertEquals(keyLabel("C major"), "C");
  assertEquals(keyLabel("C"), "C");
  assertEquals(keyLabel("C# minor"), "C#m");
  assertEquals(keyNote("E minor"), "E");
  assertEquals(keyNote("C#"), "C#");
});

Deno.test("keyFullLabel gives the full key for screen readers and hover", () => {
  assertEquals(keyFullLabel("C major"), "C major");
  assertEquals(keyFullLabel("E minor"), "E minor");
  assertEquals(keyFullLabel("A"), "A, scale not stated");
});

Deno.test("keySummary merges a bare note with its major key", () => {
  const s = keySummary(["A", "A major", "A minor"], 6);
  assertEquals(s.shown.map((k) => k.short), ["A", "Am"]);
  assertEquals(s.shown[0].full, "A major");
  assertEquals(s.more, 0);
});

Deno.test("keySummary caps a long list and counts the rest", () => {
  const keys = [
    "C",
    "C minor",
    "D",
    "D minor",
    "E",
    "E minor",
    "F",
    "F minor",
    "G",
  ];
  const s = keySummary(keys, 6);
  assertEquals(s.shown.length, 6);
  assertEquals(s.more, 3);
  assertEquals(s.all.length, 9);
});

const wav = (o) => ({
  publisher: "Pub",
  licence: "Royalty-free",
  email_required: false,
  genres: ["Drums"],
  ...o,
});

Deno.test("filterWavPacks matches name or publisher, ignoring accents and case", () => {
  const list = [
    wav({ name: "Café Drums" }),
    wav({ name: "Other", publisher: "Beta Monkey" }),
  ];
  assertEquals(filterWavPacks(list, "CAFE").map((p) => p.name), ["Café Drums"]);
  assertEquals(filterWavPacks(list, " monkey ").map((p) => p.name), ["Other"]);
  assertEquals(filterWavPacks(list, "").length, 2);
  assertEquals(filterWavPacks(list, "zzz"), []);
});

Deno.test("filterWavPacks sorts by name", () => {
  const list = [wav({ name: "beta" }), wav({ name: "Alpha" })];
  assertEquals(filterWavPacks(list, "").map((p) => p.name), ["Alpha", "beta"]);
});

Deno.test("wavLine joins publisher, licence, email and genres", () => {
  assertEquals(
    wavLine(wav({ genres: ["Drums", "House"] })),
    "Pub · Royalty-free · no email · Drums, House",
  );
  assertEquals(
    wavLine(wav({ email_required: true, genres: "unknown" })),
    "Pub · Royalty-free · email needed · genres unknown",
  );
  assertEquals(
    wavLine(wav({ genres: [] })),
    "Pub · Royalty-free · no email · genres unknown",
  );
});
