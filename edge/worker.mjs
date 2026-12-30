const site='https://openlawindia.org', path='/laws/courts/order/', day=86400;
const valid=/^(?:supreme-court\/\d{4}\/\d{2}|high-courts\/[\w-]+\/[\w-]+\/\d{4}\/\d{2}\/\d{2}(?:\/[\w-]+)*)\/[\w.-]+$/;
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const safe=v=>JSON.stringify(v).replaceAll('<','\\u003c');
const get=(url,headers={})=>fetch(url,{headers,redirect:'manual',signal:AbortSignal.timeout(7000)});
// The deploy job stamps the module hash. A logic change cannot reuse old rendered HTML.
const renderer='local-v2';
const checkMs=120000;
const freshUrl=url=>url+'?check='+Math.floor(Date.now()/checkMs);
let template,until=0;
async function shell(){
  if(template&&until>Date.now())return template;
  const r=await get(freshUrl(site+'/assets/court-edge.json'));
  if(!r.ok)throw Error('template');
  const data=await r.json();
  if(!data.reader?.includes('Loading the archived decision…')||!data.version)throw Error('reader');
  template=data;until=Date.now()+checkMs;
  return data;
}
async function loadExplanation(id,revision){
  const r=await get(site+'/assets/judgment-explanations/'+id+'.json?v='+revision);
  if(!r.ok)throw Error('summary');
  return r.json();
}
async function explanation(raw,pending){
  if(!pending)return;
  const {item,error}=await pending;
  if(error)throw error;
  const enc=new TextEncoder();
  const hash=await crypto.subtle.digest('SHA-1',enc.encode('blob '+enc.encode(raw).length+'\0'+raw));
  const sha=Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,'0')).join('');
  if(item.summary&&item.evidence&&item.source_sha===sha)return item;
}
// BEGIN SHARED COURT SEO (embedded unchanged by scripts/build.py)
function courtCaseName(original,field){
 const validParty=v=>v&&v.length<=160&&/[a-z]{2}/i.test(v)&&!/[=:]{2,}|^(?:page|case no|coram|date|appearance|in the high court|for approval)/i.test(v);
 const partyLines=original.trim().split('\n').slice(0,100).map(v=>v.trim()).filter(Boolean);
 let caseName=field('case_name');
 if(!caseName){
 for(let i=1;i<partyLines.length-1;i++){
 if(!/^(?:versus|vesus|vs\.?|v\.)$/i.test(partyLines[i]))continue;
 const left=partyLines[i-1],right=partyLines[i+1];
 if(validParty(left)&&validParty(right)&&/^[-=_]{5,}$/.test(partyLines[i-2]||'')&&/^[-=_]{5,}$/.test(partyLines[i+2]||'')){caseName=left+' vs. '+right;break}
 }
 }
 if(!caseName){
 for(let i=1;i<partyLines.length-1;i++){
 if(!/^(?:vs\.?|versus)$/i.test(partyLines[i]))continue;
 const left=partyLines[i-1],right=partyLines[i+1];
 if(validParty(left)&&validParty(right)&&/^[-=_\s]{5,}$/.test(partyLines[i+2]||'')&&/^(?:CIVIL APPLICATION|FIRST APPEAL|CASE NO|WRIT PETITION)/i.test(partyLines[i-2]||'')){caseName=left+' vs. '+right;break}
 }
 }
 if(!caseName){
 const petitioner=partyLines.find(v=>/\.{3,}\s*(?:petitioners?|appellants?)$/i.test(v));
 const respondent=partyLines.find(v=>/\.{3,}\s*respondents?$/i.test(v));
 const left=petitioner?.replace(/\.{3,}\s*(?:petitioners?|appellants?)$/i,'').trim(),right=respondent?.replace(/\.{3,}\s*respondents?$/i,'').trim();
 if(validParty(left)&&validParty(right))caseName=left+' vs. '+right;
 }
 return caseName;
}
function courtSeo(id,field,topic='',summary='',original=''){
  const clean=v=>String(v||'').replace(/\s+/g,' ').trim();
  const value=k=>{const v=clean(field(k));return /[a-z0-9]/i.test(v)&&!/^(?:null|unknown|n\/a|none|undefined|-)$/i.test(v)?v:''};
  const bench=id.split('/')[1]||'';
  const court=value('court')||(id.startsWith('supreme-court/')?'Supreme Court of India':bench.replace(/-/g,' ').replace(/\b\w/g,c=>c.toUpperCase())+' High Court');
  const record=value('cnr')||id.split('/').pop().toUpperCase();
  const number=value('case_no').replace(/^\/+/,''), neutral=value('neutral_citation');
  const refs=[...new Set([number,neutral].filter(Boolean))];
  const reference=refs.join(' · ')||record;
  const date=value('decided');
  const caseTitle=clean(topic)||courtCaseName(original,value);
  // Keep verified case references and court visible even if a case name is long.
  const name=[reference,court+' order',caseTitle&& !refs.includes(caseTitle)&&caseTitle!==reference?caseTitle:'',date].filter(Boolean).join(' · ');
  const intro=[court,reference,date].filter(Boolean).join(', ');
  const desc=clean(summary)?intro+'. '+clean(summary):'Read the full archived court order: '+intro+'. '+(record!==reference?'Record '+record+'. ':'')+'View the original source.';
  const description=desc.length<=230?desc:desc.slice(0,230).replace(/\s+\S*$/,'')+'…';
  return {court,reference,record,date,caseTitle,name,description,title:name+' | Open Law India'};
}
// END SHARED COURT SEO
async function render(id,raw,config,preview,summaryTask){
  const text=raw.replaceAll('\r',''),parts=text.match(/^---\n([\s\S]*?)\n---\n/);
  const body=text.slice(parts?.[0].length||0);
  if(!body.trim()||/^\s*(?:<!doctype|<html)/i.test(text))throw Error('invalid text');
  const field=k=>(parts?.[1].match(new RegExp('^'+k+': *(.*)$','m'))?.[1]||'').trim().replace(/^"|"$/g,'');
  const rev=config.versions[id],item=await explanation(raw,summaryTask);
  const seo=courtSeo(id,field,item?.title,item?.summary,body);
  const {date,court,reference:ref,name,description}=seo;
  const title=seo.caseTitle||ref;
  const url=site+path+'?id='+id,source='https://github.com/afsalkhanmdt/open-law-india/blob/main/courts/'+id+'.md';
  const schema={'@context':'https://schema.org','@type':'CreativeWork',name,url,description,identifier:seo.record,isBasedOn:source,...(/^\d{4}-\d{2}-\d{2}$/.test(date)?{dateCreated:date}:{})};
  const head='<title>'+esc(seo.title)+'</title><link rel="canonical" href="'+url+'">'+
    '<meta name="description" content="'+esc(description)+'"><meta property="og:title" content="'+esc(seo.title)+'">'+
    '<meta property="og:description" content="'+esc(description)+'"><meta property="og:url" content="'+url+'">'+
    '<script type="application/ld+json">'+safe(schema)+'</script>';
  let html=config.reader;
  if(preview)html=html.replace('<head>','<head><base href="'+site+'/">').replaceAll("fetch('/assets/","fetch('"+site+"/assets/").replace('if(!test&&','if(false&&');
  // Match the enhanced reader's initial geometry, including long explanations.
  const formattedDate=/^\d{4}-\d{2}-\d{2}$/.test(date)&&Number.isFinite(Date.parse(date))
    ?new Date(date).toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric',timeZone:'UTC'}):date;
  const metadata=[['Decision date',formattedDate],['Case number',field('case_no')===title?'':field('case_no')],['Record ID',field('cnr')===title?'':field('cnr')]]
    .filter(([,v])=>v).map(([label,v])=>'<span><strong>'+label+': </strong>'+esc(v)+'</span>').join('');
  const sections=[['Background','background'],['Question before the court','issue'],['Why the court decided this way','reasoning']];
  const summary=item?'<section class="tldr" data-rendered-summary><h2>This order in plain English</h2><p>'+esc(item.summary)+'</p>'+
    sections.map(([label,key])=>item[key]?'<h3>'+label+'</h3><p>'+esc(item[key])+'</p>':'').join('')+
    '<small>AI-written explanation checked against the archived text on '+esc(item.reviewed)+'. '+esc(item.evidence)+' Later developments have not been checked.</small>'+
    '<div class="court-summary-links"><a href="#judgment-text">Read full order ↓</a><a href="'+source+'">Archive source</a></div></section>'+
    '<script type="application/json" id="edge-summary">'+safe(item)+'</script>':'';
  // Insert escaped values in one pass so source text can never act as a template.
  const replacements=new Map([
    ['<title>Court order | Open Law India</title>',head],
    ['Archived court decision</p>',esc(court)+'</p>'],
    ['<h1>Court order</h1>','<h1>'+esc(title)+'</h1>'],
    ['<p id="meta" class="court-meta"></p>','<p id="meta" class="court-meta">'+metadata+'</p>'],
    ['<div id="court-explanation"></div>','<div id="court-explanation">'+summary+'</div>'],
    ['Loading the archived decision…','<div data-order-body data-prefix="'+esc(parts?.[0]||'')+'" style="white-space:pre-wrap;overflow-wrap:anywhere">'+esc(body)+'</div>'],
    ['<a id="original">','<a id="original" href="'+source+'">'],
  ]);
  // Provide a path back into this court's archive even before JavaScript runs.
  const folder='laws/courts/'+id.slice(0,id.lastIndexOf('/'));
  const archiveLink='<a href="'+esc(dirUrl(folder))+'">Other orders from this '+(id.startsWith('supreme-court/')?'month':'directory')+'</a>';
  html=html.replace('<nav aria-label="Explore the legal archive">',nav=>'<p>'+archiveLink+'</p>'+nav);
  const chunks=[];
  for(const [needle,value] of replacements){
    const i=html.indexOf(needle);
    if(i<0)throw Error('template mismatch');
    chunks.push(html.slice(0,i),value);html=html.slice(i+needle.length);
  }
  const age=Date.now()-Date.parse(date);
  return [chunks.join('')+html,rev||!(age>90*day*1000)?day:30*day];
}
const directoryRoute='/reader/', directoryAssets=site+'/assets/court-directory/';
const lawPattern=/^laws\/(?:states|union-territories|tribunals|regulators|central|constitution)(?:\/[^/\\\x00-\x1f]+)*$/;
const sourcePath=p=>p.slice(5).split('/').map(encodeURIComponent).join('/');
const dirPattern=/^laws\/courts\/(?:supreme-court(?:\/\d{4}(?:\/\d{2})?)?|high-courts(?:\/[\w-]+(?:\/[\w-]+(?:\/\d{4}(?:\/\d{2}(?:\/\d{2}(?:\/[\w-]+)*)?)?)?)?)?)$/;
const dirUrl=(p,n=1)=>directoryRoute+'?path='+encodeURIComponent(p)+(n>1?'&page='+n:'');
const dirLabel=s=>({'supreme-court':'Supreme Court of India','high-courts':'High Courts'})[s]||s.replaceAll('-',' ').replace(/\b\w/g,c=>c.toUpperCase());
let dirConfig,dirUntil=0;
async function directoryShell(){
 if(dirConfig&&dirUntil>Date.now())return dirConfig;
 const r=await get(freshUrl(directoryAssets+'config.json'));
 if(!r.ok)throw Error('directory template');
 const c=await r.json();
 if(!/^[a-f0-9]{20}$/.test(c.version)||!c.templateVersion||!c.reader?.includes('__DIRECTORY_BODY__'))throw Error('directory config');
 dirConfig=c;dirUntil=Date.now()+checkMs;return c;
}
async function directoryEntries(p,c){
 if(lawPattern.test(p)){
  if(!/^[a-f0-9]{20}$/.test(c.laws))throw Error('law index unavailable');
  const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(p)));
  const shard=((hash[0]<<4)|(hash[1]>>4)).toString(16).padStart(3,'0');
  return readShard(directoryAssets+c.laws+'/'+shard+'.json.gz',p);
 }
 const parts=p.split('/').slice(2), depth=parts[0]==='supreme-court'?3:5;
 const prefix=parts.slice(0,depth).join('/'), suffix=parts.slice(depth).join('/');
 return readShard(directoryAssets+c.version+'/'+prefix+'/index.json.gz',suffix);
}
async function readShard(url,suffix){
 const r=await get(url);
 if(!r.ok)throw Error('directory absent');
 const bytes=await r.arrayBuffer();
 if(bytes.byteLength>8*1024*1024)throw Error('large directory');
 const view=new Uint8Array(bytes);
 const body=view[0]===31&&view[1]===139?await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text():new TextDecoder().decode(bytes);
 if(body.length>8*1024*1024)throw Error('large directory');
 const rows=JSON.parse(body)[suffix];
 if(!Array.isArray(rows)||!rows.length)throw Error('directory absent');
 return rows;
}
function directoryHTML(p,page,rows,c,preview){
 const law=lawPattern.test(p),base=law?'laws':'laws/courts';
 const parts=p.split('/').slice(law?1:2),size=100,total=Math.ceil(rows.length/size);
 if(page>total)throw Error('page absent');
 const label=parts.map(dirLabel).join(' · '),title=label+(page>1?' · Page '+page:'')+' | Open Law India';
 const url=site+dirUrl(p,page),desc=law?'Browse '+label+' in the Indian legal archive. '+rows.length+' entries.':'Browse archived court orders and folders for '+label+'. '+rows.length+' entries in the '+c.snapshot+' archive index.';
 const crumb=(law?'<a href="/laws/">Laws</a>':'<a href="/laws/courts/">Court judgments</a>')+parts.map((part,i)=>' / '+(i===parts.length-1?esc(dirLabel(part)):'<a href="'+esc(dirUrl(base+'/'+parts.slice(0,i+1).join('/')))+'">'+esc(dirLabel(part))+'</a>')).join('');
 const nav=total>1?'<nav class="court-directory-pagination" aria-label="Directory pages">'+(page>1?'<a class="btn" href="'+esc(dirUrl(p,page-1))+'">← Previous</a> ':'')+'<span class="muted">Page '+page+' of '+total+'</span> '+(page<total?'<a class="btn" href="'+esc(dirUrl(p,page+1))+'">Next →</a>':'')+'</nav>':'';
 const start=(page-1)*size,items=rows.slice(start,start+size).map(value=>{
  if(law){
   const folder=value.endsWith('/'),name=folder?value.slice(0,-1):value;
   if(!name||name.includes('/')||name==='.'||name==='..')throw Error('bad law entry');
   const child=p+'/'+name;
   const link=folder||name.endsWith('.md')?(c.staticDocuments?.[child]||dirUrl(child)):'https://github.com/afsalkhanmdt/open-law-india/blob/main/'+sourcePath(child);
   return '<a class="item" href="'+esc(link)+'"><span>'+esc(dirLabel(name.replace(/\.md$/i,'')))+'</span><small>'+(folder?'Folder':'Document')+' →</small></a>';
  }
  if(typeof value==='string'&&/^new-[a-f0-9]{24}\.md$/.test(value)){
   const ident=value.slice(4,-3);
   return '<a class="item" href="/laws/courts/recent/'+ident+'/"><span>Collected judgment · '+esc(ident)+'</span><small>Document →</small></a>';
  }
  if(typeof value!=='string'||!/^[-\w.]+(?:\/)?$/.test(value)||['.','..','./','../'].includes(value))throw Error('bad entry');
  const folder=value.endsWith('/'),name=folder?value.slice(0,-1):value.slice(0,-3);
  if(!folder&&!value.endsWith('.md'))throw Error('bad order');
  const link=folder?dirUrl(p+'/'+name):path+'?id='+p.slice(12)+'/'+name;
  return '<a class="item" href="'+esc(link)+'"><span>'+esc(folder?dirLabel(name):name)+'</span><small>'+(folder?'Folder':'Document')+' →</small></a>';
 }).join('');
 const body='<nav class="crumbs" aria-label="Breadcrumb">'+crumb+'</nav><h1>'+esc(dirLabel(parts.at(-1)))+'</h1><p class="lead">'+esc(label)+'</p><p class="muted">'+(law?'':'Archived directory · '+esc(c.snapshot)+' · '+rows.length.toLocaleString('en-IN')+' entries. ')+'<a href="'+esc(dirUrl(p)+'&live=1')+'">Browse latest archive</a></p>'+
  '<input type="search" class="filter" id="directory-filter" aria-label="Filter titles on this page" placeholder="Filter titles on this page"><p class="muted" id="directory-count">'+(start+1)+'–'+Math.min(start+size,rows.length)+' of '+rows.length+' entries</p><div class="listing" id="directory-list">'+items+'</div>'+nav+'<p><a href="https://github.com/afsalkhanmdt/open-law-india/tree/main/'+esc(sourcePath(p))+'">Original archive</a></p>'+
  '<script>(function(){const input=document.getElementById("directory-filter"),rows=[...document.querySelectorAll("#directory-list .item")],count=document.getElementById("directory-count"),initial=count.textContent;input.addEventListener("input",()=>{const q=input.value.toLowerCase().trim();let n=0;for(const row of rows){row.hidden=!row.textContent.toLowerCase().includes(q);row.style.display=row.hidden?"none":"";if(!row.hidden)n++}count.textContent=q?n+" entries on this page":initial})})()</script>';
 const schema={'@context':'https://schema.org','@type':'CollectionPage',name:label,url,description:desc};
 const head='<title>'+esc(title)+'</title><meta name="description" content="'+esc(desc)+'"><link rel="canonical" href="'+esc(url)+'"><meta property="og:title" content="'+esc(title)+'"><meta property="og:description" content="'+esc(desc)+'"><meta property="og:url" content="'+esc(url)+'"><script type="application/ld+json">'+safe(schema)+'</script>';
 let html=c.reader.replace('__DIRECTORY_HEAD__',()=>head).replace('__DIRECTORY_BODY__',()=>body);
 if(preview)html=html.replace('<head>','<head><base href="'+site+'/">');
 return html;
}
async function lawDocument(request,u,ctx,preview,p){
 const fallback=()=>preview?new Response('Document fallback',{status:503,headers:{'X-Robots-Tag':'noindex'}}):fetch(request);
 try{
  const c=await directoryShell();
  const region=c.reader.match(/<template id="law-template">([\s\S]+?)<\/template>/)?.[1];
  if(!region||!c.documentRevision) return fallback();
  const url=site+(c.staticDocuments?.[p]||dirUrl(p)),key=new Request(u.origin+dirUrl(p)+'&doc='+renderer+'-'+c.templateVersion+'-'+c.documentRevision);
  const cache=caches.default,hit=await cache.match(key);
  const respond=(r,state)=>{
   const headers=new Headers(r.headers);
   headers.set('Cache-Control','private, no-store');headers.set('X-Document-Cache',state);
   headers.set('X-Document-Renderer',renderer);
   if(preview)headers.set('X-Robots-Tag','noindex');
   return new Response(request.method==='HEAD'?null:r.body,{headers});
  };
  if(hit)return respond(hit,'HIT');
  const file=sourcePath(p),repo='afsalkhanmdt/open-law-india';
  const r=await get('https://raw.githubusercontent.com/'+repo+'/'+c.documentRevision+'/'+file);
  if(r.status!==200||Number(r.headers.get('Content-Length'))>4194304)return fallback();
  const raw=await r.text();
  if(!raw.trim()||raw.length>4194304||/^\s*(?:<!doctype|<html)/i.test(raw))return fallback();
  const parts=p.split('/'),parent=parts.slice(0,-1).join('/');
  const title=raw.match(/^#\s+([^\n]{2,180})$/m)?.[1]?.trim()||dirLabel((parts.at(-1)==='README.md'?parts.at(-2):parts.at(-1)).replace(/\.md$/i,''));
  const label=parts.slice(1,-1).map(dirLabel).join(' · ');
  const description=('Read '+title+' in '+label+' on Open Law India.').slice(0,280);
  const source='https://github.com/'+repo+'/blob/'+c.documentRevision+'/'+file;
  const head='<title>'+esc(title)+' | Open Law India</title><meta name="description" content="'+esc(description)+'"><link rel="canonical" href="'+esc(url)+'"><meta property="og:title" content="'+esc(title)+'"><meta property="og:url" content="'+esc(url)+'"><script type="application/ld+json">'+safe({'@context':'https://schema.org','@type':'DigitalDocument',name:title,url,description,isBasedOn:source})+'</script>';
  const text=region.replace('</article>',()=>'<div data-document-source>'+esc(raw)+'</div></article>');
  const body='<div class="tools"><a href="'+esc(dirUrl(parent))+'">← '+esc(dirLabel(parts.at(-2)))+'</a><button type="button" id="document-share">Share</button></div><p class="muted">'+esc(label)+'</p><h1>'+esc(title)+'</h1>'+text+'<p><a href="'+esc(source)+'">Original archive</a> · <a href="https://github.com/'+repo+'/commits/main/'+esc(file)+'">Version history</a></p>';
  const html=c.reader.replace(/__DIRECTORY_HEAD__|__DIRECTORY_BODY__/g,k=>k==='__DIRECTORY_HEAD__'?head:body);
  const result=new Response(html,{headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'public, max-age='+day,'X-Content-Type-Options':'nosniff','Referrer-Policy':'strict-origin-when-cross-origin'}});
  ctx.waitUntil(cache.put(key,result.clone()).catch(()=>{}));
  return respond(result,'MISS');
 }catch{return fallback()}
}

