"""Generate non-court listings from Git tree metadata only, cached by subtree IDs."""
from collections import defaultdict
import gzip
import hashlib
import json
import re
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOTS = ('central','constitution','regulators','states','tribunals','union-territories')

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

def generate(records, folder):
    rows = defaultdict(list)
    for record in records:
        if not record:
            continue
        meta, name = record.split(b'\t',1)
        kind = meta.split()[1]
        parent, _, leaf = name.decode().rpartition('/')
        if parent and kind in (b'tree',b'blob'):
            rows['laws/'+parent].append(leaf+('/' if kind==b'tree' else ''))
    shards = defaultdict(dict)
    for path, values in rows.items():
        key = hashlib.sha256(path.encode()).hexdigest()[:3]
        shards[key][path] = sorted(values,key=directory_sort)
    for key, data in shards.items():
        raw = json.dumps(data,separators=(',',':'),ensure_ascii=False).encode()
        if len(raw)>8*1024*1024:
            raise ValueError('Oversized law directory partition '+key)
        (folder/(key+'.json.gz')).write_bytes(gzip.compress(raw,mtime=0))
    return dict(directories=len(rows),entries=sum(map(len,rows.values())))

def publish(revision, get, api, gh, cache, out):
    root = get(api+'/git/trees/'+revision,True)
    trees = {r['path']:r['sha'] for r in root['tree'] if r['type']=='tree' and r['path'] in ROOTS}
    if root['truncated'] or set(trees)!=set(ROOTS):
        raise ValueError('Incomplete law archive root')
    version = hashlib.sha256(('laws-v2'+json.dumps(trees,sort_keys=True)).encode()).hexdigest()[:20]
    folder = cache/'law-directories'/version
    stats = folder/'stats.json'
    if not stats.exists():
        folder.mkdir(parents=True,exist_ok=True)
        # Git tree enumeration avoids the Contents API's 1,000-item ceiling.
        with tempfile.TemporaryDirectory() as tmp:
            def git(*args):
                return subprocess.check_output(['git','-C',tmp,*args],timeout=360)
            git('init','--quiet')
            git('remote','add','origin',gh+'.git')
            git('fetch','--quiet','--depth=1','--no-tags','--filter=blob:none','origin',revision)
            records = git('ls-tree','-r','-t','-z',revision,'--',*ROOTS).split(b'\0')
            result = generate(records,folder)
            if not result['directories']:
                raise ValueError('Empty archive')
            stats.write_text(json.dumps(result))
    print('Law directory coverage:',stats.read_text(),flush=True)
    target = out/'assets/court-directory'
    shutil.copytree(folder,target/version,dirs_exist_ok=True)
    config = target/'config.json'
    data = json.loads(config.read_text())
    data['laws'] = version
    data['documentRevision'] = revision
    config.write_text(json.dumps(data))
