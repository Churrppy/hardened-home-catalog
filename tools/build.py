"""Validate models/ and build catalog.json, the feed the designer fetches.

  python tools/build.py            write catalog.json
  python tools/build.py --check    fail if catalog.json is out of date (nothing is written)
  python tools/build.py --out F    write somewhere else (CI uses this to validate only)

Output is deterministic (sorted by key, no timestamps) so an unchanged catalog never looks like a
change to the designer.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate import FEED_SCHEMA, MAX_FEED_BYTES, load_models  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def build(root: Path = ROOT) -> bytes:
    entries, problems = load_models(root)
    if problems:
        raise SystemExit("Catalog is invalid:\n  " + "\n  ".join(problems))
    entries.sort(key=lambda e: e["key"])
    doc = {"schema": FEED_SCHEMA, "models": entries}
    data = (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if len(data) > MAX_FEED_BYTES:
        raise SystemExit(f"catalog.json would be {len(data)} bytes; the designer accepts at most {MAX_FEED_BYTES}.")
    return data


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="fail if catalog.json is not up to date")
    ap.add_argument("--out", type=Path, help="write the feed here instead of catalog.json")
    args = ap.parse_args(argv)

    data = build()
    target = args.out or ROOT / "catalog.json"
    if args.check:
        if not target.exists() or target.read_bytes() != data:
            print(f"{target.name} is out of date: run python tools/build.py", file=sys.stderr)
            return 1
        print(f"{target.name} is up to date.")
        return 0
    target.write_bytes(data)
    count = len(json.loads(data)["models"])
    print(f"Wrote {target} ({count} models).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
