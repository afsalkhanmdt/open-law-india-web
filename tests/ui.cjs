const {chromium}=require('playwright')
const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
require('node:child_process').execFileSync(process.execPath,['tests/edge.mjs'],{stdio:'inherit'})
require('node:child_process').execFileSync(process.execPath,['tests/reader-source.cjs'],{stdio:'inherit'})
require('node:child_process').execFileSync(process.execPath,['tests/reader-browser.cjs'],{stdio:'inherit'})
const root=path.resolve('dist')
// Keep the heavily crawled HTML small and the parser reusable across IDs.
const orderHTML=fs.readFileSync(path.join(root,'laws/courts/order/index.html'),'utf8')
const orderJS=fs.readFileSync(path.join(root,'assets/court-reader.js'))
const version=require('node:crypto').createHash('sha256').update(orderJS).digest('hex').slice(0,16)
assert.ok(orderHTML.includes('<script defer src="/assets/court-reader.js?v='+version+'"></script>'))
const compressed=require('node:zlib').gzipSync(orderHTML).length
console.log('Court reader HTML bytes',Buffer.byteLength(orderHTML),'gzip',compressed,'shared JS bytes',orderJS.length)
assert.ok(compressed<4500,'Court order HTML must stay under 4.5 kB gzipped')
let readerDownloads=0
const server=http.createServer((req,res)=>{
 const u=new URL(req.url,'http://localhost');let f=path.resolve(root,'.'+decodeURIComponent(u.pathname))
 if(!f.startsWith(root+path.sep)&&f!==root){res.writeHead(403).end();return}
 if(fs.existsSync(f)&&fs.statSync(f).isDirectory())f=path.join(f,'index.html')
 if(!fs.existsSync(f)){res.writeHead(404).end();return}
 if(u.pathname==='/assets/court-reader.js'){
  readerDownloads++
  res.setHeader('Cache-Control','public, max-age=3600')
 }
 const types={'.html':'text/html','.js':'application/javascript','.css':'text/css','.json':'application/json','.svg':'image/svg+xml'}
 res.setHeader('Content-Type',types[path.extname(f)]||'application/octet-stream');fs.createReadStream(f).pipe(res)
})
;(async()=>{
 await new Promise(r=>server.listen(0,'127.0.0.1',r))
 const origin='http://127.0.0.1:'+server.address().port
 const browser=await chromium.launch({headless:true})
 try{
 // Playwright routing disables HTTP caching. Use a fresh context and stub
 // only fetch here so the browser actually reuses the versioned script.
 const warm=await browser.newPage()
 await warm.addInitScript(()=>{
   window.fetch=async url=>{
     if(!String(url).startsWith('https://raw.githubusercontent.com/'))return new Response('{}')
     window.archiveBeforeReader=typeof courtSeo==='undefined'
     return new Response('ORDER\nSource document '+String(url).split('/').pop())
   }
 })
 for(const name of ['example-a','example-b']){
   const id='supreme-court/2025/01/'+name
   await warm.goto(origin+'/laws/courts/order/?id='+id)
   await warm.locator('.court-sheet').first().waitFor({timeout:5000})
   assert.match(await warm.locator('.court-text').textContent(),new RegExp(name))
   assert.ok(await warm.evaluate(()=>window.archiveBeforeReader),'Start archive fetch before executing the deferred reader')
   assert.equal(await warm.locator('link[rel=canonical]').getAttribute('href'),'https://openlawindia.org/laws/courts/order/?id='+id)
 }
 assert.equal(readerDownloads,1,'Two different orders should share one JS download')
 await warm.close()
 console.log('Two order IDs, distinct content and canonicals, one reader download')
 for(const width of [320,390,768,1440]){
 const page=await browser.newPage({viewport:{width,height:900}})
 await page.route('**/*',r=>r.request().url().startsWith(origin)?r.continue():r.abort())
 for(const theme of ['light','dark']){
 for(const route of ['/','/laws/','/laws/constitution/','/proposals/','/recent/','/issues/','/track/','/tools/','/search/?q=Article%2021']){
 const response=await page.goto(origin+route);assert.equal(response.status(),200,route)
 await page.evaluate(t=>document.documentElement.dataset.theme=t,theme)
 if(route.startsWith('/search/')){
 await page.waitForFunction(()=>!document.querySelector('#total').hasAttribute('aria-busy'))
 assert.equal(await page.locator('form.find input').first().inputValue(),'Article 21')
 assert.ok(!(await page.locator('#total').innerText()).includes('unavailable'))
 await page.locator('#open-search-filters').click()
 assert.ok(await page.locator('#search-filters').evaluate(e=>e.open))
 await page.locator('#close-search-filters').click()
 }
 if(route==='/' && await page.locator('.recent-judgments-link').count()){
 const rows=page.locator('.judgment-row')
 assert.ok(await rows.count()>0 && await rows.count()<=3)
 for(const row of await rows.all()){
  assert.equal(await row.locator('.judgment-name').count(),1)
  assert.equal(await row.locator('.judgment-reference').count(),1)
  assert.ok((await row.locator('.judgment-dates').innerText()).includes('Uploaded:'))
  assert.ok(await row.evaluate(e=>e.scrollWidth<=e.clientWidth+2))
 }
 assert.equal(await page.locator('.recent-judgments-link svg').count(),1)
 }
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2)
 assert.ok(!overflow,'Horizontal overflow: '+route+' '+width+' '+theme)
 }
 // Verify crawlable pagination, card-contained links and the last page.
 const explained=Object.entries(JSON.parse(fs.readFileSync('content/explanations/judgments.json','utf8'))).reverse()
 const pageCount=Math.max(1,Math.ceil(explained.length/20)),explainedBase='/laws/courts/explained/'
 const hrefs=(from,to)=>explained.slice(from,to).map(([id])=>'/laws/courts/order/?id='+id)
 const response=await page.goto(origin+'/laws/courts/');assert.equal(response.status(),200)
 await page.evaluate(t=>document.documentElement.dataset.theme=t,theme)
 const section=page.locator('#explained-orders-list')
 await section.locator('summary').click()
 assert.deepEqual(await section.locator('.explained-list a').evaluateAll(links=>links.map(a=>a.getAttribute('href'))),hrefs(0,20))
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2),'Explained list overflow '+width+' '+theme)
 if(pageCount>1){
   await section.getByRole('link',{name:'Next →',exact:true}).click()
   assert.equal(new URL(page.url()).pathname,explainedBase+'page/2/')
   await page.evaluate(t=>document.documentElement.dataset.theme=t,theme)
   assert.deepEqual(await page.locator('.explained-list a').evaluateAll(links=>links.map(a=>a.getAttribute('href'))),hrefs(20,40))
   assert.equal(await page.locator('link[rel=canonical]').getAttribute('href'),'https://openlawindia.org'+explainedBase+'page/2/')
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2),'Explained page overflow '+width+' '+theme)
   await page.getByRole('link',{name:'← Previous',exact:true}).click()
   assert.equal(new URL(page.url()).pathname,explainedBase)
 }
 if(width===390&&theme==='light'){
   for(let p=1;p<=pageCount;p++){
     const route=p===1?explainedBase:explainedBase+'page/'+p+'/'
     const res=await page.goto(origin+route);assert.equal(res.status(),200,route)
     assert.deepEqual(await page.locator('.explained-list a').evaluateAll(links=>links.map(a=>a.getAttribute('href'))),hrefs((p-1)*20,p*20))
     assert.equal(await page.locator('link[rel=canonical]').getAttribute('href'),'https://openlawindia.org'+route)
     assert.equal(await page.getByRole('link',{name:'Next →',exact:true}).count(),p<pageCount?1:0)
     assert.equal(await page.getByRole('link',{name:'← Previous',exact:true}).count(),p>1?1:0)
   }
 }
 // Exercise the actual reader with deterministic archive fixtures in both themes.
 const cnr='TEST010002972024',path='/laws/courts/order/?id=high-courts/test/principal/2025/07/10/test010002972024-3'
 const cacheRoute=url=>url.pathname==='/assets/court-source-v1.bin', sourceRoute=url=>url.pathname==='/laws/courts/order/source'
 const rawRoute='https://raw.githubusercontent.com/afsalkhanmdt/open-law-india/main/courts/'+path.split('?id=')[1]+'.md'
 let fills=0,direct=0
 await page.route(cacheRoute,r=>{fills++;return r.abort()})
 await page.route(sourceRoute,r=>{fills++;return r.abort()})
 await page.route(rawRoute,r=>{direct++;return r.fulfill({contentType:'text/plain; charset=utf-8',body:'---\ncourt: Test Court\ncnr: '+cnr+'\ndecided: 2025-07-10\n---\nArticle 226 of the Constitution of India. Section 135 of the Electricity Act, 2003.'})})
 await page.route('**/assets/case-history/297.json',r=>r.fulfill({json:{'test010002972024 test/principal':Array.from({length:10},(_,i)=>'2025/07/'+(10+i)+'/'+(3+i))}}))
 await page.route('**/assets/court-links.json',r=>r.fulfill({json:{
   acts:{electricity:['The Electricity Act, 2003','/laws/central/acts/electricity-act-2003/',{'135':'sec-135.md'}]},
   articles:{226:'/laws/constitution/art-226/'},related:{'constitution:226':[['high-courts/test/principal/2020/01/02/test010012342020-1','Application for review of a municipal decision']]}
 }}))
 await page.goto(origin+path)
 await page.evaluate(t=>document.documentElement.dataset.theme=t,theme)
 for(const id of ['case-history','order-laws','related-orders']){
   const section=page.locator('#'+id)
   await section.waitFor({state:'visible',timeout:5000})
   if(!await section.evaluate(e=>e.open))await section.locator('summary').click()
   assert.equal(await section.locator('summary .ui-icon').count(),1)
   assert.ok(await section.evaluate(e=>e.scrollWidth<=e.clientWidth+2),id+' overflow '+width)
 }
 const share=page.getByRole('button',{name:'Share',exact:true})
 assert.equal(await share.count(),1)
 assert.equal(await share.locator('svg.ui-icon').count(),1)
 assert.equal(await share.innerText(),'')
 await page.evaluate(()=>Object.defineProperty(navigator,'share',{configurable:true,value:async data=>{window.sharedOrder=data.url}}))
 await share.click()
 assert.equal(await page.evaluate(()=>window.sharedOrder),'https://openlawindia.org'+path)
 assert.equal(await page.locator('#case-history .court-event').count(),10)
 assert.equal(await page.locator('#case-history [aria-current]').count(),1)
 assert.equal(await page.locator('#case-history a').count(),9)
 // The shared court parser must preserve explicit source pages, redaction
 // placeholders and separator text at every viewport and theme.
 assert.equal(direct,1)
 await page.unroute(rawRoute)
 await page.route(rawRoute,r=>{direct++;return r.fulfill({contentType:'text/plain; charset=utf-8',body:'---\ncourt: Test Court\npages: 2\n---\nORDER\nFirst source page\n-----\n[REDACTED]\fSecond source page\nFinal direction.'})})
 await page.goto(origin+path)
 await page.evaluate(t=>document.documentElement.dataset.theme=t,theme)
 await page.locator('#court-tools').waitFor({state:'visible'})
 assert.equal(await page.locator('.court-sheet').count(),2)
 assert.match(await page.locator('.court-sheet').first().innerText(),/\[REDACTED\]/)
 assert.match(await page.locator('.court-sheet').first().innerText(),/-----/)
 assert.match(await page.locator('.court-sheet').last().innerText(),/Second source page/)
 await page.click('#court-next')
 assert.equal(await page.locator('#court-page-select').inputValue(),'1')
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2))
 assert.equal(fills,0,'Direct fetching must not request the CDN or Worker')
 assert.equal(direct,2,'Both documents must be fetched directly from GitHub')
 assert.equal(await page.locator('link[rel=canonical]').getAttribute('href'),'https://openlawindia.org'+path)
 if(width===390&&theme==='light'){
   await page.goto(origin+path+'&id=invalid')
   assert.equal(await page.locator('meta[name=robots]').getAttribute('content'),'noindex')
   assert.equal(await page.locator('link[rel=canonical]').count(),0)
   assert.equal(direct,2,'Ambiguous IDs must not reach the archive')
 }
 await page.unroute(sourceRoute)
 await page.unroute(cacheRoute)
 await page.unroute(rawRoute)
 await page.unroute('**/assets/case-history/297.json')
 await page.unroute('**/assets/court-links.json')
 }
 if(width===390){
  await page.goto(origin+'/laws/constitution/art-014/')
  await page.locator('.law-reader #court-find').click({timeout:5000})
  await page.fill('#court-query','law')
  assert.ok(await page.locator('.court-sheet mark').count())
  await page.click('#court-find')
  await page.click('#court-fullscreen')
  assert.equal(await page.locator('.court-focus').count(),1)
  await page.click('#court-fullscreen')
  await page.goto(origin+'/proposals/')
  assert.equal(await page.locator('.law-reader').count(),0)
  const worker=(await import('../edge/worker.mjs')).default
  const config=JSON.parse(fs.readFileSync('dist/assets/court-directory/config.json'))
  const originalFetch=global.fetch,originalCaches=global.caches
  global.caches={default:{match:async()=>undefined,put:async()=>{}}}
  global.fetch=async url=>String(url).includes('config.json')?Response.json(config):new Response('# Test document\n\n|Type|Number|\n|---|---|\n|Rule|1|\fSecond sheet')
  const target='/reader/?path=laws%2Fstates%2Fkerala%2Fexample.md'
  const result=await worker.fetch(new Request('https://openlawindia.org'+target),{},{waitUntil:()=>{}})
  global.fetch=originalFetch;global.caches=originalCaches
  assert.equal(result.headers.get('X-Document-Cache'),'MISS')
  const html=await result.text()
  await page.route('**/reader/**',r=>r.fulfill({contentType:'text/html',body:html}))
  await page.goto(origin+target)
  await page.locator('.law-reader #court-find').waitFor({timeout:5000})
  assert.equal(await page.locator('.court-sheet').count(),2)
  assert.equal(await page.locator('.court-sheet table').count(),1)
  await page.click('#court-next')
  assert.equal(await page.locator('#court-page-select').inputValue(),'1')
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2))
 }
 await page.close()
 }
 }finally{await browser.close();server.close()}
})().catch(e=>{console.error(e);server.close();process.exitCode=1})
