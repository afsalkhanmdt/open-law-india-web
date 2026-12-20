;(()=>{
  const $=s=>document.querySelector(s)
  const track=(name,extra={})=>window.gtag?.('event',name,{content_id:location.pathname,...extra})
  const toggle=$('#toggle-measurement')
  if(toggle){
    const show=()=>{
      const off=localStorage.getItem('oli-exclude')==='1'
      $('#measurement-status').textContent=off?'This browser is excluded from analytics.':'Analytics enabled for ordinary browsing.'
      toggle.textContent=off?'Include this browser':'Exclude this browser'
    }
    try{
      show()
      toggle.onclick=()=>{localStorage.setItem('oli-exclude',localStorage.getItem('oli-exclude')==='1'?'0':'1');show()}
    }catch{$('#measurement-status').textContent='Browser storage is unavailable.';toggle.disabled=true}
  }
  const form=$('#track-form')
  if(form){
    const out=$('#track-result'),submit=form.querySelector('button')
    form.onsubmit=async e=>{
      e.preventDefault()
      const receipt=$('#receipt').value.trim()
      if(!/^[1-9]\d{0,12}\.[a-f0-9]{64}$/.test(receipt)){out.textContent='Enter the whole private receipt, including its number.';return}
      submit.disabled=true
      out.textContent='Checking status…'
      try{
        const response=await fetch('https://openlawindia-community.afsalkhanmdt.workers.dev/track',{method:'POST',cache:'no-store',referrerPolicy:'no-referrer',headers:{'Content-Type':'application/json'},body:JSON.stringify({receipt})})
        if(response.status===404){out.textContent='Receipt not recognised.';return}
        if(!response.ok)throw Error()
        const result=await response.json()
        out.textContent=({published:'Published. ',under_review:'Awaiting private review.',not_published:'Closed without publication or removed.'})[result.state]||'Status unavailable.'
        if(result.state==='published'){
          const t=result.topic,detail=t.startsWith('idea/')
          const url=t==='ideas'?'/ideas/?id='+result.id:detail?'/ideas/?id='+Number(t.slice(5)):Object.keys(proposalTopics).find(k=>proposalTopics[k]===t)
          if(url)out.append(Object.assign(document.createElement('a'),{href:url+(t==='ideas'?'':'#comment-'+result.id),textContent:'View contribution'}))
        }
        form.reset()
      }catch{out.textContent='Could not reach the service. Keep your receipt and retry.'}
      finally{submit.disabled=false}
    }
    submit.disabled=false
  }
  const article=$('main .paper')
  if(location.pathname.startsWith('/proposals/')&&article){
    track('proposal_view')
    let last=0,started=false,read=false
    function scroll(){
      const b=article.getBoundingClientRect()
      if(b.height>0&&b.top>=0&&b.top<innerHeight)started=true
      if(started&&!read&&b.top<last&&b.top+b.height*.75<=innerHeight&&b.bottom>0){
        read=true;track('proposal_read_75');removeEventListener('scroll',scroll)
      }
      last=b.top
    }
    addEventListener('scroll',scroll,{passive:true});scroll()
  }
  const discussion=$('#discussion')
  if(discussion&&'IntersectionObserver' in window){
    const io=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)){track('discussion_view');io.disconnect()}})
    io.observe(discussion)
  }
  document.addEventListener('click',async e=>{
    const a=e.target.closest('a')
    if(!a)return
    if(a.matches('.paper .reference')&&a.origin!==location.origin)track('source_opened')
    if(a.matches('.permalink')){
      try{await navigator.clipboard.writeText(a.href);a.textContent='Link copied';setTimeout(()=>a.textContent='#',1800)}catch{}
    }
  })
  const input=$('input[name="title"]')
  if(input){
    const related=document.createElement('div')
    related.className='related'
    related.setAttribute('aria-live','polite')
    input.parentElement.after(related)
    let timer,records
    input.addEventListener('input',()=>{
      clearTimeout(timer)
      related.replaceChildren()
      const keywords=input.value.toLowerCase().match(/[a-z]{4,}/g)?.filter(x=>!['with','from','should','under','this','that','india','indian','rights','need','must'].includes(x))
      if(!keywords?.length)return
      timer=setTimeout(async()=>{
        try{
          records??=await fetch('/catalog.json').then(r=>r.json())
          const matches=records.map(x=>[x,keywords.filter(k=>(x.title+' '+x.summary).toLowerCase().includes(k)).length]).filter(x=>x[1]).sort((a,b)=>b[1]-a[1]).slice(0,3)
          related.textContent=matches.length?'Possible matches to check before submitting':'No title match in this archive. Existing remedies may still apply.'
          for(const [item] of matches)related.append(Object.assign(document.createElement('a'),{href:item.url,textContent:item.type+' · '+item.title,target:'_blank',rel:'noopener noreferrer'}))
        }catch{related.textContent='Archive lookup unavailable. Check India Code before relying on a proposed change.'}
      },350)
    })
  }
})()
