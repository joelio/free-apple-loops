// Filter, sort and URL-state logic for the page. Plain ES module, no deps.

export const TEMPO_MIN = 60, TEMPO_MAX = 180;
export const SORTS = ["status", "name", "loops", "tempo", "keys"];
export const NOTES = [
  "C",
  "C#",
  "D",
  "D#",
  "E",
  "F",
  "F#",
  "G",
  "G#",
  "A",
  "A#",
  "B",
];
const STATUS_ORDER = { "verified": 0, "partly-tagged": 1, "unchecked": 2 };

export function defaultState() {
  return {
    q: "",
    genres: [],
    noEmail: false,
    verified: false,
    logic: false,
    fullOnly: false,
    key: "",
    sort: "status",
    dir: "asc",
  };
}

export function parseState(search, knownGenres = []) {
  const state = defaultState();
  try {
    const p = new URLSearchParams(search);
    state.q = p.get("q") ?? "";
    const known = new Map(knownGenres.map((g) => [g.toLowerCase(), g]));
    const seen = new Set();
    const add = (g) => {
      const hit = known.get(g.trim().toLowerCase());
      if (hit && !seen.has(hit)) {
        seen.add(hit);
        state.genres.push(hit);
      }
    };
    for (const g of p.getAll("g")) {
      if (known.has(g.trim().toLowerCase())) add(g);
      else g.split(",").forEach(add); // old URLs joined genres with commas
    }
    state.noEmail = p.get("noemail") === "1";
    state.verified = p.get("verified") === "1";
    state.logic = p.get("logic") === "1";
    state.fullOnly = p.get("full") === "1";
    const key = p.get("key");
    if (NOTES.includes(key)) state.key = key;
    const sort = p.get("sort");
    if (SORTS.includes(sort)) state.sort = sort;
    if (p.get("dir") === "desc") state.dir = "desc";
  } catch {
    return defaultState();
  }
  return state;
}

export function stateToSearch(state) {
  const d = defaultState();
  const p = new URLSearchParams();
  if (state.q !== d.q) p.set("q", state.q);
  for (const g of state.genres) p.append("g", g);
  if (state.noEmail) p.set("noemail", "1");
  if (state.verified) p.set("verified", "1");
  if (state.logic) p.set("logic", "1");
  if (state.fullOnly) p.set("full", "1");
  if (state.key) p.set("key", state.key);
  if (state.sort !== d.sort) p.set("sort", state.sort);
  if (state.dir !== d.dir) p.set("dir", state.dir);
  const s = p.toString();
  return s ? "?" + s : "";
}

const list = (v) => Array.isArray(v) ? v : [];

export function allGenres(packs) {
  const seen = new Map();
  for (const pack of packs) {
    for (const g of list(pack.genres)) {
      if (!seen.has(g.toLowerCase())) seen.set(g.toLowerCase(), g);
    }
  }
  return [...seen.entries()].sort((a, b) =>
    a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0
  )
    .map((e) => e[1]);
}

const fold = (s) =>
  String(s).normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

export function keyNote(key) {
  return key.split(" ")[0];
}

export function keyLabel(key) {
  const [note, scale] = key.split(" ");
  return scale === "minor" ? note + "m" : note;
}

export function keyFullLabel(key) {
  const [note, scale] = key.split(" ");
  if (scale === "major" || scale === "minor") return `${note} ${scale}`;
  return `${note}, scale not stated`;
}

// Distinct keys as shown in a row: a bare note and its major key read the same
// ("A"), so they merge, keeping the stated scale. At most `max` are shown.
export function keySummary(keys, max = 6) {
  const byShort = new Map();
  for (const k of keys) {
    const short = keyLabel(k);
    const full = keyFullLabel(k);
    const seen = byShort.get(short);
    if (!seen) byShort.set(short, { short, full });
    else if (seen.full.endsWith("not stated")) seen.full = full;
  }
  const all = [...byShort.values()];
  return { all, shown: all.slice(0, max), more: Math.max(0, all.length - max) };
}

export function filterPacks(packs, state) {
  const q = fold(state.q.trim());
  const genres = state.genres.map((g) => g.toLowerCase());
  return packs.filter((p) => {
    if (q && !fold(p.name + " " + p.publisher).includes(q)) return false;
    if (
      genres.length &&
      !list(p.genres).some((g) => genres.includes(g.toLowerCase()))
    ) return false;
    if (state.noEmail && p.email_required) return false;
    if (state.verified && p.status !== "verified") return false;
    if (state.logic && p.source !== "logic") return false;
    if (state.fullOnly && p.kind === "demo") return false;
    if (state.key && !list(p.keys).some((k) => keyNote(k) === state.key)) {
      return false;
    }
    return true;
  });
}

// WAV addendum: search by name or publisher (same folding as the main list),
// sorted by name.
export function filterWavPacks(packs, query) {
  const q = fold(String(query).trim());
  return packs
    .filter((p) => !q || fold(p.name + " " + p.publisher).includes(q))
    .sort(byName);
}

export function wavLine(p) {
  const genres = list(p.genres).length ? p.genres.join(", ") : "genres unknown";
  return [
    p.publisher,
    p.licence,
    p.email_required ? "email needed" : "no email",
    genres,
  ].join(" · ");
}

// Returns a number to sort by, or null when the value is unknown.
const SORT_VALUE = {
  status: (p) => STATUS_ORDER[p.status] ?? 3,
  loops: (p) => typeof p.loops === "number" ? p.loops : null,
  tempo: (p) => p.tempo && p.tempo !== "unknown" ? p.tempo.min : null,
  // Keys sort by the first key's note, in C..B order (scale ignored).
  keys: (p) => {
    const k = list(p.keys)[0];
    return k === undefined ? null : NOTES.indexOf(keyNote(k));
  },
};

const byName = (a, b) =>
  a.name.localeCompare(b.name, "en", { sensitivity: "base" });

export function sortPacks(packs, sort, dir) {
  const sign = dir === "desc" ? -1 : 1;
  const value = SORT_VALUE[sort];
  return [...packs].sort((a, b) => {
    if (!value) return sign * byName(a, b);
    const va = value(a), vb = value(b);
    if (va === null && vb !== null) return 1; // unknown always last
    if (vb === null && va !== null) return -1;
    if (va !== vb && va !== null) return sign * (va - vb);
    return byName(a, b); // ties by name, always ascending
  });
}

export function tempoBar(tempo) {
  if (!tempo || tempo === "unknown") return null;
  const span = TEMPO_MAX - TEMPO_MIN;
  const clamp = (n) => Math.min(TEMPO_MAX, Math.max(TEMPO_MIN, n));
  const lo = clamp(tempo.min), hi = clamp(tempo.max);
  return { left: (lo - TEMPO_MIN) / span * 100, width: (hi - lo) / span * 100 };
}
