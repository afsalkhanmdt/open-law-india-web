const site='https://openlawindia.org', path='/laws/courts/order/', day=86400;
const valid=/^(?:supreme-court\/\d{4}\/\d{2}|high-courts\/[\w-]+\/[\w-]+\/\d{4}\/\d{2}\/\d{2}(?:\/[\w-]+)*)\/[\w.-]+$/;
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const safe=v=>JSON.stringify(v).replaceAll('<','\\u003c');
const get=(url,headers={})=>fetch(url,{headers,redirect:'manual',signal:AbortSignal.timeout(7000)});
// The deploy job stamps the module hash. A logic change cannot reuse old rendered HTML.
const renderer='local-v2';
const checkMs=120000;
const freshUrl=url=>url+'?check='+Math.floor(Date.now()/checkMs);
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
  let cached;
  try{cached=await caches.default.match(key)}catch{/* A cache outage must not hide the archive. */}
  if(cached?.status===200 && cached.headers.get('X-Court-Id')===id)return cached;
  const url=freshUrl('https://raw.githubusercontent.com/afsalkhanmdt/open-law-india/main/courts/'+id+'.md');
  const r=await get(url);
  if(r.status===404){const missing=error(404);missing.headers.set('X-Court-Id',id);return missing;}
  if(r.status!==200||Number(r.headers.get('Content-Length'))>524288)return error(502);
  const bytes=await r.arrayBuffer();
  if(!bytes.byteLength||bytes.byteLength>524288||/^\s*(?:<!doctype|<html)/i.test(new TextDecoder().decode(bytes)))return error(502);
  const result=new Response(bytes,{headers:{
   'Cache-Control':'public, max-age=0, s-maxage=2592000, must-revalidate',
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
  return fetch(request);
 }
};
