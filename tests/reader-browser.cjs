// Self-contained browser regressions for the shared reader and its recent-order adapter.
const {chromium}=require('playwright'),fs=require('node:fs'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const region=read('scripts/reading-region.html'),css=read('scripts/civic.css');
const parser=read('scripts/parse-sheets.js'),controls=read('scripts/reading-controls.js');
const adapter=read('scripts/document-reader.js').replace('__PARSE_SHEETS__',parser).replace('__READING_CONTROLS__',controls);
const compact=s=>s.replace(/\s/g,'');
const fixtures=[
 {source:'1/2 REFERENCE.doc\nORDER\nFirst paragraph\n[REDACTED]\n-----\n2/2 REFERENCE.doc\nSecond paragraph',recent:false},
 {source:'ORDER\nFirst page\n-----\n[REDACTED]\fSecond page\nFinal direction.',recent:true}
];
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{} )});
 try{
 for(const width of [320,390,768,1440]){
  const page=await browser.newPage({viewport:{width,height:900}});
  for(const theme of ['light','dark'])for(const {source,recent} of fixtures){
   await page.setContent('<html data-theme="'+theme+'"><head><style>'+css+'</style></head><body><main id="app"><div class="court-reader'+(recent?' law-reader':'')+'"><p id="court-label">Test Court</p>'+region+'</div></main></body></html>');
   if(recent){
    await page.evaluate(source=>{const sheet=document.createElement('section'),raw=document.createElement('div');sheet.className='court-sheet';raw.dataset.judgmentSource='';raw.textContent=source;sheet.append(raw);document.querySelector('.court-text').replaceChildren(sheet)},source);
    await page.addScriptTag({content:adapter});
   }else await page.evaluate(({source,parser,controls})=>{const body=document.querySelector('.court-text');new Function('body','original','field','courtName',parser+'\n'+controls)(body,source,key=>key==='pages'?'2':'','Test Court')},{source,parser,controls});
   assert.equal(await page.locator('.court-sheet').count(),2);
   assert.equal(compact(await page.locator('.court-text').textContent()),compact(source));
   assert.ok(await page.locator('#court-pages').isVisible());
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
   assert.ok(await page.locator('.court-more>summary').evaluate(e=>e.getBoundingClientRect().right<=innerWidth+1));
   await page.click('#court-next');assert.equal(await page.locator('#court-page-select').inputValue(),'1');
   await page.click('#court-find');await page.fill('#court-query','REDACTED');assert.equal(await page.locator('.court-sheet mark').count(),1);
   await page.click('#court-find');await page.click('#court-fullscreen');assert.equal(await page.locator('.court-focus').count(),1);
   await page.click('#court-fullscreen');assert.equal(await page.locator('.court-focus').count(),0);
  }
  await page.close();
 }
 console.log('Shared reader browser checks passed at four widths in both themes');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
