"""Build an incremental public sitemap. Never store Google inspection results here."""
import concurrent.futures
import datetime as dt
import hashlib
import html
import http.client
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


COURT_INDEX = "/sitemap-courts.xml"
SUPREME_SHARD = "/sitemap-courts-supreme-court-0001.xml.gz"
COURT_GROUP_SIZE = 50


def court_index_groups(root):
    """Partition the legacy court sitemap without changing any shard URL."""
    if root.tag != "{%s}sitemapindex" % NS:
        raise ValueError("Expected legacy court sitemap index")
    paths = locations(root)
    if paths.count(SUPREME_SHARD) != 1:
        raise ValueError("Missing Supreme Court sitemap")
    numbered = {}
    for path in paths:
        if path == SUPREME_SHARD:
            continue
        match = re.fullmatch(r"/sitemap-courts-high-courts-(\d{4})\.xml\.gz", path)
        if not match:
            raise ValueError("Unexpected court sitemap: " + path)
        number = int(match.group(1))
        if number in numbered:
            raise ValueError("Duplicate court sitemap number")
        numbered[number] = path
    if not numbered or sorted(numbered) != list(range(1, len(numbered)+1)):
        raise ValueError("Missing court sitemap shard")
    groups = {}
    ordered = [numbered[n] for n in sorted(numbered)]
    for offset in range(0, len(ordered), COURT_GROUP_SIZE):
        path = "/sitemap-courts-high-courts-part-%02d.xml" % (offset // COURT_GROUP_SIZE + 1)
        groups[path] = ordered[offset:offset+COURT_GROUP_SIZE]
    return groups


def publish_court_indexes(out):
    groups = court_index_groups(ET.parse(out/COURT_INDEX[1:]).getroot())
    for path, children in groups.items():
        root = ET.Element("{%s}sitemapindex" % NS)
        for child in children:
            if not (out/child[1:]).is_file():
                raise ValueError("Missing court sitemap file: " + child)
            entry = ET.SubElement(root, "{%s}sitemap" % NS)
            ET.SubElement(entry, "{%s}loc" % NS).text = SITE+child
        save_xml(out/path[1:], root)
    robots = out/"robots.txt"
    original = robots.read_text(encoding="utf-8")
    lines = original.splitlines()
    additions = ["Sitemap: "+SITE+path for path in list(groups)+[SUPREME_SHARD]
                 if "Sitemap: "+SITE+path not in lines]
    if additions:
        robots.write_text(original.rstrip("\n")+"\n"+"\n".join(additions)+"\n", encoding="utf-8")
    print("Court sitemap indexes:", len(groups), "high court shards:", sum(map(len, groups.values())))
    return groups


def verify_court_indexes(read=read_live):
    groups = court_index_groups(ET.fromstring(read(COURT_INDEX)))
    robots = read("/robots.txt").splitlines()
    for path, children in groups.items():
        root = ET.fromstring(read(path))
        if root.tag != "{%s}sitemapindex" % NS or locations(root) != children:
            raise ValueError("Incorrect court sitemap index: "+path)
    for path in [COURT_INDEX, SUPREME_SHARD, *groups]:
        if "Sitemap: "+SITE+path not in robots:
            raise ValueError("Missing court sitemap in robots.txt: "+path)
    print("Live court sitemap indexes verified:", len(groups))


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
    verify_court_indexes(read_live)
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


def sample_court_reader(phase):
    """Compare public HTML across two IDs at one edge. Never log case details."""
    conn = http.client.HTTPSConnection("openlawindia.org", timeout=6)
    try:
        ids = json.loads((Path(__file__).resolve().parents[1]/"content/seo/priority-orders.json").read_text())
        previous = None
        for n, ident in enumerate(ids[:2], 1):
            if not re.fullmatch(r"[\w./-]+", ident) or ".." in ident:
                continue
            if conn.sock is None:
                conn.connect()
            start = time.monotonic()
            conn.request("GET", "/laws/courts/order/?id="+ident, headers={
                "Accept-Encoding": "gzip", "User-Agent": "OpenLawIndia-PublicationCheck/1.0"})
            with conn.getresponse() as r:
                headers = time.monotonic()
                data = r.read(512*1024)
                end = time.monotonic()
                encoding = r.getheader("Content-Encoding", "identity")
                print("COURT_HTML", phase, n, r.status, r.getheader("CF-Cache-Status", "-"),
                      "edge", r.getheader("CF-Ray", "-").split("-")[-1],
                      "age", r.getheader("Age", "-"), encoding, len(data),
                      "headers_ms", round((headers-start)*1000, 1),
                      "total_ms", round((end-start)*1000, 1),
                      "cache_control", r.getheader("Cache-Control", "-"))
                if encoding == "gzip":
                    import gzip
                    data = gzip.decompress(data)
                if previous is not None:
                    print("COURT_HTML identical across IDs", previous == data,
                          "shared script", b"/assets/court-reader.js?v=" in data)
                previous = data
    except (OSError, http.client.HTTPException, ValueError, EOFError) as exc:
        # A timing sample is informational, independent of the deployment checks.
        print("COURT_HTML sample unavailable", type(exc).__name__)
    finally:
        conn.close()


if __name__ == "__main__":
    run_id = os.environ["GITHUB_RUN_ID"]
    if sys.argv[1] == "build":
        sample_court_reader("before")
        raw = read_live(STATE, bootstrap=True)
        publish_court_indexes(Path("dist"))
        publish(Path("dist"), None if raw is None else json.loads(raw), dt.datetime.now(IST).date(), run_id)
    elif sys.argv[1] == "verify":
        sample_court_reader("after")
        verify(run_id)
        for path in ("/", "/laws/constitution/art-032/", "/bills/integrated-gst-2026/"):
            verify_https_redirect(path)
    else:
        raise SystemExit("Specify build or verify")
