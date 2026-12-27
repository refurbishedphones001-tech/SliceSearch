import api from './search-backend.mjs'
import assert from 'node:assert/strict'
const request=(q,method='GET')=>api.fetch(new Request('https://example.org/v5/search?q='+encodeURIComponent(q),{method}))
assert.equal((await request('')).status,400)
assert.equal((await request('a'.repeat(261))).status,400)
assert.equal((await request('ab','POST')).status,405)
const original=globalThis.fetch
try {
 globalThis.fetch=async url=>{
  const u=new URL(url)
  if(u.hostname==='api.mwmbl.org')return Response.json([{title:[{value:'Doc'}],extract:[{value:'Summary'}],url:'https://example.org'}])
  if(u.hostname==='api.stackexchange.com')return Response.json({items:u.pathname.includes('/answers/')?[{answer_id:123,body:'<b>Use a test.</b>'}]:[{accepted_answer_id:123,title:'Testing'}]})
  assert.equal(u.hostname,'en.wikipedia.org')
  return Response.json({query:{pages:[{title:'Test',extract:'Test document'}]}})
 }
 const r=await request('Python test')
 assert.equal(r.status,200)
 assert.equal(r.headers.get('access-control-allow-origin'),'https://refurbishedphones001-tech.github.io')
 const data=await r.json()
 assert.deepEqual(data.hits.map(x=>x.via),['Wikimedia','Stack Overflow answer','Mwmbl'])
 assert.equal(data.hits[1].full,'Use a test.')
 globalThis.fetch=async()=>{throw Error('offline')}
 assert.equal((await request('Test')).status,503)
}finally{globalThis.fetch=original}
console.log('Backend validation, provider merging and outage handling passed')
