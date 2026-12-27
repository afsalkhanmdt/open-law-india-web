"""Build compact directory listings from the existing frozen court sitemap."""
import gzip
import hashlib
import json
import re
import shutil
import tempfile
from collections import defaultdict
from pathlib import Path

ORDER = re.compile(rb'/laws/courts/order/\?id=((?:supreme-court/\d{4}/\d{2}|high-courts/[\w-]+/[\w-]+/\d{4}/\d{2}/\d{2}(?:/[\w-]+)*)/[\w.-]+)</loc>')
SCHEMA = b'court-directory-v3'

def directory_sort(value):
    name = value.rstrip('/')
    # Dates and year/month/day folders newest first; undated names alphabetical.
    match = re.search(r'(?<!\d)((?:18|19|20)\d{2})(?:[-_](\d{2})(?:[-_](\d{2}))?)?(?!\d)', name)
    if match:
        y, m, d = (int(x or 0) for x in match.groups())
        return (not value.endswith('/'), 0, -y, -m, -d, name.casefold())
    if value.endswith('/') and re.fullmatch(r'\d{2}', name) and 1 <= int(name) <= 31:
        return (False, 0, 0, 0, -int(name), name)
    return (not value.endswith('/'), 1, 0, 0, 0, name.casefold())

def publish(files, cache, out):
    if __package__:
        from . import recent_judgments
    else:
        import recent_judgments
    merged = sorted(set(recent_judgments.MERGED_PATHS))
    signature = hashlib.sha256(SCHEMA)
    signature.update(json.dumps(merged).encode())
    for file in files:
        signature.update(hashlib.sha256(file.read_bytes()).digest())
    version = signature.hexdigest()[:20]
    folder = cache/'directory'/version
    if not (folder/'stats.json').is_file():
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        parents = defaultdict(set)
        count = 0
        # Partition by month; only one sitemap and one monthly partition in memory.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for file in files:
                bins = defaultdict(list)
                for ident in ORDER.findall(gzip.decompress(file.read_bytes())):
                    parts = ident.split(b'/')
                    n = 3 if parts[0] == b'supreme-court' else 5
                    if any(p in (b'.', b'..') for p in parts):
                        continue
                    bins[b'/'.join(parts[:n])].append(b'/'.join(parts[n:]))
                    count += 1
                for prefix, paths in bins.items():
                    target = root/prefix.decode()
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open('ab') as f:
                        f.write(b'\n'.join(paths)+b'\n')
            for ident in merged:
                parts = ident.split('/')
                n = 3 if parts[0] == 'supreme-court' else 5
                if any(not re.fullmatch(r'[\w-]+', p) for p in parts):
                    continue
                target = root/'/'.join(parts[:n])
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open('ab') as f:
                    f.write(('/'.join(parts[n:])+'\n').encode())
            def write(prefix, rows):
                target = folder/prefix/'index.json.gz'
                target.parent.mkdir(parents=True, exist_ok=True)
                data = json.dumps({k: sorted(v, key=directory_sort) for k,v in rows.items()}, separators=(',',':')).encode()
                if len(data) > 8*1024*1024:
                    raise ValueError('Oversized court directory shard: '+prefix)
                target.write_bytes(gzip.compress(data, compresslevel=5, mtime=0))
            dirs = orders = 0
            for file in root.rglob('*'):
                if not file.is_file():
                    continue
                prefix = file.relative_to(root).as_posix()
                parts = prefix.split('/')
                for i in range(1,len(parts)):
                    parents['/'.join(parts[:i])].add(parts[i]+'/')
                rows = defaultdict(set)
                for line in file.read_text().splitlines():
                    parts = line.split('/')
                    for i in range(len(parts)-1):
                        rows['/'.join(parts[:i])].add(parts[i]+'/')
                    rows['/'.join(parts[:-1])].add(parts[-1]+'.md')
                orders += sum(not v.endswith('/') for values in rows.values() for v in values)
                dirs += len(rows)
                write(prefix, rows)
            for prefix, values in parents.items():
                write(prefix, {'':values})
            if not count or not orders:
                raise ValueError('No court directory paths')
            (folder/'stats.json').write_text(json.dumps(dict(paths=count,orders=orders,directories=dirs+len(parents))))
    target = out/'assets/court-directory'
    shutil.copytree(folder,target/version,dirs_exist_ok=True)
    # Build a template from the exact existing reader UI, without its dynamic noindex/router.
    html = (out/'reader/index.html').read_text()
    html, n = re.subn(r'<script>\s*\(function\(\)\{\s*const path=new URLSearchParams\(location.search\).*?</script>', '', html, count=1, flags=re.S)
    if n != 1:
        raise ValueError('Reader canonical script changed')
    html = re.sub(r'<script defer src="/assets/routes.js[^"]*"></script>', '<script>const SEO_ROUTES={},SEO_REVERSE={};</script>', html)
    html, n = re.subn(r'<div id="app" aria-live="polite">.*?</div></div></main>', '<div id="app" aria-live="polite" data-static>__DIRECTORY_BODY__</div></div></main>', html, count=1, flags=re.S)
    if n != 1:
        raise ValueError('Reader body changed')
    html = re.sub(r'<title>.*?</title>', '__DIRECTORY_HEAD__', html, count=1, flags=re.S)
    html = re.sub(r'<meta name="description" content="[^"]*">','',html,count=1)
    config = dict(version=version, templateVersion=hashlib.sha256(html.encode()).hexdigest()[:16], reader=html, snapshot='Historical archive and collected judgments')
    (target/'config.json').write_text(json.dumps(config))
    print('Court directory coverage:', (folder/'stats.json').read_text(),flush=True)
