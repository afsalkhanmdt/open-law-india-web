const {chromium}=require('playwright')
const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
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
 }
 await page.close()
 }
 }finally{await browser.close();server.close()}
})().catch(e=>{console.error(e);server.close();process.exitCode=1})
