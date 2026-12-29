"""Bounded, source-backed SEO helpers; no user/search data or runtime services."""
import concurrent.futures
import html
import json
import re
from urllib.parse import urlsplit, urlunsplit

def https_internal(url):
    parsed=urlsplit(url)
    if parsed.scheme=="http" and parsed.netloc.lower()=="openlawindia.org":
        return urlunsplit(("https",parsed.netloc,parsed.path,parsed.query,parsed.fragment))
    return url

def description(value, limit=230):
    value=" ".join(value.split())
    if len(value)<=limit:
        return value
    cut=value[:limit-1].rsplit(" ",1)[0]
    return (cut or value[:limit-1])+"…"

def page_title(key,label):
    # Keep official bill heading visible; use the standard abbreviation in its title tag.
    if key.startswith("bills/"):
        label=re.sub(r"^The ", "",label)
        label=re.sub(r"Integrated Goods and Services Tax", "Integrated GST (IGST)", label, flags=re.I)
        label=re.sub(r"Central Goods and Services Tax", "Central GST (CGST)", label, flags=re.I)
    return label

def bill_description(record,status,date,summary):
    # Lifecycle comes from the same checked record as the visible bill page, never a fixed date.
    name=page_title("bills/",record["title"])
    return description(f"{name}. {status}. {summary} Read the bill text and legislative timeline.")

# Thematic links are not assertions about current legal applicability.
RELATED={
    "091":["089","090","092","093"],
    "165":["177","163","164"],
    "177":["165","168","182"],
    "182":["168","181","183","184","185"],
    "215":["214","216","219","226"],
    "219":["214","215","217","220"],
    "260":["245","253","261"],
    "330-a":["330","332-a","334-a"],
    "333":["170","332","334"],
    "346":["343","345","347","348"],
    "354":["268","269","270","352","353"],
    "362":["363","363-a"],
}

def article_links(url,pages):
    article=re.fullmatch(r"/laws/constitution/art-([0-9a-z-]+)/",url)
    if not article or article[1] not in RELATED:return ""
    links=[]
    for n in RELATED[article[1]]:
        target="/laws/constitution/art-"+n+"/"
        if target not in pages or not pages[target][-1]:continue
        label=pages[target][1]
        links.append('<li><a href="'+html.escape(target,quote=True)+'">'+html.escape(label)+'</a></li>')
    if not links:return ""
    return '<nav aria-label="Related constitutional provisions"><h2>Related constitutional provisions</h2><ul>'+''.join(links)+'</ul></nav>'

ORDER_ID=re.compile(r"high-courts/[a-z-]+/[a-z-]+/\d{4}/\d{2}/\d{2}/[a-z]{4}\d{12}-\d{1,6}")
CASE_NO=re.compile(r"[A-Za-z0-9][A-Za-z0-9 /().-]{0,79}")

def priority_court_links(root,raw):
    """Crawlable links to a small selection of current public records.
    Fetch only at build time; do not copy parties, judgment body or user queries.
    """
    ids=json.loads((root/"content/seo/priority-orders.json").read_text())
    if len(ids)>50 or len(ids)!=len(set(ids)) or not all(ORDER_ID.fullmatch(i) for i in ids):
        raise ValueError("Invalid bounded SEO order manifest")
    def read(ident):
        try:
            content=raw("courts/"+ident+".md")
            m=re.match(r"^---\n([\s\S]*?)\n---\n",content.replace("\r",""))
            if not m or not content[m.end():].strip():return None
            case=re.search(r'^case_no: *"?([^"\n]+)"?$',m[1],re.M)
            ref=case[1].strip() if case and CASE_NO.fullmatch(case[1].strip()) else ident.split("/")[-1].upper()
            if ref.lower() in ("none","unknown","null","n/a"):ref=ident.split("/")[-1].upper()
            parts=ident.split("/")
            court=parts[1].replace("-"," ").title()+" High Court"
            date="-".join(parts[3:6])
            return '<li><a href="/laws/courts/order/?id='+html.escape(ident,quote=True)+'">'+html.escape(court+" — "+ref+" ("+date+")")+'</a></li>'
        except Exception as exc:
            print("Skipping unavailable priority court record:",ident,type(exc).__name__,flush=True)
            return None
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        links=[v for v in pool.map(read,ids) if v]
    if not links:return ""
    return '<section><h2>Selected archived court orders</h2><ul>'+''.join(links)+'</ul></section>'
