"""Step 5: fetch the English Wikipedia article source for every film in the catalogue.

Usage: fetch_text.py [MAX_BATCHES]
One request at a time, 50 articles each, waiting whenever Wikipedia asks us to.
Resumable: finished articles are kept in raw/wikipedia.sqlite (compressed) and skipped next time.
"""
import gzip
import http.client
import json
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

from wd import ROOT

API = "https://en.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "film-catalogue-build/0.1 (generic client)", "Accept-Encoding": "gzip"}
BATCH, PAUSE = 50, 1.0


def call(params, tries=8):
    body = urllib.parse.urlencode({"format": "json", "formatversion": 2, "maxlag": 5, **params}).encode()
    for attempt in range(tries):
        wait, why = 5 * 2**attempt, ""
        try:
            with urllib.request.urlopen(urllib.request.Request(API, data=body, headers=HEADERS), timeout=90) as r:
                raw = r.read()
                data = json.loads(gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw)
            if "error" not in data:
                return data
            why = data["error"].get("code")
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
            wait, why = int(e.headers.get("Retry-After") or wait), f"HTTP {e.code}"
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError, json.JSONDecodeError) as e:
            why = type(e).__name__
        print(f"  {why}, waiting {min(wait, 300)}s", flush=True)
        time.sleep(min(wait, 300))
    raise RuntimeError("Wikipedia kept refusing; run again later to resume")


def fetch(titles):
    """{requested title: (final title, revision, wikitext)}, following normalisation, redirects and continuation."""
    params = {"action": "query", "prop": "revisions", "rvprop": "ids|content", "rvslots": "main",
              "redirects": 1, "titles": "|".join(titles)}
    alias, pages, more = {}, {}, {}
    while True:
        data = call({**params, **more})
        q = data["query"]
        for m in q.get("normalized", []) + q.get("redirects", []):
            alias[m["from"]] = m["to"]
        for p in q["pages"]:
            if p.get("revisions"):
                rev = p["revisions"][0]
                pages[p["title"]] = (p["title"], rev["revid"], rev["slots"]["main"]["content"])
        if "continue" not in data:
            break
        more = data["continue"]
    out = {}
    for t in titles:
        end = t
        for _ in range(4):
            end = alias.get(end, end)
        if end in pages:
            out[t] = pages[end]
    return out


def main():
    films = json.loads((ROOT / "build" / "films.json").read_text())
    db = sqlite3.connect(ROOT / "raw" / "wikipedia.sqlite")
    db.execute("CREATE TABLE IF NOT EXISTS source (qid TEXT PRIMARY KEY, title TEXT, revision INTEGER, wikitext BLOB)")
    done = {q for (q,) in db.execute("SELECT qid FROM source")}
    todo = {}  # a few films share one article
    for q, f in films.items():
        if f.get("wikipedia") and q not in done:
            todo.setdefault(urllib.parse.unquote(f["wikipedia"]).replace("_", " "), []).append(q)
    titles = sorted(todo, key=lambda t: -films[todo[t][0]]["links"])
    batches = [titles[i:i + BATCH] for i in range(0, len(titles), BATCH)]
    if len(sys.argv) > 1:
        batches = batches[: int(sys.argv[1])]
    print(f"{len(done)} already here, {len(batches)} batches to fetch", flush=True)
    start, missing = time.time(), []
    for n, batch in enumerate(batches, 1):
        got = fetch(batch)
        missing += [t for t in batch if t not in got]
        db.executemany("INSERT OR REPLACE INTO source VALUES (?,?,?,?)",
                       [(q, title, rev, zlib.compress(text.encode(), 9)) for t, (title, rev, text) in got.items() for q in todo[t]])
        db.commit()
        if n % 20 == 0 or n == len(batches):
            print(f"batch {n}/{len(batches)}, {time.time() - start:.0f}s, {len(missing)} missing", flush=True)
        time.sleep(PAUSE)
    print("missing:", missing[:20])


if __name__ == "__main__":
    main()
