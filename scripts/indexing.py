"""Build an incremental public sitemap. Never store Google inspection results here."""
import concurrent.futures
import datetime as dt
import hashlib
import html
import json
import os
from pathlib import Path
import re
import sys
import time

from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
import xml.etree.ElementTree as ET

if __package__:
    from . import seo
else:
    import seo

SITE = "https://openlawindia.org"
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("", NS)
STATE = "/indexing-state.json"
RECENT = "/sitemap-recent.xml"
ROOTS = ("/recent/", "/laws/courts/recent/", "/proposals/")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def read_live(path, bootstrap=False):
    if not path.startswith("/") or path.startswith("//") or "#" in path:
        raise ValueError("Unexpected publication path")
    for delay in (0, 2, 6):
        time.sleep(delay)
        try:
            url = SITE + path
            if path.endswith((".json", ".xml")):
                url += "?verify=" + str(time.time_ns())
            with urlopen(Request(url, headers={"User-Agent": "OpenLawIndia-PublicationCheck/1.0"}), timeout=20) as r:
                if r.status != 200 or r.url != url:
                    raise ValueError("Redirect or bad HTTP status for " + path)
                if "noindex" in r.headers.get("X-Robots-Tag", "").lower():
                    raise ValueError("Blocked by HTTP header: " + path)
                return r.read().decode("utf-8")
        except (OSError, ValueError) as exc:
            if isinstance(exc, HTTPError) and exc.code == 404 and bootstrap:
                # Don't reset history on a transient missing manifest.
                if RECENT not in read_live("/sitemap.xml"):
                    return None
            if delay == 6:
                raise


def locations(tree):
    result = []
    for loc in tree.findall(".//{*}loc"):
        if not loc.text or not loc.text.startswith(SITE + "/"):
            raise ValueError("Off-site URL in sitemap")
        result.append(loc.text[len(SITE):])
    if not result or len(set(result)) != len(result):
        raise ValueError("Missing or duplicate sitemap entry")
    return result


def verify_page(path, page):
    head, sep, body = page.partition("</head>")
    if not sep or re.findall(r'<link rel="canonical" href="([^"]+)"', head) != [html.escape(SITE+path, quote=True)]:
        raise ValueError("Incorrect canonical: " + path)
    if re.search(r'<meta\b[^>]*(?:robots|googlebot)[^>]*\bnoindex\b', head, re.I):
        raise ValueError("Blocked page: " + path)
    if '<div id="app"' not in body:
        raise ValueError("Missing page content: " + path)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def verify_https_redirect(path, opener=None):
    """Check the live redirect without following it or touching Cloudflare settings."""
    if not path.startswith("/") or path.startswith("//"):
        raise ValueError("Invalid redirect probe")
    opener = opener or build_opener(NoRedirect())
    try:
        with opener.open(Request("http://openlawindia.org"+path, method="GET", headers={"User-Agent":"OpenLawIndia-PublicationCheck/1.0"}), timeout=20):
            raise ValueError("HTTP URL served without redirect: "+path)
    except HTTPError as err:
        if err.code not in (301,308) or err.headers.get("Location") != SITE+path:
            raise ValueError("Incorrect HTTPS redirect: "+path) from err
    print("HTTPS permanent redirect verified:",path)

def digest(path, page):
    # Ignore navigation, changing script hashes, analytics and purely visual changes.
    verify_page(path, page)
    main = page.split('<div id="app"', 1)[1].split('>', 1)[1].split('</main>', 1)[0]
    main = re.sub(r'<(script|style)\b[^>]*>.*?</\1>', '', main, flags=re.S|re.I)
    links = re.findall(r'(?:href|src|data)="([^"]*)"', main)
    text = ' '.join(html.unescape(re.sub(r'<[^>]*>', ' ', main)).split())
    if not text:
        raise ValueError("Empty page: " + path)
    payload=[text, links]
    # Metadata-only improvements on the current priority cohort belong in the rolling
    # recent sitemap. Preserve existing hashes for the untouched archive.
    article=re.fullmatch(r"/laws/constitution/art-([0-9a-z-]+)/",path)
    if path=="/bills/integrated-gst-2026/" or article and article[1] in seo.RELATED:
        header=page.split("</head>",1)[0]
        payload.append(re.findall(r'<title>.*?</title>|<meta name="description" content="[^"]*">',header,re.S))
    return hashlib.sha256(json.dumps(payload).encode()).hexdigest()


