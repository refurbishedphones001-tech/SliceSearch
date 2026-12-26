from functools import lru_cache
from threading import Lock
from urllib.parse import urlencode,quote
from urllib.request import Request,urlopen
import json,re,sqlite3
from contextlib import closing
from fastapi import HTTPException
from pydantic import BaseModel,Field

def wiki(query):
    params=dict(action='query',generator='search',gsrsearch=query,gsrlimit=3,prop='extracts',exintro=1,explaintext=1,format='json',origin='*')
    req=Request('https://en.wikipedia.org/w/api.php?'+urlencode(params),headers={'User-Agent':'SliceSearch/0.2 (educational search demo)'})
    with urlopen(req,timeout=15) as r:
        pages=json.load(r).get('query',{}).get('pages',{})
    return [('https://en.wikipedia.org/wiki/'+quote(p['title'].replace(' ','_')),p['title'],p['extract']) for p in sorted(pages.values(),key=lambda p:p['index']) if p.get('extract','').strip()]

class Claim(BaseModel):
    url:str
    claim:str=Field(min_length=1,max_length=2000)

lock=Lock()
@lru_cache(1)
def model():
    from fastembed import TextEmbedding
    return TextEmbedding("sentence-transformers/all-MiniLM-L6-v2",threads=2)
@lru_cache(4)
def encode(lines):
    import numpy as np
    return np.stack(list(model().embed(lines)))

def setup(api,dbpath,index,page,open_slice,tokens):
    @api.get('/web')
    def web(query:str):
        try: docs=wiki(query[:250])
        except Exception as e: raise HTTPException(502,'Wikipedia unavailable') from e
        for doc in docs:index(*doc)
        return [doc[0] for doc in docs]

    @api.post('/verify')
    def verify(req:Claim):
        page(req.url)
        with closing(sqlite3.connect(dbpath())) as c:
            row=c.execute('select id from parts where url=? and passage=?',(req.url,req.claim.strip())).fetchone()
        return {'matched':bool(row),'evidence':open_slice(req.url,row[0]) if row else None}

    @api.get('/semantic')
    def semantic(query:str,url:str=''):
        with closing(sqlite3.connect(dbpath())) as c:
            rows=c.execute('select url,id,passage from parts where (?="" or url=?) order by rowid desc limit 256',(url,url)).fetchall()
        if not rows:return {}
        try:
            with lock:
                matrix=encode(tuple(r[2][:1000] for r in rows))
                scores=matrix@next(model().embed([query[:500]]))
        except Exception as e:raise HTTPException(503,'Install the AI option and download MiniLM first.') from e
        i=int(scores.argmax())
        if scores[i]<0.25:return {}
        key,sid,_=rows[i]
        result=open_slice(key,sid)
        _,title,_,_,total=page(key)
        return dict(**result,slice_id=sid,title=title,total=total,count=tokens(json.dumps(result,ensure_ascii=False,separators=(',',':'))),excerpt=tokens(result['passage']),similarity=float(scores[i]))
    @api.get('/token.js')
    def tokenizer_script():
        from fastapi.responses import FileResponse
        from pathlib import Path
        return FileResponse(Path(__file__).parent/'demo'/'token.js',media_type='text/javascript')