async function directory(request,u,ctx,preview){
 const p=u.searchParams.get('path')||'',pageParam=u.searchParams.get('page')||'1',page=Number(pageParam);
 const fallback=()=>preview?new Response('Directory fallback',{status:503,headers:{'X-Robots-Tag':'noindex','X-Directory-Cache':'FALLBACK'}}):fetch(request);
 if(!['GET','HEAD'].includes(request.method)||p.length>300||p.split('/').some(s=>s==='.'||s==='..')||(!dirPattern.test(p)&&(!lawPattern.test(p)||p.endsWith('.md')))||u.searchParams.getAll('path').length!==1||u.searchParams.has('live')||!/^\d{1,5}$/.test(pageParam)||page<1||u.searchParams.getAll('page').length>1)return fallback();
 try{
  const c=await directoryShell(),key=new Request(u.origin+dirUrl(p,page)+'&edge='+renderer+'-'+(lawPattern.test(p)?c.laws:c.version)+'-'+c.templateVersion);
  const cache=caches.default,hit=await cache.match(key);
  const respond=(r,state)=>{
   const headers=new Headers(r.headers);headers.set('Cache-Control','private, no-store');headers.set('X-Directory-Cache',state);headers.set('X-Directory-Renderer',renderer);
   if(preview)headers.set('X-Robots-Tag','noindex');
   return new Response(request.method==='HEAD'?null:r.body,{status:r.status,headers});
  };
  if(hit)return respond(hit,'HIT');
  const rows=await directoryEntries(p,c);
  const html=directoryHTML(p,page,rows,c,preview);
  const response=new Response(html,{headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'public, max-age='+day,'X-Content-Type-Options':'nosniff','Referrer-Policy':'strict-origin-when-cross-origin'}});
  ctx.waitUntil(cache.put(key,response.clone()).catch(()=>{}));
  return respond(response,'MISS');
 }catch(e){return fallback()}
}

