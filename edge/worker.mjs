// BEGIN court privacy
// SHA-256 of normalized case keys. Keep correspondence and identity data out of Git.
async function withheldOrder(id){
  const key=id.split('/').pop().toLowerCase().replace(/-\d+$/,'');
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(key));
  const hash=Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,'0')).join('');
  return [
    '8e885b7f7f52c9127ae6469b3c19e4661451f7d280590eb9afa0375c0567dc6a',
    '749a4f9e38092ef1d5bfdd66bbd777201b943d16752c2b656a8f2453ac15f991',
    '839def8091c137b7d8c067f9af7afcb98ac8a2dc7b1117f39cf3a3d2edc41f3c',
    '77f3a5a5a4a995bcf8a8375cdaf6d53e08b62b0bb52401790825e648976106ba',
  ].includes(hash);
}
async function withheldCaption(id,raw){
  if(!id.startsWith('supreme-court/'))return false;
  const caption=raw.slice(0,3000).toLowerCase().replace(/[().\s:_-]/g,'');
  const re=/(?:slp|specialleavepetition)(?:criminal|crl)(?:nos?)?0*(\d{1,7})(?:\/|of)(\d{4})(?!\d)/g;
  for(const [,num,year] of caption.matchAll(re)){
    const key='slp-crl-'+num+'-'+year;
    const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(key));
    if(Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join('')===
      'b36cd839859cf9b50d8a9267687e25f7791a535f4aba62791f7bbf43cace2d86')return true;
  }
  return false;
}
// END court privacy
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
async function explanation(id,raw,revision){
  if(!revision)return;
  const r=await get(site+'/assets/judgment-explanations/'+id+'.json?v='+revision);
  if(!r.ok)throw Error('summary');
  const item=await r.json(),enc=new TextEncoder();
  const hash=await crypto.subtle.digest('SHA-1',enc.encode('blob '+enc.encode(raw).length+'\0'+raw));
  const sha=Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,'0')).join('');
  if(item.summary&&item.evidence&&item.source_sha===sha)return item;
}
async function render(id,raw,config,preview){
  const text=raw.replaceAll('\r',''),parts=text.match(/^---\n([\s\S]*?)\n---\n/);
  const body=text.slice(parts?.[0].length||0);
  if(!body.trim()||/^\s*(?:<!doctype|<html)/i.test(text))throw Error('invalid text');
  const field=k=>(parts?.[1].match(new RegExp('^'+k+': *(.*)$','m'))?.[1]||'').trim().replace(/^"|"$/g,'');
  const date=field('decided'),ref=field('case_no')||field('neutral_citation')||field('cnr')||id.split('/').pop();
  const court=field('court')||(id.startsWith('supreme')?'Supreme Court of India':'High Court');
  const rev=config.versions[id],item=await explanation(id,raw,rev);
  const title=item?.title||field('case_name')||ref;
  const name=[...new Set([title,court,ref,date].filter(Boolean))].join(' · ');
  const url=site+path+'?id='+id,source='https://github.com/afsalkhanmdt/open-law-india/blob/main/courts/'+id+'.md';
  const description=(item?.summary||'Read the complete archived order for '+name+'.').slice(0,260);
  const schema={'@context':'https://schema.org','@type':'CreativeWork',name,url,description,identifier:field('cnr')||ref,isBasedOn:source};
  const head='<title>'+esc(name)+' | Open Law India</title><link rel="canonical" href="'+url+'">'+
    '<meta name="description" content="'+esc(description)+'"><meta property="og:title" content="'+esc(name)+'">'+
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
   const link=folder||name.endsWith('.md')?dirUrl(child):'https://github.com/afsalkhanmdt/open-law-india/blob/main/'+sourcePath(child);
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
  const url=site+dirUrl(p),key=new Request(u.origin+dirUrl(p)+'&doc='+renderer+'-'+c.templateVersion+'-'+c.documentRevision);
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

// Only a reviewed, fixed transcription can be served. Never render the archive metadata or cached order.
async function redactedPage(id){
  const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(id.toLowerCase()));
  if(Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join('')!=='dae9215d0cc615ec936cc66e2c4f63b51f68c43e96fd64afe5f853f59fdf8b4c')return;
  // Pin the reviewed bytes. A missing or changed record must stay unavailable.
  const response=await get('https://raw.githubusercontent.com/afsalkhanmdt/open-law-india/main/courts/'+id.toLowerCase()+'.md');
  if(response.status!==200)return;
  const raw=await response.text();
  const checksum=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(raw));
  if(Array.from(new Uint8Array(checksum),x=>x.toString(16).padStart(2,'0')).join('')!=='4176b5c72c5d342e4219be6fe78ee8fc10fecc043e30a072ea5f1b3d08736da5')return;
  const text=raw.slice(raw.indexOf('IN THE HIGH COURT'))
    .replace(/CRIMINAL PETITION No\.[^\n]+/,'CRIMINAL PETITION · XX')
    .replace(/CR\.NO\.[^\n]+/,'XX')
    .replace(/Crime\nNo\.[^,]+/,'Crime XX')
    .replace(/to enable him to write\nhis VI semester examination/,'XX')
    .replace(/Since he is a student\nand his 6th semester exam was scheduled/,'XX')
    .replace('writing examination','XX')
    .replace('He is a student aged XX years.','XX')
    .replace('petitioner being a student and','petitioner being XX and')
    .replace(/^\s*\d{1,2}\s*$/gm,'\n').trim();
  const reader=(await shell()).reader;
  const start=reader.indexOf('<div class="court-reader">'),end=reader.indexOf('</main>',start);
  if(start<0||end<0)throw Error('reader structure');
  const body='<div class="court-reader"><div class="tools"><a href="/laws/courts/">← Court judgments</a></div>'+
    '<p class="court-label">High Court of Karnataka</p><h1>XX v. State of Karnataka</h1>'+
    '<p class="court-meta">5 October 2021</p><p class="muted">Personal details have been replaced with XX for privacy.</p>'+
    '<div class="court-reading-heading"><h2 id="judgment-text">Redacted order</h2></div>'+
    '<div class="court-text redacted-document" aria-label="Redacted court document"><article class="redacted-paper">'+esc(text)+'</article></div>'+
    '<p class="court-source">Indian court records via Dattam Labs · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> · Redacted by Open Law India</p></div>';
  const html=(reader.slice(0,start)+body+'</div></div>'+reader.slice(end))
    .replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi,'')
    .replace('<head>','<head><meta name="robots" content="noindex, noarchive, nosnippet"><style>.redacted-document{background:#e5e7eb;padding:clamp(8px,3vw,32px);border-radius:8px;overflow:auto}.redacted-paper{box-sizing:border-box;max-width:794px;min-height:1123px;margin:0 auto;padding:clamp(20px,6vw,76px);background:#fff;color:#171717;box-shadow:0 2px 12px #0002;font:16px/1.7 Georgia,serif;white-space:pre-wrap;overflow-wrap:anywhere;text-align:left}@media(max-width:600px){.redacted-paper{min-height:0;font-size:14px;padding:20px 16px}}@media print{.redacted-document{padding:0;background:#fff;overflow:visible}.redacted-paper{max-width:none;min-height:0;padding:0;box-shadow:none;font-size:12pt}.court-reader .tools,.court-source{display:none}}</style>')
    .replace('<title>Court order |','<title>Redacted court order |');
  return new Response(html,{headers:{'Content-Type':'text/html; charset=utf-8','X-Robots-Tag':'noindex, noarchive, nosnippet','Referrer-Policy':'no-referrer','Content-Security-Policy':"script-src 'none'; connect-src 'none'; object-src 'none'; base-uri 'none'",'X-Content-Type-Options':'nosniff'}});
}
export default {
 async fetch(request,env,ctx){
  const u=new URL(request.url),preview=u.origin!==site;
  const doc=u.searchParams.get('path')||'';
  if(u.pathname===directoryRoute&&['GET','HEAD'].includes(request.method)&&doc.length<=600&&lawPattern.test(doc)&&/\.md$/i.test(doc)&&!doc.split('/').some(x=>x==='.'||x==='..')&&u.searchParams.getAll('path').length===1&&!u.searchParams.has('live'))return lawDocument(request,u,ctx,preview,doc);
  if(u.pathname.startsWith(directoryRoute)&&u.pathname!==directoryRoute)return fetch(request);
  if(u.pathname===directoryRoute||u.pathname==='/reader')return directory(request,u,ctx,preview);
  if(!['GET','HEAD'].includes(request.method))return new Response(null,{status:405});
  const id=u.searchParams.get('id')||'';
  const respond=(r,state)=>{
    const headers=new Headers(r.headers);
    headers.set('Cache-Control','private, no-store');
    headers.set('X-Order-Cache',state);
    headers.set('X-Order-Renderer',renderer);
    headers.delete('X-Source-Tag');
    headers.delete('X-Checked-At');
    if(preview||r.status===404)headers.set('X-Robots-Tag','noindex');
    return new Response(request.method==='HEAD'?null:r.body,{status:r.status,headers});
  };
  if(u.pathname!==path||id.length>300||u.searchParams.getAll('id').length!==1||!valid.test(id)||id.includes('..')||id.endsWith('/.'))
    return respond(new Response('Choose a valid court order.',{status:404}),'INVALID');
  if(await withheldOrder(id)){
    try{
      const page=await redactedPage(id);
      if(page)return respond(page,'REDACTED');
    }catch{ /* Stay unavailable when the site template cannot be verified. */ }
    return respond(new Response('Order unavailable.',{status:410,headers:{'X-Robots-Tag':'noindex, noarchive'}}),'UNAVAILABLE');
  }
  try{
    const config=await shell();
    const key=new Request(u.origin+path+'?id='+id+'&edge='+renderer+'-'+config.version+'-'+(config.versions[id]||'0'));
    const cache=caches.default,hit=await cache.match(key);
    if(hit && Date.now()-Number(hit.headers.get('X-Checked-At'))<checkMs)return respond(hit,'HIT');
    // Revalidate only a requested order. A time bucket avoids reusing an old raw GitHub response.
    const etag=hit?.status===200 && hit.headers.get('X-Source-Tag');
    const url=freshUrl('https://raw.githubusercontent.com/afsalkhanmdt/open-law-india/main/courts/'+id+'.md');
    const r=await get(url,etag?{'If-None-Match':etag}:{});
    const save=(result,state,tag)=>{
      result.headers.delete('Age');
      result.headers.set('X-Checked-At',String(Date.now()));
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
    const raw=await r.text();
    if(raw.length>524288)throw Error('large');
    if(await withheldCaption(id,raw))return respond(new Response('Order unavailable.',{status:410,headers:{'X-Robots-Tag':'noindex, noarchive'}}),'UNAVAILABLE');
    const [html,ttl]=r.status===404?['<meta name="robots" content="noindex"><h1>Order unavailable</h1><a href="'+site+'/laws/courts/">Court archive</a>',300]:await render(id,raw,config,preview);
    const result=new Response(String(html),{status:r.status,headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'public, max-age='+ttl,'X-Content-Type-Options':'nosniff','Referrer-Policy':'strict-origin-when-cross-origin'}});
    return save(result,'MISS',r.headers.get('ETag'));
  }catch(e){
    if(preview)return respond(new Response('Reader fallback: '+e.message,{status:503}),'FALLBACK');
    return respond(await fetch(request),'FALLBACK');
  }
 }
};
