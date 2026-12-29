// Self-contained browser regressions for the shared reader and its recent-order adapter.
const {chromium}=require('playwright'),fs=require('node:fs'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const region=read('scripts/reading-region.html'),css=read('scripts/civic.css');
const parser=read('scripts/parse-sheets.js'),controls=read('scripts/reading-controls.js');
const adapter=read('scripts/document-reader.js').replace('__PARSE_SHEETS__',parser).replace('__READING_CONTROLS__',controls);
const helpers=read('index.html').split('\n').filter(line=>/^(?:const (?:safeURL|a)=|function (?:el|linkText|markdown)\()/.test(line)).join('\n');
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
  // The isolated layout glyph is hidden in the caption only, not in legal text.
  const caption='IN THE HIGH COURT\nCounsel, Advocate\n{{\n\n-Versus-\nRespondent\nORDER\nClause {a} remains.\n{{\nBody text.\fSecond page';
  for(const theme of ['light','dark']){
   await page.setContent('<html data-theme="'+theme+'"><head><style>'+css+'</style></head><body><main id="app"><div class="court-reader law-reader">'+region+'</div></main></body></html>');
   await page.evaluate(raw=>{const node=document.createElement('div');node.dataset.judgmentSource='';node.textContent=raw;document.querySelector('.court-text').replaceChildren(node)},caption);
   await page.evaluate(code=>new Function(code)(),adapter);
   assert.equal(await page.locator('.court-sheet').count(),2);
   assert.equal(compact(await page.locator('.court-text').textContent()),compact(caption));
   assert.equal(await page.locator('.court-caption-decoration').count(),1);
   assert.equal(await page.locator('.court-caption-decoration').isVisible(),false);
   assert.match(await page.locator('.court-text').innerText(),/Clause \{a\} remains/);
   assert.equal((await page.locator('.court-text').innerText()).split('{{').length-1,1);
   await page.click('#court-find');await page.fill('#court-query','{{');
   assert.equal(await page.locator('.court-sheet mark').count(),1);
   assert.equal(await page.locator('.court-caption-decoration mark').count(),0);
  }
  // Unmarked source extracts have known page counts, but no known boundaries.
  const estimated='ORDER\n'+Array.from({length:55},(_,i)=>'Clause '+(i+1)+': The original text remains in order.\n').join('');
  await page.setContent('<html><head><style>'+css+'</style></head><body><main id="app"><div class="court-reader">'+region+'</div></main></body></html>');
  await page.evaluate(({source,parser,controls})=>new Function('body','original','field','courtName',parser+'\n'+controls)(document.querySelector('.court-text'),source,k=>k==='pages'?'3':'','Test Court'),{source:estimated,parser,controls});
  assert.equal(await page.locator('.court-estimated-sheet').count(),3);
  assert.equal(compact(await page.locator('.court-text').textContent()),compact(estimated));
  assert.equal(await page.locator('.court-pagination-note').count(),0);
  assert.equal(await page.locator('#court-page-select').getAttribute('aria-label'),'Jump to reading page');
  // Verified PDF boundaries must retain leading, interior and trailing no-text pages.
  const physical='\fFirst text\f\fLast text\f\f';
  await page.setContent('<html><head><style>'+css+'</style></head><body><main id="app"><div class="court-reader law-reader">'+region+'</div></main></body></html>');
  await page.evaluate(raw=>{const n=document.createElement('div');n.dataset.judgmentSource='';n.dataset.judgmentPages='5';n.textContent=raw;document.querySelector('.court-text').replaceChildren(n)},physical);
  await page.evaluate(code=>new Function(code)(),adapter);
  assert.equal(await page.locator('.court-sheet').count(),5);
  assert.deepEqual(await page.locator('.court-sheet').evaluateAll(nodes=>nodes.map(n=>n.classList.contains('court-unavailable-sheet'))),[true,false,true,false,true]);
  assert.equal(await page.locator('.court-sheet:not(.court-unavailable-sheet)').allTextContents().then(s=>s.join('')),'First textLast text');
  assert.equal(await page.locator('.court-estimated-sheet').count(),0);
  async function law(raw){
   await page.setContent('<html><head><style>'+css+'</style></head><body><main id="app"><div class="court-reader law-reader">'+region+'</div></main></body></html>');
   await page.evaluate(raw=>{const e=document.createElement('div');e.dataset.documentSource='';e.textContent=raw;document.querySelector('.court-text').replaceChildren(e)},raw);
   await page.evaluate(code=>new Function(code)(),helpers+'\n'+adapter);
  }
  await law('# Statute\n\n5. First provision\n9. Next provision\n\n| Section | Date |\n| --- | --- |\n| 12 | 2026 |');
  assert.deepEqual(await page.locator('ol>li').evaluateAll(nodes=>nodes.map(n=>n.value)),[5,9]);
  assert.equal(await page.locator('.court-sheet table').count(),1);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
  const ocr='TITLE\n1. Text with line break\ncontinued on the next line.';
  await law('---\nsource: scan\n---\n'+ocr);
  assert.equal(await page.locator('.court-sheet pre').textContent(),ocr);
  await page.close();
 }
 console.log('Shared reader browser checks passed at four widths in both themes');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