// Public bytes live outside the Worker route. Only the miss endpoint runs here.
const orderBytesPath='/assets/court-source-v1.bin';
async function orderSource(request,u,ctx){
 const id=u.searchParams.get('id')||'';
 const error=status=>new Response(null,{status,headers:{'Cache-Control':'no-store','X-Robots-Tag':'noindex'}});
 if(request.method!=='GET')return error(405);
 if(id.length>300||u.searchParams.getAll('id').length!==1||!valid.test(id)||id.includes('..')||id.endsWith('/.'))return error(400);
 const key=new Request(u.origin+orderBytesPath+'?id='+id);
 try{
  const cached=await caches.default.match(key);
  if(cached?.status===200 && cached.headers.get('X-Court-Id')===id)return cached;
  const url=freshUrl('https://raw.githubusercontent.com/afsalkhanmdt/open-law-india/main/courts/'+id+'.md');
  const r=await get(url);
  if(r.status===404){const missing=error(404);missing.headers.set('X-Court-Id',id);return missing;}
  if(r.status!==200||Number(r.headers.get('Content-Length'))>524288)return error(502);
  const bytes=await r.arrayBuffer();
  if(!bytes.byteLength||bytes.byteLength>524288||/^\s*(?:<!doctype|<html)/i.test(new TextDecoder().decode(bytes)))return error(502);
  const result=new Response(bytes,{headers:{
   'Cache-Control':'public, max-age=0, s-maxage=120, must-revalidate',
   'Content-Type':'text/plain; charset=utf-8','X-Content-Type-Options':'nosniff',
   'X-Robots-Tag':'noindex','X-Court-Id':id
  }});
  ctx.waitUntil(caches.default.put(key,result.clone()).catch(()=>{}));
  return result;
 }catch{return error(502)}
}

