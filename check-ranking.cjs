const assert=require('node:assert/strict'),fs=require('node:fs')
global.window=global
require('./demo/token.js')
for(const path of ['index.html','demo/index.html']){
 const app=fs.readFileSync(path,'utf8')
 const {webResult,topicTerms}=new Function(app.slice(app.indexOf('function webResult'),app.indexOf('function listWeb'))+';return {webResult,topicTerms}')()
 const doc=(title,full)=>({title,url:'https://example.org/'+encodeURIComponent(title),text:full.slice(0,400),full})
 const footer='\nThe archive contains published research, exhibition guides, and information about the museum collections.'.repeat(36)
 const trials=[
  ['Which port does the Atlas server normally use?', 'Atlas server', 'The Atlas server uses TCP port 7890 for client connections.', '7890'],
  ['When was the Harbor Museum founded?', 'Harbor Museum', 'The Harbor Museum was founded in 1932 by local historians.', '1932'],
  ['Where is the Silver Observatory located?', 'Silver Observatory', 'The Silver Observatory is located in Port Aurora.', 'Port Aurora']
 ]
 for(const [q,title,s,key] of trials){
  const hits=[doc('Glossary',q+'\nPlease sign in to access this page.'+footer),doc(title,s+footer)]
  const r=webResult(q,hits)
  assert.ok(r.passage.includes(key),q)
  assert.ok(r.chosen.full.includes(r.passage))
  assert.equal(r.total,countTokens(r.chosen.full))
  assert.equal(r.count,countTokens(JSON.stringify([r.url,r.passage])))
  assert.ok(r.count*10<=3*r.total)
 }
 assert.equal(webResult('What is the height of Mount Indigo?',[doc('Archives',footer)]),null)
 assert.deepEqual(topicTerms('What is the official currency of Luminara?'),['currency','Luminara'])
 console.log(path,'OK')
}

// Exercise browser provider parsing without sending a query outside the test.
async function testOpenSearch(){
 const app=fs.readFileSync('demo/index.html','utf8')
 let calls=0
 const fetch=async(url,opts)=>{
  assert.equal(new URL(url).searchParams.get('s'),'sun & moon')
  assert.equal(opts.credentials,'omit')
  calls++
  if(calls===2)return {ok:false,status:429,headers:new Headers({'Retry-After':'90'})}
  return {ok:true,json:async()=>['https://example.org/a','https://example.org/a','javascript:void(0)','http://example.org','https://u@example.org/'].map(url=>({url,title:[{value:'Sky'}],extract:[{value:'Solar '},{value:'system'}]}))}
 }
 const search=new Function('fetch','let nextOpen=0;'+app.slice(app.indexOf('async function openSearch'),app.indexOf('async function wikiCandidates'))+';return openSearch')(fetch)
 const results=await search('sun & moon')
 assert.equal(results.length,1)
 assert.equal(results[0].text,'Solar system')
 assert.deepEqual(await search('sun & moon'),[])
 assert.deepEqual(await search('sun & moon'),[])
 assert.equal(calls,2)
 console.log('Mwmbl parser and backoff OK')
}
testOpenSearch().catch(e=>{console.error(e);process.exitCode=1})

for(const path of ['index.html','demo/index.html']){
 const app=fs.readFileSync(path,'utf8')
 const rank=new Function(app.slice(app.indexOf('function latentScores'),app.indexOf('function oneExcerpt'))+';return latentScores')()
 const rows=['A playwright authored the drama.','The castle was built in the north.','A storm hit the coast.','', 'A pianist composed a concerto.']
 const scores=rank('Who wrote the drama?',rows)
 assert.ok(scores.every(Number.isFinite))
 assert.equal(scores.indexOf(Math.max(...scores)),0)
 assert.deepEqual(rank('Who wrote the drama?',rows),scores)
 assert.deepEqual(rank('unknown',[]),[])
 assert.ok(rank('Who created it?',['invented','sunrise'])[0]>rank('Who created it?',['invented','sunrise'])[1])
 console.log(path,'semantic ranking passed')
}
