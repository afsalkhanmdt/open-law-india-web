import assert from 'node:assert/strict';
import fs from 'node:fs';
import worker from '../edge/worker.mjs';
const read=p=>fs.readFileSync('dist/'+p,'utf8');
const config=JSON.parse(read('assets/court-edge.json')), [id]=Object.keys(config.versions);
const cache=new Map(),jobs=[],ctx={waitUntil:p=>jobs.push(p)};
globalThis.caches={default:{match:k=>cache.get(k.url)?.clone(),put:async(k,v)=>cache.set(k.url,v)}};
let raw='---\ncourt: "Test Court"\ndecided: "2018-04-02"\n---\nOrder <script>bad()</script> $&',status=200;
globalThis.fetch=async url=>{
 if(url instanceof Request)return new Response('fallback');
 if(url.includes('court-edge.json'))return Response.json(config);
 if(url.includes('/assets/'))return new Response(read(url.split('.org/')[1].split('?')[0]));
 return new Response(raw,{status});
};
const run=(k,host='openlawindia.org',method='GET')=>worker.fetch(new Request('https://'+host+'/laws/courts/order/?id='+k,{method}),{},ctx);
const key='high-courts/bombay/appellate-side/2018/04/02/test-';
const first=await run(key+1),html=await first.text();
assert.equal(first.headers.get('X-Order-Cache'),'MISS',html.slice(0,80));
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
assert(!(await (await run(id)).text()).includes('id="edge-summary"'));
if(process.argv[2]){
 const docs=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
 for(const [ident,src] of docs){
  raw=src;
  const response=await run(ident,'preview.workers.dev');
  const page=await response.text();
  assert(page.includes('id="edge-summary"'),ident+' '+page.slice(0,90));
 }
 console.log(docs.length,'summaries verified');
}
await Promise.all(jobs);
console.log('Edge checks passed');