export default {
 async fetch(request,env,ctx){
  const u=new URL(request.url),preview=u.origin!==site;
  if(u.origin==='http://openlawindia.org')return Response.redirect(site+u.pathname+u.search,301);
  if(u.pathname===path+'source'){
   const response=await orderSource(request,u,ctx);
   const headers=new Headers(response.headers);
   headers.set('Cache-Control','private, no-store');
   headers.set('X-Order-Renderer',renderer);
   return new Response(response.body,{status:response.status,headers});
  }
  const doc=u.searchParams.get('path')||'';
  if(u.pathname===directoryRoute&&['GET','HEAD'].includes(request.method)&&doc.length<=600&&lawPattern.test(doc)&&/\.md$/i.test(doc)&&!doc.split('/').some(x=>x==='.'||x==='..')&&u.searchParams.getAll('path').length===1&&!u.searchParams.has('live'))return lawDocument(request,u,ctx,preview,doc);
  if(u.pathname.startsWith(directoryRoute)&&u.pathname!==directoryRoute)return fetch(request);
  if(u.pathname===directoryRoute||u.pathname==='/reader')return directory(request,u,ctx,preview);
  if(!['GET','HEAD'].includes(request.method))return new Response(null,{status:405});
  const id=u.searchParams.get('id')||'';
  const started=Date.now(),timing=[];
  const measure=async(name,task)=>{
    const start=Date.now();
    try{return await task;}finally{timing.push(name+';dur='+(Date.now()-start));}
  };
  const respond=(r,state)=>{
    const headers=new Headers(r.headers);
    headers.set('Cache-Control','private, no-store');
    headers.set('X-Order-Cache',state);
    headers.set('X-Order-Renderer',renderer);
    headers.delete('X-Source-Tag');
    headers.delete('X-Checked-At');
    headers.delete('X-Order-Version');
    headers.set('Server-Timing',[...timing,'worker;dur='+(Date.now()-started)].join(', '));
    if(preview||r.status===404)headers.set('X-Robots-Tag','noindex');
    // A pass-through HTML shell has no order-specific head until JS executes.
    if(!preview && r.status===200 && state==='FALLBACK' && /^text\/html\b/i.test(headers.get('Content-Type')||''))
      headers.set('Link','<'+site+path+'?id='+id+'>; rel="canonical"');
    return new Response(request.method==='HEAD'?null:r.body,{status:r.status,headers});
  };
  if(u.pathname!==path||id.length>300||u.searchParams.getAll('id').length!==1||!valid.test(id)||id.includes('..')||id.endsWith('/.'))
    return respond(new Response('Choose a valid court order.',{status:404}),'INVALID');
  try{
    // Keep the template/summary revision in the entry, so a cold isolate can
    // look up the order while loading the template. Never serve a mismatched entry.
    const key=new Request(u.origin+path+'?id='+id+'&edge='+renderer);
    const cache=caches.default;
    const url=freshUrl('https://raw.githubusercontent.com/afsalkhanmdt/open-law-india/main/courts/'+id+'.md');
    const source=tag=>measure('source',get(url,tag?{'If-None-Match':tag}:{}));
    const lookup=measure('lookup',cache.match(key));
    // On a definite cache miss the source does not depend on the template.
    // Keep all promises request-local and attach a rejection handler immediately.
    const early=lookup.then(entry=>entry?null:source()).then(response=>({response}),error=>({error}));
    const [config,entry]=await Promise.all([measure('template',shell()),lookup]);
    const revision=config.versions[id],version=config.version+'-'+(revision||'0');
    const hit=entry?.headers.get('X-Order-Version')===version?entry:null;
    if(hit && Date.now()-Number(hit.headers.get('X-Checked-At'))<checkMs)return respond(hit,'HIT');
    const etag=hit?.status===200 && hit.headers.get('X-Source-Tag');
    // A summary is useful only on a full render. Handle its rejection immediately
    // in case a missing or unavailable source makes it unnecessary.
    const startSummary=()=>measure('summary',loadExplanation(id,revision))
      .then(item=>({item}),error=>({error}));
    let summaryTask=revision && !hit ? startSummary() : null;
    const first=await early;
    if(first.error)throw first.error;
    const r=first.response || await source(etag);
    const save=(result,state,tag)=>{
      result.headers.delete('Age');
      result.headers.set('X-Checked-At',String(Date.now()));
      result.headers.set('X-Order-Version',version);
      if(tag)result.headers.set('X-Source-Tag',tag);
      ctx.waitUntil(cache.put(key,result.clone()).catch(()=>{}));
      return respond(result,state);
    };
    if(etag && (r.status===304 || (r.status===200 && etag===r.headers.get('ETag')))){
      if(r.body)ctx.waitUntil(r.body.cancel().catch(()=>{}));
      return save(new Response(hit.body,{headers:hit.headers}),'HIT',etag);
    }
    if(r.status!==404&&r.status!==200)throw Error('source');
    if(Number(r.headers.get('Content-Length'))>524288)throw Error('large');
    if(revision && hit && r.status===200)summaryTask=startSummary();
    const raw=await r.text();
    if(raw.length>524288)throw Error('large');
    const [html,ttl]=r.status===404?['<meta name="robots" content="noindex"><h1>Order unavailable</h1><a href="'+site+'/laws/courts/">Court archive</a>',300]:await render(id,raw,config,preview,summaryTask);
    const result=new Response(String(html),{status:r.status,headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'public, max-age='+ttl,'X-Content-Type-Options':'nosniff','Referrer-Policy':'strict-origin-when-cross-origin'}});
    return save(result,'MISS',r.headers.get('ETag'));
  }catch(e){
    if(preview)return respond(new Response('Reader fallback: '+e.message,{status:503}),'FALLBACK');
    return respond(await fetch(request),'FALLBACK');
  }
 }
};
