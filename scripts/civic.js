(()=>{
  const $=s=>document.querySelector(s), all=s=>[...document.querySelectorAll(s)]
  const path=location.pathname
  const locale=document.documentElement.lang||'en'
  const messages={en:{bookmarked:'Bookmarked on this browser. Find it under More.',removed:'Bookmark removed.',unavailable:'Storage unavailable.'}}
  const strings=messages[locale]||messages.en
  const track=(name,params={})=>window.gtag?.('event',name,{content_id:path,...params})
  function read(key,fallback){
    try{return JSON.parse(localStorage.getItem(key))??fallback}catch{return fallback}
  }
  function write(key,value){
    try{localStorage.setItem(key,JSON.stringify(value));return true}catch{return false}
  }
  const current=path.startsWith('/bills/')?'/recent/':path.startsWith('/ideas/')?'/proposals/':path.startsWith('/reader/')?'/laws/':path
  const active=all('.primary a').find(a=>a.pathname===current||a.pathname!=='/'&&current.startsWith(a.pathname))
  ;(active||$('#more-nav')).setAttribute('aria-current','page')
  const saved=read('oli-saved',{})
  const bookmark=$('#bookmark')
  if(bookmark){
    bookmark.setAttribute('aria-pressed',String(!!saved[path]))
    bookmark.onclick=()=>{
      if(saved[path])delete saved[path]
      else saved[path]=$('main h1').textContent
      if(!write('oli-saved',saved)){$('#feedback').textContent=strings.unavailable;return}
      bookmark.setAttribute('aria-pressed',String(!!saved[path]))
      $('#feedback').textContent=saved[path]?strings.bookmarked:strings.removed
      if(saved[path])track('bookmark_added')
    }
  }
  if($('#saved')){
    $('#saved').innerHTML='<h2>Bookmarks on this browser</h2>'
    for(const [href,title] of Object.entries(saved)){
      if(/^\/(laws|bills|proposals)\//.test(href))$('#saved').append(Object.assign(document.createElement('a'),{href,textContent:title}))
    }
    if(!Object.keys(saved).length)$('#saved').append('Use the bookmark icon on any proposal or law to save it here.')
  }
  const state=$('#state')
  if(state){
    const entries=all('.timeline article'),buttons=all('#filters button')
    const states=[...new Set(entries.map(x=>x.dataset.region))].filter(x=>!['Central','Citizen proposal'].includes(x)).sort()
    for(const name of states)state.add(new Option(name,name))
    const last=read('oli-state','')
    if(states.includes(last))state.value=last
    let filter=0,limit=10
    function refresh(){
      state.hidden=filter!==2
      buttons.forEach((button,i)=>button.setAttribute('aria-pressed',String(i===filter)))
      let count=0
      for(const item of entries){
        const match=!filter||item.dataset.region===['','Central',state.value,'Citizen proposal'][filter]
        item.hidden=!match||++count>limit
      }
      $('#load').hidden=count<=limit
      $('#feed-status').textContent=count?'Showing '+Math.min(limit,count)+' of '+count:'Choose a state with available records.'
    }
    buttons.forEach((b,i)=>b.onclick=()=>{filter=i;limit=10;refresh();if(i===2)state.focus()})
    state.onchange=()=>{write('oli-state',state.value);limit=10;refresh()}
    $('#load').onclick=()=>{limit+=10;refresh()}
    refresh()
  }
  const idea=$('#idea')
  if(idea){
    const problem=idea.elements.problem.parentElement,change=idea.elements.change.parentElement
    change.firstChild.textContent='What should change?'+(idea.dataset.issue?' (optional)':'')
    const evidence=document.createElement('label')
    evidence.innerHTML='Add evidence (optional)<textarea maxlength="300" name="evidence" placeholder="Link to a report or official source"></textarea>'
    change.after(evidence)
    const steps=[[idea.elements.title.parentElement,problem],[change],[evidence],[]]
    const labels=['Describe a problem','Suggest a solution','Add evidence','Submit for discussion']
    const review=[...idea.children].filter(el=>!steps.flat().includes(el))
    const preview=document.createElement('p')
    preview.style.whiteSpace='pre-wrap'
    review[0].before(preview)
    steps[3]=[preview,...review]
    const heading=idea.parentElement.querySelector('h2')
    heading.tabIndex=-1
    const back=Object.assign(document.createElement('button'),{type:'button',textContent:'Back'})
    const next=Object.assign(document.createElement('button'),{type:'button',textContent:'Continue',className:'btn'})
    const actions=document.createElement('div')
    actions.className='actions'
    actions.append(back,next)
    idea.append(actions)
    let step=0
    function show(n,focus=true){
      step=n
      heading.textContent=(step+1)+' of 4 · '+labels[step]
      steps.forEach((group,i)=>group.forEach(el=>el.hidden=i!==step))
      const related=idea.querySelector('.related')
      if(related)related.hidden=step!==0
      back.hidden=!step;next.hidden=step===3
      preview.textContent=['title','problem','change','evidence'].map(k=>idea.elements[k].value.trim()).filter(Boolean).join('\n\n')
      if(focus){heading.focus();heading.scrollIntoView({block:'start'});track('submission_step',{step:step+1})}
    }
    next.onclick=()=>{
      for(const row of steps[step]){
        const field=row.querySelector('input,textarea')
        field.setCustomValidity(field.required&&field.value.trim().length<field.minLength?'Enter at least '+field.minLength+' characters.':'')
        if(!field.reportValidity())return
      }
      show(step+1)
    }
    back.onclick=()=>show(step-1)
    idea.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.name==='title'){e.preventDefault();next.click()}})
    idea.addEventListener('submit',e=>{if(step!==3){e.preventDefault();e.stopImmediatePropagation()}},true)
    document.addEventListener('posted',()=>show(0,false))
    show(0,false)
  }
  const archive=$('.paper')?.closest('details')
  if(archive&&location.hash.match(/^#(doc-|note-)/))archive.open=true
  const draft=$('#draft')
  if($('#matches')){
    for(const link of all('.topics a')){
      if(link.search===location.search)link.setAttribute('aria-current','page')
    }
  }
  if($('#discussion')){
    document.addEventListener('discussion-ready',()=>{
      const box=$('#discussion')
      const help=box.querySelector('h2+p')||box.querySelector('p')
      if(help)help.textContent='Choose a position or write a comment. Your contribution will be screened before publication.'
    })
  }
  if(draft){
    const reveal=()=>{if(location.hash.startsWith('#doc-'))draft.open=true}
    reveal();addEventListener('hashchange',reveal)
    draft.ontoggle=()=>{if(draft.open)track('draft_opened')}
    for(const heading of all('#draft h4[id]')){
      const number=heading.textContent.match(/^\d+/)?.[0]
      if(!number)continue
      const amend=document.createElement('button')
      amend.textContent='Amend clause '+number
      amend.dataset.stance='Amendment'
      amend.dataset.number=number
      heading.after(amend)
    }
    function choose(button){
      const stance=$('#discussion select')
      if(!stance)return
      stance.value=button.dataset.stance
      stance.dispatchEvent(new Event('change'))
      const clause=$('#discussion input[name=clause]')
      if(button.dataset.number)clause.value=button.dataset.number
      ;(clause.required&&!clause.value?clause:$('#discussion textarea')).focus({preventScroll:true})
    }
    for(const button of all('[data-stance]'))button.onclick=()=>{
      location.hash='discussion'
      $('#discussion').scrollIntoView()
      if($('#discussion select'))choose(button)
      else document.addEventListener('discussion-ready',()=>choose(button),{once:true})
      track('opinion_started')
    }
    for(const a of all('a[href="#discussion"]'))a.onclick=()=>track('discussion_join')
  }
  // Count only published positions. Never infer a vote from a button click.
  async function counts(){
    await Promise.all(all('[data-count]').map(async node=>{
      const topic=node.dataset.count
      try{
        const r=await fetch('https://openlawindia-community.afsalkhanmdt.workers.dev/posts?topic='+encodeURIComponent(topic))
        if(!r.ok)throw Error()
        const {posts,more}=await r.json()
        const n=s=>posts.filter(p=>p.stance===s).length
        const label=n('Support')+' support · '+n('Oppose')+' oppose · '+posts.length+' comment'+(posts.length===1?'':'s')
        node.textContent=(more?'Latest 50 · ':'')+label
      }catch{node.textContent='Discussion counts unavailable'}
    }))
  }
  counts()
  document.addEventListener('posted',counts)
})()
