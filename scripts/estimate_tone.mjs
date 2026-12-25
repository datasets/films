// Step 6: estimate tone axes and quality from Wikipedia text and Wikidata facts, for films without tag scores.
// Learns from films that have both. Method: weighted words (TF-IDF) and ridge regression, no packages needed.
//
//   node scripts/estimate_tone.mjs --test    measure accuracy on held-out films, write nothing
//   node scripts/estimate_tone.mjs           fit on all films with tag scores, write build/tone_all.json
import { DatabaseSync } from "node:sqlite";
import { readFileSync, writeFileSync } from "node:fs";
import { inflateSync } from "node:zlib";
import { sections } from "./wikitext.mjs";

const root = new URL("..", import.meta.url);
const load = (p) => JSON.parse(readFileSync(new URL(p, root), "utf8"));
function words(text, prefix, counts) {
  const w = text.toLowerCase().match(/[a-zà-ÿ][a-zà-ÿ'-]{2,}/g) ?? [];
  for (let i = 0; i < w.length; i++) {
    for (const t of i ? [w[i], w[i - 1] + " " + w[i]] : [w[i]]) {
      const k = prefix + ":" + t;
      counts.set(k, (counts.get(k) ?? 0) + 1);
    }
  }
}

function featurise(f, wikitext) {
  const text = new Map(), facts = new Map();
  if (wikitext) for (const [k, v] of Object.entries(sections(wikitext))) words(v, k, text);
  for (const k of ["genres", "directors", "countries", "languages", "cast"]) for (const v of f[k]) facts.set(k + "=" + v, 1);
  facts.set("decade=" + Math.floor(f.year / 10), 1);
  return [text, facts];
}

/** Turn token counts into sparse unit vectors, using only words seen often enough in the training films. */
function vectoriser(train) {
  const df = [new Map(), new Map()];
  for (const row of train) row.forEach((m, g) => { for (const t of m.keys()) df[g].set(t, (df[g].get(t) ?? 0) + 1); });
  const index = new Map();
  const idf = [];
  df.forEach((d, g) => {
    for (const [t, n] of d) if (n >= (g ? 4 : 10) && n < 0.4 * train.length) { index.set(g + t, idf.length); idf.push(Math.log(train.length / n)); }
  });
  const vec = (row) => {
    const ids = [], vals = [];
    row.forEach((m, g) => {
      const at = vals.length;
      let norm = 0;
      for (const [t, n] of m) {
        const i = index.get(g + t);
        if (i === undefined) continue;
        const v = (1 + Math.log(n)) * idf[i];
        ids.push(i); vals.push(v); norm += v * v;
      }
      const scale = (g ? 0.7 : 1) / (Math.sqrt(norm) || 1);
      for (let j = at; j < vals.length; j++) vals[j] *= scale;
    });
    return { ids: Int32Array.from(ids), vals: Float64Array.from(vals) };
  };
  return { vec, size: idf.length };
}

/** Ridge regression for many outputs at once, by conjugate gradients on (XX' + lambda I) A = Y. Returns weights X'A. */
function ridge(X, Y, size, lambda, iterations = 40) {
  const n = X.length, k = Y[0].length;
  const T = (A) => { // X' A
    const W = new Float64Array(size * k);
    for (let i = 0; i < n; i++) for (let j = 0; j < X[i].ids.length; j++) {
      const o = X[i].ids[j] * k, v = X[i].vals[j];
      for (let c = 0; c < k; c++) W[o + c] += v * A[i * k + c];
    }
    return W;
  };
  const A = new Float64Array(n * k), R = new Float64Array(n * k);
  Y.forEach((y, i) => R.set(y, i * k));
  const P = R.slice();
  const dots = (U, V) => { const d = new Float64Array(k); for (let i = 0; i < U.length; i++) d[i % k] += U[i] * V[i]; return d; };
  let rr = dots(R, R);
  for (let it = 0; it < iterations; it++) {
    const W = T(P), Q = new Float64Array(n * k);
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < X[i].ids.length; j++) { const o = X[i].ids[j] * k, v = X[i].vals[j]; for (let c = 0; c < k; c++) Q[i * k + c] += v * W[o + c]; }
      for (let c = 0; c < k; c++) Q[i * k + c] += lambda * P[i * k + c];
    }
    const pq = dots(P, Q), next = new Float64Array(k);
    for (let i = 0; i < A.length; i++) { const a = rr[i % k] / (pq[i % k] || 1); A[i] += a * P[i]; R[i] -= a * Q[i]; next[i % k] += R[i] * R[i]; }
    for (let i = 0; i < P.length; i++) P[i] = R[i] + (next[i % k] / (rr[i % k] || 1)) * P[i];
    rr = next;
  }
  return T(A);
}

