"""Exercise directory index generation and template contract."""
import gzip
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import court_directories

root=Path('dist/directory-test')
root.mkdir(parents=True,exist_ok=True)
(root/'reader').mkdir(exist_ok=True)
(root/'reader/index.html').write_text(Path(sys.argv[1]).read_text())
ids=['supreme-court/1950/03/1950-insc-1','high-courts/bombay/appellate-side/2022/09/07/hcbm010357982022-1']
ids += [f'high-courts/bombay/appellate-side/2022/09/07/test-{i:03}' for i in range(105)]
ids += ['high-courts/bombay/appellate-side/2022/09/08/nested/test-1',ids[0]]
file=root/'fixture.xml.gz'
file.write_bytes(gzip.compress(''.join('<loc>https://openlawindia.org/laws/courts/order/?id='+k+'</loc>' for k in ids).encode()))
court_directories.publish([file],root/'cache',root)
config=json.loads((root/'assets/court-directory/config.json').read_text())
assert 'data-static' in config['reader']
assert "m.content='noindex,follow'" not in config['reader']
folder=root/'assets/court-directory'/config['version']
assert json.loads(gzip.decompress((folder/'high-courts/bombay/index.json.gz').read_bytes()))=={'':['appellate-side/']}
assert json.loads((folder/'stats.json').read_text())['orders']==len(set(ids))
import law_directories
version='12345678901234567890'
target=folder.parent/version
target.mkdir(exist_ok=True)
records=[b'040000 tree abc\tstates/kerala',b'100644 blob abc\tstates/kerala/A&B.md',b'100644 blob abc\tstates/kerala/act 1.pdf']
records.extend(f'100644 blob abc\tcentral/acts/example/section-{i:04}.md'.encode() for i in range(1001))
assert law_directories.generate(records,target)['entries']==1004
config['laws']=version
(folder.parent/'config.json').write_text(json.dumps(config))
