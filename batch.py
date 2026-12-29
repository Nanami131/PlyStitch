"""Build one offline review queue and apply its accepted edits to new tifxyz grids."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from ply import write_merged
from review import Book
from surface import box, digest, inventory, propose, read, require


def discover(root):
    require(root.is_dir(), "Expected a segment or folder of segments")
    if (root / "meta.json").is_file():
        return {root.name: root}
    sources = {}
    for path in sorted(root.rglob("*.tifxyz")):
        if not path.is_dir():
            continue
        rel = path.relative_to(root)
        if rel.name == "source.tifxyz" and len(rel.parts) > 1:
            rel = rel.parent
        require(str(rel) not in sources, "Ambiguous segment name")
        sources[str(rel)] = path
    require(sources, "No tifxyz segments found")
    return sources


def review(root, output, ct=None, holes=None):
    sources = discover(root)
    require(not holes or len(sources) == 1, "Choose a single segment for --holes")
    output.mkdir(parents=True, exist_ok=False)
    book = Book(output)
    log = []
    for name, src in sources.items():
        try:
            p, step = read(src)
        except (OSError, ValueError, KeyError, TypeError) as e:
            log.append(dict(segment=name, status="error", reason=str(e)))
            continue
        parent = digest(p)
        scan = ct or src.parent / "ct"
        seen = set()
        for k, roi, q in inventory(p, step):
            if holes and k not in holes:
                continue
            seen.add(k)
            entry = dict(segment=name, k=k)
            log.append(entry)
            if (
                not str(scan).startswith("https://")
                and not (Path(scan) / ".zarray").is_file()
            ):
                if not (Path(scan) / f"{k}.npz").is_file():
                    entry.update(status="no crop")
                    continue
            try:
                v, o = box(scan, q, k)
                grids = propose(q, v, o, step)
            except (
                ValueError,
                KeyError,
                OSError,
                RuntimeError,
                TypeError,
                IndexError,
            ) as e:
                entry.update(status="error", reason=str(e))
                continue
            book.add(
                f"{name} / {k}",
                "Existing gap",
                "Check nearby sections and native knots. Leave a break open if you cannot follow the layer.",
                grids,
                v,
                o,
                name,
                k,
                step,
                "v0.1",
                roi=[s.start for s in roi],
                parent=parent,
            )
            item = book.items[-1]
            entry.update(
                status="ready",
                index=len(book.items) - 1,
                **{
                    key: item[key]
                    for key in (
                        "n",
                        "nodes",
                        "dark",
                        "after",
                        "priority",
                        "warning",
                        "stats",
                    )
                },
            )
        for k in sorted(set(holes or []) - seen):
            log.append(dict(segment=name, k=k, status="unsupported"))
        if not seen and not holes:
            log.append(dict(segment=name, status="no supported gaps"))
    (output / "queue.json").write_text(json.dumps(log, indent=2))
    require(book.items, "No reviewable gaps. See queue.json for coverage and errors.")
    print(
        len(book.items),
        "ready.",
        len(log) - len(book.items),
        "other entries in queue.json",
    )
    print(output / "review.html")
    if any(row["status"] in ("error", "unsupported") for row in log):
        raise SystemExit("Partial review. Check queue.json before applying edits.")


def commit(root, session, output):
    sources = discover(root)
    require(not output.exists(), "Choose a new output directory")
    packet = json.loads(session.read_text())
    require(packet["format"] == "PlyStitch-2", "Choose a saved review file")
    groups = defaultdict(list)
    used = set()
    for record in packet["decisions"]:
        name, k = record["segment"], record["k"]
        require(
            name in sources and (name, k) not in used, "Unknown or duplicate decision"
        )
        used.add((name, k))
        require(record["decision"] in ("keep", "open"), "Invalid decision")
        if record["decision"] == "keep":
            groups[name].append(record)
    require(groups, "No accepted repairs")
    receipt = []
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as stage:
        folder = Path(stage) / "copies"
        folder.mkdir()
        for name, records in groups.items():
            src = sources[name]
            p, step = read(src)
            before = digest(p)
            require(
                all(r.get("parent") in (None, before) for r in records),
                "Parent grid changed",
            )
            dst = folder / (src.relative_to(root) if src != root else src.name)
            dst.parent.mkdir(parents=True, exist_ok=True)
            count = write_merged(src, dst, p, step, records)
            result, scale = read(dst)
            require(
                scale == step and digest(read(src)[0]) == before,
                "Source or scale changed",
            )
            receipt.append(
                dict(
                    segment=name,
                    file=str(dst.relative_to(folder)),
                    accepted=[r["k"] for r in records],
                    changed=count,
                    unchanged=p.shape[0] * p.shape[1] - count,
                    before=before,
                    after=digest(result),
                )
            )
        (folder / "receipt.json").write_text(json.dumps(receipt, indent=2))
        require(not output.exists(), "Destination exists")
        folder.rename(output)
    print(len(groups), "new segments.", output / "receipt.json")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="action", required=True)
    for action in ["review", "apply"]:
        p = sub.add_parser(action)
        p.add_argument("root", type=Path)
        if action == "review":
            p.add_argument(
                "--ct", help="Shared registered level-0 Zarr or per-hole CT folder"
            )
            p.add_argument("--holes", type=int, nargs="+")
        else:
            p.add_argument("session", type=Path)
        p.add_argument("output", type=Path)
    args = vars(ap.parse_args())
    {"review": review, "apply": commit}[args.pop("action")](**args)
