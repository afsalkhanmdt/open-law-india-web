import assert from 'node:assert/strict';
import fs from 'node:fs';
import worker from '../edge/worker.mjs';
const read=p=>fs.readFileSync('dist/'+p,'utf8');
const config=JSON.parse(read('assets/court-edge.json')), [id]=Object.keys(config.versions);
const cache=new Map(),jobs=[],ctx={waitUntil:p=>jobs.push(p)};
globalThis.caches={default:{match:k=>cache.get(k.url)?.clone(),put:async(k,v)=>cache.set(k.url,v)}};
let raw='---\ncourt: "Test Court"\ndecided: "2018-04-02"\n---\nOrder <script>bad()</script> $&',status=200;
const now=Date.now;
let clock=now(),tag='"original"',checks=0;
Date.now=()=>clock;
globalThis.fetch=async (url,options)=>{
 if(url instanceof Request)return new Response('fallback');
 if(url.includes('court-edge.json'))return Response.json(config);
 if(url.includes('/assets/'))return process.argv[2]?new Response(read(url.split('.org/')[1].split('?')[0])):Response.json({summary:'stale',evidence:true,source_sha:'wrong'});
 checks++;
 if(status===200 && options.headers['If-None-Match']===tag)return new Response(null,{status:304});
 return new Response(raw,{status,headers:{ETag:tag}});
};
const run=(k,host='openlawindia.org',method='GET')=>worker.fetch(new Request('https://'+host+'/laws/courts/order/?id='+k,{method}),{},ctx);
const key='high-courts/bombay/appellate-side/2018/04/02/test-';
const first=await run(key+1),html=await first.text();
assert.equal(first.headers.get('X-Order-Cache'),'MISS',html.slice(0,80));
assert(html.includes('<span><strong>Decision date: </strong>2 April 2018</span>'));
assert(html.includes('Order &lt;script&gt;bad()&lt;/script&gt; $&'));
assert(html.includes('rel="canonical" href="https://openlawindia.org/laws/courts/order/?id='+key+'1"'));
assert.equal((await run(key+'1&utm_source=test')).headers.get('X-Order-Cache'),'HIT');
assert.equal((await run(key+2)).headers.get('X-Order-Cache'),'MISS');
assert.equal((await run(key+2,'openlawindia.org','HEAD')).body,null);
assert.equal((await run(key+'1&id=bad')).status,404);
assert.equal((await run('../bad')).status,404);
assert.equal((await run(key+3,'example.workers.dev')).headers.get('X-Robots-Tag'),'noindex');
status=503;assert.equal(await (await run(key+4)).text(),'fallback');
status=404;assert.equal((await run(key+4)).status,404);
status=200;
const stale=await run(id);assert.equal(stale.headers.get("X-Order-Cache"),"MISS");assert(!(await stale.text()).includes('id="edge-summary"'));
const before=checks;
assert.equal((await run(key+1)).headers.get('X-Order-Cache'),'HIT');
assert.equal(checks,before);
clock+=121000;
assert.equal((await run(key+2)).headers.get('X-Order-Cache'),'HIT');
assert.equal(checks,before+1);
tag='"updated"';raw='Corrected judgment';
const corrected=await run(key+1);
assert.equal(corrected.headers.get('X-Order-Cache'),'MISS');
assert((await corrected.text()).includes(raw));
assert.equal((await run(key+2)).headers.get('X-Order-Cache'),'HIT');
assert.equal(checks,before+2);
clock+=121000;status=404;
assert.equal((await run(key+1)).status,404);
clock+=121000;status=200;
assert.equal((await run(key+1)).status,200);
config.versions[id]='newsummary';
clock+=121000;
assert.equal((await run(id)).headers.get('X-Order-Cache'),'MISS');
assert.equal((await run(key+1)).headers.get('X-Order-Cache'),'HIT');
Date.now=now;
if(process.argv[2]){
 const docs=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
 for(const [ident,src] of docs){
  raw=src;
  const response=await run(ident,'preview.workers.dev');
  const page=await response.text();
  assert(page.includes('data-rendered-summary'));
  assert(page.includes('class="court-summary-links"'));
  assert(page.includes('id="edge-summary"'),ident+' '+page.slice(0,90));
 }
 console.log(docs.length,'summaries verified');
}
await Promise.all(jobs);
console.log('Edge checks passed');

 // Synthetic key. No actual case details in fixtures or logs.
 const source=fs.readFileSync('edge/worker.mjs','utf8');
 const synthetic=source.replace(/'[0-9a-f]{64}'/,"'"+(await import('node:crypto')).createHash('sha256').update('testcase').digest('hex')+"'");
 const guarded=(await import('data:text/javascript;base64,'+Buffer.from(synthetic).toString('base64'))).default;
 for(const method of ['GET','HEAD']){
   const before=checks;
   const response=await guarded.fetch(new Request('https://openlawindia.org/laws/courts/order/?id=supreme-court/2020/01/TESTCASE-3',{method}),{},ctx);
   assert.equal(response.status,410);
   assert.match(response.headers.get('X-Robots-Tag'),/noindex/);
   assert.match(response.headers.get('Cache-Control'),/no-store/);
   assert.equal(checks,before);
 }
