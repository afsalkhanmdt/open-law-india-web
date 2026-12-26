const {chromium}=require('playwright')
const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
require('node:child_process').execFileSync(process.execPath,['tests/edge.mjs'],{stdio:'inherit'})
const root=path.resolve('dist')
const server=http.createServer((req,res)=>{
 const u=new URL(req.url,'http://localhost');let f=path.resolve(root,'.'+decodeURIComponent(u.pathname))
 if(!f.startsWith(root+path.sep)&&f!==root){res.writeHead(403).end();return}
 if(fs.existsSync(f)&&fs.statSync(f).isDirectory())f=path.join(f,'index.html')
 if(!fs.existsSync(f)){res.writeHead(404).end();return}
 const types={'.html':'text/html','.js':'application/javascript','.css':'text/css','.json':'application/json','.svg':'image/svg+xml'}
 res.setHeader('Content-Type',types[path.extname(f)]||'application/octet-stream');fs.createReadStream(f).pipe(res)
})
;(async()=>{
 await new Promise(r=>server.listen(0,'127.0.0.1',r))
 const origin='http://127.0.0.1:'+server.address().port
 const browser=await chromium.launch({headless:true})
 try{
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
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2)
 assert.ok(!overflow,'Horizontal overflow: '+route+' '+width+' '+theme)
 }
 // Exercise the actual reader with deterministic archive fixtures in both themes.
 const cnr='TEST010002972024',path='/laws/courts/order/?id=high-courts/test/principal/2025/07/10/test010002972024-3'
 await page.route('https://raw.githubusercontent.com/**',r=>r.fulfill({body:'---\ncourt: Test Court\ncnr: '+cnr+'\ndecided: 2025-07-10\n---\nArticle 226 of the Constitution of India. Section 135 of the Electricity Act, 2003.'}))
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
 await page.unroute('https://raw.githubusercontent.com/**')
 await page.unroute('**/assets/case-history/297.json')
 await page.unroute('**/assets/court-links.json')
 }
 await page.close()
 }
 }finally{await browser.close();server.close()}
})().catch(e=>{console.error(e);server.close();process.exitCode=1})
