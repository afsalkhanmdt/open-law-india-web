// Shared by the static builder and the reader. Match explicit citations only.
function courtCitations(text, catalog) {
  const {acts,articles}=catalog;
  const aliases={
    ipc:['IPC'],crpc:['CrPC','Cr PC','Criminal Procedure Code'],cpc:['CPC','Civil Procedure Code'],
    mv:['MV Act'],ni:['NI Act'],evidence:['Evidence Act'],
    'bharatiya-nagarik-suraksha-sanhita-2023':['BNSS'],
    'bharatiya-nyaya-sanhita-2023':['BNS'],
    'narcotic-drugs-and-psychotropic-substances-act-1985':['NDPS Act'],
    'protection-of-children-from-sexual-offences-act-2012':['POCSO Act'],
    'arbitration-and-conciliation-act-1996':['Arbitration and Conciliation Act'],
    'insolvency-and-bankruptcy-code-2016':['IBC']
  };
  const normalize=s=>s.toLowerCase().replace(/&/g,' and ').replace(/[^a-z0-9]+/g,' ').trim();
  const names=new Map(), hits=new Map();
  for(const [key,[label]] of Object.entries(acts)){
    const full=normalize(label).replace(/^the /,'');
    for(const name of [full,full.replace(/ (?:18|19|20)\d{2}$/,''),...(aliases[key]||[]).map(normalize)]){
      if(!name || /^(?:act|code|rules|the act)$/.test(name))continue;
      names.set(name,names.has(name)&&names.get(name)!==key?null:key);
    }
  }
  const body=text.replace(/\b(?:[a-z]{1,2}\.\s*)+[a-z]\.?\b/gi,s=>s.replace(/[.\s]/g,''))
    .replace(/(\d)\s*-\s*([A-Z])\b/g,'$1$2').replace(/\s+/g,' ');
  const pattern=/\b(articles?|sections?|secs?\.?|u\s*\/\s*s\.?)\s*(?:no\.?\s*)?(\d{1,4}[a-z]{0,3}(?:\s*\([0-9a-z]{1,5}\))*(?:\s*(?:,\s*(?:and\s+)?|and\s+|&\s*|\/|read with\s+|r\/w\s+)\d{1,4}[a-z]{0,3}(?:\s*\([0-9a-z]{1,5}\))*)*)\s*,?\s*(?:of\s+)?(?:the\s+)?/gi;
  for(const m of body.matchAll(pattern)){
    const tail=body.slice(m.index+m[0].length,m.index+m[0].length+190);
    const article=/^art/i.test(m[1]);
    let key;
    if(article){
      if(!/^constitution of india\b/i.test(tail))continue;
      key='constitution';
    }else{
      const words=normalize(tail.split(/[;:!?\n]/)[0]).split(' ');
      for(let n=Math.min(30,words.length);n;n--){
        const name=words.slice(0,n).join(' ');
        if(!names.has(name))continue;
        key=names.get(name);
        // Never map a historical reference to a different enactment year.
        if(key && /^(?:18|19|20)\d{2}$/.test(words[n]||'') && !acts[key][0].includes(words[n]))key=null;
        break;
      }
      if(!key)continue;
    }
    for(const num of m[2].replace(/\([^)]*\)/g,'').match(/\d+[a-z]{0,3}/gi)||[]){
      const number=num.toUpperCase();
      if(article&&!articles[number])continue;
      hits.set(key+':'+number,{key,number});
    }
  }
  return hits;
}

if(typeof module!=='undefined' && module.exports){
  module.exports=courtCitations;
  if(require.main===module){
    const [catalog,docs]=JSON.parse(require('fs').readFileSync(0,'utf8')),groups={};
    for(const [id,title,text] of docs){
      for(const ref of courtCitations(text,catalog).keys())(groups[ref]??=[]).push([id,title]);
    }
    process.stdout.write(JSON.stringify(groups));
  }
}

