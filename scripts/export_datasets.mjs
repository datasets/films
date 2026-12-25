// Write the three open dataset repos' data files: films (CC0), film-plots (CC BY-SA), film-tone (CC BY-NC).
// Usage: node scripts/export_datasets.mjs [DATASETS_DIR]   (default ~/src/datasets)
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { DatabaseSync } from "node:sqlite";
import { inflateSync } from "node:zlib";
import { sections } from "./wikitext.mjs";

const out = process.argv[2] ?? `${homedir()}/src/datasets`;
const films = JSON.parse(readFileSync("build/films.json"));
const tone = JSON.parse(readFileSync("build/tone_all.json"));
const ids = Object.keys(films).sort((a, b) => films[b].links - films[a].links || a.localeCompare(b));

const cell = (v) => (v == null ? "" : /[",\n\r]/.test((v = String(v).replace(/[\ufeff\u200e\u200f]/g, "").trim())) ? `"${v.replaceAll('"', '""')}"` : v);
function csv(path, header, rows) {
  mkdirSync(path.replace(/\/[^/]*$/, ""), { recursive: true });
  const text = [header, ...rows].map((r) => r.map(cell).join(",")).join("\n") + "\n";
  writeFileSync(path, text);
  console.log(`${path}: ${rows.length} rows, ${(Buffer.byteLength(text) / 1e6).toFixed(1)} MB`);
}
const list = (v) => [...new Set(v ?? [])].join("; ");
const page = (f) => (f.wikipedia ? `https://en.wikipedia.org/wiki/${f.wikipedia}` : "");

csv(`${out}/films/data/films.csv`,
  ["wikidata_id", "title", "original_title", "year", "minutes", "directors", "cast", "countries", "languages", "genres", "awards_won", "awards_nominated", "wikimedia_pages", "imdb_id", "tmdb_id", "wikipedia_url"],
  ids.map((q) => {
    const f = films[q], awards = (kind) => list(Object.keys(f.awards).filter((a) => f.awards[a] === kind).sort());
    return [q, f.title, f.original_title, f.year, f.minutes, list(f.directors), list(f.cast), list(f.countries), list(f.languages), list(f.genres), awards("won"), awards("nominated"), f.links, [...f.imdb].sort()[0], f.tmdb, page(f)];
  }));

csv(`${out}/film-tone/data/film-tone.csv`,
  ["wikidata_id", "title", "year", "basis", "quality", ...tone.axes.map((a) => a.replaceAll(/[ -]/g, "_"))],
  ids.filter((q) => tone.films[q]).map((q) => {
    const t = tone.films[q];
    return [q, films[q].title, films[q].year, t.measured ? "measured" : "estimated", t.quality.toFixed(2), ...t.scores.map((s) => s.toFixed(2))];
  }));

const db = new DatabaseSync("raw/wikipedia.sqlite", { readOnly: true });
const get = db.prepare("SELECT title, revision, wikitext FROM source WHERE qid = ?");
const tidy = (s) => s.replace(/[ \t\u00a0]+/g, " ").replace(/\s+/g, " ").replace(/\{\{Refn[\s\S]*$/, "").replace(/\((?: *[;,])+ */g, "(").replace(/ ?\( *\)/g, "").replace(/ +([,.;:])/g, "$1").trim();
const byDecade = {};
for (const q of ids) {
  const a = get.get(q);
  if (!a) continue;
  const s = sections(inflateSync(a.wikitext).toString());
  const link = `https://en.wikipedia.org/w/index.php?oldid=${a.revision}`;
  const decade = films[q].year < 1960 ? "before-1960" : `${Math.floor(films[q].year / 10) * 10}s`;
  (byDecade[decade] ??= []).push([q, films[q].title, films[q].year, tidy(s.l), tidy(s.p), a.title, link]);
}
for (const [d, rows] of Object.entries(byDecade).sort())
  csv(`${out}/film-plots/data/film-plots-${d}.csv`, ["wikidata_id", "title", "year", "introduction", "plot", "wikipedia_title", "wikipedia_revision_url"], rows);
