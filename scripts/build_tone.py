"""Step 2: reduce the tag scores to tone axes and a quality score.

Reads raw/genome-2021/. Output: build/tone.json {imdb_id: {"title", "scores": [..], "quality", "rating"}}
Uses the tag scores and film metadata only, not the review text in the download.
"""
import csv
import json
import statistics as st
from array import array

from axes import AXES, BAD, GOOD, split
from wd import ROOT

RAW = ROOT / "raw" / "genome-2021"


def standardise(values):
    mean, sd = st.fmean(values), st.pstdev(values) or 1.0
    return [(v - mean) / sd for v in values]


def average(columns):
    return standardise([st.fmean(row) for row in zip(*columns)])


def main():
    wanted = {t for tags in [*AXES.values(), GOOD, BAD] for t in split(tags)}
    with (RAW / "tagdl.csv").open(newline="") as f:
        rows = csv.reader(f)
        next(rows)
        by_tag = {}
        for tag, item, score in rows:
            if tag in wanted:
                by_tag.setdefault(tag, {})[int(item)] = float(score)
    missing = sorted(wanted - by_tag.keys())
    print("tags not in the dataset, ignored:", missing or "none")

    meta = {}
    with (RAW / "metadata_updated.json").open() as f:
        for line in f:
            m = json.loads(line)
            meta[m["item_id"]] = m

    scored = next(iter(by_tag.values())).keys()
    assert all(c.keys() == scored for c in by_tag.values()), "tags cover different films"
    items = sorted(scored & meta.keys())
    print("scored films with no metadata, dropped:", sorted(scored - meta.keys()))
    z = {tag: array("f", standardise([col[i] for i in items])) for tag, col in by_tag.items()}

    axes = {name: average([z[t] for t in split(tags) if t in z]) for name, tags in AXES.items()}
    good, bad = (average([z[t] for t in split(tags) if t in z]) for tags in (GOOD, BAD))

    ratings = standardise([meta[i]["avgRating"] for i in items])
    quality = standardise([r * 2 + g - b for r, g, b in zip(ratings, good, bad)])

    out = {}
    for n, i in enumerate(items):
        m = meta[i]
        out["tt" + m["imdbId"].zfill(7)] = {
            "title": m["title"], "director": m["directedBy"], "rating": m["avgRating"],
            "quality": round(quality[n], 3), "scores": [round(axes[a][n], 3) for a in AXES],
        }
    (ROOT / "build").mkdir(exist_ok=True)
    (ROOT / "build" / "tone.json").write_text(json.dumps({"axes": list(AXES), "films": out}, ensure_ascii=False))
    print(len(out), "films,", len(AXES), "axes")
    for a in AXES:
        best = sorted(range(len(items)), key=lambda n: -axes[a][n])[:5]
        print(f"{a:18}", " | ".join(meta[items[n]]["title"] for n in best))


if __name__ == "__main__":
    main()