function courtConnections(id,cnr,date,original){
  const byId=k=>document.getElementById(k);
  const make=(parent,tag,value='')=>{
    const el=document.createElement(tag);el.textContent=value;parent.append(el);return el;
  };
  const link=(parent,title,href)=>{const el=make(parent,'a',title);el.href=href;return el};
  const url=key=>'/laws/courts/order/?id='+key;
  const json=async path=>{const r=await fetch(path);if(!r.ok)throw Error();return r.json()};
  const match=id.match(/^high-courts\/([\w-]+\/[\w-]+)\/(\d{4}\/\d\d\/\d\d)\/([a-z]{4}\d{12})-(\d+)$/);
  async function history(){
    if(!match||match[3]!==cnr.toLowerCase()||match[2].replaceAll('/','-')!==date)return;
    const [,bench,day,code,num]=match, current=day+'/'+num;
    const panel=byId('case-history');
    const db=await json('/assets/case-history/'+code.slice(9,12)+'.json');
    const entries=new Set([current,...(db[code+' '+bench]||[])]);
    const sorted=[...entries].filter(s=>/^\d{4}\/\d\d\/\d\d\/\d+$/.test(s)).sort((a,b)=>a.slice(0,10).localeCompare(b.slice(0,10))||Number(a.slice(11))-Number(b.slice(11)));
    const multi=sorted.length>1;
    make(panel,'summary',multi?'Case timeline · '+sorted.length+' archived orders':'Case timeline · only this order found');
    make(panel,'p','Matched by CNR '+cnr+' and bench. The archive may omit hearings and later orders. Check the court record for current status.');
    const list=make(panel,'ol');
    for(const item of sorted){
      const row=make(list,'li'),day=item.slice(0,10),no=item.slice(11);
      const label=new Date(day.replaceAll('/','-')+'T00:00:00Z').toLocaleDateString('en-IN',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'})+' · Order '+no;
      if(item===current)make(row,'strong',label+' · Viewing now').setAttribute('aria-current','page');
      else link(row,label,url('high-courts/'+bench+'/'+day+'/'+code+'-'+no));
    }
    panel.hidden=false;
    panel.open=multi&&sorted.length<=5;
  }
  async function laws(){
    const catalog=await json('/assets/court-links.json');
    const refs=courtCitations(original,catalog);
    if(!refs.size)return;
    const panel=byId('order-laws'),other=byId('related-orders'),related=new Map();
    make(panel,'summary','Laws cited in this order · '+refs.size);
    make(panel,'p','These are references in the text, including arguments by the parties. Check which version applied on the order date.');
    const list=make(panel,'ul');
    for(const [ref,{key,number}] of refs){
      const row=make(list,'li');
      let label;
      if(key==='constitution'){
        label='Article '+number+' · Constitution of India';
        link(row,label,catalog.articles[number]);
      }else{
        const [name,act,sections]=catalog.acts[key];
        const section=sections?.[number];
        label='Section '+number+' · '+name;
        if(section){
          link(row,'Section '+number,'/reader/?path='+encodeURIComponent('laws/central/acts/'+key+'/'+section));
          row.append(' · ');link(row,name,act);
        }else{
          row.append('Section '+number+' · ');
          const pdf=act.startsWith('https:');
          const a=link(row,name+(pdf?' (India Code PDF)':''),act);
          if(pdf)a.referrerPolicy='no-referrer';
        }
      }
      for(const [target,title] of catalog.related[ref]||[]){
        if(target===id||(match&&target.includes('/'+match[3]+'-')))continue;
        if(!related.has(target))related.set(target,{title,labels:[]});
        related.get(target).labels.push(label);
      }
    }
    panel.hidden=false;panel.open=refs.size<=4;
    if(!related.size)return;
    make(other,'summary','Other orders citing these provisions · '+related.size);
    make(other,'p','Selected from explained orders. Shared citations do not imply the same outcome.');
    const rows=make(other,'ul');
    for(const [target,item] of [...related].sort((a,b)=>b[1].labels.length-a[1].labels.length)){
      const row=make(rows,'li');link(row,item.title,url(target));make(row,'small',item.labels.join(' · '));
    }
    other.hidden=false;
  }
  history().catch(()=>{if(match&&cnr){
    const panel=byId('case-history');panel.replaceChildren();make(panel,'summary','Case timeline unavailable');
    make(panel,'p','The archive index could not be loaded. The full order is available below.');panel.hidden=false;
  }});
  laws().catch(()=>{});
}
