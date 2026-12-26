const files={} // Standalone autocomplete Worker. Deploy with the demo on the same origin or set hintHost in the UI.
export default {
 async fetch(request){
 const u=new URL(request.url)
 if(request.method!=='GET'&&request.method!=='HEAD')return new Response('',{status:405})
 if(u.pathname==='/suggest'){
  const headers={'Cache-Control':'no-store','Access-Control-Allow-Origin':'*','Content-Type':'application/json; charset=utf-8'}
  const q=(u.searchParams.get('q')||'').trim()
  if(q.length<2||q.length>100||/https?:|@|\d{7}/i.test(q))return Response.json([],{headers})
  try{
   const upstream=await fetch('https://suggestqueries.google.com/complete/search?client=firefox&hl=en&gl=in&q='+encodeURIComponent(q),{signal:AbortSignal.timeout(6500),redirect:'error'})
   if(!upstream.ok)throw Error()
   const list=(await upstream.json())[1]
   return Response.json(list.filter(x=>typeof x==='string'&&x.length<=250).slice(0,8),{headers})
  }catch{return Response.json([],{headers,status:503})}
 }
 const path=u.pathname==='/'?'index.html':u.pathname.slice(1)
 if(!Object.hasOwn(files,path))return new Response('Not found',{status:404})
 const mime={js:'application/javascript',html:'text/html',json:'application/json',txt:'text/plain'}[path.split('.').pop()]
 return new Response(request.method==='HEAD'?null:files[path],{headers:{'Content-Type':mime+'; charset=utf-8','Cache-Control':'no-cache','X-Content-Type-Options':'nosniff'}})
 }}
