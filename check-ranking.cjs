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
