"""Run offline reproduction and exercise the two export paths in a fresh directory."""

import argparse
import csv
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from batch import commit
from benchmark import ROOT
from import_check import check
from surface import inventory, read, require


def run(*args):
    print("+", *args, flush=True)
    subprocess.run([sys.executable, *args], check=True, cwd=ROOT)


def view(page, out):
    subprocess.run(["node", "check_viewer.cjs", page, out], check=True, cwd=ROOT)
    require((out / "review.json").is_file(), "Incomplete viewer test")


def compare(path, expected):
    with path.open() as f, expected.open() as g:
        rows, reference = list(csv.reader(f)), list(csv.reader(g))
    require(len(rows) == len(reference), f"Row count differs for {expected.name}")
    for i, (a, b) in enumerate(zip(rows, reference), 1):
        require(len(a) == len(b), f"Column count differs in row {i}")
        for x, y in zip(a, b):
            if x == y:
                continue
            require(
                math.isclose(float(x), float(y), abs_tol=1e-5, rel_tol=1e-6),
                f"Unexpected value at {expected.name} row {i} / {x} vs {y}",
            )
    print("Matched", expected.name, len(rows) - 1, flush=True)


def verify_batch(work, loader):
    examples = ROOT / "examples"
    queue, exports, output = (work / k for k in ("queue", "batch", "applied"))
    source_files = {
        p: hashlib.sha256(p.read_bytes()).digest()
        for p in examples.rglob("*")
        if p.is_file()
    }
    run("batch.py", "review", examples, queue)
    view(queue, exports)
    session = exports / "review.json"
    packet = json.loads(session.read_text())
    rows = packet["decisions"]
    require(
        len(rows) == 12 and sum(r["decision"] == "open" for r in rows) == 1,
        "Expected eleven approvals",
    )
    run("batch.py", "apply", examples, session, output)
    receipt = json.loads((output / "receipt.json").read_text())
    require(len(receipt) == 6, "Missing parent")
    changed = total = 0
    for item in receipt:
        src, dst = examples / item["file"], output / item["file"]
        before, step = read(src)
        expected = before.copy()
        actual, stride = read(dst)
        expected_ids = []
        tables = {
            r["k"]: r
            for r in rows
            if r["segment"] == item["segment"] and r["decision"] == "keep"
        }
        for k, roi, _ in inventory(before, step):
            if k in tables:
                patch = np.asarray(tables[k]["xyz"], dtype=np.float32)[::step, ::step]
                missing = before[roi][..., 0] < 0
                expected[roi][missing] = patch[missing]
                expected_ids.append(k)
        require(
            set(expected_ids) == set(tables) == set(item["accepted"]),
            "Unexpected accepted set",
        )
        require(
            step == stride and actual.tobytes() == expected.tobytes(),
            "Output grid mismatch",
        )
        count = int((before != expected).any(axis=2).sum())
        require(
            count == item["changed"]
            and count + item["unchanged"] == before.shape[0] * before.shape[1],
            "Receipt mismatch",
        )
        changed += count
        total += before.shape[0] * before.shape[1]
        if loader:
            check(dst, loader)
    require(changed == 363, "Expected 406 minus 43 knots in the skipped gap")
    require(
        all(
            hashlib.sha256(p.read_bytes()).digest() == h
            for p, h in source_files.items()
        ),
        "Source changed",
    )
    print(
        "Selective merge", changed, "changed", total - changed, "unchanged", flush=True
    )

    for mode in ("duplicate", "stale", "boundary", "existing"):
        bad = json.loads(session.read_text())
        choices = bad["decisions"]
        last = next(r for r in reversed(choices) if r["decision"] == "keep")
        if mode == "duplicate":
            choices.append(last)
        if mode == "stale":
            last["parent"] = "different grid"
        if mode == "boundary":
            last["xyz"][0][0][1] += 1
        pkt = work / "bad.json"
        pkt.write_text(json.dumps(bad))
        target = output if mode == "existing" else work / "rejected"
        try:
            commit(examples, pkt, target)
        except ValueError:
            require(
                mode == "existing" or not target.exists(), "Partial batch left behind"
            )
        else:
            raise AssertionError("Invalid batch accepted / " + mode)
    print("Four invalid batches rejected", flush=True)


def verify(args, folder):
    loader = None
    reader = []
    if args.reader:
        sys.path.insert(0, str(args.reader))
        from tifxyz import load_tifxyz

        loader = load_tifxyz
        reader = ["--spiral-fitting", args.reader]
    run("audit.py", folder / "by_scroll.csv")
    compare(folder / "by_scroll.csv", ROOT / "study/by_scroll.csv")
    run("demo.py", folder / "demo")
    run("replay.py", *(["--all", "--cache", args.cache] if args.all else []))
    view(ROOT, folder / "exports")
    run("verify_exports.py", folder / "exports", *reader)
    if loader:
        output = folder / "reader_samples.csv"
        run("reader_check.py", folder / "exports", args.reader, output)
        compare(output, ROOT / "study" / output.name)
    if args.quicklook:
        view(args.quicklook, folder / "short")
        for i in range(7):
            require(
                (folder / "short" / f"{i}.json").read_bytes()
                == (folder / "exports" / f"{i}.json").read_bytes(),
                "Standalone export differs",
            )
    verify_batch(folder, loader)
    if args.all:
        jobs = [
            ("coarse", ["coarse.py"]),
            ("triage", ["triage.py"]),
            ("sensitivity", ["sensitivity.py"]),
            *[
                (key, ["knots.py", key])
                for key in (
                    "knots",
                    "knots_unrestricted",
                    "blocks",
                    "blocks_unrestricted",
                )
            ],
            *[
                (key, ["fieldcheck.py", key])
                for key in ("edges", "edges_unanchored", "support")
            ],
        ]
        for key, cmd in jobs:
            out = folder / (key + ".csv")
            if key == "coarse":
                run(*cmd, out, args.cache)
            elif cmd[0] in ("fieldcheck.py", "sensitivity.py"):
                run(*cmd, "--output", out)
            else:
                run(*cmd, "--cache", args.cache, "--output", out)
            compare(out, ROOT / "study" / out.name)
    print("Offline checks passed", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--reader", type=lambda x: Path(x).resolve())
    ap.add_argument("--cache", type=lambda x: Path(x).resolve(), default=ROOT / "cache")
    ap.add_argument("--quicklook", type=lambda x: Path(x).resolve())
    args = ap.parse_args()
    with TemporaryDirectory() as tmp:
        verify(args, Path(tmp))
