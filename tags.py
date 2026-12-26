"""Builds the tagged region history shown by index.html.

backfill  scan the whole archive (34 GB, kept in cache/); resumes where it stopped
update    add the days published since the last run
serve     show the page at http://127.0.0.1:8000
"""
import argparse
import functools
import gzip
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.request
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import UTC, date, datetime, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from signatures import ORGS, Scanner

ROOT = Path(__file__).resolve().parent
DUMPS = ROOT / "cache" / "regions"
DAYS = ROOT / "cache" / "days"
DATA = ROOT / "data"
DAILY = DATA / "daily"

ARCHIVE = "https://archive.nsupc.dev/"
PASSWORDED = "https://www.nationstates.net/cgi-bin/api.cgi?q=regionsbytag;tags=password"
PUREE = "https://esfalsa.com/puree/data/history.json"
USER_AGENT = "tagged-region-history (https://github.com/audreyreal/tagged-region-history)"

ATTEMPTS = 5
WORKERS = 6
CHUNKS = 24
MIN_REGIONS = 1000


def fetch(url: str, sha1: str | None = None) -> bytes:
    """Download url, retrying on errors and on a body that does not match sha1."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                body = response.read()
            if sha1 and hashlib.sha1(body).hexdigest() != sha1:
                raise OSError(f"SHA1 mismatch for {url}")
            return body
        except Exception:
            if attempt == ATTEMPTS:
                raise
            time.sleep(2**attempt)


def archive_index() -> dict[str, str]:
    """Dump date -> SHA1, oldest first."""
    page = fetch(ARCHIVE).decode()
    found = re.findall(
        r'regions/(\d{4}-\d\d-\d\d)-regions\.xml\.gz">regions</a>.*?<code>([0-9a-f]{40})</code>', page, re.S
    )
    if len(found) < 4000:
        raise RuntimeError(f"{ARCHIVE} lists only {len(found)} region dumps; its page format probably changed")
    return dict(sorted(found))


def load(src: str, sha1: str, cache: bool) -> bytes:
    """Decompressed XML of one region dump."""
    path = DUMPS / f"{src}.xml.gz"
    if cache and path.exists():
        body = path.read_bytes()
        if hashlib.sha1(body).hexdigest() == sha1:
            return gzip.decompress(body)
    body = fetch(f"{ARCHIVE}file/nsarchive/regions/{src}-regions.xml.gz", sha1)
    if cache:
        part = path.with_suffix(".part")
        part.write_bytes(body)
        os.replace(part, path)
    return gzip.decompress(body)


def scan(scanner: Scanner, src: str, sha1: str, cache: bool) -> tuple[int, dict]:
    lu, regions, tags = scanner.scan(load(src, sha1, cache))
    if regions < MIN_REGIONS:
        raise ValueError(f"dump {src} holds only {regions} regions")
    return lu, tags


def game_day(src: str, lu: int) -> str:
    """The day a dump describes: the one before its update. File names are off by one in 2018-2023."""
    updated = datetime.fromtimestamp(lu, UTC).date() if lu else date.fromisoformat(src)
    return (updated - timedelta(days=1)).isoformat()


def slug(name: str) -> str:
    return name.strip().lower().replace(" ", "_")


def passworded() -> set[str]:
    """Slugs of the regions that have a password right now."""
    body = fetch(PASSWORDED).decode()
    regions = re.search(r"<REGIONS>(.*?)</REGIONS>", body, re.S)
    if not regions:
        raise RuntimeError("NationStates returned no password region list")
    text = regions[1].removeprefix("<![CDATA[").removesuffix("]]>")
    return {slug(name) for name in html.unescape(text).split(",")}


def row(src: str, lu: int, tags: dict, locked: set[str]) -> dict:
    """One day's counts. locked holds region slugs."""
    counts = {part: {"lead": Counter(), "extra": Counter()} for part in ("open", "locked")}
    for name, (lead, participants, _evidence, colony) in tags.items():
        part = counts["locked" if colony or slug(name) in locked else "open"]
        part["lead"][lead] += 1
        part["extra"].update(org for org in participants if org != lead)
    return {"d": game_day(src, lu), "src": src, **counts}