function fitPredict(trainRows, trainY, testRows, lambda) {
  const { vec, size } = vectoriser(trainRows);
  const k = trainY[0].length;
  const mean = Array.from({ length: k }, (_, c) => trainY.reduce((s, y) => s + y[c], 0) / trainY.length);
  const W = ridge(trainRows.map(vec), trainY.map((y) => y.map((v, c) => v - mean[c])), size, lambda);
  return testRows.map((row) => {
    const x = vec(row), out = mean.slice();
    for (let j = 0; j < x.ids.length; j++) for (let c = 0; c < k; c++) out[c] += x.vals[j] * W[x.ids[j] * k + c];
    return out;
  });
}

function correlation(a, b) {
  const n = a.length, ma = a.reduce((s, v) => s + v) / n, mb = b.reduce((s, v) => s + v) / n;
  let ab = 0, aa = 0, bb = 0;
  for (let i = 0; i < n; i++) { ab += (a[i] - ma) * (b[i] - mb); aa += (a[i] - ma) ** 2; bb += (b[i] - mb) ** 2; }
  return ab / Math.sqrt(aa * bb);
}

const films = load("build/films.json"), tone = load("build/tone.json");
const names = [...tone.axes, "quality"];
const db = new DatabaseSync(new URL("raw/wikipedia.sqlite", root).pathname, { readOnly: true });
const text = new Map(db.prepare("SELECT qid, wikitext FROM source").all().map((r) => [r.qid, r.wikitext]));
const get = (q) => { const t = text.get(q); return t ? inflateSync(t).toString() : ""; };
const target = (f) => { const t = f.imdb.map((i) => tone.films[i]).find(Boolean); return t && [...t.scores, t.quality]; };
const LAMBDA = 1;

if (process.argv.includes("--test")) {
  const known = Object.entries(films).filter(([q, f]) => target(f) && text.has(q)).map(([q, f]) => ({ year: f.year, row: featurise(f, get(q)), y: target(f), h: Number(q.slice(1)) % 10 }));
  const splits = { "random tenth": (f) => f.h === 0, "2011 on, learning from earlier": (f) => f.year >= 2011 };
  const table = {};
  for (const [label, isTest] of Object.entries(splits)) {
    const train = known.filter((f) => !isTest(f)), test = known.filter(isTest);
    const pred = fitPredict(train.map((f) => f.row), train.map((f) => f.y), test.map((f) => f.row), LAMBDA);
    const r = names.map((_, c) => correlation(pred.map((p) => p[c]), test.map((f) => f.y[c])));
    table[label] = r;
    console.log(`${label}: ${train.length} to learn from, ${test.length} tested, average correlation ${(r.slice(0, -1).reduce((a, b) => a + b) / (r.length - 1)).toFixed(2)}`);
  }
  const order = names.map((_, c) => c).sort((a, b) => Object.values(table)[1][b] - Object.values(table)[1][a]);
  for (const c of order) console.log(names[c].padEnd(18), Object.values(table).map((r) => r[c].toFixed(2)).join("   "));
} else {
  const all = Object.entries(films), known = all.filter(([q, f]) => target(f) && text.has(q));
  const todo = all.filter(([, f]) => !target(f));
  const pred = fitPredict(known.map(([q, f]) => featurise(f, get(q))), known.map(([, f]) => target(f)), todo.map(([q, f]) => featurise(f, get(q))), LAMBDA);
  const out = {};
  const put = (q, y, measured) => { out[q] = { measured, scores: y.slice(0, -1).map((v) => +v.toFixed(3)), quality: +y.at(-1).toFixed(3) }; };
  for (const [q, f] of all) if (target(f)) put(q, target(f), true);
  todo.forEach(([q], i) => put(q, pred[i], false));
  writeFileSync(new URL("build/tone_all.json", root), JSON.stringify({ axes: tone.axes, films: out }));
  console.log(`${known.length} films learned from, ${todo.length} estimated, ${Object.keys(out).length} in total`);
}
