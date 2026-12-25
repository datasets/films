"""Small Wikidata query client: retries, polite parallelism, on-disk cache."""
import hashlib
import http.client
import json
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "raw" / "wikidata"
HEADERS = {"User-Agent": "film-catalogue-build/0.1 (generic client)", "Accept": "application/sparql-results+json"}


def sparql(query, tries=5):
    """Run a query, returning a list of {var: value}. Successful results are cached by query text."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / (hashlib.sha1(query.encode()).hexdigest() + ".json")
    if path.exists():
        return json.loads(path.read_text())
    body = urllib.parse.urlencode({"query": query, "format": "json"}).encode()
    for attempt in range(tries):
        try:
            req = urllib.request.Request("https://query.wikidata.org/sparql", data=body, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=70) as r:
                rows = json.load(r)["results"]["bindings"]
            out = [{k: v["value"] for k, v in row.items()} for row in rows]
            path.write_text(json.dumps(out, ensure_ascii=False))
            return out
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, json.JSONDecodeError, ConnectionError) as e:
            wait = int(getattr(e, "headers", None) and e.headers.get("Retry-After") or 0) or 5 * 2**attempt
            err = e
            time.sleep(min(wait, 90))
    raise RuntimeError(f"query failed after {tries} tries: {err}\n{query[:300]}")
