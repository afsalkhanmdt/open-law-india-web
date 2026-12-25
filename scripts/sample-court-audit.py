"""Sample 10 distinct documents per court from a pinned archive revision."""
import os, json, random, urllib.request, urllib.error, concurrent.futures, time
from pathlib import Path
from functools import lru_cache
from urllib.parse import quote
BASE="https://api.github.com/repos/afsalkhanmdt/open-law-india"
HEADERS={"Authorization":"Bearer "+os.environ["GITHUB_TOKEN"],"Accept":"application/vnd.github+json"}
def get(url, headers=HEADERS):
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=45) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code not in (429,500,502,503,504):
                raise
            if attempt == 5:
                raise
            time.sleep(min(60, 2**attempt * 2))

revision=os.environ.get("AUDIT_ARCHIVE_REVISION","c19829129ac994700f60edec68dece0123724822")
cache=Path("audit-sample.json")
if cache.exists():
    data=json.loads(cache.read_text())
    records=data.get("records",[])
    from collections import Counter
    counts=Counter(x["path"].split("/")[2] for x in records)
    if data.get("revision")==revision and len(records)==250 and len({x["path"] for x in records})==250 and len(counts)==25 and set(counts.values())=={10} and all(x.get("text") for x in records):
        print("Using cached 250-document sample")
        raise SystemExit(0)
    cache.unlink()

@lru_cache(maxsize=None)
def entries(path):
    return json.loads(get(BASE+"/contents/"+quote(path)+"?ref="+revision))
def sample(court):
    rng=random.Random("oli-audit-v1:"+court)
    root="courts/high-courts/"+court
    found={}
    def walk(path):
        rows=entries(path)
        files=[x for x in rows if x["type"]=="file" and x["name"].endswith(".md")]
        dirs=[x for x in rows if x["type"]=="dir"]
        rng.shuffle(files);rng.shuffle(dirs)
        if files:
            for x in files[:2]:
                found[x["path"]]=x
        for x in dirs:
            if len(found)>=10: break
            walk(x["path"])
    # Spread across years and benches before filling remaining slots.
    benches=[x for x in entries(root) if x["type"]=="dir"]
    years=[y for b in benches for y in entries(b["path"]) if y["type"]=="dir"]
    rng.shuffle(years)
    for y in years:
        if len(found)>=10: break
        before=len(found)
        # One randomly selected date per year, then diversify further if needed.
        p=y["path"]
        for _ in range(4):
            rows=entries(p)
            files=[x for x in rows if x["type"]=="file" and x["name"].endswith(".md")]
            if files:
                x=rng.choice(files);found[x["path"]]=x;break
            dirs=[x for x in rows if x["type"]=="dir"]
            if not dirs: break
            p=rng.choice(dirs)["path"]
    if len(found)<10: walk(root)
    if len(found)<10: raise RuntimeError(court+": insufficient records")
    return list(found.values())[:10]
courts=[x["name"] for x in entries("courts/high-courts") if x["type"]=="dir"]
assert len(courts)==25, courts
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    files=[x for group in pool.map(sample,courts) for x in group]
def fetch(x):
    url="https://raw.githubusercontent.com/afsalkhanmdt/open-law-india/"+revision+"/"+quote(x["path"])
    return {"path":x["path"],"text":get(url,{}).decode("utf-8")}
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    records=list(pool.map(fetch,files))
assert len({x["path"] for x in records})==250
Path("audit-sample.json").write_text(json.dumps({"revision":revision,"records":records},ensure_ascii=False))
