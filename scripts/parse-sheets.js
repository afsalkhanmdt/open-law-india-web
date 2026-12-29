 const parseSingleSheetSource=(body,original,field)=>{
 // Presentation only: retain every nonblank source line and its order.
 const fragment=document.createDocumentFragment();
 let paragraph=[],frontMatter=true;
 let sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet);
 const flush=()=>{if(!paragraph.length)return;const p=document.createElement('p');p.textContent=paragraph.map(line=>line.trim()).join(' ');if(frontMatter&&p.textContent.length<=400){p.className='court-case-detail';if(/^(?:(?:IN )?THE .*HIGH COURT|CASE NO\.?|COMPANY PETITION NO\.?|APPEAL FROM ORDER|CIVIL APPLICATION|FIRST APPEAL STAMP|NAGPUR BENCH|CORAM\s*:|HONOURABLE|HON['’]?BLE)/i.test(p.textContent))p.classList.add('court-case-heading');if(/^(?:(?:ORDINARY |EXTRAORDINARY )?(?:ORIGINAL |APPELLATE )?(?:CIVIL |CRIMINAL )?JURISDICTION|DATE\s*:|DATE OF DECISION\s*:|FOR APPROVAL AND SIGNATURE)/i.test(p.textContent))p.classList.add('court-case-subheading')}sheet.append(p);paragraph=[]};
 const sourceLines=original.split('\n').flatMap(line=>courtName==='High Court of Delhi'?line.replace(/([.,]\s+|\band\s+)(?=W\.P[.][^\s]{1,5}\s*(?:\d|$))/gi,'$1\n').split('\n'):[line]);
 const expectedPages=Number(field('pages'));
 // Only accept complete sequential marker families, including implicit first pages.
 // A page number embedded in a repeated case header is a start marker.
 const headerPages=sourceLines.map((line,i)=>{
 const value=line.trim(), suffix=value.match(/^(.{1,160}?)\s+Page\s+(\d+)\s+of\s+(\d+)$/i);
 const prefix=value.match(/^(\d+)\s*\/\s*(\d+)\s+(.{1,160})$/);
 return {i,m:suffix||(prefix?[prefix[0],prefix[3],prefix[1],prefix[2]]:null)};
 }).filter(x=>x.m&&Number(x.m[3])===expectedPages);
 const headerSequence=expectedPages>1&&headerPages.length===expectedPages&&headerPages.every((x,j)=>Number(x.m[2])===j+1&&x.m[1]===headerPages[0].m[1]);
 // Footer sequences are distinct from start markers: a repeated header after each footer is strong evidence.
 const numberedFooters=sourceLines.map((line,i)=>({i,m:line.trim().match(/Page\s*(\d+)\s+of\s+(\d+)$/i)})).filter(x=>x.m&&Number(x.m[2])===expectedPages);
 const gujaratFooters=/Gujarat/i.test(courtName)&&expectedPages>1&&numberedFooters.length===expectedPages&&numberedFooters.every((x,j)=>Number(x.m[1])===j+1);
 // Repeated case headers at extracted block starts provide page evidence even without numbers.
 const blockHeaders=new Map();
 for(const [i,line] of sourceLines.entries()){
 const t=line.trim();
 if(i>0&&sourceLines[i-1].trim()!==''||! /^(?:R\/[A-Z.]+\/\d+\/\d+|[A-Z][A-Z. ()/-]{2,40}\s*(?:No\.?\s*)?\d+\/\d+).*$/i.test(t)||t.length>160)continue;
 if(!blockHeaders.has(t))blockHeaders.set(t,[]);
 blockHeaders.get(t).push(i);
 }
 const repeatedBlocks=expectedPages>1&&!headerSequence&&!gujaratFooters?Array.from(blockHeaders.values()).find(v=>v.length===expectedPages):null;
 const markerFamilies=[
 /^\.{2,}\s*(\d+)\s*\.{2,}$/,
 /^(\d+)\s*\/\s*\d+$/,
 /^(\d+)\s*[-–]$/,
 /^Page\s+(\d+)\s+of\s+\d+$/i,
 /^\S.*\s+\((\d+)\s+of\s+\d+\)\s+\[.+\]$/i,
 /^(.+?)\s+\[(\d+)\]$/,
 /^(.+?)\s+(\d+)$/
 ];
 let validatedMarkers=new Map();
 for(let family=0;family<markerFamilies.length;family++){
 if(family===3&&(courtName==='Madras High Court'||gujaratFooters))continue;
 const groups=new Map();
 for(const [i,line] of sourceLines.entries()){
 const m=line.trim().match(markerFamilies[family]);if(!m)continue;
 if(family>=5&&(!/[A-Za-z]/.test(m[1])||m[1].length>150))continue;
 const key=family>=5?m[1].replace(/\s+/g,' ').trim():'';
 const n=Number(family>=5?m[2]:m[1]);
 if(!groups.has(key))groups.set(key,[]);groups.get(key).push({i,n});
 }
 for(const entries of groups.values()){
 if(expectedPages>1&&(entries.length===expectedPages||entries.length===expectedPages-1)&&entries.every((x,j)=>x.n===j+expectedPages-entries.length+1)){
 validatedMarkers=new Map(entries.map(x=>[x.i,x.n]));break;
 }
 }
 if(validatedMarkers.size)break;
 }
 const bareNumbers=sourceLines.map((line,i)=>({line:line.trim(),i})).filter(x=>/^\d{1,4}$/.test(x.line));
 const barePages=expectedPages>1&&bareNumbers.length===expectedPages&&bareNumbers.every((x,i)=>Number(x.line)===i+1);
 const continuationNumbers=bareNumbers.filter(x=>x.i>0&&sourceLines[x.i-1].trim()==='');
 const continuationPages=expectedPages>1&&continuationNumbers.length===expectedPages-1&&continuationNumbers.every((x,i)=>Number(x.line)===i+2);
 const explicitMarkers=sourceLines.map((line,i)=>({i,m:line.trim().match(/^(?:page\s*(?:no\.?\s*#?\s*)?(\d+)(?:\s*(?:of|\/)\s*\d+)?|[-–]\s*(\d+)\s*[-–])$/i)})).filter(x=>x.m);
 const explicitPages=expectedPages>1&&explicitMarkers.length===expectedPages&&explicitMarkers.every((x,i)=>Number(x.m[1]||x.m[2])===i+1);
 const spacedMarkers=sourceLines.map((line,i)=>({i,m:line.trim().match(/^P\s+a\s+g\s+e\s+(\d+)\s*\|\s*(\d+)$/i)})).filter(x=>x.m);
 const spacedPages=expectedPages>1&&spacedMarkers.length===expectedPages&&spacedMarkers.every((x,i)=>Number(x.m[1])===i+1&&Number(x.m[2])===expectedPages);
 const footerNumbers=sourceLines.map(line=>line.trim().match(/^Page\s*(\d+)\s+of\s+(\d+)$/i)).filter(Boolean);
 const footerPages=courtName==='Madras High Court'&&expectedPages>1&&footerNumbers.length===expectedPages&&footerNumbers.every((m,i)=>Number(m[1])===i+1&&Number(m[2])===expectedPages);
 let pendingSheet=false;
 const runningHeaders=sourceLines.map(line=>line.trim().match(/^([A-Za-z][A-Za-z .'-]{0,35})\s+(\d{1,4})\s+(\d+-[A-Z][A-Z0-9-]+-\d{4})$/i)).filter(Boolean);
 const repeatedHeader=m=>runningHeaders.some(n=>n[1]===m[1]&&n[3]===m[3]&&n[2]!==m[2]);
 for(const [lineIndex,line] of sourceLines.entries()){
 const trimmed=line.trim();
 if(!trimmed){flush();continue}
 // Standalone repeated braces between counsel and the opposing-party heading
 // are layout glyphs from extracted case captions, not operative legal text.
 // Keep the glyphs in the DOM and source, but omit them from the reading view.
 if(frontMatter&&/^(?:\{{2,}|\}{2,})$/.test(trimmed)){
  const previous=sourceLines.slice(0,lineIndex).reverse().find(x=>x.trim())?.trim()||'';
  const next=sourceLines.slice(lineIndex+1).find(x=>x.trim())?.trim()||'';
  if(/\b(?:Advocate|Counsel|Pleader|Advocates|Counsels|Senior Advocate|AGA|APP)\s*[.,;:]?$/i.test(previous)&&/^(?:[-–]\s*)?(?:V\s*E\s*R\s*S\s*U\s*S|V\/S|VS\.?)(?:\s*[-–])?$/i.test(next)){
   flush();const decoration=document.createElement('p');decoration.className='court-caption-decoration';decoration.hidden=true;decoration.textContent=trimmed;sheet.append(decoration);continue
  }
 }
 if(gujaratFooters&&numberedFooters.some(x=>x.i===lineIndex)){
 flush();const p=document.createElement('p');p.className='court-running-header';p.textContent=trimmed;sheet.append(p);pendingSheet=true;continue
 }
 if(pendingSheet&&gujaratFooters){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet);pendingSheet=false}
 if(headerSequence&&headerPages.some(x=>x.i===lineIndex)){
 flush();const n=Number(headerPages.find(x=>x.i===lineIndex).m[2]);
 if(n>1){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}
 const p=document.createElement('p');p.className='court-running-header';p.textContent=trimmed;sheet.append(p);continue
 }
 if(repeatedBlocks&&repeatedBlocks.includes(lineIndex)){
 flush();if(lineIndex!==repeatedBlocks[0]){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}
 const p=document.createElement('p');p.className='court-running-header';p.textContent=trimmed;sheet.append(p);continue
 }
 if(!repeatedBlocks&&!headerSequence&&!gujaratFooters&&validatedMarkers.has(lineIndex)){
 flush();const n=validatedMarkers.get(lineIndex);
 if(n>1&&sheet.querySelector('p,.court-page-marker,h3:not(.court-document-heading)')){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}
 const p=document.createElement('p');p.className='court-running-header';p.textContent=trimmed;sheet.append(p);continue
 }
 if(!repeatedBlocks&&!headerSequence&&!gujaratFooters&&spacedPages&&spacedMarkers.some(x=>x.i===lineIndex)){flush();const m=spacedMarkers.find(x=>x.i===lineIndex).m;if(Number(m[1])>1){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}const marker=document.createElement('div');marker.className='court-page-marker';marker.textContent=trimmed;sheet.append(marker);continue}
 if(frontMatter&&/^(?:HIGH COURT OF|AT (?:SRINAGAR|IMPHAL|SHILLONG|BILASPUR)|A\s+G\s+A\s+R\s+T\s+A\s+L\s+A|COURT NO\.|Record of Proceedings|WPS No\.|WP\s*\(C\)\s*No\.|BAIL APPLN\.|AB No\.|CRL\.L\.P\s*No\.|Crl\.M\.C\. No\.|BA\. No\.|Through\s*:-|Serial No\.|Supplementary List|Date of hearing & order|Item No\.|NAFR$|REPORTABLE$)/i.test(trimmed)){flush();paragraph.push(line);flush();continue}
 if(frontMatter&&/^(?:[-–]\s*)?(?:V\s*E\s*R\s*S\s*U\s*S|V\/S|VS)(?:\s*[-–])?$/i.test(trimmed)||frontMatter&&/^B\s+E\s+F\s+O\s+R\s+E$/i.test(trimmed)){flush();const h=document.createElement('h3');h.textContent=trimmed;sheet.append(h);continue}
 if(/^(?:Order on Board|JUDGMENT\s*\(ORAL\)|ORDER\s*:\s*\(per the Hon[’']ble Chief Justice\))\s*[:.]?$/i.test(trimmed)){flush();frontMatter=false;const h=document.createElement('h3');h.textContent=trimmed;sheet.append(h);continue}
 if(!repeatedBlocks&&!headerSequence&&!gujaratFooters&&!validatedMarkers.size&&footerPages&&/^Page\s*\d+\s+of\s+\d+$/i.test(trimmed)){flush();const marker=document.createElement('div');marker.className='court-page-marker';marker.textContent=trimmed;sheet.append(marker);pendingSheet=true;continue}
 if(pendingSheet&&/^https?:\/\/\S+$/i.test(trimmed)){const p=document.createElement('p');p.className='court-signature-note';p.textContent=trimmed;sheet.append(p);continue}
 if(pendingSheet){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet);pendingSheet=false}
 if(frontMatter&&/^(?:Mat\.?\s*Appeal|Civil Writ Jurisdiction Case|CRL OP No\.?|S\.B\. Criminal Miscellaneous|CNR(?: No\.)?\s*[:.]?|AT JODHPUR|\[ CIRCUIT BENCH|CORAM\s*$|DATED\s*:|Date of decision)/i.test(trimmed)){flush();paragraph.push(line);flush();continue}
 if(/^(?:\*{3,}|[-=_\s]{5,})$/.test(trimmed)){flush();const rule=document.createElement('p');rule.className='court-source-rule';rule.textContent=trimmed;sheet.append(rule);continue}
 if(/^(?:I attest to the accuracy and|integrity of this document|Sd\/-)\s*$/i.test(trimmed)){flush();const p=document.createElement('p');p.className='court-signature-note';p.textContent=trimmed;sheet.append(p);continue}

 if(frontMatter&&courtName==='High Court of Delhi'&&/^(?:[$%]\s*[-\d]|Present:|(?:\+\s*)?W\.P\.|Afr\.\s)/i.test(trimmed)){flush();paragraph.push(line);if(/^[%$]/.test(trimmed))flush();continue}
 if(/^\*\s*$/.test(trimmed)){flush();const rule=document.createElement('p');rule.className='court-source-rule';rule.textContent=trimmed;sheet.append(rule);continue}

 if(!repeatedBlocks&&!headerSequence&&!gujaratFooters&&!validatedMarkers.size&&(barePages||continuationPages&&Number(trimmed)>=2&&continuationNumbers.some(x=>x.i===lineIndex))&&/^\d{1,4}$/.test(trimmed)){
 flush();if(Number(trimmed)>1&&sheet.querySelector('p,.court-page-marker,h3:not(.court-document-heading)')){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}
 const marker=document.createElement('div');marker.className='court-page-marker';marker.textContent=trimmed;sheet.append(marker);continue
 }
 if(/^(?:O\s+R\s+D\s+E\s+R|C\s*A\s*V\s+ORDER|PER COURT)\s*[:.\-]*$/i.test(trimmed)){flush();frontMatter=false;const h=document.createElement('h3');h.textContent=trimmed;sheet.append(h);continue}
 if(/^(?:Signed By:|Signing Date:|Signature Not Verified|This is a digitally signed order\.|The authenticity of the order can be re-verified|The Order is downloaded from)/i.test(trimmed)){flush();const p=document.createElement('p');p.className='court-signature-note';p.textContent=trimmed;sheet.append(p);continue}
 if(frontMatter&&/^(?:\*?\s*(?:IN THE |THE )?HIGH COURT OF|DATED THIS|ORDER RESERVED ON|ORDER DELIVERED ON|WRIT PETITION|CRIMINAL APPLICATION|R\/CRIMINAL MISC\.APPLICATION|BENCH AT|BETWEEN\s*:|AND\s*$|Through:|For (?:Petitioner|Respondent|Applicant)|APP for|CORAM\s*:)/i.test(trimmed))flush();
 if(frontMatter&&/^(?:HIGH COURT OF JUDICATURE AT|IN THE HIGH COURT FOR|AT (?:HYDERABAD|JABALPUR)|APPLICATION U\/S|Court No\.|CRIMINAL PETITION No\.|MCRC No\.|Cont\. Case \(Civil\)|W\.P\.\(C\)\. No\.|Counsel for|For Opp\. Parties|For the O\.P\.|Order No\.\s*\d+\s+Dated:|COURT[’']S OR JUDGE[’']S ORDERS)/i.test(trimmed)){flush();paragraph.push(line);flush();continue}
 if(/^(?:Digitally signed by|Uploaded on\s+\d|Whether speaking\/reasoned:|Whether reportable:)/i.test(trimmed)){flush();const p=document.createElement('p');p.className='court-signature-note';p.textContent=trimmed;sheet.append(p);continue}
 const markdownHeading=trimmed.match(/^#{1,6}\s+(.+)$/);
 if(markdownHeading){flush();const h=document.createElement('h3');h.className='court-document-heading';h.textContent=trimmed;sheet.append(h);continue}
 if(frontMatter&&/^(?:NAGPUR BENCH|[A-Z]+ BENCH AT|CIVIL APPLICATION|FIRST APPEAL STAMP|Office Notes,|(?:Ms|Mr|Shri|Smt)\.?\s|DATE\s*:)/i.test(trimmed)){flush();paragraph.push(line);if(!/^Office Notes,/i.test(trimmed))flush();continue}
 if(frontMatter&&/^(?:Vs\.?|V\.)$/i.test(trimmed)){flush();const h=document.createElement('h3');h.textContent=trimmed;sheet.append(h);continue}
 if(frontMatter&&/^(?:Executive Engineer,)/i.test(trimmed))flush();
 if(frontMatter&&/^(?:Two weeks time|Heard learned|Heard the learned|The Court made the following Order|The present application has been|Learned counsel appearing|Learned counsel for the|During hearing)/i.test(trimmed)){flush();frontMatter=false}
 if(/^[-=_\s]{5,}$/.test(trimmed)){flush();const rule=document.createElement('p');rule.className='court-source-rule';rule.textContent=trimmed;sheet.append(rule);continue}
 if(/^(?:APPEAL FROM ORDER|FOR APPROVAL AND SIGNATURE|HON['’]?BLE|APPEARANCE\s*:|CORAM\s*:|DATE OF DECISION\s*:)/i.test(trimmed)){flush();paragraph.push(line);flush();continue}
 const running=trimmed.match(/^([A-Za-z][A-Za-z .'-]{0,35})\s+(\d{1,4})\s+(\d+-[A-Z][A-Z0-9-]+-\d{4})$/i);
 if(!repeatedBlocks&&!headerSequence&&!gujaratFooters&&!validatedMarkers.size&&running&&repeatedHeader(running)){
 flush();if(sheet.querySelector('p,.court-page-marker,h3:not(.court-document-heading)')){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}
 const marker=document.createElement('div');marker.className='court-page-marker';marker.textContent=trimmed;sheet.append(marker);continue
 }
 if(!repeatedBlocks&&!headerSequence&&!gujaratFooters&&!validatedMarkers.size&&!footerPages&&/^(?:page\s*(?:no\.?\s*#?\s*)?\d+(?:\s*(?:of|\/)\s*\d+)?|[-–]\s*\d+\s*[-–])$/i.test(trimmed)){
 flush();const marker=document.createElement('div');marker.className='court-page-marker';marker.textContent=trimmed;if(!explicitPages||Number(explicitMarkers.find(x=>x.i===lineIndex)?.m.slice(1).find(Boolean))===1){sheet.append(marker);continue}if(sheet.querySelector('p,.court-page-marker,h3:not(.court-document-heading)')){sheet=document.createElement('section');sheet.className='court-sheet';fragment.append(sheet)}sheet.append(marker);continue
 }
 if(/^(?:JUDGMENT|JUDGEMENT|ORDER|COMMON ORDER|ORAL ORDER|ORAL JUDGMENT|ORAL JUDGEMENT|COMMON JUDGMENT|JUDGMENT\s*(?:&|AND)\s*ORDER|REASONS|FINAL ORDER|OPERATIVE ORDER|BACKGROUND|FACTS|CONCLUSION|VERSUS|VESUS|VS\.?|BEFORE|P\.C\.)\s*[:.]?$/i.test(trimmed)){
 flush();if(!/^(?:VERSUS|VESUS|VS\.?|BEFORE)/i.test(trimmed))frontMatter=false;const h=document.createElement('h3');h.textContent=trimmed;sheet.append(h);continue
 }
 if(/^(?:(?:\d{1,3}(?:\.\d{1,3})*|[ivxlcdm]{1,7})[.)]|\[\d{1,4}\])\s+\S/i.test(trimmed)){flush();if(!frontMatter||!/^\d+\.\s+Whether\b/i.test(trimmed))frontMatter=false}
 if(frontMatter&&/^(?:IN THE HIGH COURT|ORDINARY ORIGINAL CIVIL JURISDICTION|COMPANY PETITION NO\.?|CORAM\s*:|MR\.|MS\.|M\/S\.)/i.test(trimmed))flush();
 if(frontMatter&&/(?:…|\.{3})\s*(?:Petitioners?|Respondents?)$/i.test(trimmed)){flush();paragraph.push(line);flush();continue}
 if(frontMatter&&paragraph.length&&/^(?:CASE NO\.?|ADVOCATE FOR|HONOURABLE|DATE\s*:)/i.test(paragraph[0].trim()))flush();
 if(frontMatter&&/^(?:\d{1,3}\s*:|THE .*HIGH COURT|THE STATE OF|CASE NO\.?|ADVOCATE FOR|HONOURABLE|DATE\s*:)/i.test(trimmed))flush();
 paragraph.push(line);
 }
 flush();body.replaceChildren(fragment);

 };
 // Source text is the authority. Explicit form-feeds take precedence over
 // all inferred boundaries; sequential numbered headers/footers are next.
 const normalizeSource=value=>value.replace(/\s/g,'');
 const totalPages=Number(field('pages'));
 const validCount=Number.isInteger(totalPages)&&totalPages>1&&totalPages<=500;
 const rawParts=original.split('\f').filter(part=>part.trim());
 const sourceLines=original.match(/[^\n]*\n|[^\n]+$/g)||[];
 const lineOffsets=[0];
 for(const line of sourceLines)lineOffsets.push(lineOffsets.at(-1)+line.length);
 const partition=indices=>indices.map((start,i)=>original.slice(lineOffsets[start],lineOffsets[indices[i+1]??sourceLines.length]));
 // Recognize only sequential full marker sets, with a bounded positional check
 // to avoid taking unrelated clause numbers for page boundaries.
 function numberedParts(){
  if(!validCount||sourceLines.length<totalPages)return null;
  const mean=sourceLines.length/totalPages;
  const families=[
   /^\s*page\s*(?:no\.?\s*)?[-–:#]?\s*(\d+)\s*(?:of|\/)\s*(\d+)\s*$/i,
   /^\s*(\d+)\s*\/\s*(\d+)\s+.{1,160}$/,
   /^\s*(\d+)\s*\/\s*(\d+)\s*$/,
   /^\s*[-–.]?\s*(\d+)\s*[-–.]?\s*$/
  ];
  for(const pattern of families){
   const candidates=sourceLines.map((line,index)=>({index,m:line.trim().match(pattern)}))
    .filter(x=>x.m&&Number(x.m[1])>=1&&Number(x.m[1])<=totalPages&&(!x.m[2]||Number(x.m[2])===totalPages));
   if(candidates.length<totalPages)continue;
   // Pick the best complete sequential set for start and end marker layouts.
   for(const footer of [false,true]){
    let last=-1,score=0;const chosen=[];
    for(let n=1;n<=totalPages;n++){
     const ideal=(footer?n:n-1)*mean;
     const viable=candidates.filter(x=>Number(x.m[1])===n&&x.index>last)
      .sort((a,b)=>Math.abs(a.index-ideal)-Math.abs(b.index-ideal));
     const hit=viable[0];if(!hit||Math.abs(hit.index-ideal)>mean*.75){chosen.length=0;break}
     chosen.push(hit.index);last=hit.index;score+=Math.abs(hit.index-ideal)/mean;
    }
    if(chosen.length!==totalPages||score/totalPages>.46)continue;
    const starts=footer?[0,...chosen.slice(0,-1).map(i=>i+1)]:[0,...chosen.slice(1)];
    const parts=partition(starts);
    if(parts.length===totalPages&&parts.every(p=>normalizeSource(p).length>=12))return parts;
   }
  }
  return null;
 }
 // When page-break evidence was lost in the archive extraction, use a balanced
 // reconstruction from the independently supplied page count. Prefer paragraph
 // and clause boundaries; never split words, invent text or create empty pages.
 function estimateParts(){
  if(!validCount||sourceLines.length<totalPages||normalizeSource(original).length<totalPages*30)return null;
  const starts=[0],weights=[0];
  for(const line of sourceLines)weights.push(weights.at(-1)+normalizeSource(line).length);
  const target=weights.at(-1)/totalPages;
  for(let n=1;n<totalPages;n++){
   const previous=starts.at(-1);let best=-1,bestScore=Infinity;
   for(let i=previous+1;i<=sourceLines.length-(totalPages-n);i++){
    const size=weights[i]-weights[previous],remaining=weights.at(-1)-weights[i];
    if(size<12||remaining<(totalPages-n)*12)continue;
    const current=sourceLines[i]?.trim()||'',prior=sourceLines[i-1]?.trim()||'';
    const distance=Math.abs(weights[i]-n*target)/target;
    const preference=(!prior||!current||/^(?:#{1,6}\s|\d+[.)]\s|\([a-z0-9]+\)\s)/i.test(current))?0:0.12;
    const score=distance+preference;if(score<bestScore){bestScore=score;best=i}
   }
   if(best<0)return null;starts.push(best);
  }
  const parts=partition(starts);
  if(parts.length!==totalPages||parts.some(p=>normalizeSource(p).length<12))return null;
  return parts;
 }
 const rendered=document.createDocumentFragment();
 function renderPart(source,forced=false,mode='source'){
  const box=document.createElement('div');
  try{parseSingleSheetSource(box,source,forced?key=>key==='pages'?'1':field(key):field)}catch{}
  const parsed=Array.from(box.children);
  const safe=parsed.length&&normalizeSource(box.textContent)===normalizeSource(source)&&parsed.every(s=>s.textContent.trim());
  if(!safe||forced){
   const sheet=document.createElement('section');sheet.className='court-sheet';
   if(safe){for(const item of parsed)sheet.append(...item.childNodes)}
   else {const pre=document.createElement('pre');pre.textContent=source;sheet.append(pre)}
   if(mode==='estimated')sheet.classList.add('court-estimated-sheet');
   rendered.append(sheet);
  }else rendered.append(...box.childNodes);
 }
 const physicalPages=field('pagination')==='verified'&&Number.isInteger(totalPages)&&totalPages>0&&original.endsWith('\f')?original.split('\f').slice(0,-1):null;
 if(physicalPages&&physicalPages.length===totalPages){
  for(const part of physicalPages){
   if(part.trim())renderPart(part,true);
   else{
    const sheet=document.createElement('section');sheet.className='court-sheet court-unavailable-sheet';
    const note=document.createElement('p');note.className='court-extraction-status';note.textContent='No extractable text on this page. See the original PDF.';sheet.append(note);rendered.append(sheet);
   }
  }
 }else if(rawParts.length>1){
  for(const part of rawParts)renderPart(part,true);
 }else if(rawParts.length){
  const numbered=numberedParts();
  if(numbered){for(const part of numbered)renderPart(part,true)}
  else{
   renderPart(original);
   if(validCount&&rendered.childNodes.length!==totalPages){
    const estimates=estimateParts();
    if(estimates){rendered.replaceChildren();for(const part of estimates)renderPart(part,true,'estimated')}
   }
  }
 }
 if(rendered.childNodes.length)body.replaceChildren(rendered);
