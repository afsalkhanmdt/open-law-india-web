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
export default {
 async fetch(request,env,ctx){
  const u=new URL(request.url),preview=u.origin!==site;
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
    const [html,ttl]=r.status===404?['<meta name="robots" content="noindex"><h1>Order unavailable</h1><a href="'+site+'/laws/courts/">Court archive</a>',300]:await render(id,raw,config,preview);
    const result=new Response(String(html),{status:r.status,headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'public, max-age='+ttl,'X-Content-Type-Options':'nosniff','Referrer-Policy':'strict-origin-when-cross-origin'}});
    return save(result,'MISS',r.headers.get('ETag'));
  }catch(e){
    if(preview)return respond(new Response('Reader fallback: '+e.message,{status:503}),'FALLBACK');
    return respond(await fetch(request),'FALLBACK');
  }
 }
};