def evolve(current, previous, today):
    initial = previous is None
    old = {} if initial else previous["pages"]
    if not initial and (previous["schema"] != 1 or not old or previous["as_of"] > str(today)):
        raise ValueError("Invalid prior publication history")
    pages, recent, check = {}, [], []
    for path, fingerprint in sorted(current.items()):
        prev = old.get(path)
        if not prev:
            # Existing URLs predate tracking. No fabricated publication or modification dates.
            changed = None if initial else str(today)
            row = dict(hash=fingerprint, first=changed, modified=changed, observed=str(today))
        else:
            row = dict(prev)
            if fingerprint != prev["hash"]:
                row.update(hash=fingerprint, modified=str(today))
        pages[path] = row
        baseline = not row["first"] and re.fullmatch(r'/(?:bills/.+|proposals/.+|laws/courts/recent/[0-9a-f]{24})/', path)
        stamp = row["modified"] or (row["observed"] if baseline else None)
        if path in ROOTS or (stamp and 0 <= (today-dt.date.fromisoformat(stamp)).days < 30):
            recent.append(path)
        if prev and prev["hash"] != fingerprint or (not initial and not prev):
            check.append(path)
    return dict(schema=1, as_of=str(today), pages=pages, recent=recent, check=check)


def save_xml(path, root):
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def publish(out, previous, today, run):
    index = ET.parse(out/"sitemap.xml").getroot()
    maps, current = {}, {}
    for path in locations(index):
        if path == RECENT:
            continue
        if not re.fullmatch(r"/sitemap-[a-z-]+\.xml", path):
            raise ValueError("Unexpected sitemap path")
        root = ET.parse(out/path[1:]).getroot()
        maps[path] = root
        for url in locations(root):
            if url in current:
                continue
            if url.startswith("/reader/?path="):
                current[url] = "directory"
                continue
            if not url.endswith("/") or ".." in url.split("/") or "//" in url:
                raise ValueError("Invalid page URL: " + url)
            current[url] = digest(url, (out/url.strip("/")/"index.html").read_text())
    state = evolve(current, previous, today)
    state["run"] = run
    if len(state["recent"]) > 50000:
        raise ValueError("Recent sitemap needs partitioning")
    recent = ET.Element("{%s}urlset" % NS)
    for url in state["recent"]:
        entry = ET.SubElement(recent, "{%s}url" % NS)
        ET.SubElement(entry, "{%s}loc" % NS).text = SITE+url
    maps[RECENT] = recent
    for path, root in maps.items():
        for entry in root:
            url = entry.find("{*}loc").text[len(SITE):]
            stamp = state["pages"][url]["modified"]
            if stamp:
                ET.SubElement(entry, "{%s}lastmod" % NS).text = stamp
        save_xml(out/path[1:], root)
    if RECENT not in locations(index):
        entry = ET.SubElement(index, "{%s}sitemap" % NS)
        ET.SubElement(entry, "{%s}loc" % NS).text = SITE+RECENT
    save_xml(out/"sitemap.xml", index)
    (out/STATE[1:]).write_text(json.dumps(state, separators=(",", ":")))
    print("Indexable URLs:", len(current), "recent:", len(state["recent"]), "new or updated:", len(state["check"]))
    return state


def verify(run):
    for delay in (0, 5, 10, 20, 30):
        time.sleep(delay)
        try:
            state = json.loads(read_live(STATE))
            if state["run"] != run:
                raise ValueError("Waiting for the current deployment")
            if RECENT not in locations(ET.fromstring(read_live("/sitemap.xml"))):
                raise ValueError("Missing recent sitemap")
            if locations(ET.fromstring(read_live(RECENT))) != state["recent"]:
                raise ValueError("Recent sitemap differs from build")
            break
        except (OSError, ValueError):
            if delay == 30:
                raise
    targets = set(state["check"]) | set(ROOTS) | {"/"}
    targets &= state["pages"].keys()
    def inspect(path):
        verify_page(path, read_live(path))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(inspect, sorted(targets)))
    print("Live canonical pages verified:", len(targets))
    # Checkpoint logs expose only already-public paths and publication dates.
    # Keep the earlier cohorts available after missed checks or delayed indexing.
    cutoff = str(dt.date.fromisoformat(state["as_of"]) - dt.timedelta(days=44))
    rows = [[p, r["first"], r["modified"], r["observed"]] for p, r in state["pages"].items()
            if (r["modified"] or r["observed"]) >= cutoff and (r["modified"] or p in state["recent"])]
    print("INDEX_COUNT", len(rows))
    for i in range(0, len(rows), 20):
        print("INDEX_BATCH", json.dumps(rows[i:i+20], separators=(",", ":")))
    print("INDEX_END", run)


if __name__ == "__main__":
    run_id = os.environ["GITHUB_RUN_ID"]
    if sys.argv[1] == "build":
        raw = read_live(STATE, bootstrap=True)
        publish(Path("dist"), None if raw is None else json.loads(raw), dt.datetime.now(IST).date(), run_id)
    elif sys.argv[1] == "verify":
        verify(run_id)
        for path in ("/", "/laws/constitution/art-032/", "/bills/integrated-gst-2026/"):
            verify_https_redirect(path)
    else:
        raise SystemExit("Specify build or verify")