def label(org: str) -> str:
    if org in ORGS:
        return ORGS[org][0]
    return org.removeprefix("~").replace("_", " ").title()


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_outputs(rows: list[dict]) -> None:
    by_day = {r["d"]: r for r in sorted(rows, key=lambda r: r["src"])}
    years: dict[int, list[str]] = {}
    orgs = set()
    for day, r in sorted(by_day.items()):
        years.setdefault(int(day[:4]), []).append(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n")
        for part in ("open", "locked"):
            orgs.update(r[part]["lead"], r[part]["extra"])
    for year, lines in years.items():
        write_text(DAILY / f"{year}.jsonl", "".join(lines))
    index = {"years": sorted(years), "labels": {org: label(org) for org in sorted(orgs)}}
    write_text(DATA / "orgs.json", json.dumps(index, ensure_ascii=False, indent=1) + "\n")


def snapshot_puree() -> None:
    """Purée's own total is only a comparison line, so a failure keeps the old copy."""
    try:
        history = {
            datetime.strptime(entry["Date"], "%d %B %Y").date().isoformat(): entry["Count"]
            for entry in json.loads(fetch(PUREE))
        }
    except Exception as error:
        print(f"warning: kept the old Purée totals: {error}", file=sys.stderr)
        return
    write_text(DATA / "puree.json", json.dumps(history, sort_keys=True, indent=0) + "\n")


def day_path(src: str) -> Path:
    return DAYS / f"{src}.json.gz"


def read_day(src: str, rules: str) -> dict | None:
    """Cached tags of one dump, or None when missing or made by other rules."""
    path = day_path(src)
    if not path.exists():
        return None
    day = json.loads(gzip.decompress(path.read_bytes()))
    return day if day["rules"] == rules else None


def scan_chunk(chunk: list[tuple[str, str]], rules: str) -> list[str]:
    """Scan consecutive dumps into cache/days; returns the dates that failed."""
    scanner = Scanner()
    failed = []
    for src, sha1 in chunk:
        if read_day(src, rules):
            continue
        try:
            lu, tags = scan(scanner, src, sha1, cache=True)
        except Exception as error:
            failed.append(src)
            print(f"{src} FAILED: {error}", flush=True)
            continue
        path = day_path(src)
        part = path.with_suffix(".part")
        part.write_bytes(gzip.compress(json.dumps({"rules": rules, "lu": lu, "tags": tags}).encode()))
        os.replace(part, path)
        print(f"{src} {len(tags)} tags", flush=True)
    return failed


def backfill() -> int:
    DUMPS.mkdir(parents=True, exist_ok=True)
    DAYS.mkdir(parents=True, exist_ok=True)
    rules = hashlib.sha1((ROOT / "signatures.py").read_bytes()).hexdigest()
    index = list(archive_index().items())
    size = -(-len(index) // CHUNKS)
    failed = []
    with ProcessPoolExecutor(WORKERS) as pool:
        chunks = [pool.submit(scan_chunk, index[i : i + size], rules) for i in range(0, len(index), size)]
        for chunk in as_completed(chunks):
            failed += chunk.result()

    # Dumps do not record passwords. A region locked today counts as locked on
    # past days for as long as it was tagged without a break.
    live = passworded()
    rows = []
    for src, _ in reversed(index):
        if src in failed:
            continue
        day = read_day(src, rules)
        live &= {slug(name) for name in day["tags"]}
        rows.append(row(src, day["lu"], day["tags"], live))
    write_outputs(rows)
    snapshot_puree()
    print(f"{len(rows)} dumps counted")
    if failed:
        print(f"{len(failed)} dates failed: {', '.join(sorted(failed))}", file=sys.stderr)
    return 1 if failed else 0


def update() -> int:
    rows = [json.loads(line) for path in sorted(DAILY.glob("*.jsonl")) for line in path.open(encoding="utf-8")]
    if not rows:
        print("no history in data/daily; run: python tags.py backfill", file=sys.stderr)
        return 1
    newest = max(r["src"] for r in rows)
    missing = [(src, sha1) for src, sha1 in archive_index().items() if src > newest]
    if missing:
        locked = passworded()
        scanner = Scanner()
        for src, sha1 in missing:
            lu, tags = scan(scanner, src, sha1, cache=False)
            rows.append(row(src, lu, tags, locked))
            print(f"{src} {len(tags)} tags", flush=True)
        write_outputs(rows)
    else:
        print("up to date")
    snapshot_puree()
    return 0


def serve() -> int:
    handler = functools.partial(SimpleHTTPRequestHandler, directory=ROOT)
    with ThreadingHTTPServer(("127.0.0.1", 8000), handler) as server:
        print("http://127.0.0.1:8000", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("backfill", "update", "serve"))
    sys.exit({"backfill": backfill, "update": update, "serve": serve}[parser.parse_args().command]())
