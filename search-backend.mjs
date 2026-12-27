let stackPause=0
async function queryAPI(u){
 const headers={'Content-Type':'application/json','Cache-Control':'no-store','Access-Control-Allow-Origin':'https://refurbishedphones001-tech.github.io'}
 const q=(u.searchParams.get('q')||'').trim()
 const reply=(body,status=200)=>Response.json(body,{headers,status})
 if(q.length<2||q.length>260||/[\x00-\x1f|]/.test(q))return reply({error:'Invalid query'},400)
 const diagnostics={}
 async function api(name,url){
  try{
   const r=await fetch(url,{redirect:'error',signal:AbortSignal.timeout(6700),headers:{'User-Agent':'SliceSearch/5.0 (https://refurbishedphones001-tech.github.io/SliceSearch-Demo/)',Accept:'application/json'}})
   diagnostics[name]=r.status
   if(r.ok)return await r.json()
  }catch{diagnostics[name]='unavailable'}
  return {}
 }
 const terms=q.match(/[\p{L}\d]+(?:[.'-][\p{L}\d]+)*/gu)||[]
 const skip=new Set('a an the for to how when who whose which where what in of is on by from with as at this it did does do was were are its has had many any much would you i my can country city called known year first main official used named located please me tell give'.split(' '))
 const keys=terms.filter(w=>!skip.has(w.toLowerCase()))
 const entity=keys.filter(w=>/^[A-Z]/.test(w)&&w!=='SI').join(' ')
 const compact=keys.join(' ')||q
 const wiki=(name,args)=>api(name,'https://en.wikipedia.org/w/api.php?'+new URLSearchParams({action:'query',format:'json',formatversion:2,...args}))
 const search=wiki('search',{list:'search',srsearch:compact,srlimit:5})
 const general=api('mwmbl','https://api.mwmbl.org/search/?'+new URLSearchParams({s:q}))
 const code=/\b(python|programming|java|javascript|css|html|git|linux|sql|command|function|array|npm|react|code|docker|c\+\+)\b/i.test(q)
 const stack=code&&Date.now()>stackPause?api('stack','https://api.stackexchange.com/2.3/search/advanced?'+new URLSearchParams({site:'stackoverflow',q,sort:'relevance',accepted:'True',pagesize:2,filter:'withbody'})):null
 const results=await search
 const titles=[...new Set([entity,compact,...(results.query?.search||[]).map(t=>t.title)].filter(t=>t&&t.length<100))].slice(0,6)
 const pages=await Promise.all(titles.map((title,i)=>wiki('page'+i,{titles:title,prop:'extracts',redirects:1,explaintext:1})))
 const hits=[]
 for(const data of pages){
  const p=data.query?.pages?.[0]
  if(!p?.extract||p.extract.length>250000||/may (also )?refer to:/i.test(p.extract.slice(0,170))||hits.some(h=>h.title===p.title))continue
  hits.push({title:p.title,full:p.extract,url:'https://en.wikipedia.org/wiki/'+encodeURIComponent(p.title.replaceAll(' ','_')),wiki:true,via:'Wikimedia',focused:p.title.toLowerCase()===entity.toLowerCase()})
  if(hits.length===4)break
 }
 const so=await stack
 if(so?.backoff)stackPause=Date.now()+so.backoff*1000
 const plain=s=>s.replace(/<[^>]*>/g,' ').replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&').replace(/\s+/g,' ').trim()
 if(so?.items?.length){
  const ids=so.items.map(x=>x.accepted_answer_id).filter(Number.isSafeInteger)
  if(ids.length&&!so.backoff){
   const ans=await api('answers','https://api.stackexchange.com/2.3/answers/'+ids.join(';')+'?site=stackoverflow&filter=withbody')
   for(const a of ans.items||[]){
    const post=so.items.find(x=>x.accepted_answer_id===a.answer_id)
    if(post&&a.body)hits.push({title:plain(post.title)+' · '+plain(a.owner?.display_name||'Stack Overflow'),url:'https://stackoverflow.com/a/'+a.answer_id,full:plain(a.body),via:'Stack Overflow answer'})
   }
  }
 }
 const web=await general
 for(const h of Array.isArray(web)?web.slice(0,5):[]){
  if(!/^https:\/\//.test(h.url)||!Array.isArray(h.extract)||!Array.isArray(h.title))continue
  hits.push({title:h.title.map(x=>x.value).join('').slice(0,225),url:h.url,text:h.extract.map(x=>x.value).join('').slice(0,1500),via:'Mwmbl'})
 }
 return reply({version:5,hits,diagnostics},hits.length?200:503)
}

// Standalone Worker adapter. The hosted site mounts queryAPI next to /suggest.
export default {
 async fetch(request){
  const u=new URL(request.url)
  if(request.method!=='GET')return new Response('',{status:405})
  if(u.pathname!=='/v5/search')return new Response('',{status:404})
  return queryAPI(u)
 }
}
