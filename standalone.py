"""Bundle a selection of cases into one self-contained file."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def bundle(out, count):
    page = (ROOT / "review.html").read_text()
    records = json.loads(page.split("const records=")[1].split(";\n")[0])[:count]
    entries = []
    for i in range(len(records)):
        raw = (ROOT / f"slices/{i}.js").read_text()
        entries.append(raw.removeprefix(f"openRecord({i},").removesuffix(");"))
    js = (ROOT / "viewer.js").read_text()
    start = js.index(' const s=document.createElement("script");')
    end = js.index("function openRecord(", start)
    js = (
        "const inline=["
        + ",".join(entries)
        + "];\n"
        + js[:start]
        + " openRecord(page,inline[page]);\n}\n"
        + js[end:]
    )
    manifest = json.dumps(records, separators=(",", ":")).replace("<", r"\u003c")
    out.write_text(
        (ROOT / "layout.html")
        .read_text()
        .replace("/*DATA*/", manifest)
        .replace("/*VIEWER*/", js)
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("output", type=Path)
    a.add_argument("--count", type=int, default=6)
    args = a.parse_args()
    bundle(args.output, args.count)
