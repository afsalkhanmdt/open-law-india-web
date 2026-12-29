(async function(){
  const $=s=>document.querySelector(s)
  function node(tag,text){const el=document.createElement(tag);el.textContent=text;return el}
  // Reader buttons own canonical URLs and must not be rebound by generic sharing.
  const share=$('button.share:not(#download-copy):not(#court-share):not(#document-share)')
  if(share)share.onclick=async()=>{
    const url=location.origin+location.pathname+(location.pathname==='/ideas/'?location.search:'')
    try{
      if(navigator.share)await navigator.share({url,title:document.title})
      else {await navigator.clipboard.writeText(url);($('#feedback')||share).textContent='Link copied'}
      window.gtag?.('event','share',{content_id:location.pathname})
    }catch(e){if(e.name!=='AbortError')($('#feedback')||share).textContent=url}
  }
  if($('#compare'))$('#compare').onclick=()=>{
    const out=$('#changes')
    out.replaceChildren()
    try{
      const changes=compareClauses($('#before').value,$('#after').value)
      for(const change of changes)out.append(node('p',change))
      if(!changes.length)out.textContent='No line differences.'
    }catch(err){out.textContent=err.message}
  }
  const norm=s=>s.toLowerCase().replace(/\bart(?:icle)?[.\s-]*0*(\d+)\b[ -]([a-z])\b/g,'article $1$2').replace(/\bart(?:icle)?[.\s-]*0*(\d+)/g,'article $1').replace(/\b0+(?=\d)/g,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim()
  const filter=$('#static-filter')
  if(filter){
    const links=Array.from($('#static-list').children).map(el=>[el,norm(el.textContent)])
    filter.oninput=()=>{
      const query=norm(filter.value),exact=/^article \d+[a-z]*$/.test(query)
      let count=0
      for(const [el,title] of links){
        el.hidden=!!query&&(exact?!(' '+title+' ').includes(' '+query+' '):!title.includes(query))
        if(!el.hidden)count++
      }
      $('#static-count').textContent=count+(count===1?' entry shown':' entries shown')
    }
    filter.oninput()
  }
  const form=$('#idea')
  if(form)form.onsubmit=e=>e.preventDefault()
  if(form)$("#download-copy").onclick=e=>{
    e.preventDefault()
    const f=new FormData(form),a=document.createElement('a')
    const draft=['# '+f.get('title'),'## Problem',f.get('problem'),'## Proposed change',f.get('change'),'## Evidence',f.get('evidence')||''].join('\n\n')
    a.href=URL.createObjectURL(new Blob([draft],{type:'text/plain'}))
    a.download='citizen-proposal.md';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
    $('#draft-status').textContent='Download requested. Nothing has been submitted.'
    window.gtag?.('event','draft_download')
  }
  if($('#matches')){
    const input=$('form.find input')||$('.find input'),kind=$('#kind'),region=$('#region'),list=$('#matches'),more=$('#more')
    let timeout
    try{
      const params=new URLSearchParams(location.search)
      input.value=params.get('q')||''
      const persist=()=>{const url=new URL(location.href);for(const [key,value] of [['q',input.value],...['kind','region','year','status'].map(id=>[id,$('#'+id).value])]){if(value)url.searchParams.set(key,value);else url.searchParams.delete(key)}history.replaceState(null,'',url)}
      input.addEventListener('input',persist)
      const controller=new AbortController();timeout=setTimeout(()=>controller.abort(),15000)
      const response=await fetch('/catalog.json',{signal:controller.signal})
      if(!response.ok)throw Error()
      const data=await response.json();clearTimeout(timeout)
      for(const r of [...new Set(data.map(x=>x.region).filter(Boolean))].sort())region.add(new Option(r,r))
      for(const x of data)x.search=norm([x.title,x.summary,x.url,x.event,x.date].join(' '))
      const year=$('#year'),status=$('#status')
      for(const x of data){
        x.year=x.date.slice(0,4)||x.title.match(/\b(?:18|19|20)\d{2}\b/)?.[0]
        x.status=x.type==='Proposal'?'Open for discussion':x.event.split(' · ')[1]?.replace(/ \(date first observed\)/,'')
      }
      for(const field of [year,status]){
        const values=[...new Set(data.map(x=>x[field.id]).filter(Boolean))].sort()
        for(const v of field===year?values.reverse():values)field.add(new Option(v,v))
      }
      for(const field of [kind,region,year,status]){field.value=params.get(field.id)||'';if(field.selectedIndex<0)field.selectedIndex=0}
      const topics=[
        [/\b(privacy|data leak|personal data|hacked|spyware|online safety|phone tracking)\b/,/privacy|data protection|software security|information technology|article 21 /],
        [/\b(education|school|study|tuition|college)\b/,/educat|school|university|article 21a/],
        [/\b(healthcare|hospital|doctor|medicine|health care)\b/,/health|hospital|medical|drugs/],
        [/\b(employment|job|fired|salary|paid|wages|workplace)\b/,/employ|labour|wages|industrial disputes|workplace/],
        [/\b(consumer rights|refund|faulty|defective|shopping|overcharged)\b/,/consumer protection|consumer rights|sale of goods/],
        [/\b(marry|choose my partner|interfaith|inter caste)\b/,/marriage|honour crimes/],
        [/\b(delayed|certificate|public services)\b/,/public services delivery/],
        [/\b(equality|discrimination)\b/,/article 14 |article 15 |discrimination/],
        [/\b(speech|express myself)\b/,/article 19 |freedom of speech/]
      ]
      let rows,pos
      function next(){
        for(const x of rows.slice(pos,pos+25)){
          const li=node('li',''),a=node('a',x.title)
          a.href=x.url
          const date=/^\d{4}-\d{2}-\d{2}$/.test(x.date)?new Date(x.date+'T00:00:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}):x.date
          const summary=(x.summary||'').replace(/^Citizen draft · /,'')
          li.append(node('small',[x.type==='Proposal'?'Citizen proposal':x.type,date,x.type==='Proposal'?'Open for discussion':x.event].filter(Boolean).join(' · ')),a,node('p',summary))
          list.append(li)
        }
        pos+=25;more.hidden=pos>=rows.length
      }
      let noResultTimer
      function render(){
        persist();$('#total').removeAttribute('aria-busy')
        const q=norm(input.value),words=q.split(' ').filter(w=>!['what','is','the','my','do','i','can','a','if','are','for','how','to','of','in'].includes(w))
        const related=topics.filter(([pattern])=>pattern.test(q)).map(([,match])=>match)
        const exactArticle=/^article \d+[a-z]*$/.test(q)
        rows=data.filter(x=>(!exactArticle||(' '+norm(x.title)+' ').includes(' '+q+' '))&&(!kind.value||kind.value===x.type)&&(!region.value||region.value===x.region)&&(!year.value||x.year===year.value)&&(!status.value||x.status===status.value)&&(words.every(w=>x.search.includes(w))||related.some(m=>m.test(x.search))))
        const score=x=>{
          const title=norm(x.title)
          return title===q?4:(' '+title+' ').includes(' '+q+' ')?3:title.includes(q)?2:words.every(w=>x.search.includes(w))?1.5:x.type==='Proposal'?1.2:1
        }
        rows.sort((a,b)=>score(b)-score(a)||b.date.localeCompare(a.date))
        list.replaceChildren();pos=0;next()
        clearTimeout(noResultTimer)
        if(!rows.length&&q)noResultTimer=setTimeout(()=>window.gtag?.('event','search_no_results',{document_type:kind.value||'all'}),900)
        $('#total').textContent=rows.length?rows.length+(rows.length===1?' result':' results'):'No matches. Try fewer words or clear a filter.'
      }
      more.onclick=next;input.oninput=kind.onchange=region.onchange=year.onchange=status.onchange=render
      input.form.onsubmit=e=>{e.preventDefault();render()}
      render()
    }catch{clearTimeout(timeout);const total=$('#total');total.removeAttribute('aria-busy');total.textContent='Search unavailable. ';const retry=node('button','Retry');retry.type='button';retry.onclick=()=>location.reload();total.append(retry)}
  }
})()

;(async function discussion(){
  const endpoint='https://openlawindia-community.afsalkhanmdt.workers.dev'
  const $=s=>document.querySelector(s)
  const el=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text})
  const link=(title,href)=>Object.assign(el('a',title),{href})
  const btn=(title,fn)=>Object.assign(el('button',title),{type:'button',className:'share',onclick:fn})
  const box=$('.community[data-topic]')
  const ideaId=Number(new URLSearchParams(location.search).get('id'))
  const detail=$('#idea-details')
  if(detail)box.dataset.topic='idea/'+ideaId
  const topic=box?.dataset.topic
  const api=async(path,data)=>{
    const r=await fetch(endpoint+path,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{})
    if(!r.ok)throw Error(({409:'This entry already exists.',429:'Posting limit reached. Try again next hour.',400:'Check the entry and try again.'})[r.status]||'Service unavailable. Keep a copy and refresh.')
    return r.json()
  }
  const path=t=>'/posts?topic='+encodeURIComponent(t)
  let following={}
  try{following=JSON.parse(localStorage.getItem('oli-follow')||'{}')||{}}catch{}
  const listing=$('#participation')
  if(listing||location.pathname==='/tools/'){
    try{
      const {topics}=await api('/summary')
      const count=t=>topics.find(x=>x.topic===t)||{total:0,recent:0,latest:0}
      const links=[...document.querySelectorAll('main a')].filter(a=>proposalTopics[a.pathname])
      const ordered=Object.entries(proposalTopics).sort((a,b)=>count(b[1]).recent-count(a[1]).recent)
      const active=ordered.filter(([,t])=>count(t).recent>=3)
      for(const a of links){
        const n=count(proposalTopics[a.pathname]).total
        if(a.matches('.card,.item'))a.append(el('small',n?' · '+n+' comment'+(n===1?'':'s'):' · Start the discussion'))
      }
      if(listing){
        const plural=(n,label)=>n+' '+label+(n===1?'':'s')
        const comments=topics.filter(x=>x.topic!=='ideas').reduce((n,x)=>n+x.total,0)
        if(count('ideas').total)listing.append(el('strong',plural(count('ideas').total,'citizen idea')+' · '+plural(comments,'public comment')))
        listing.append(el('small','Comments show contributions, not a count of individual supporters or a representative vote.'))
        if(count('ideas').total){
          const {posts}=await api(path('ideas'))
          listing.append(el('h2','New citizen drafts'))
          for(const p of posts.slice(0,5)){
            const n=count('idea/'+p.id).total
            listing.append(link(p.body.split('\n')[0]+' · '+plural(n,'comment'),'/ideas/?id='+p.id),el('br',''))
          }
        }
        if(active.length){
          listing.append(el('h2','Active discussions this week'))
          for(const [href,t] of active){
            const a=links.find(x=>x.pathname===href)
            if(a)listing.append(link(a.querySelector('h3')?.textContent+' · '+plural(count(t).recent,'comment')+' this week',href+'#discussion'),el('br',''))
          }
        }
      }
      const saved=Object.entries(following).filter(([,v])=>v?.url?.startsWith('/')&&!v.url.startsWith('//'))
      if(saved.length){
        const section=el('section','')
        section.append(el('h2','Following on this browser'))
        for(const [t,v] of saved)section.append(link(v.title+(count(t).latest>v.latest?' · New activity':''),v.url+'#discussion'),el('br',''))
        ($('#saved')||$('main h1').parentNode).append(section)
      }
    }catch{if(listing)listing.textContent='Discussion counts unavailable.'}
  }
  if(!box)return
  const idea=$('#idea'),form=idea||el('form',''),status=el('p',''),feed=el('div','')
  status.setAttribute('role','status')
  feed.id=idea?'ideas':'comments'
  box.append(status,feed)
  status.textContent='Checking posting availability…'
  const postPath=path(topic)
  const date=p=>new Date(p.created*1000).toLocaleDateString('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',year:'numeric'})
  
  let parent=null,latest=0,enabled=false
  const replyLabel=el('p','')
  const clearReply=()=>{parent=null;replyLabel.replaceChildren()}
  function entry(p){
    const article=el('article','')
    article.id='comment-'+p.id
    article.className='comment'
    const permanent=link('#'+p.id+' · '+date(p),'#'+article.id)
    const meta=el('div','')
    meta.className='comment-meta'
    const author=el('strong',topic==='proposals/2'&&p.id===1?'Project discussion starter':'Community contribution')
    const avatar=el('span','')
    avatar.className='comment-avatar'
    avatar.setAttribute('aria-hidden','true')
    avatar.innerHTML='<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="8" r="3"/><path d="M5 21v-2a7 7 0 0 1 14 0v2"/></svg>'
    meta.append(avatar,author,permanent)
    if(topic==='proposals/2'&&p.id===1)meta.append(el('small','AI-assisted'))
    if(p.parent)meta.append(link('Reply to #'+p.parent,'#comment-'+p.parent))
    if(p.stance)meta.append(el('small',p.stance))
    article.append(meta)
    if(idea){
      article.append(el('h4',p.body.split('\n')[0]),link('Read draft and discuss →','/ideas/?id='+p.id))
    }else{
      article.append(el('p',p.body))
      if(p.stance==='Amendment'&&detail){
        const comparison=el('details','')
        comparison.append(el('summary','Compare with the original clause'))
        const clause=detail.querySelector('[data-clause]')
        if(clause)comparison.append(el('p',compareClauses(clause.textContent,p.body).join('\n')||'Identical wording.'))
        article.append(comparison)
      }
    }
    const actions=el('div','')
    actions.className='post-actions'
    actions.append(btn('Copy link',async e=>{
      const button=e.currentTarget
      try{await navigator.clipboard.writeText(permanent.href);button.textContent='Link copied'}catch{button.textContent=permanent.href}
    }))
    if(!idea&&enabled)actions.append(btn('Reply',()=>{
      const existing=article.querySelector(':scope > .inline-reply')
      if(existing){existing.querySelector('textarea').focus();return}
      const reply=el('form','')
      reply.className='inline-reply discussion-composer'
      const surface=el('div','')
      surface.className='composer-surface'
      const label=el('label','')
      label.className='composer-label'
      const input=Object.assign(el('textarea',''),{required:true,minLength:25,maxLength:1800,placeholder:'Write a reply…'})
      input.setAttribute('aria-label','Reply to comment '+p.id)
      label.append(input)
      const consent=Object.assign(el('input',''),{type:'checkbox',required:true})
      const agree=el('label',' I agree to automated screening and public display. I have left out personal information.')
      agree.className='discussion-consent'
      agree.prepend(consent)
      const toolbar=el('div','')
      toolbar.className='composer-toolbar'
      const cancel=btn('Cancel',()=>reply.remove())
      const send=Object.assign(el('button','Post reply'),{type:'submit',className:'btn',disabled:true})
      const feedback=el('p','')
      feedback.setAttribute('role','status')
      let busy=false
      const sync=()=>{
        input.style.height='auto'
        input.style.height=Math.min(240,Math.max(80,input.scrollHeight))+'px'
        send.disabled=busy||!consent.checked||input.value.trim().length<25||input.value.length>1800
        cancel.disabled=busy
      }
      toolbar.append(cancel,send)
      surface.append(label,agree,toolbar)
      reply.append(surface,feedback)
      article.append(reply)
      reply.addEventListener('input',sync)
      reply.addEventListener('change',sync)
      reply.onsubmit=async e=>{
        e.preventDefault()
        if(send.disabled)return
        busy=true;sync();feedback.textContent='Checking your reply…'
        try{
          const result=await api(postPath,{body:input.value.trim(),consent:consent.checked,parent:p.id,stance:'Comment'})
          feedback.textContent=result.state==='published'?'Reply published.':'Received for private review.'
          if(result.receipt)feedback.append(' Save your private receipt: ',el('code',result.receipt),' · ',link('Track submission','/track/'))
          surface.remove()
          document.dispatchEvent(new Event('posted'))
          if(result.state==='published'){
            try{const data=await api(postPath+'&id='+result.id);const child=data.posts.find(x=>x.id===result.id);if(child&&!feed.querySelector('#comment-'+child.id)){const node=entry(child);node.classList.add('thread-reply');article.after(node)}}catch{}
          }
        }catch(err){feedback.textContent=err.message;busy=false;sync()}
      }
      input.focus();sync()
    }))
    if(enabled)actions.append(btn('Report',async e=>{
      const button=e.currentTarget
      if(!confirm('Flag this contribution for private review?'))return
      try{await api(postPath,{report:p.id});button.textContent='Reported';button.disabled=true}catch(err){button.textContent=err.message}
    }))
    const actionIcons={'Copy link':'M10 13a4 4 0 0 0 6 0l4-4a4 4 0 0 0-6-6l-2 2M14 11a4 4 0 0 0-6 0l-4 4a4 4 0 0 0 6 6l2-2','Reply':'M9 5l-6 6 6 6M3 11h10a7 7 0 0 1 7 7','Report':'M5 21V3m0 1h14l-3 5 3 5H5'}
    for(const button of actions.querySelectorAll('button')){
      const d=actionIcons[button.textContent]
      if(!d)continue
      const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
      svg.setAttribute('viewBox','0 0 24 24')
      svg.setAttribute('aria-hidden','true')
      svg.setAttribute('fill','none')
      svg.setAttribute('stroke','currentColor')
      svg.setAttribute('stroke-width','1.8')
      const path=document.createElementNS(svg.namespaceURI,'path')
      path.setAttribute('d',d)
      svg.append(path)
      button.prepend(svg)
    }
    article.append(actions)
    return article
  }
  async function page(before=0){
    const data=await api(postPath+(before?'&before='+before:''))
    enabled=data.enabled
    if(!before){
      latest=data.posts[0]?.id||0
      feed.replaceChildren(el('h3',idea?'Recent citizen ideas':'Recent comments'))
      if(!data.posts.length)feed.append(el('p',idea?'Be the first to describe an issue affecting your community.':'What would you change in this draft? Start the discussion.'))
    }
    for(const post of data.posts)if(!feed.querySelector('#comment-'+post.id))feed.append(entry(post))
    if(!idea)for(const post of data.posts.filter(x=>x.parent)){
      const child=feed.querySelector('#comment-'+post.id),root=feed.querySelector('#comment-'+post.parent)
      if(child&&root&&child!==root){child.classList.add('thread-reply');root.after(child)}
    }
    if(data.more)feed.append(btn('Older entries',async e=>{
      const b=e.currentTarget
      b.disabled=true
      try{await page(data.posts.at(-1).id);b.remove()}catch{b.disabled=false;b.textContent='Retry loading older entries'}
    }))
  }
  async function jump(){
    const id=Number(location.hash.match(/^#comment-(\d+)$/)?.[1])
    if(id&&!$('#comment-'+id)){
      const p=(await api(postPath+'&id='+id)).posts[0]
      if(p)feed.append(entry(p))
    }
    if(id)$('#comment-'+id)?.scrollIntoView()
    else if(location.hash==='#ideas'||location.hash==='#discussion')$(location.hash)?.scrollIntoView()
  }
  try{
    if(detail){
      if(!Number.isSafeInteger(ideaId)||ideaId<1)throw Error()
      const p=(await api(path('ideas')+'&id='+ideaId)).posts[0]
      if(!p)throw Error()
      const [title,...sections]=p.body.split('\n\n')
      $('main h1').textContent=title
      document.title=title+' | Open Law India'
      const clause=el('p',p.draft||'No generated clause available.')
      clause.dataset.clause='1'
      detail.append(el('h2','Original suggestion'),el('p',sections.join('\n\n')||p.body),el('h2','Draft clause · Version 1'),clause,el('small','AI-assisted draft for discussion. Verify the wording and legal implications.'),el('h2','History'),el('p',date(p)+' · Submitted, screened and opened for discussion. Proposed amendments appear below.'))
      const checks=el('details','')
      checks.append(el('summary','Review the draft before relying on it'))
      for(const question of ['Which existing remedy or law applies, and where is the evidence of a gap?','Which level of government has authority? Would this conflict with existing laws or constitutional rights?','Who would implement and fund the change? How should misuse be prevented?'])checks.append(el('p',question))
      checks.append(link('Search the archive','/search/'),' · ',link('Check official law on India Code','https://www.indiacode.nic.in/'))
      detail.append(checks)
    }
    await page()
    status.textContent=enabled?'':'Posting is paused.'
  }catch{
    status.textContent='Discussion unavailable. Refresh or try again later.'
    if(detail)detail.append(link('Browse public ideas','/contribute/#ideas'))
    return
  }
  if(!idea){
    const draftTitle=$('main h1')
    if(detail)draftTitle.after(link('Jump to discussion','#discussion'),' · ',link('Permanent link',location.pathname+'?id='+ideaId))
  }
  const follow=btn('',()=>{
    if(following[topic])delete following[topic]
    else following[topic]={title:$('main h1').textContent,url:location.pathname+location.search,latest}
    save()
    if(following[topic]&&follow.getAttribute('aria-pressed')==='true')window.gtag?.('event','proposal_followed',{content_id:location.pathname})
  })
  follow.classList.add('follow-control')
  function save(){
    try{
      localStorage.setItem('oli-follow',JSON.stringify(following))
      follow.setAttribute('aria-pressed',String(!!following[topic]))
      follow.innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/></svg> '+(following[topic]?'Following':'Follow')
      follow.title=following[topic]?'Unfollow on this browser':'Follow on this browser'
    }catch{follow.textContent='Browser storage unavailable'}
  }
  if(following[topic])following[topic].latest=latest
  save()
  const bar=el('div','')
  bar.className='post-actions follow-bar'
  bar.append(follow)
  $('footer nav').append(link('Discussion RSS',endpoint+'/feed.xml?topic='+encodeURIComponent(topic)))
  const h=box.querySelector('h2')
  if(idea) feed.after(bar)
  else if(h){
    const header=el('div','')
    header.className='discussion-header'
    h.before(header)
    header.append(h,bar)
  }
  else box.prepend(bar)
  bar.append(el('small','Follow to see new comments on the proposals page, or use Discussion RSS in the footer.'))
  window.addEventListener('hashchange',()=>jump().catch(()=>{}))
  let refreshComposer=()=>{},posting=false
  if(enabled){
    const consent=$('#idea-consent')||Object.assign(el('input',''),{type:'checkbox',required:true})
    const submit=$('#idea-submit')||el('button','Post comment')
    if(!idea){
      const stance=el('select','')
      stance.name='stance'
      stance.setAttribute('aria-label','Contribution type')
      for(const t of ['Comment','Support','Oppose','Amendment'])stance.add(new Option(t,t))
      const label=el('label','Your comment or proposed amendment')
      label.append(Object.assign(el('textarea',''),{name:'comment',required:true,minLength:25,maxLength:1800}))
      const agree=el('label',' I agree to automated screening and public display. I have left out personal information.')
      agree.classList.add('discussion-consent')
      agree.prepend(consent)
      submit.className='btn'
      form.classList.add('discussion-composer')
      const textarea=label.querySelector('textarea')
      textarea.placeholder='Share your thoughts or suggest an amendment…'
      label.className='composer-label'
      label.firstChild.textContent=''
      textarea.setAttribute('aria-label','Your comment or proposed amendment')
      const composer=el('div','')
      composer.className='composer-surface'
      const toolbar=el('div','')
      toolbar.className='composer-toolbar'
      submit.textContent='Post'
      toolbar.append(stance,submit)
      composer.append(label,agree,toolbar)
      const guidance=el('p','Use 25–1,800 characters. Discuss the policy and cite reliable sources.')
      guidance.className='composer-guidance'
      form.append(replyLabel,composer,guidance)
      guidance.hidden=true
      refreshComposer=()=>{
        textarea.style.height='auto'
        textarea.style.height=Math.min(240,Math.max(80,textarea.scrollHeight))+'px'
        guidance.hidden=!textarea.value && document.activeElement!==textarea
        submit.disabled=posting||!consent.checked||textarea.value.trim().length<25||textarea.value.length>textarea.maxLength||(stance.value==='Amendment'&&!form.elements.clause?.value.trim())
      }
      form.addEventListener('input',refreshComposer)
      form.addEventListener('change',refreshComposer)
      textarea.addEventListener('focus',refreshComposer)
      textarea.addEventListener('blur',refreshComposer)
      const clause=Object.assign(el('input',''),{name:'clause',maxLength:100,placeholder:'e.g. 2 or 4(b)'})
      const row=el('label','Clause number or section title')
      row.append(clause)
      composer.insertBefore(row,toolbar)
      row.className='composer-clause'
      const sync=()=>{
        row.hidden=stance.value!=='Amendment'
        clause.required=!row.hidden
        label.querySelector('textarea').maxLength=row.hidden?1800:1680
        refreshComposer()
      }
      stance.onchange=sync
      sync()
      box.insertBefore(form,status)
      document.dispatchEvent(new Event('discussion-ready'))
    }
    const isIssue=idea?.dataset.issue==='true'
    const start=e=>{
      if(!e.target.matches('textarea,input[type=text],input[name=title]'))return
      window.gtag?.('event',idea?'idea_started':'comment_started',{content_id:location.pathname})
      form.removeEventListener('input',start)
    }
    form.addEventListener('input',start)
    form.onsubmit=async e=>{
      e.preventDefault()
      if(submit.disabled)return
      const data=new FormData(form),fields=(idea?['title','problem','change']:['comment']).map(k=>data.get(k).trim())
      if(isIssue){
        fields[0]='Public issue — '+fields[0]
        fields[2]='Suggested solution — '+(fields[2]||'No proposed solution. Explore existing remedies first.')
      }
      if(fields.some((v,i)=>v.length<(idea?(i?30:8):25))){status.textContent='Please add more detail to each field.';return}
      if(idea){
        $('#draft-status').textContent=''
        if(data.get('evidence')?.trim())fields[2]+='\nEvidence: '+data.get('evidence').trim()
        fields[1]=fields[1].replace(/\n{2,}/g,'\n')
      }else if(data.get('stance')==='Amendment'){
        if(!data.get('clause').trim()){status.textContent='Identify a clause to amend.';return}
        fields[0]='Clause '+data.get('clause').trim()+' — '+fields[0]
      }
      if(fields.join('\n\n').length>1800){status.textContent='Shorten the entry to 1,800 characters including evidence.';return}
      posting=true
      submit.disabled=true
      status.textContent='Checking your entry…'
      try{
        const result=await api(postPath,{body:fields.join('\n\n'),consent:consent.checked,parent,stance:data.get('stance')})
        const published=result.state==='published'
        status.textContent=published?'Published. ':'Received for private review.'
        if(published&&idea)status.append(link('View your draft and track discussion','/ideas/?id='+result.id))
        if(result.receipt){
          const code=el('code',result.receipt)
          const receiptBox=el('span','Save this private receipt to check your status later. ')
          receiptBox.className='receipt'
          receiptBox.append(code,btn('Copy receipt',async e=>{
            const button=e.currentTarget
            try{await navigator.clipboard.writeText(result.receipt);button.textContent='Receipt copied'}catch{button.textContent='Select and copy the code above'}
          }),' · ',link('Track a submission','/track/'))
          status.append(receiptBox)
        }
        if(published)window.gtag?.('event',idea?'idea_published':'comment_published',{content_id:location.pathname})
        form.reset();clearReply();status.scrollIntoView({block:'center'});form.querySelector('select')?.dispatchEvent(new Event('change'));document.dispatchEvent(new Event('posted'))
        window.gtag?.('event',idea?'idea_received':'comment_received',{moderation_state:result.state})
        if(!idea&&data.get('stance')==='Amendment')window.gtag?.('event','amendment_received',{content_id:location.pathname})
        await page().catch(()=>{})
      }catch(err){status.textContent=err.message}
      finally{posting=false;submit.disabled=false;refreshComposer()}
    }
    submit.disabled=false
    refreshComposer()
  }
  await jump().catch(()=>{})
})()
