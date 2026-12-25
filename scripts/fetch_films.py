"""Step 3: choose which candidates go in, and fetch their details from Wikidata.

A film goes in if it has 20 or more Wikipedia languages; or 10 or more and is recent;
or 10 or more and won or was nominated for a major award; or is in include.txt.
Shorts, and anything under 40 minutes, are left out.
Output: build/films.json
"""
import datetime
import json
import statistics
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from wd import ROOT, sparql

AWARDS = {
    "Q179808": "Palme d'Or", "Q209459": "Golden Lion", "Q154590": "Golden Bear",
    "Q102427": "Oscar, Best Picture", "Q105304": "Oscar, Best International Feature",
    "Q139184": "BAFTA, Best Film", "Q2925687": "BAFTA, Best Film Not in English",
    "Q645595": "César, Best Film", "Q777921": "European Film Award, Best Film",
}
SHORT_FILM = "Q24862"
YEARS = {"Q746574": 1989, "Q107675028": 2021, "Q125933907": 2025}  # wrong on Wikidata, checked against Wikipedia
PROPS = {"P57": "directors", "P364": "languages", "P495": "countries", "P136": "genres",
         "P345": "imdb", "P4947": "tmdb", "P161": "cast", "P1476": "original_title"}
LISTS = {"directors", "languages", "countries", "genres", "imdb", "cast"}


def qid(uri):
    return uri.rsplit("/", 1)[-1]


def batches(items, n=250):
    items = sorted(items)
    return [items[i:i + n] for i in range(0, len(items), n)]


def values(ids):
    return " ".join("wd:" + i for i in ids)


def run(template, ids):
    queries = [template % values(b) for b in batches(ids)]
    with ThreadPoolExecutor(4) as pool:
        return [row for rows in pool.map(sparql, queries) for row in rows]


def labels(ids):
    out = {}
    for r in run('SELECT ?i ?l (LANG(?l) AS ?g) WHERE { VALUES ?i { %s } ?i rdfs:label ?l . FILTER(LANG(?l) IN ("en","mul")) }', ids):
        if r["g"] == "en" or qid(r["i"]) not in out:
            out[qid(r["i"])] = r["l"]
    return out


def main():
    cands = json.loads((ROOT / "build" / "candidates.json").read_text())
    this_year = datetime.date.today().year
    awards = {}
    for r in sparql("SELECT ?f ?a ?p WHERE { VALUES ?a { %s } VALUES ?p { wdt:P166 wdt:P1411 } ?f ?p ?a }" % values(AWARDS)):
        kind = "won" if r["p"].endswith("P166") else "nominated"
        awards.setdefault(qid(r["f"]), {}).setdefault(AWARDS[qid(r["a"])], []).append(kind)

    forced = {line.split()[0] for line in (ROOT / "include.txt").read_text().splitlines() if line.startswith("Q")}
    left_out = {line.split()[0] for line in (ROOT / "exclude.txt").read_text().splitlines() if line.startswith("Q")}
    chosen, why = set(forced), Counter({"include.txt": len(forced)})
    for q, c in cands.items():
        if SHORT_FILM in c["classes"] or q in chosen or q in left_out:
            continue
        rule = ("20+ languages" if c["links"] >= 20 else "recent" if c["year"] >= this_year - 5 else "award" if q in awards else None)
        if rule:
            chosen.add(q)
            why[rule] += 1
    print("chosen by rule:", dict(why))

    films = {q: {"links": cands.get(q, {}).get("links", 0), "year": cands.get(q, {}).get("year"),
                 "awards": {k: ("won" if "won" in v else "nominated") for k, v in awards.get(q, {}).items()},
                 **{name: [] for name in LISTS}} for q in chosen}
    pairs = " ".join("wdt:" + p for p in PROPS)
    entities = set()
    for r in run("SELECT ?f ?p ?v WHERE { VALUES ?f { %s } VALUES ?p { " + pairs + " } ?f ?p ?v }", chosen):
        name, v = PROPS[qid(r["p"])], r["v"]
        if v.startswith("http://www.wikidata.org/entity/"):
            v = qid(v)
            entities.add(v)
        f = films[qid(r["f"])]
        if name in LISTS:
            f[name].append(v)
        else:
            f.setdefault(name, v)
    for r in run("SELECT ?f ?v WHERE { VALUES ?f { %s } ?f wdt:P725 ?v }", chosen):  # voice actors
        v = qid(r["v"])
        if v not in films[qid(r["f"])]["cast"]:
            films[qid(r["f"])]["cast"].append(v)
            entities.add(v)
    # Lengths come in minutes, seconds or hours; psn: is the same value converted to seconds.
    lengths = {}
    for r in run("SELECT ?f ?v WHERE { VALUES ?f { %s } ?f p:P2047 ?s . ?s a wikibase:BestRank ; psn:P2047/wikibase:quantityAmount ?v }", chosen):
        lengths.setdefault(qid(r["f"]), []).append(float(r["v"]) / 60)
    for q, v in lengths.items():
        films[q]["minutes"] = round(statistics.median_low(v))  # several cuts: take the middle one
    for r in run("SELECT ?f ?a WHERE { VALUES ?f { %s } ?a schema:about ?f ; schema:isPartOf <https://en.wikipedia.org/> }", chosen):
        films[qid(r["f"])]["wikipedia"] = r["a"].split("/wiki/", 1)[1]

    names, titles = labels(entities), labels(chosen)
    for q, f in films.items():
        f["title"] = titles.get(q) or f.get("original_title")
        for name in LISTS - {"imdb"}:
            f[name] = [names[v] for v in f[name] if v in names]
        f["languages"] = list(dict.fromkeys("English" if v.endswith(" English") and v[:3] not in ("Old", "Mid") else v for v in f["languages"]))
        f["year"] = YEARS.get(q, f["year"])
    films = {q: f for q, f in films.items() if q in forced or (
        f["title"] and f.get("minutes", 90) >= 40 and not ("minutes" not in f and any("short film" in g for g in f["genres"])))}
    (ROOT / "build" / "films.json").write_text(json.dumps(films, ensure_ascii=False, indent=0, sort_keys=True))
    print(len(films), "films")
    for k in ("directors", "languages", "genres", "cast", "minutes", "imdb", "tmdb", "wikipedia", "awards"):
        print(f"  {k:10} {100 * sum(bool(f.get(k)) for f in films.values()) / len(films):.1f}%")


if __name__ == "__main__":
    main()
