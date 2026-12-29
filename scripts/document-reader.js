// Loaded on archive readers and full-text law/bill pages only.
(()=>{
 const app=document.getElementById('app');
 const key=new URLSearchParams(location.search).get('path')||'';
 const template=document.getElementById('law-template');
 const eligible=template && /^laws\/(central|states|constitution|union-territories|regulators|tribunals)\/.+\.md$/i.test(key);
 function parseText(body,original,courtName,field){
 __PARSE_SHEETS__
 }
 function tools(body){
 __READING_CONTROLS__
 }
 function format(body,raw){
  const text=raw.replaceAll('\r',''),front=text.match(/^---\n([\s\S]*?)\n---\n/);
  const field=k=>(front?.[1].match(new RegExp('^'+k+': *(.+)$','m'))?.[1]||'').replace(/^"|"$/g,'');
  const original=text.slice(front?.[0].length||0);
  if(!original.trim())return;
  const result=document.createDocumentFragment();
  if(front){
   const details=document.createElement('details'),summary=document.createElement('summary'),pre=document.createElement('pre');
   summary.textContent='Document metadata';pre.textContent=front[1];details.append(summary,pre);result.append(details);
  }
  // Keep tables, lists, emphasis and references in structured Markdown.
  const structured=/^(?:\s*[-*+] |\s*\d+[.)] |\s*\||~~~|```|> )|\[.+?\]\(|\*\*|\| *:?-{2}/m.test(original);
  // Metadata-bearing OCR extracts may contain numbered clauses and incidental
  // punctuation. Keep their line breaks unless the source has actual Markdown structure.
  const extracted=!!front&&!/^#{1,6} |^\s*\|.*\|\s*$|^```|^~~~|\[.+?\]\(https?:/m.test(original);
  if((extracted||!structured) && !original.includes('\f') && (Number(field('pages'))>1||/^\s*Page +\d+ +of +\d+/im.test(original))){
   const box=document.createElement('div');
   parseText(box,original,field('court'),field);
   if(box.textContent.replace(/\s/g,'')===original.replace(/\s/g,''))result.append(...box.childNodes);
  }
  if(!result.querySelector('.court-sheet')){
   for(const part of original.split('\f')){
    if(!part.trim())continue;
    const section=document.createElement('section');section.className='court-sheet';
    if(!extracted&&(structured||/^#{1,6} /m.test(part)))section.append(...markdown(part).childNodes);
    else {const pre=document.createElement('pre');pre.textContent=part;section.append(pre)}
    if(!section.textContent.trim())section.textContent=part;
    result.append(section);
   }
  }
  body.replaceChildren(result);
 }
 function mount(){
  let body=app.querySelector('.law-reader .court-text');
  if(!body&&eligible){
   const article=app.querySelector('article.paper');
   if(!article)return false;
   const clone=template.content.cloneNode(true);body=clone.querySelector('.court-text');
   const sheet=document.createElement('section');sheet.className='court-sheet';
   sheet.append(...article.childNodes);body.append(sheet);article.replaceWith(clone);
  }
  if(!body)return false;
  const judgment=body.querySelector('[data-judgment-source]');
  if(judgment){
   const original=judgment.textContent;
   parseText(body,original,document.getElementById('court-label')?.textContent||'',k=>k==='pages'?judgment.dataset.judgmentPages||'':k==='pagination'&&judgment.dataset.judgmentPages?'verified':'');
  }
  const raw=body.querySelector('[data-document-source]');
  if(raw)try{format(body,raw.textContent)}catch{ /* Keep the server-rendered text. */ }
  // Use reading sheets for unpaginated material without moving individual table rows.
  if(!judgment?.dataset.judgmentPages&&body.querySelectorAll('.court-sheet').length===1){
   const first=body.querySelector('.court-sheet');let sheet=first,n=0;
   const blocks=[...first.children];
   if(blocks.length===1&&blocks[0].tagName==='PRE'&&blocks[0].textContent.length>4000){
    const text=blocks[0].textContent,lines=[];let pos=0;
    while(pos<text.length){
     let end=Math.min(text.length,pos+3500);
     if(end<text.length){
      const newline=text.lastIndexOf('\n',end),space=text.lastIndexOf(' ',end);
      if(newline>pos+1800)end=newline+1;else if(space>pos)end=space+1;
      else {const next=text.slice(end).search(/\s/);end=next<0?text.length:end+next+1}
     }
     lines.push(text.slice(pos,end));pos=end;
    }
    if(lines.join('')===text){
     first.replaceChildren();
     for(const line of lines){const pre=document.createElement('pre');pre.textContent=line;first.append(pre)}
    }
   }
   for(const block of [...first.children]){
    const len=block.textContent.length;
    if(n>0 && n+len>3600){const next=document.createElement('section');next.className='court-sheet court-reading-sheet';first.classList.add('court-reading-sheet');sheet.after(next);sheet=next;n=0}
    if(sheet!==first)sheet.append(block);n+=len;
   }
  }
  const share=document.getElementById('document-share');
  if(share){
   share.className='share';
   share.onclick=async()=>{
    const url=document.querySelector('link[rel=canonical]').href;
    try{if(navigator.share)await navigator.share({title:document.title,url});
     else {await navigator.clipboard.writeText(url);share.textContent='Link copied'}
    }catch(e){if(e.name!=='AbortError')window.prompt('Copy link',url)}
   };
  }
  tools(body);
  return true;
 }
 if(!mount()&&eligible){
  const observer=new MutationObserver(()=>{if(mount())observer.disconnect()});
  observer.observe(app,{childList:true,subtree:true});
 }
})();
