"""Download the official SNAP file, validate it and build TuGraph import tables."""
import argparse
import csv
import gzip
import hashlib
import json
import shutil
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
URL = "https://snap.stanford.edu/data/CollegeMsg.txt.gz"


def write_csv(path, header, records):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proxy", help="Optional HTTPS proxy URL")
    args = parser.parse_args()
    DATA.mkdir(exist_ok=True)
    source = DATA / "CollegeMsg.txt.gz"
    if not source.exists():
        handler = urllib.request.ProxyHandler({"https": args.proxy} if args.proxy else {})
        opener = urllib.request.build_opener(handler)
        partial = source.with_suffix(".gz.part")
        with opener.open(URL, timeout=25) as response, partial.open("wb") as destination:
            shutil.copyfileobj(response, destination)
        partial.replace(source)

    users = set()
    pairs = defaultdict(list)
    with gzip.open(source, "rt", encoding="ascii") as raw:
        for line_number, line in enumerate(raw, 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            src, dst, timestamp = map(int, line.split())
            if min(src, dst, timestamp) <= 0:
                raise ValueError(f"Invalid value on line {line_number}")
            users.update((src, dst))
            pairs[src, dst].append(timestamp)
    count = sum(map(len, pairs.values()))
    if (len(users), len(pairs), count) != (1899, 20296, 59835):
        raise ValueError("Unexpected dataset size. Verify the official snapshot.")
    first = min(map(min, pairs.values()))
    last = max(map(max, pairs.values()))
    write_csv(DATA / "users.csv", ["id"], ((user,) for user in sorted(users)))
    write_csv(DATA / "messages.csv", ["src", "dst", "count", "first_ts", "last_ts"],
              ((a, b, len(times), min(times), max(times))
               for (a, b), times in sorted(pairs.items())))
    summary = {
        "source": URL, "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "nodes": len(users), "pairs": len(pairs), "events": count,
        "self_loops": sum(a == b for a, b in pairs),
        "first_utc": datetime.fromtimestamp(first, timezone.utc).isoformat(),
        "last_utc": datetime.fromtimestamp(last, timezone.utc).isoformat(),
        "elapsed_days": (last - first) / 86400,
    }
    (DATA / "source_stats.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
