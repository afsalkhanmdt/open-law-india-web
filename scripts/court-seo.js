function courtCaseName(original,field){
 const validParty=v=>v&&v.length<=160&&/[a-z]{2}/i.test(v)&&!/[=:]{2,}|^(?:page|case no|coram|date|appearance|in the high court|for approval)/i.test(v);
 const partyLines=original.trim().split('\n').slice(0,100).map(v=>v.trim()).filter(Boolean);
 let caseName=field('case_name');
 if(!caseName){
 for(let i=1;i<partyLines.length-1;i++){
 if(!/^(?:versus|vesus|vs\.?|v\.)$/i.test(partyLines[i]))continue;
 const left=partyLines[i-1],right=partyLines[i+1];
 if(validParty(left)&&validParty(right)&&/^[-=_]{5,}$/.test(partyLines[i-2]||'')&&/^[-=_]{5,}$/.test(partyLines[i+2]||'')){caseName=left+' vs. '+right;break}
 }
 }
 if(!caseName){
 for(let i=1;i<partyLines.length-1;i++){
 if(!/^(?:vs\.?|versus)$/i.test(partyLines[i]))continue;
 const left=partyLines[i-1],right=partyLines[i+1];
 if(validParty(left)&&validParty(right)&&/^[-=_\s]{5,}$/.test(partyLines[i+2]||'')&&/^(?:CIVIL APPLICATION|FIRST APPEAL|CASE NO|WRIT PETITION)/i.test(partyLines[i-2]||'')){caseName=left+' vs. '+right;break}
 }
 }
 if(!caseName){
 const petitioner=partyLines.find(v=>/\.{3,}\s*(?:petitioners?|appellants?)$/i.test(v));
 const respondent=partyLines.find(v=>/\.{3,}\s*respondents?$/i.test(v));
 const left=petitioner?.replace(/\.{3,}\s*(?:petitioners?|appellants?)$/i,'').trim(),right=respondent?.replace(/\.{3,}\s*respondents?$/i,'').trim();
 if(validParty(left)&&validParty(right))caseName=left+' vs. '+right;
 }
 return caseName;
}
function courtSeo(id,field,topic='',summary='',original=''){
  const clean=v=>String(v||'').replace(/\s+/g,' ').trim();
  const value=k=>{const v=clean(field(k));return /[a-z0-9]/i.test(v)&&!/^(?:null|unknown|n\/a|none|undefined|-)$/i.test(v)?v:''};
  const bench=id.split('/')[1]||'';
  const court=value('court')||(id.startsWith('supreme-court/')?'Supreme Court of India':bench.replace(/-/g,' ').replace(/\b\w/g,c=>c.toUpperCase())+' High Court');
  const record=value('cnr')||id.split('/').pop().toUpperCase();
  const number=value('case_no').replace(/^\/+/,''), neutral=value('neutral_citation');
  const refs=[...new Set([number,neutral].filter(Boolean))];
  const reference=refs.join(' · ')||record;
  const date=value('decided');
  const caseTitle=clean(topic)||courtCaseName(original,value);
  // Keep verified case references and court visible even if a case name is long.
  const name=[reference,court+' order',caseTitle&& !refs.includes(caseTitle)&&caseTitle!==reference?caseTitle:'',date].filter(Boolean).join(' · ');
  const intro=[court,reference,date].filter(Boolean).join(', ');
  const desc=clean(summary)?intro+'. '+clean(summary):'Read the full archived court order: '+intro+'. '+(record!==reference?'Record '+record+'. ':'')+'View the original source.';
  const description=desc.length<=230?desc:desc.slice(0,230).replace(/\s+\S*$/,'')+'…';
  return {court,reference,record,date,caseTitle,name,description,title:name+' | Open Law India'};
}
