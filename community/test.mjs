import assert from 'node:assert/strict'
import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import api from './worker.mjs'
const db=new DatabaseSync(':memory:')
db.exec(readFileSync(new URL('schema.sql',import.meta.url),'utf8'))
const env={DB:{batch:async qs=>qs.map(q=>q.run()),prepare(s){const q=db.prepare(s);return {first:()=>q.get(),all:()=>({results:q.all()}),run:()=>({meta:q.run()}),bind:(...args)=>({
 first:()=>q.get(...args),run:()=>({meta:((r)=>({...r,last_row_id:r.lastInsertRowid}))(q.run(...args))}),all:()=>({results:q.all(...args)})})}}},
 AI:{run:async()=>({response:'PUBLISH'})},RATE_SECRET:'test'}
const request=(text,topic='ideas',extra={})=>{
 const body=text?JSON.stringify({body:text,consent:true,...extra}):undefined
 return api.fetch(new Request('https://example.org/posts?topic='+topic,{method:body?'POST':'GET',body,headers:{
 Origin:'https://openlawindia.org','Content-Type':'application/json','Content-Length':String(body?.length||0),'CF-Connecting-IP':'192.0.2.1'}}),env)
}
const test='Please provide accessible paper copies of bills.'
assert.equal((await request(test)).status,405)
const health=()=>api.fetch(new Request('https://example.org/health'),env)
assert.equal((await (await health()).json()).moderation,'review')
db.exec("UPDATE readiness SET state='pending'")
env.AI.run=async(_,v)=>({response:v.max_tokens===10?'PASS':v.max_tokens===260?"Libraries shall offer paper copies of bills.":v.messages[1].content.includes('miracle')?'HOLD':'PUBLISH'})
assert.equal((await (await health()).json()).moderation,'passed')
db.exec("UPDATE readiness SET state='on' WHERE state='passed'")
assert.equal((await request(test,'private')).status,404)
const live=await (await request(test)).json();assert.equal(live.state,'published')
assert.equal((await request(test)).status,409)
assert.equal((await (await request(test+' me@example.org')).json()).state,'held')
env.AI.run=async()=>({response:'unsure'})
assert.equal((await (await request(test+' in every state')).json()).state,'held')
assert.equal((await request(test)).status,429)
assert.equal((await (await request()).json()).posts.length,1)
assert.equal((await (await request(null,'proposals/2')).json()).posts.length,0)
db.exec('DELETE FROM limits')
env.AI.run=async()=>({response:'PUBLISH'})
assert.match((await (await request()).json()).posts[0].draft,/Libraries/)
const thread='idea/1'
assert.equal((await (await request(test+' https://sansad.in/ls/legislation/bills',thread)).json()).state,'published')
const id=(await (await request(null,thread)).json()).posts[0].id
assert.equal((await request(test+' Add language options.',thread,{parent:id,stance:'Amendment'})).status,201)
assert.equal((await (await request(null,thread)).json()).posts[0].parent,id)
assert.equal((await request('flag',thread,{report:id})).status,200)
assert.equal((await (await api.fetch(new Request('https://example.org/summary'),env)).json()).queue.pending,3)
assert.equal((await (await request(test+' https://example.com',thread)).json()).state,'held')
assert.ok(!(await (await api.fetch(new Request('https://example.org/feed.xml?topic=idea/1'),env)).text()).includes('example.com'))
const lookup=receipt=>api.fetch(new Request('https://example.org/track',{method:'POST',headers:{Origin:'https://openlawindia.org','Content-Type':'application/json'},body:JSON.stringify({receipt})}),env)
assert.equal((await (await lookup(live.receipt)).json()).state,'published')
assert.equal((await lookup('2.'+live.receipt.split('.')[1])).status,404)
db.exec('DELETE FROM limits')
const held=await (await request('Please address this matter privately me@example.org')).json()
assert.deepEqual(await (await lookup(held.receipt)).json(),{state:'under_review'})
assert.equal((await (await api.fetch(new Request('https://example.org/qualified'),env)).json()).drafts.length,0)
db.exec("UPDATE posts SET created=unixepoch()-90000,body=body||' https://sansad.in/ls/legislation/bills' WHERE id=1; UPDATE reports SET resolved=1")
await request('A public library should also publish print instructions in accessible local languages.',thread,{stance:'Amendment'})
const qualified=await (await api.fetch(new Request('https://example.org/qualified'),env)).json()
assert.equal(qualified.drafts[0].id,1)
assert.equal(qualified.drafts[0].versions.length,2)

db.exec('DROP TABLE votes')
const vote=(choice,token='a'.repeat(32),topic='proposals/2',origin='https://openlawindia.org')=>{
 const body=JSON.stringify({token,choice})
 return api.fetch(new Request('https://example.org/votes?topic='+topic,{method:'POST',headers:{Origin:origin,'Content-Type':'application/json','Content-Length':String(body.length),'CF-Connecting-IP':'192.0.2.9'},body}),env)
}
const totals=async(...args)=>(await vote(...args)).json()
assert.equal((await vote(1,undefined,undefined,'https://example.com')).status,403)
assert.equal((await vote(2)).status,400)
assert.equal((await vote(1,'bad')).status,400)
assert.equal((await vote(1,undefined,'ideas')).status,404)
const before=await totals()
assert.equal(before.mine,0)
await vote(1)
assert.deepEqual(await totals(1),{...before,mine:1,up:1})
assert.equal((await totals(undefined,undefined,'proposals/new-2')).mine,0)
assert.equal((await totals(1,'b'.repeat(32))).up,2)
assert.deepEqual(await totals(-1),{...before,mine:-1,up:1,down:1})
assert.equal((await totals()).mine,-1)
assert.deepEqual(await totals(0),{...before,up:1})
db.exec("UPDATE limits SET hits=60 WHERE bucket LIKE 'vote-%'")
assert.equal((await vote(1)).status,429)
assert.equal((await totals()).mine,0)
