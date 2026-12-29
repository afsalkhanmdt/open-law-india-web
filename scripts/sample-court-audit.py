"""Fetch the immutable 300-document audit cohort (250 court, 50 other legal texts)."""
import concurrent.futures
import json
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import quote

manifest = json.loads(Path("scripts/document-audit-manifest.json").read_text())
revision = manifest["revision"]
entries = manifest["records"]
assert len(entries) == len({x["path"] for x in entries}) == 300
counts = Counter(x["category"] for x in entries)
assert len(counts) == 30 and set(counts.values()) == {10}
assert sum(x["category"].startswith("courts/") for x in entries) == 250
cache = Path("audit-sample.json")

def valid(data):
    records = data.get("records", [])
    return (data.get("revision") == revision
            and [{k: r.get(k) for k in ("path", "category")} for r in records] == entries
            and all(isinstance(r.get("text"), str) and r["text"].strip() for r in records))

if cache.exists():
    try:
        if valid(json.loads(cache.read_text())):
            print("Using cached pinned 300-document sample")
            raise SystemExit(0)
    except (ValueError, TypeError, AttributeError):
        pass
    cache.unlink()

def fetch(entry):
    url = "https://raw.githubusercontent.com/afsalkhanmdt/open-law-india/" + revision + "/" + quote(entry["path"])
    for attempt in range(6):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return {**entry, "text": response.read().decode("utf-8")}
        except (urllib.error.URLError, TimeoutError) as error:
            if isinstance(error, urllib.error.HTTPError) and error.code not in (429, 500, 502, 503, 504):
                raise
            if attempt == 5:
                raise
            time.sleep(min(60, 2**attempt * 2))

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    records = list(pool.map(fetch, entries))
data = {"revision": revision, "records": records}
assert valid(data)
temporary = cache.with_suffix(".tmp")
temporary.write_text(json.dumps(data, ensure_ascii=False))
temporary.replace(cache)
print("Fetched 300 pinned documents from 30 categories")
