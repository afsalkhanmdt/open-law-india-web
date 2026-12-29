"""Build static judgment pages only from the anonymously available archive."""
import datetime as dt
import hashlib
import html
import json
import os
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
DIRECTORIES = {}
MERGED_PATHS = []
LATEST = []


def judgment_details(court, folder, key, decision, uploaded):
    """Display verified archive metadata, not the raw PDF filename."""
    if court == "supreme":
        name = "Supreme Court of India"
    else:
        code = folder.split("/")[2]
        name = code.replace("-", " ").title() + " High Court" if re.fullmatch(r"[a-z]+(?:-[a-z]+)*", code) and code != "unknown" else "High Court"
    stem = Path(key).stem
    match = re.fullmatch(r"([A-Z]{4}\d{12})_(\d+)_(\d{4}-\d{2}-\d{2})", stem, re.I) if court == "high" else None
    reference = ("CNR " + match[1].upper() + " · Document " + match[2]) if match else stem.replace("_", " ")
    def date_label(day):
        return f"{day.day} {day:%b %Y}"
    dates = []
    if decision:
        dates.append(("Order date" if court == "high" else "Decision date", date_label(decision)))
    dates.append(("Uploaded", date_label(uploaded)))
    return name, reference, dates


def judgment_item(details, url):
    name, reference, dates = details
    date_html = "".join(f'<span>{E(label)}: {E(value)}</span>' for label, value in dates)
    return (f'<a class="item judgment-row" href="{E(url)}"><span class="judgment-name">{E(name)}</span>'
            f'<span class="judgment-meta"><small class="judgment-reference">{E(reference)}</small>'
            f'<small class="judgment-dates">{date_html}</small></span></a>')


def snapshot(cache):
    cache.mkdir(exist_ok=True, parents=True)
    old = cache / "judgments.zip"
    tmp = cache / "judgments.part"
    ref = os.environ.get("JUDGMENT_REVISION", "refs/heads/main")
    if ref != "refs/heads/main" and not re.fullmatch("[0-9a-f]{40}", ref):
        raise ValueError("Unexpected judgment revision")
    url = "https://codeload.github.com/" + REPO + "/zip/" + ref
    try:
        with urllib.request.urlopen(url, timeout=90) as response, tmp.open("wb") as out:
            shutil.copyfileobj(response, out)
        with zipfile.ZipFile(tmp) as z:
            if z.testzip() or not any("/documents/" in n and n.endswith(".json") for n in z.namelist()):
                raise ValueError("Incomplete judgments archive")
        tmp.replace(old)
        (cache/"judgments-revision.txt").write_text(ref)
    except urllib.error.HTTPError as exc:
        if exc.code == 404 and not old.exists() and not os.environ.get("JUDGMENT_REVISION"):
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


