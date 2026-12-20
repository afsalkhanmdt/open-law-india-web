import assert from 'node:assert/strict'
import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import api from './worker.mjs'
const db=new DatabaseSync(':memory:')
db.exec(readFileSync(new URL('schema.sql',import.meta.url),'utf8'))
const env={DB:{prepare(s){const q=db.prepare(s);return {run:()=>q.run(),bind:(...args)=>({
 first:()=>q.get(...args),run:()=>({meta:q.run(...args)}),all:()=>({results:q.all(...args)})})}}},
 AI:{run:async()=>({response:'PUBLISH'})},RATE_SECRET:'test'}
const request=(text,topic='ideas')=>{
 const body=text?JSON.stringify({body:text,consent:true}):undefined
 return api.fetch(new Request('https://example.org/posts?topic='+topic,{method:body?'POST':'GET',body,headers:{
 Origin:'https://openlawindia.org','Content-Type':'application/json','Content-Length':String(body?.length||0),'CF-Connecting-IP':'192.0.2.1'}}),env)
}
const test='Please provide accessible paper copies of bills.'
assert.equal((await request(test)).status,405)
env.POSTING='on'
assert.equal((await request(test,'private')).status,404)
assert.equal((await (await request(test)).json()).state,'published')
assert.equal((await request(test)).status,409)
assert.equal((await (await request(test+' me@example.org')).json()).state,'held')
env.AI.run=async()=>({response:'unsure'})
assert.equal((await (await request(test+' in every state')).json()).state,'held')
assert.equal((await request(test)).status,429)
assert.equal((await (await request()).json()).posts.length,1)
assert.equal((await (await request(null,'proposals/2')).json()).posts.length,0)
