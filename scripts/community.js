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
  if(form)form.onsubmit=e=>e.preventDefault()
  if(form)$("#download-copy").onclick=e=>{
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
        const score=x=>{const title=norm(x.title);return title===q?3:title.endsWith(" "+q)?2:Number(title.includes(q))}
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

;(async function discussion(){
  const endpoint='https://openlawindia-community.afsalkhanmdt.workers.dev'
  const box=document.querySelector('.community[data-topic]')
  if(!endpoint||!box)return
  const url=endpoint+'/posts?topic='+encodeURIComponent(box.dataset.topic)
  const element=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text})
  const feed=element('div',''),status=element('p','')
  status.setAttribute('role','status')
  box.append(status,feed)
  status.textContent='Checking posting availability…'
  async function refresh(){
    const res=await fetch(url)
    if(!res.ok)throw Error()
    const {posts,enabled}=await res.json()
    feed.replaceChildren(element('h3',box.dataset.topic==='ideas'?'Recent citizen ideas':'Recent comments'))
    if(!posts.length)feed.append(element('p','No published entries yet.'))
    for(const post of posts){
      const text=element('p',post.body)
      text.style.whiteSpace='pre-wrap'
      feed.append(element('small','#'+post.id+' · '+new Date(post.created*1000).toLocaleDateString('en-IN')),text)
    }
    return enabled
  }
  try{if(!await refresh())throw Error();status.textContent=''}catch{status.textContent='Public posting is temporarily unavailable. Please try again later.';return}
  const idea=document.querySelector('#idea'),form=idea||element('form','')
  if(!idea){
    const label=element('label','Your comment or proposed amendment')
    label.append(Object.assign(document.createElement('textarea'),{name:'comment',required:true,minLength:25,maxLength:1800}))
    form.append(label)
  }
  const consent=document.querySelector('#idea-consent')||Object.assign(document.createElement('input'),{type:'checkbox',required:true})
  const label=element('label',' I agree to automated screening and public display. I have left out personal information.')
  if(!idea)label.prepend(consent)
  const submit=document.querySelector('#idea-submit')||element('button','Post comment')
  if(!idea){
  submit.className='btn'
  form.append(label,element('p','No account required. Posts are citizen opinions. Review the privacy and participation rules before submitting.'),submit)
  box.insertBefore(form,status)
  }
  form.onsubmit=async e=>{
    e.preventDefault()
    if(submit.disabled)return
    if(idea)document.querySelector("#draft-status").textContent=""
    const data=new FormData(idea||form)
    const body=(idea?['title','problem','change']:['comment']).map(k=>data.get(k).trim()).join('\n\n')
    submit.disabled=true
    status.textContent='Checking your entry…'
    try{
      const response=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({body,consent:consent.checked})})
      if(!response.ok){
        status.textContent=({409:'This entry already exists.',429:'Posting limit reached. Try again next hour.',400:'Check the entry length and try again.'})[response.status]||'Unable to confirm submission. Keep a copy.'
        return
      }
      const result=await response.json()
      status.textContent=result.state==='published'?'Published.':'Received for review. This entry is private until approved.'
      form.reset()
      window.gtag?.('event',idea?'idea_received':'comment_received',{moderation_state:result.state})
      await refresh().catch(()=>{})
    }catch{status.textContent='Unable to confirm submission. Keep a copy and refresh.'}
    finally{submit.disabled=false}
  }
  submit.disabled=false
})()
