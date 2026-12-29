// Audit the actual shared browser reader against an immutable 300-document cohort.
const fs=require('node:fs'),assert=require('node:assert/strict'),{chromium}=require('playwright');
const read=path=>fs.readFileSync(path,'utf8');
const manifest=JSON.parse(read('scripts/document-audit-manifest.json')),sample=JSON.parse(read('audit-sample.json'));
const parser=read(process.env.AUDIT_PARSER||'scripts/parse-sheets.js'),controls=read('scripts/reading-controls.js');
const adapter=read('scripts/document-reader.js').replace('__PARSE_SHEETS__',parser).replace('__READING_CONTROLS__',controls);
const helpers=read('index.html').split('\n').filter(line=>/^(?:const (?:safeURL|a)=|function (?:el|linkText|markdown)\()/.test(line)).join('\n');
const region=read('scripts/reading-region.html'),reportName='court-audit-report.json';
const expectedGroups=new Map();
for(const rec of manifest.records)expectedGroups.set(rec.category,(expectedGroups.get(rec.category)||0)+1);
const valid=sample.revision===manifest.revision&&sample.records.length===300&&manifest.records.length===300&&expectedGroups.size===30&&[...expectedGroups.values()].every(n=>n===10)&&new Set(manifest.records.map(r=>r.path)).size===300&&JSON.stringify(sample.records.map(({path,category})=>({path,category})))===JSON.stringify(manifest.records)&&sample.records.every(r=>typeof r.text==='string'&&r.text.trim());
if(!valid)throw Error('Audit sample does not match the pinned 300-document manifest');
const normalize=s=>s.replace(/\s/g,'');
function tokens(s){return s.replace(/\[([^\]\n]+)\]\(https?:\/\/[^\s)]+\)/g,'$1').match(/[\p{L}\p{M}\p{N}]+/gu)||[]}
function coverage(input,output){let j=0;for(const word of output)if(word===input[j])j++;return input.length?j/input.length:1}
const front=/^---\n([\s\S]*?)\n---\n/;
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{})});
 const results=[];
 try{
  const page=await browser.newPage({viewport:{width:390,height:844}});
  for(const record of sample.records){
   const text=record.text.replaceAll('\r',''),meta=text.match(front),original=text.slice(meta?.[0].length||0).trim();
   const field=k=>(meta?.[1].match(new RegExp('^'+k+':\\s*(.*)$','m'))?.[1]||'').trim().replace(/^["']|["']$/g,'');
   const court=record.category.startsWith('courts/'),expected=Number(field('pages'));
   const failures=[];
   try{
    const output=await page.evaluate(({source,raw,parser,helpers,adapter,region,court,expected,courtName})=>{
     document.body.innerHTML='<main id="app"><div class="court-reader'+(court?'':' law-reader')+'">'+region+'</div></main>';
     const body=document.querySelector('.court-text');
     if(court)new Function('body','original','field','courtName',parser)(body,source,k=>k==='pages'?String(expected):'',courtName);
     else{
      const rawNode=document.createElement('div');rawNode.dataset.documentSource='';rawNode.textContent=raw;body.replaceChildren(rawNode);
      new Function(helpers+'\n'+adapter)();
     }
     const sheets=[...body.querySelectorAll('.court-sheet')];
     const originalLayout=sheets.map(s=>s.textContent).join('');
     const listItems=sheets.flatMap(s=>[...s.querySelectorAll('ol>li')]);
     // Markers are CSS-generated text: insert their literal values into the audit
     // copy before comparing source legal numbering, not into production DOM.
     for(const item of listItems){if(item.hasAttribute('value'))item.prepend(document.createTextNode(item.getAttribute('value')+'. '))}
     const rendered=sheets.map(s=>s.innerText).join('\n');
     const heading=[...body.querySelectorAll('h2,h3,h4,h5,h6')].map(h=>h.textContent);
     return {originalLayout,rendered,sheets:sheets.length,empty:sheets.some(s=>!s.textContent.trim()),estimated:sheets.some(s=>s.classList.contains('court-estimated-sheet')),reading:sheets.some(s=>s.classList.contains('court-reading-sheet')),sheetLengths:sheets.map(s=>s.textContent.replace(/\s/g,'').length),heading,oversized:[...body.querySelectorAll('.court-case-heading')].some(n=>n.textContent.length>400),listCount:listItems.length,numbering:listItems.every(li=>li.hasAttribute('value')),tables:body.querySelectorAll('.court-sheet table').length,rawFallback:!!body.querySelector('[data-document-source]')};
    },{source:original,raw:text,parser,helpers,adapter,region,court,expected,courtName:field('court')});
    if(!output.sheets||output.empty)failures.push('empty sheet');
    let retention;
    if(court){
     if(!meta||expected<1)failures.push('missing page metadata');
     if(expected>0&&output.sheets!==expected)failures.push('pagination '+output.sheets+'/'+expected);
     retention=normalize(output.originalLayout)===normalize(original)?1:coverage(tokens(original),tokens(output.originalLayout));
     if(normalize(output.originalLayout)!==normalize(original))failures.push('source characters changed');
     const heading=/^(?:JUDGMENT|JUDGEMENT|ORDER|ORAL ORDER|ORAL JUDGMENT|O\s+R\s+D\s+E\s+R)\s*[:.]?$/im;
     if(heading.test(original)&&!output.heading.some(h=>heading.test(h)))failures.push('unrecognized ruling heading');
     if(output.oversized)failures.push('oversized case heading');
     if(output.estimated&&output.sheetLengths.some(n=>n<12))failures.push('estimated page lacks content');
    }else{
     const sourceTokens=tokens(original),outputTokens=tokens(output.rendered);
     retention=normalize(output.originalLayout)===normalize(original)?1:coverage(sourceTokens,outputTokens);
     if(retention<.995)failures.push('text retention '+retention.toFixed(4));
     const numbers=t=>t.filter(v=>/^\p{N}+$/u.test(v));
     if(normalize(output.originalLayout)!==normalize(original)&&coverage(numbers(sourceTokens),numbers(outputTokens))<1)failures.push('numeric reference lost');
     const headings=original.match(/^#{1,6}\s+\S.*$/gm)||[];
     if(headings.length>output.heading.length)failures.push('missing document headings');
     if(!output.numbering)failures.push('ordered legal numbering not preserved');
     if(output.rawFallback)failures.push('raw reader failed to mount');
     if(expected>0&&output.sheets!==expected)failures.push('pagination '+output.sheets+'/'+expected);
    }
    results.push({path:record.path,category:record.category,pass:!failures.length,failures,expectedPages:expected||null,renderedPages:output.sheets,retention,pagination:output.estimated?'estimated':output.reading?'reading':expected>0?'source-based':'not specified'});
   }catch(e){results.push({path:record.path,category:record.category,pass:false,failures:['parser error '+e.message.split('\n')[0]]})}
   if(results.length%50===0)console.log('Audited',results.length,'of 300');
  }
 }finally{await browser.close()}
 const groups={},cohorts={court:{total:0,passed:0},nonCourt:{total:0,passed:0}};
 for(const r of results){const g=groups[r.category]??={total:0,passed:0};const c=cohorts[r.category.startsWith('courts/')?'court':'nonCourt'];g.total++;c.total++;g.passed+=Number(r.pass);c.passed+=Number(r.pass)}
 const passed=results.filter(r=>r.pass).length,rate=passed/results.length;
 const court=results.filter(r=>r.category.startsWith('courts/')),sourceBasedPasses=court.filter(r=>r.pass&&r.pagination==='source-based').length,estimatedPasses=court.filter(r=>r.pass&&r.pagination==='estimated').length;
 const report={revision:sample.revision,valid,passed,total:results.length,rate,threshold:.8,cohorts,sourceBasedPasses,estimatedPasses,groups,results};
 fs.writeFileSync(reportName,JSON.stringify(report,null,2));
 const summary=['# Shared document parser audit','Archive revision: '+sample.revision,'Passed: '+passed+'/'+results.length+' ('+(rate*100).toFixed(1)+'%)','Court: '+cohorts.court.passed+'/'+cohorts.court.total,'Non-court: '+cohorts.nonCourt.passed+'/'+cohorts.nonCourt.total,'Source-based court passes: '+sourceBasedPasses+'; estimated-boundary court passes: '+estimatedPasses,'Threshold: 80% overall and separately in each cohort','Sample valid: '+valid,'','| Category | Passed | Total |','|---|---:|---:|',...Object.entries(groups).map(([c,g])=>'| '+c+' | '+g.passed+' | '+g.total+' |'),'','Structural reader tests; estimated breaks are explicitly labeled. Original PDF page positions and legal accuracy are not independently certified.'].join('\n');
 console.log(summary);if(process.env.GITHUB_STEP_SUMMARY)fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY,summary+'\n');
 if(rate<.8||Object.values(cohorts).some(c=>c.passed/c.total<.8))process.exitCode=1;
})().catch(e=>{console.error(e);process.exitCode=1});
