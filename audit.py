"""Recount paired errors, mask coverage and CT proxies without a numerical runtime."""

import csv
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "study"


def load(name):
    with (ROOT / name).open() as f:
        return list(csv.DictReader(f))


def report(rows, expected):
    groups = defaultdict(dict)
    for r in rows:
        key = (r.get("shard"), r["case"], r["id"], r["n"])
        method = r["method"]
        assert method not in groups[key]
        groups[key][method] = r
    assert len(groups) == expected
    methods = ["main", "Koiter", "RimFit", "Koiter+RimFit", "v0.1", "PlyStitch"]
    print(
        f"{len(groups)} masks on {len(set(k[2].split('-')[0] for k in groups))} scrolls"
    )
    print(
        "method           nodes    RMSE   >2    >4     max     rev   wins by PlyStitch"
    )
    for method in methods:
        values = [v[method] for v in groups.values()]
        n, s, a, b, r = [
            sum(float(t[k]) for t in values)
            for k in ["n", "sse", "gt2", "gt4", "reversed"]
        ]
        wins = sum(
            float(v["PlyStitch"]["sse"]) < float(v[method]["sse"])
            for v in groups.values()
        )
        peak = max(float(v["peak"]) for v in values)
        print(
            f"{method:15} {int(n):6}  {math.sqrt(s / n):6.4f} {int(a):5} {int(b):5}  {peak:6.3f} {int(r):4}   {wins if method != 'PlyStitch' else '-'}"
        )
    return groups


def by_scroll(groups, out):
    with out.open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "partition",
                "scroll",
                "method",
                "cases",
                "nodes",
                "rmse",
                "gt2",
                "gt4",
                "peak",
                "reversed",
            ]
        )
        for label, g in groups.items():
            for roll in sorted({k[2].split("-")[0] for k in g}):
                for method in next(iter(g.values())):
                    values = [
                        v[method] for k, v in g.items() if k[2].split("-")[0] == roll
                    ]
                    n, s, a, b, r = [
                        sum(float(t[k]) for t in values)
                        for k in ["n", "sse", "gt2", "gt4", "reversed"]
                    ]
                    w.writerow(
                        [
                            label,
                            roll,
                            method,
                            len(values),
                            int(n),
                            math.sqrt(s / n),
                            int(a),
                            int(b),
                            max(float(t["peak"]) for t in values),
                            int(r),
                        ]
                    )


if __name__ == "__main__":
    d = load("paired.csv")
    groups = {}
    for label, rows, n in [
        ("original", [r for r in d if r["shard"] != "13"], 200),
        ("holdout", [r for r in d if r["shard"] == "13"], 40),
        ("outlines", load("stress.csv"), 12),
    ]:
        print(label)
        groups[label] = report(rows, n)
    assert {k[2].split("-")[0] for k in groups["holdout"]}.isdisjoint(
        {k[2].split("-")[0] for k in groups["original"]}
    )
    assert {k[2] for k in groups["outlines"]}.isdisjoint(
        {k[2] for k in groups["holdout"]}
    )
    print("Existing gaps   nodes, % below rim P10, m7 nodes, % m7 >= 128")
    d = load("natural.csv")
    for method in dict.fromkeys(r["method"] for r in d):
        v = [r for r in d if r["method"] == method]
        assert len(set((r["segment"], r["hole"]) for r in v)) == len(v) == 12

        def rate(k):
            subset = [(int(r["nodes"]), float(r[k])) for r in v if r[k]]
            n = sum(i for i, _ in subset)
            return n, round(sum(i * s for i, s in subset) / n, 3)

        print(method, *rate("below_p10_pct"), *rate("m7_ge128_pct"))
    if len(sys.argv) > 1:
        by_scroll(groups, Path(sys.argv[1]))