def publish(archive, add, head, link, region):
    if not archive:
        return ""
    records, notices, hashes = [], [], set()
    readable = set()
    details = {}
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
            raw_text = doc.get("text", "")
            extraction = doc.get("extraction") or {}
            count = extraction.get("page_count")
            verified_pages = (type(count) is int and count > 0
                              and raw_text.endswith("\f") and raw_text.count("\f") == count)
            text = raw_text if verified_pages and raw_text.strip() else raw_text.strip()
            pagination = f' data-judgment-pages="{count}"' if verified_pages and text else ""
            court_name, ref = title.split(" · ", 1)
            body = '<div class="court-reader law-reader"><p class="court-label" id="court-label">'+E(court_name)+'</p><h1>'+E(ref)+'</h1>'
            body += '<p class="court-meta" id="meta"><span><strong>Dataset upload: </strong>'+stamp.strftime("%d %B %Y")+'</span></p>'
            body += '<div class="court-reading-heading"><h2 id="judgment-text">Full judgment</h2></div>'
            body += region.replace("Loading the archived decision…", '<section class="court-sheet"><div data-judgment-source'+pagination+' style="white-space:pre-wrap;overflow-wrap:anywhere">'+E(text or "This document requires OCR. Open the source PDF to read it.")+'</div></section>')
            body += '<p class="court-source">'+link("Open source PDF",expected)+' · '+link("Archive source","https://github.com/"+REPO+"/blob/main/"+path)+'. Verify the extracted text against the original PDF.</p></div>'
            url = "/" + slug + "/"
            add(slug, url, title, desc, body, "laws", bool(text))
            if text:
                readable.add(url)
            records.append((stamp, court, title, url))
            # Only use verified path metadata; do not infer a decision date from upload time.
            if court == "supreme":
                folder = "courts/supreme-court"
            else:
                match_bench = re.search(r"/court=([^/]+)/bench=([^/]+)/", key)
                court_names = {"10_8":"patna","11_24":"sikkim","14_25":"manipur","16_20":"tripura","17_21":"meghalaya","18_6":"gauhati","19_16":"calcutta","1_12":"jammu-and-kashmir","20_7":"jharkhand","21_11":"orissa","22_18":"chhattisgarh","23_23":"madhya-pradesh","24_17":"gujarat","27_1":"bombay","28_2":"andhra-pradesh","29_3":"karnataka","2_5":"himachal-pradesh","32_4":"kerala","33_10":"madras","36_29":"telangana","3_22":"punjab-and-haryana","5_15":"uttarakhand","7_26":"delhi","8_9":"rajasthan","9_13":"allahabad"}
                bench_names = {"patnahcucisdb94":"principal","gujarathc":"principal","karhcdharwad":"dharwad","karhckalaburagi":"kalaburagi","karnataka_bng_old":"principal","newas":"appellate-side","newos":"original-side","highcourtofkerala":"principal"}
                code, bench = match_bench.groups() if match_bench else ("unknown","unknown")
                folder = "courts/high-courts/" + court_names.get(code,code) + "/" + bench_names.get(bench,bench)
            DIRECTORIES.setdefault(folder, []).append((stamp.isoformat(), title, url))
            # High Court filenames encode the order date; Supreme Court reports
            # have a standalone decision date in the opening case header.
            decision = None
            if court == "high":
                date_match = re.search(r"_(\d{4}-\d{2}-\d{2})\.pdf$", key)
                if date_match:
                    try: decision = dt.date.fromisoformat(date_match.group(1))
                    except ValueError: pass
            else:
                date_match = re.search(r"(?m)^\s*(\d{1,2} [A-Za-z]+ \d{4})\s*$", text[:1500])
                if date_match:
                    try: decision = dt.datetime.strptime(date_match.group(1), "%d %B %Y").date()
                    except ValueError: pass
            details[url] = judgment_details(court, folder, key, decision, stamp.date())
            if decision and decision.year == int(year):
                suffix = decision.strftime("%Y/%m" if court == "supreme" else "%Y/%m/%d")
                MERGED_PATHS.append(folder.removeprefix("courts/") + "/" + suffix + "/new-" + ident)
    if not records:
        raise ValueError("No valid judgment documents")
    records.sort(reverse=True)
    LATEST[:] = [(details[url], url) for _, _, _, url in records if url in readable][:3]
    title = "Recent court judgments"
    desc = "Browse Supreme Court and High Court documents by dataset upload date."
    pages = 1
    def route(i):
        return "/" + BASE + (f"/page/{i}" if i > 1 else "") + "/"
    for i in range(1, pages + 1):
        body = '<nav class="crumbs" aria-label="Breadcrumb">'+link("Court judgments","/laws/courts/")+" / "+title+"</nav>"
        body += head(title,desc)
        start=(i-1)*50
        body += '<p class="muted">'+str(start+1)+'–'+str(min(start+30,len(records)))+' of '+str(len(records))+' entries</p>'
        body += '<input type="search" class="filter" id="directory-filter" aria-label="Filter titles on this page" placeholder="Filter titles on this page"><p class="muted" id="directory-count" role="status"></p><div class="listing" id="directory-list">'
        for stamp, court, label, url in records[start:start+30]:
            body += judgment_item(details[url], url)
        body += """</div><script>(()=>{const q=document.getElementById('directory-filter'),items=document.querySelectorAll('#directory-list .item');q.addEventListener('input',()=>{let n=0;for(const item of items){const show=item.textContent.toLowerCase().includes(q.value.trim().toLowerCase());item.style.display=show?'':'none';if(show)n++}document.getElementById('directory-count').textContent=q.value?n+' matching entries':''})})();</script>"""
        if pages>1:
            body += '<nav class="court-directory-pagination" aria-label="Directory pages">'
            if i>1: body+=link("← Previous",route(i-1),"btn")
            body+=f' <span class="muted">Page {i} of {pages}</span> '
            if i<pages: body+=link("Next →",route(i+1),"btn")
            body+="</nav>"
        if i==1 and notices:
            body+='<h2>From the Supreme Court website</h2><p class="muted">These links open the court viewer.</p><div class="listing">'
            body+="".join('<a class="item" href="'+E(url)+'"><span>'+E(label or date)+'</span><small>Source ↗</small></a>' for date,label,url in sorted(notices,reverse=True)[:25])+"</div>"
        body+='<p>'+link("Browse all collected judgments","/laws/courts/recent/archive/","btn")+'</p><p>'+link("Collection and sources","https://github.com/"+REPO)+'</p>'
        add(route(i).strip("/"), route(i), title if i == 1 else f"{title} · Page {i}", desc, body, "laws")
    # Keep the rolling feed bounded; archive by court level and upload month.
    archive_base = BASE + "/archive"
    buckets = {}
    for row in records:
        stamp, court, _, _ = row
        buckets.setdefault((court, stamp.strftime("%Y/%m")), []).append(row)
    root = head("Collected court judgments", "Browse by court and dataset upload month.")
    for court, label in (("supreme", "Supreme Court"), ("high", "High Courts")):
        root += "<h2>" + label + "</h2><div class=\"listing\">"
        for level, month in sorted(buckets, reverse=True):
            if level != court:
                continue
            slug = archive_base + "/" + court + "/" + month
            rows = buckets[level, month]
            root += link(month + " · " + str(len(rows)) + " judgments", "/" + slug + "/", "item")
            total = (len(rows) + 49) // 50
            for page in range(1, total + 1):
                page_slug = slug + ("/page/" + str(page) if page > 1 else "")
                body = head(label + " · " + month, "Dataset upload month, not necessarily decision month.")
                body += link("All collected judgments", "/" + archive_base + "/")
                body += '<div class="listing">'
                for stamp, _, title, url in rows[(page-1)*50:page*50]:
                    body += judgment_item(details[url], url)
                body += "</div>"
                if page > 1:
                    body += link("Previous", "/" + slug + ("/page/" + str(page-1) if page > 2 else "") + "/", "btn")
                if page < total:
                    body += link("Next", "/" + slug + "/page/" + str(page+1) + "/", "btn")
                add(page_slug, "/" + page_slug + "/", label + " · " + month + " · Page " + str(page), "Collected judgments by upload month.", body, "laws")
        root += "</div>"
    add(archive_base, "/" + archive_base + "/", "Collected court judgments", "Browse collected judgments by upload month.", root, "laws")
    # Generate bounded per-bench indexes, linked from the original directory renderer.
    for folder, items in DIRECTORIES.items():
        items.sort(reverse=True)
        base = BASE + "/by-court/" + folder.removeprefix("courts/")
        months = {}
        for stamp, title, url in items:
            months.setdefault(stamp[:7], []).append((title,url))
        body = head("Collected judgments", "Browse by dataset upload month.")
        for month, rows in sorted(months.items(), reverse=True):
            slug = base + "/" + month
            body += link(month + " · " + str(len(rows)), "/" + slug + "/", "item")
            for p in range(0,len(rows),50):
                page = p//50+1
                dest = slug + ("/page/"+str(page) if page>1 else "")
                content = head("Collected judgments · "+month, "Dataset upload month.")
                content += link("All months","/"+base+"/")
                content += "".join(judgment_item(details[url], url) for title,url in rows[p:p+50])
                if page>1: content += link("Previous","/"+slug+("/page/"+str(page-1) if page>2 else "")+"/","btn")
                if p+50<len(rows): content += link("Next","/"+slug+"/page/"+str(page+1)+"/","btn")
                add(dest,"/"+dest+"/","Collected judgments · "+month,"Browse collected court judgments.",content,"laws")
        add(base,"/"+base+"/","Collected judgments","Browse collected court judgments by month.",body,"laws")
    print("Published judgment documents:", len(records))
    return link(title, route(1), "item")
