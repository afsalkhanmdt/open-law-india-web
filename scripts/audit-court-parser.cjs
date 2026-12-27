// Execute the actual reader parser from its shared source, not a duplicate.
const fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('scripts/parse-sheets.js','utf8');
const start=source.indexOf('const fragment=document.createDocumentFragment();');
const end=source.indexOf('flush();body.replaceChildren(fragment);',start);
if(start<0||end<0)throw Error('Parser boundaries changed');
const parser=new vm.Script('(function(){'+source.slice(start,end)+'flush();return fragment;})()');
class Node {
 constructor(tag){this.tag=tag;this.children=[];this.value='';this.className='';this.classList={add:c=>{this.className+=' '+c}}}
 append(...nodes){this.children.push(...nodes)}
 set textContent(v){this.value=String(v);this.children=[]}
 get textContent(){return this.value+this.children.map(n=>n.textContent).join(' ')}
 querySelector(){return this.children.find(n=>n.tag==='p'||n.className.includes('court-page-marker')||n.tag==='h3'&&!n.className.includes('court-document-heading'))||null}
}
const document={createDocumentFragment:()=>new Node('fragment'),createElement:t=>new Node(t)};
const sample=JSON.parse(fs.readFileSync('audit-sample.json','utf8'));
const normalize=s=>s.toLowerCase().match(/[\p{L}\p{N}]+/gu)||[];
const results=sample.records.map(({path,text})=>{
 const parts=text.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n([\s\S]*)$/);
 const failures=[];
 if(!parts)return {path,pass:false,failures:['missing metadata']};
 const field=k=>{const m=parts[1].match(new RegExp('^'+k+':\\s*(.*)$','m'));return (m?.[1]||'').trim().replace(/^["']|["']$/g,'')};
 const original=parts[2].trim(),expected=Number(field('pages'));
 try{
  const tree=parser.runInNewContext({document,original,field,courtName:field('court')},{timeout:5000});
  const sheets=tree.children;
  if(!sheets.length||sheets.some(s=>!s.children.some(n=>n.tag==='p'||n.tag==='h3')))failures.push('empty sheet');
  if(expected>0&&sheets.length!==expected)failures.push('pagination '+sheets.length+'/'+expected);
  const nodes=sheets.flatMap(s=>s.children);
  // Compare substantive word order; exclude only explicitly recognized pagination lines.
  const strip=s=>s.split('\n').filter(l=>!/^\s*(?:page\s*(?:no\.?\s*#?\s*)?\d+(?:\s*(?:of|\/)\s*\d+)?|P\s+a\s+g\s+e\s+\d+\s*\|\s*\d+|[-–]\s*\d+\s*[-–]|\d{1,4})\s*$/i.test(l)).join('\n');
  const input=normalize(strip(original)),output=normalize(nodes.filter(n=>!n.className.includes('court-page-marker')).map(n=>strip(n.textContent)).join('\n'));
  let j=0;for(const word of output)if(word===input[j])j++;
  const retention=input.length?j/input.length:0;
  if(retention<0.995)failures.push('text retention '+retention.toFixed(4));
  if(nodes.some(n=>n.className.includes('court-case-heading')&&n.textContent.length>400))failures.push('oversized case heading');
  const heading=/^(?:JUDGMENT|JUDGEMENT|ORDER|ORAL ORDER|ORAL JUDGMENT|O\s+R\s+D\s+E\s+R)\s*[:.]?$/im;
  if(heading.test(original)&&!nodes.some(n=>n.tag==='h3'&&heading.test(n.textContent)))failures.push('unrecognized ruling heading');
  return {path,pass:!failures.length,failures,expectedPages:expected,renderedPages:sheets.length,retention};
 }catch(e){return {path,pass:false,failures:['parser error: '+e.message]}}
});
const groups={};for(const r of results){const court=r.path.split('/')[2];const g=groups[court]??={total:0,passed:0};g.total++;g.passed+=Number(r.pass)}
const passed=results.filter(r=>r.pass).length,rate=passed/results.length;
const valid=results.length===250&&Object.keys(groups).length===25&&Object.values(groups).every(g=>g.total===10)&&new Set(results.map(r=>r.path)).size===250;
const report={revision:sample.revision,valid,passed,total:results.length,rate,threshold:0.8,groups,results};
fs.writeFileSync('court-audit-report.json',JSON.stringify(report,null,2));
const summary=['# Court parser audit','Archive revision: '+sample.revision,'Passed: '+passed+'/'+results.length+' ('+(rate*100).toFixed(1)+'%)','Threshold: 80%','Sample valid: '+valid,'','| Court | Passed | Total |','|---|---:|---:|',...Object.entries(groups).map(([c,g])=>'| '+c+' | '+g.passed+' | '+g.total+' |'),'','Automated structural checks only; not visual or legal accuracy certification.'].join('\n');
console.log(summary);if(process.env.GITHUB_STEP_SUMMARY)fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY,summary+'\n');
if(!valid||rate<0.8)process.exitCode=1;
