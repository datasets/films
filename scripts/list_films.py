"""Step 1: list candidate films from Wikidata, one year at a time.

Keeps anything typed as a film (or a subclass) with 10 or more Wikipedia languages.
Output: build/candidates.json  {qid: {"links": n, "classes": [qid...], "year": first release year}}
"""
import json
from concurrent.futures import ThreadPoolExecutor

from wd import ROOT, sparql

YEARS = range(1895, 2027)
MIN_LINKS = 10


def qid(uri):
    return uri.rsplit("/", 1)[-1]


def slices(year):
    """Recent years are big enough to time out, so split them by quarter."""
    if year < 1960:
        return [(f"{year}-01-01", f"{year + 1}-01-01")]
    edges = [f"{year}-01-01", f"{year}-04-01", f"{year}-07-01", f"{year}-10-01", f"{year + 1}-01-01"]
    return list(zip(edges, edges[1:]))


def fetch(span):
    a, b = span
    return sparql(
        f"""SELECT ?f ?s ?c ?d WHERE {{
  ?f wdt:P577 ?d . FILTER(?d >= "{a}T00:00:00Z"^^xsd:dateTime && ?d < "{b}T00:00:00Z"^^xsd:dateTime)
  ?f wikibase:sitelinks ?s . FILTER(?s >= {MIN_LINKS})
  ?f wdt:P31 ?c . }}"""
    )


def main():
    film_classes = {qid(r["c"]) for r in sparql("SELECT ?c WHERE { ?c wdt:P279* wd:Q11424 }")}
    spans = [s for y in YEARS for s in slices(y)]
    films = {}
    with ThreadPoolExecutor(4) as pool:
        for i, rows in enumerate(pool.map(fetch, spans), 1):
            for r in rows:
                if qid(r["c"]) not in film_classes:
                    continue
                f = films.setdefault(qid(r["f"]), {"links": int(r["s"]), "classes": [], "year": 9999})
                if qid(r["c"]) not in f["classes"]:
                    f["classes"].append(qid(r["c"]))
                f["year"] = min(f["year"], int(r["d"][:4]))
            if i % 40 == 0 or i == len(spans):
                print(f"{i}/{len(spans)} slices, {len(films)} films", flush=True)
    (ROOT / "build").mkdir(exist_ok=True)
    (ROOT / "build" / "candidates.json").write_text(json.dumps(films, indent=0, sort_keys=True))
    for n in (10, 20):
        print(f"links >= {n}:", sum(f["links"] >= n for f in films.values()))


if __name__ == "__main__":
    main()
