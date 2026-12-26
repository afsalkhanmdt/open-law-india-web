"""Small static lookups for the court reader. No runtime directory API."""
import concurrent.futures as cf
import gzip
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import tempfile
from collections import defaultdict

# Bucket by three digits of the serial number, not the year or court.
ORDER = re.compile(rb'/laws/courts/order/\?id=high-courts/([\w-]+/[\w-]+)/(\d{4}/\d\d/\d\d)/([a-z]{4}\d{12})-(\d{1,6})</loc>')

def timelines(files, cache, out):
    signature = hashlib.sha256(b'cnr-v1')
    for file in files:
        signature.update(hashlib.sha256(file.read_bytes()).digest())
    folder = cache/'timeline'/signature.hexdigest()
    if not (folder/'stats.json').is_file():
        folder.mkdir(parents=True, exist_ok=True)
        count = groups = linked = 0
        # Partition first, keeping memory independent of total archive size.
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for file in files:
                bins = defaultdict(list)
                for bench, date, cnr, number in ORDER.findall(gzip.decompress(file.read_bytes())):
                    bins[cnr[9:11]].append(b' '.join((cnr,bench,date,number)))
                    count += 1
                for prefix, lines in bins.items():
                    with (root/prefix.decode()).open('ab') as f:
                        f.write(b'\n'.join(lines)+b'\n')
            if not count:
                raise ValueError('No CNR paths matched the High Court snapshot')
            for prefix in root.iterdir():
                cases = defaultdict(set)
                for line in prefix.read_text().splitlines():
                    cnr,bench,date,num = line.split()
                    cases[cnr+' '+bench].add(date+'/'+num)
                shards = defaultdict(dict)
                for key, dates in cases.items():
                    if len(dates)>1:
                        shards[key[9:12]][key] = sorted(dates)
                        groups += 1
                        linked += len(dates)
                for suffix in '0123456789':
                    shard = prefix.name+suffix
                    (folder/(shard+'.json')).write_text(json.dumps(shards[shard],separators=(',',':')))
            (folder/'stats.json').write_text(json.dumps(dict(paths=count,cases=groups,linked=linked)))
    print('Court timeline coverage', (folder/'stats.json').read_text(),flush=True)
    shutil.copytree(folder,out/'assets/case-history',dirs_exist_ok=True)

# Official source records for legacy laws not in our central Acts snapshot.
EXTERNAL = {
    'ipc': ('Indian Penal Code, 1860','4219/1/THE-INDIAN-PENAL-CODE-1860.pdf'),
    'crpc': ('Code of Criminal Procedure, 1973','9180/1/crpc_act_1973.pdf'),
    'cpc': ('Code of Civil Procedure, 1908','2191/1/aA1908-05.pdf'),
    'ni': ('Negotiable Instruments Act, 1881','2189/1/a1881-26.pdf'),
    'mv': ('Motor Vehicles Act, 1988','1798/1/aA1988-59.pdf'),
    'registration': ('Registration Act, 1908','2190/5/A1908-16.pdf'),
    'evidence': ('Indian Evidence Act, 1872','4218/1/THE-INDIAN-EVIDENCE-ACT-1872.pdf'),
}
SECTIONS = """electricity-act-2003 limitation-act-1963 arbitration-and-conciliation-act-1996
bharatiya-nagarik-suraksha-sanhita-2023 bharatiya-nyaya-sanhita-2023
hindu-marriage-act-1955 narcotic-drugs-and-psychotropic-substances-act-1985
protection-of-children-from-sexual-offences-act-2012 specific-relief-act-1963
information-technology-act-2000 protection-of-women-from-domestic-violence-act-2005
insolvency-and-bankruptcy-code-2016""".split()

def publish(root,out,pages,records,raw,contents,cached):
    acts = {key:[name,'https://www.indiacode.nic.in/bitstream/123456789/'+file]
            for key,(name,file) in EXTERNAL.items()}
    articles = {}
    for url,(_,label,*_) in pages.items():
        article = re.fullmatch('/laws/constitution/art-([0-9a-z-]+)/',url)
        if article:
            articles[article[1].replace('-','').lstrip('0').upper()] = url
        act = re.fullmatch('/laws/central/acts/([a-z0-9-]+)/',url)
        if act and 6<len(label)<170:
            acts[act[1]] = [label,url]
    def sections(slug):
        path='central/acts/'+slug
        try:
            names=json.loads(cached('law-sections',path,7*86400,
                lambda:json.dumps([x['name'] for x in contents(path) if x['type']=='file'])))
            return slug,{m[1].replace('-','').lstrip('0').upper():n for n in names
                         if (m:=re.fullmatch(r'sec-(\d+(?:-[a-z]+)?)\.md',n))}
        except Exception:
            return slug,{}
    def read(pair):
        ident,item=pair
        try:
            src=raw('courts/'+ident+'.md')
            data=src.encode()
            if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==item['source_sha']:
                return [ident,item['title'],src.split('\n---\n',1)[-1]]
        except Exception:
            pass
    script=root/'scripts/court-links.js'
    with cf.ThreadPoolExecutor(max_workers=8) as pool:
        for slug,sections_by_number in pool.map(sections,[k for k in SECTIONS if k in acts]):
            acts[slug].append(sections_by_number)
        catalog=dict(acts=acts,articles=articles)
        # Reprocess only new or changed source blobs when the parser is unchanged.
        version=hashlib.sha256(script.read_bytes()+json.dumps(sorted(acts)).encode()+json.dumps(sorted(articles)).encode()).hexdigest()
        store=root/'.source-cache'/'court-citations'/version
        store.mkdir(parents=True,exist_ok=True)
        def path(item):
            return store/(item['source_sha']+'.json')
        pending=[pair for pair in records.items() if not path(pair[1]).is_file()]
        texts=list(filter(None,pool.map(read,pending)))
    if texts:
        output=subprocess.run(['node',str(script)],input=json.dumps([catalog,texts]),text=True,
                              capture_output=True,check=True).stdout
        refs=defaultdict(list)
        for ref,rows in json.loads(output).items():
            for ident,_ in rows:
                refs[ident].append(ref)
        for ident,_,_ in texts:
            path(records[ident]).write_text(json.dumps(refs[ident]))
    index=defaultdict(list)
    verified=0
    for ident,item in records.items():
        if path(item).is_file():
            verified+=1
            for ref in json.loads(path(item).read_text()):
                index[ref].append([ident,item['title']])
    catalog['related']=index
    print('Law links:',len(acts),'Acts,',len(articles),'articles,',verified,'verified texts,',
          len(index),'citation groups,',len(texts),'freshly scanned',flush=True)
    (out/'assets/court-links.json').write_text(json.dumps(catalog,separators=(',',':')))
