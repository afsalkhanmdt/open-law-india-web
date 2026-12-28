"""Offline daily inspection planner. Run locally with the owner's private ledger, never in Pages."""
from collections import Counter
from datetime import date
import json
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl
import re
import sys

ORIGIN = "https://openlawindia.org"
LIMIT = 1600  # leave room for the six fixed URLs, retries and interactive inspections


def read_batch(log):
    batches = [json.loads(x) for x in re.findall(r'INDEX_BATCH (\[.*\])', log)]
    count = re.findall(r'INDEX_COUNT (\d+)', log)
    rows = {p: (first, changed, observed) for batch in batches for p, first, changed, observed in batch}
    if not count or len(rows) != int(count[-1]) or not re.search(r'INDEX_END \d+', log):
        raise ValueError("Incomplete publication log")
    for path in rows:
        if not re.fullmatch(r'/(?!/)[^\s#\\]*', path) or '..' in path.split('/'):
            raise ValueError("Invalid path in log")
    return rows


def plan(rows, ledger, today):
    due = []
    for path, (first, modified, observed) in rows.items():
        rec = ledger.get(path, {})
        if rec.get('observed') != observed:
            rec = {}
        age = (today - date.fromisoformat(first or observed)).days
        checked = rec.get('checked')
        last = (date.fromisoformat(checked)-date.fromisoformat(first or observed)).days if checked else -1
        if checked == str(today):
            continue
        # Always measure day seven. Catch up missed checks without polling indexed URLs forever.
        if age >= 7 and last < 7:
            rank = 0
        elif age >= 14 and last < 14 and rec.get("state") != "indexed":
            rank = 1
        elif age >= 3 and last < 3:
            rank = 2
        elif modified and checked and modified > checked:
            rank = 3
        elif age >= 28 and last < 28 and rec.get("state") != "indexed":
            rank = 4
        elif not checked and (not first or age >= 1):
            rank = 5
        else:
            continue
        due.append((rank, -age, path))
    return [p for _, _, p in sorted(due)]


def classify(path, result):
    if not result.get('coverageState') or not result.get('verdict'):
        raise ValueError("No inspection verdict")
    fetch = result.get("pageFetchState", "")
    reason = result["coverageState"]
    if result.get("robotsTxtState") == "DISALLOWED" or result.get("indexingState", "").startswith("BLOCKED") or fetch not in ("", "SUCCESSFUL", "PAGE_FETCH_STATE_UNSPECIFIED"):
        return "blocked"
    def canonical_key(url):
        parts = urlsplit(url)
        return (parts.scheme, parts.netloc, parts.path, sorted(parse_qsl(parts.query, keep_blank_values=True)))
    if result.get("googleCanonical") and canonical_key(result["googleCanonical"]) != canonical_key(ORIGIN+path):
        return 'alternate'
    if result["verdict"] == "PASS":
        return "indexed"
    if "unknown to Google" in reason:
        return "unknown"
    if result.get("lastCrawlTime") or fetch == "SUCCESSFUL":
        return "crawled"
    if "Discovered" in reason:
        return "discovered"
    return "unresolved"


def record(data, rows, results, today):
    day = str(today)
    ledger = data.setdefault("urls", {})
    daily = data.setdefault("daily", {})
    alerts, errors = [], []
    for path, result in results.items():
        if path not in rows:
            continue
        try:
            state = classify(path, result)
        except (ValueError, AttributeError):
            errors.append(path)
            continue
        first, modified, observed = rows[path]
        rec = ledger.setdefault(path, {})
        if rec.get('observed') != observed:
            rec.clear()
        age = (today-date.fromisoformat(first or observed)).days
        before = rec.get("state")
        rec.update(first=first, observed=observed, checked=day, state=state, reason=result["coverageState"])
        if state == 'indexed':
            rec.setdefault("first_indexed_check", day)
        if result.get("lastCrawlTime"):
            rec["last_crawl"] = result["lastCrawlTime"]
        if age == 7:
            rec["at_seven"] = state
        issue = None
        if state in ('blocked', 'alternate'):
            issue = state
        elif state != 'indexed':
            if before == "indexed":
                issue = "regression"
            elif age >= 14:
                issue = "14+ days"
            elif age >= 7:
                issue = "7+ days"
            elif age >= 3 and state == "unknown":
                issue = "undiscovered"
        if issue and issue != rec.get("alert"):
            alerts.append([issue, path, rec["reason"]])
        rec["alert"] = issue
    for path in list(ledger):
        if path not in rows and (today - date.fromisoformat(ledger[path]['checked'])).days > 45:
            del ledger[path]
    cohort = [p for p, (first, _, _) in rows.items() if first and (today-date.fromisoformat(first)).days == 7]
    measured = [ledger.get(p, {}).get("at_seven") for p in cohort]
    seen = [v for v in ledger.values() if v['checked'] == day]
    delays = [(date.fromisoformat(v["first_indexed_check"])-date.fromisoformat(v["first"])).days
              for v in seen if v.get("first") and v.get("first_indexed_check") == day]
    pct = round(100*measured.count('indexed')/len(cohort), 1) if cohort and None not in measured else None
    counts = Counter(v['state'] for v in seen)
    stats = dict(new=sum(first == day for first,_,_ in rows.values()),
                 checked=len(seen), states=dict(counts),
                 crawled_with_timestamp=sum(bool(v.get("last_crawl")) for v in seen),
                 day7_eligible=len(cohort),
                 day7_checked=len(cohort)-measured.count(None), day7_indexed=measured.count("indexed"),
                 day7_percent=pct, below_target=pct is not None and pct<90,
                 mean_days_until_first_seen_indexed=round(sum(delays)/len(delays), 2) if delays else None)
    daily[day] = stats
    for first, n in Counter(x[0] for x in rows.values() if x[0]).items():
        if first != day:
            earlier = daily.setdefault(first,{})
            earlier["new"] = max(n, earlier.get("new", 0))
    return dict(stats=stats, alerts=alerts, errors=errors, pending=len(plan(rows, ledger, today)))


if __name__ == '__main__':
    # python index_watch.py YYYY-MM-DD checkpoint.log private.json [results.json]
    today = date.fromisoformat(sys.argv[1])
    rows = read_batch(Path(sys.argv[2]).read_text())
    private = Path(sys.argv[3])
    data = json.loads(private.read_text())
    if data.get("schema") != 1 or data.get("site") != ORIGIN:
        raise ValueError("Wrong private ledger")
    if len(sys.argv) == 4:
        due = plan(rows, data.get("urls", {}), today)
        print(json.dumps(dict(due=len(due), paths=due[:LIMIT])))
    else:
        result = record(data, rows, json.loads(Path(sys.argv[4]).read_text()), today)
        private.write_text(json.dumps(data, ensure_ascii=False, separators=(',',':'))+'\n')
        print(json.dumps(result))
