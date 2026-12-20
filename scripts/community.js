(async function(){
  const $=s=>document.querySelector(s)
  function node(tag,text){const el=document.createElement(tag);el.textContent=text;return el}
  const share=$('.share')
  if(share)share.onclick=async()=>{
    const url=location.origin+location.pathname
    try{
      if(navigator.share)await navigator.share({url,title:document.title})
      else {await navigator.clipboard.writeText(url);share.textContent='Link copied'}
      window.gtag?.('event','share',{content_id:location.pathname})
    }catch(e){if(e.name!=='AbortError')share.textContent=url}
  }
  if($('#compare'))$('#compare').onclick=()=>{
    const lines=id=>$(id).value.split(/\r?\n/)
    const a=lines('#before'),b=lines('#after'),out=$('#changes')
    out.replaceChildren()
    for(let i=0;i<Math.max(a.length,b.length);i++){
      if(a[i]!==b[i])out.append(node('p','Line '+(i+1)+'\nEarlier — '+(a[i]??'[absent]')+'\nRevised — '+(b[i]??'[absent]')))
    }
    if(!out.children.length)out.textContent='No line differences.'
  }
  const form=$('#idea')
  if(form)form.onsubmit=e=>{
    e.preventDefault()
    const f=new FormData(form),a=document.createElement('a')
    const draft=['# '+f.get('title'),'## Problem',f.get('problem'),'## Proposed change',f.get('change')].join('\n\n')
    a.href=URL.createObjectURL(new Blob([draft],{type:'text/plain'}))
    a.download='citizen-proposal.md';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
    $('#draft-status').textContent='Download requested. Nothing has been submitted.'
    window.gtag?.('event','draft_download')
  }
  if($('#matches')){
    const input=$('.find input'),kind=$('#kind'),region=$('#region'),list=$('#matches'),more=$('#more')
    input.value=new URLSearchParams(location.search).get('q')||''
    try{
      const response=await fetch('/catalog.json')
      if(!response.ok)throw Error()
      const data=await response.json()
      for(const r of [...new Set(data.map(x=>x.region).filter(Boolean))].sort())region.add(new Option(r,r))
      const norm=s=>s.toLowerCase().replace(/\b0+(?=\d)/g,'').replace(/[^a-z0-9]+/g,' ').trim()
      for(const x of data)x.search=norm([x.title,x.summary,x.url,x.event,x.date].join(' '))
      let rows,pos
      function next(){
        for(const x of rows.slice(pos,pos+25)){
          const li=node('li',''),a=node('a',x.title)
          a.href=x.url
          li.append(node('small',[x.type,x.date,x.event].filter(Boolean).join(' · ')),a,node('p',x.summary))
          list.append(li)
        }
        pos+=25;more.hidden=pos>=rows.length
      }
      function render(){
        const q=norm(input.value),words=q.split(' ')
        rows=data.filter(x=>(!kind.value||kind.value===x.type)&&(!region.value||region.value===x.region)&&words.every(w=>x.search.includes(w)))
        const score=x=>Number(norm(x.title).includes(q))
        rows.sort((a,b)=>score(b)-score(a)||b.date.localeCompare(a.date))
        list.replaceChildren();pos=0;next()
        $('#total').textContent=rows.length?rows.length+' results':'No matches. Try fewer words or clear a filter.'
      }
      more.onclick=next;input.oninput=kind.onchange=region.onchange=render
      $('.find').onsubmit=e=>{e.preventDefault();render()}
      render()
    }catch{$('#total').textContent='Search unavailable. Reload or use the archive menu.'}
  }
})()
