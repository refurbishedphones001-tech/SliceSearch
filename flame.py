"""Local agent-search/1 adapter for public text. Run with python flame.py.
Smoke test from Bash after downloading the organizer's script:
MODE=check ENGINE_CMD="python3 flame.py" QUERY="Voice over Internet Protocol" bash run-benchmark.sh
No account or private benchmark site support. Use a separate temporary index.
"""
import os, tempfile, json, sqlite3
from pathlib import Path
from contextlib import closing
from urllib.parse import urlencode
from urllib.request import urlopen
import uvicorn
from fastapi import FastAPI
import app as engine
from features import wiki

api=FastAPI()
scratch=tempfile.TemporaryDirectory()
engine.db=Path(scratch.name)/'flame.sqlite'
engine.init()
def error(code,message):
    return {'error':dict(code=code,message=message)}

def load(q):
    try:
        url='https://slicesearch-flame-rkr26.shaanali8213.chatgpt.site/v5/search?'+urlencode({'q':q})
        with urlopen(url,timeout=8) as r:
            hits=json.load(r)['hits']
        docs=[(h['url'],h['title'],h['full']) for h in hits if h.get('full') and h['url'].startswith('https://')]
        if docs:return docs
    except (OSError,ValueError,KeyError):
        pass
    return wiki(q)

@api.post('/{action}')
def call(action:str,body:dict):
    if body.get('contract')!='agent-search/1' or body.get('account') or body.get('source'):
        return error('unsupported','Only public search with agent-search/1 is available.')
    q=body.get('query','')
    url=body.get('url','')
    if action=='find':
        if body.get('freshness'):return error('unsupported','Publication dates unavailable.')
        if not isinstance(q,str) or not q.strip():return error('unsupported','Missing query')
        try:
            docs=load(q[:250])
        except Exception:
            return error('internal','Public source lookup failed.')
        for doc in docs:engine.index(*doc)
        urls={x[0] for x in docs}
        rows=engine.find(q,body.get('role') or '')
        return {'results':[dict(url=r['url'],title=r['title'][:200],date=None,trust=0.0,why=r['reason'][:300]) for r in rows if r['url'] in urls][:10]}
    if not isinstance(url,str) or not url.startswith('https://'):return error('not_found','Unknown source')
    warnings=[dict(code='other',detail='Publication date and source trust unverified.')]
    if action=='inspect':
        outline=[]
        for _,sid,section,line,_ in engine.ranked(q,url):
            if len(line.encode())>40000:continue
            outline.append(dict(slice_id=sid,kind='section',title=line[:110],tokens=engine.tokens(line)))
            if len(outline)==24:break
        return dict(outline=outline,warnings=warnings)
    if action=='open':
        sid=body.get('slice_id','')
        with closing(sqlite3.connect(engine.db)) as db:
            row=db.execute('select passage from parts where url=? and id=?',(url,sid)).fetchone()
        if not row or len(row[0].encode())>40000:return error('not_found','Unknown or oversized passage')
        return dict(slice_id=sid,kind='section',content=row[0],date=None,warnings=warnings)
    return error('unsupported','Unknown endpoint')

if __name__=='__main__':
    uvicorn.run(api,host='127.0.0.1',port=int(os.getenv('PORT','8787')),access_log=False)
