"""Build static judgment pages only from the anonymously available archive."""
import datetime as dt
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import urllib.error
import urllib.parse
import urllib.request
import zipfile

REPO = "afsalkhanmdt/open-law-india-judgments"
BASE = "laws/courts/recent"
E = html.escape


def snapshot(cache):
    cache.mkdir(exist_ok=True, parents=True)
    old = cache / "judgments.zip"
    tmp = cache / "judgments.part"
    url = "https://codeload.github.com/" + REPO + "/zip/refs/heads/main"
    try:
        with urllib.request.urlopen(url, timeout=90) as response, tmp.open("wb") as out:
            shutil.copyfileobj(response, out)
        with zipfile.ZipFile(tmp) as z:
            if z.testzip() or not any("/documents/" in n and n.endswith(".json") for n in z.namelist()):
                raise ValueError("Incomplete judgments archive")
        tmp.replace(old)
    except urllib.error.HTTPError as exc:
        if exc.code == 404 and not old.exists():
            print("::warning::Judgments repository is not publicly available yet")
            return None
        if not old.exists() or exc.code in (403, 404):
            raise
        print("::warning::Using previous judgment snapshot", exc)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        if not old.exists():
            raise
        print("::warning::Using previous judgment snapshot", exc)
    finally:
        tmp.unlink(missing_ok=True)
    return old


def publish(archive, add, head, link):
    if not archive:
        return ""
    records, notices, hashes = [], [], set()
    with zipfile.ZipFile(archive) as z:
        for name in sorted(z.namelist()):
            path = name.partition("/")[2]
            if re.fullmatch(r"courts/supreme-court/\d{4}-\d\d-\d\d-\d+\.json", path):
                item = json.loads(z.read(name))
                if item["source"].startswith("https://www.sci.gov.in/view-pdf/?"):
                    notices.append((item["date"], item["title"], item["source"]))
                continue
            match = re.fullmatch(r"documents/(high|supreme)/(\d{4})/([a-f0-9]{24})\.json", path)
            if not match:
                continue
            court, year, ident = match.groups()
            doc = json.loads(z.read(name))
            meta = doc["metadata"]
            key = meta["key"]
            expected = f"https://indian-{court}-court-judgments.s3.ap-south-1.amazonaws.com/" + urllib.parse.quote(key, safe="/=")
            if (doc["source"] != expected or not key.startswith(f"data/pdf/year={year}/")
                    or not key.lower().endswith(".pdf") or ".." in key.split("/")
                    or hashlib.sha256(key.encode()).hexdigest()[:24] != ident):
                raise ValueError("Unexpected judgment source " + path)
            digest = doc["sha256"]
            if digest in hashes:
                continue
            hashes.add(digest)
            stamp = dt.datetime.fromisoformat(meta["uploaded"]).astimezone(dt.timezone(dt.timedelta(hours=5, minutes=30)))
            title = ("Supreme Court of India" if court == "supreme" else "High Court") + " · " + Path(key).stem.replace("_", " ")
            desc = "Uploaded to the public dataset on " + stamp.strftime("%d %B %Y") + ". This is the upload date, which may differ from the decision date."
            slug = BASE + "/" + ident
            body = head(title, desc) + link("All recent judgments", "/" + BASE + "/", "item") + link("Open source PDF", expected, "item")
            text = doc.get("text", "").strip()
            body += "<section class='tldr'><h2>About this copy</h2><p>Check quotations against the source PDF. Text extraction can change spacing and omit scanned pages.</p></section>"
            body += "<article class='paper'><div style='white-space:pre-wrap;overflow-wrap:anywhere'>" + E(text or "This document requires OCR. Open the source PDF to read it.") + "</div></article>"
            url = "/" + slug + "/"
            add(slug, url, title, desc, body, "laws", bool(text))
            records.append((stamp, court, title, url))
    if not records:
        raise ValueError("No valid judgment documents")
    records.sort(reverse=True)
    title = "Recent court judgments"
    desc = "Browse Supreme Court and High Court documents by dataset upload date."
    pages = (len(records) + 49) // 50
    def route(i):
        return "/" + BASE + (f"/page/{i}" if i > 1 else "") + "/"
    for i in range(1, pages + 1):
        body = head(title if i == 1 else f"{title} · Page {i}", desc)
        body += "<section class='tldr'><h2>Coverage</h2><p>This rolling collection supplements the historical archive. Upload dates can differ from decision dates.</p></section>"
        body += link("Court archive", "/laws/courts/", "item")
        if i > 1:
            body += link("Newer uploads", route(i - 1), "item")
        for stamp, court, label, url in records[(i-1)*50:i*50]:
            body += link(stamp.strftime("%d %b %Y") + " · " + label, url, "item")
        if i < pages:
            body += link("Older uploads", route(i + 1), "item")
        if i == 1 and notices:
            body += "<h2>From the Supreme Court website</h2><p>These links open the court viewer. Some judgments may also appear above.</p>"
            body += "".join(link(label or date, url, "item") for date, label, url in sorted(notices, reverse=True)[:25])
        body += link("Collection and sources", "https://github.com/" + REPO, "item")
        add(route(i).strip("/"), route(i), title if i == 1 else f"{title} · Page {i}", desc, body, "laws")
    print("Published judgment documents:", len(records))
    return link(title, route(1), "item")
