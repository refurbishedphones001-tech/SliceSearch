import re, sqlite3, hashlib, sys, json
from pathlib import Path
from datetime import date
from contextlib import closing
import tiktoken
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field

root=Path(__file__).parent
db=root/'index.sqlite'
codec=tiktoken.get_encoding('cl100k_base')
app=FastAPI(title="SliceSearch")
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1','testserver'])
def tokens(s):
    return len(codec.encode_ordinary(s))

def index(url,title,text,stamp=None):
    chunks=[]
    section=title
    for line in text.splitlines():
        line=line.strip()
        if not line: continue
        if line.startswith('#'):
            section=line.lstrip('# ').strip() or title
            continue
        for sentence in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])',line):
            chunks.append((url,hashlib.sha256((str(len(chunks))+section+'\n'+sentence).encode()).hexdigest()[:16],section,sentence))
    if not chunks: raise HTTPException(422,'No readable passages')
    with closing(sqlite3.connect(db)) as c, c:
        c.execute('delete from parts where url=?',(url,))
        c.execute('insert or replace into pages values (?,?,?,?,?)',(url,title,text,stamp,tokens(text)))
        c.executemany('insert into parts values (?,?,?,?)',chunks)

def init():
    with closing(sqlite3.connect(db)) as c:
        c.executescript("""create table if not exists pages(url primary key,title,body,stamp,total);
        create virtual table if not exists parts using fts5(url unindexed,id unindexed,section,passage,tokenize='porter unicode61');""")
        if c.execute('select count(*) from pages').fetchone()[0]:return
    for name,body in samples.items():
        index('sample://'+name.lower().replace(' ','-'),name,body)

samples={
'Atlas API guide':"""# Authentication
Create a project in the console before issuing a key. Each key belongs to one workspace. Rotate credentials from the settings panel.
# File transfers
The API allows 100 uploads per minute per workspace. The maximum file size is 25 MB. Use multipart encoding for binary files.
# Limits
Clients can make 600 read requests per minute. The server returns HTTP 429 when a quota is exceeded. Check the Retry-After header before sending another request.
# Webhooks
Failed webhooks are retried for 24 hours. Each delivery includes a unique event identifier. Use this identifier to avoid processing duplicate events.
# Storage
Archived files remain available for 30 days. Administrators can restore archived files from the dashboard. Deletion after this period is permanent.""",
'Beacon support handbook':"""# Plans
Customers may switch plans at any time. A change takes effect at the next billing cycle. Invoices are emailed to the account owner.
# Returns
The refund window is 14 days from purchase. Contact support with your order number. Approved returns go to the original payment method.
# Availability
Live chat opens at 9 AM on weekdays. Email support operates every day. Priority tickets receive a response within four hours.
# Account access
Password reset links expire after 15 minutes. Users can request a replacement link from the sign-in page. Only the most recent link remains active."""
}
init()
def page(url):
    with closing(sqlite3.connect(db)) as c:
        row=c.execute('select * from pages where url=?',(url,)).fetchone()
    if not row: raise HTTPException(404,'Unknown source')
    return row

def ranked(query,url=None):
    stop=set('a how many much what when do does for the is an of in can are i to and per from my this it long which on at'.split())
    terms=[w for w in re.findall(r'\w+',query.lower()) if w not in stop][:24]
    if not terms:return []
    sql='select url,id,section,passage,bm25(parts,0,0,0.4,1) from parts where parts match ?'
    args=[' OR '.join('"'+w+'"' for w in terms)]
    if url:
        sql+=' and url=?'
        args.append(url)
    with closing(sqlite3.connect(db)) as c:
        return c.execute(sql+' order by 5,rowid limit 100',args).fetchall()

@app.get('/find')
def find(query:str,role:str='',freshness:date|None=None):
    hits={}
    for url,sid,sec,line,score in ranked(query):
        if url in hits:continue
        _,title,_,stamp,_=page(url)
        if freshness and (not stamp or stamp<str(freshness)):continue
        boost=bool(role and role.lower() in (title+' '+sec+' '+line).lower())
        hits[url]=dict(url=url,title=title,date=stamp,trust_score=0.0,reason='Keyword match in '+sec+(' plus role match' if boost else ''),rank=-score*(1.2 if boost else 1))
    return sorted(hits.values(),key=lambda h:-h['rank'])

@app.get('/inspect')
def inspect(url:str,query:str):
    _,title,_,stamp,total=page(url)
    rows=ranked(query,url)
    with closing(sqlite3.connect(db)) as c:
        outline=[r[0] for r in c.execute('select distinct section from parts where url=?',(url,))]
    return dict(title=title,total=total,outline=outline,warnings=['Unverified source']+([] if stamp else ['Unknown publication date']),matches=[dict(slice_id=r[1],section=r[2]) for r in rows[:5]])

@app.get('/open')
def open_slice(url:str,slice_id:str,compact:bool=False,source_number:int|None=None):
    with closing(sqlite3.connect(db)) as c:
        row=c.execute('select section,passage from parts where url=? and id=?',(url,slice_id)).fetchone()
    if not row:raise HTTPException(404,'Unknown passage')
    if compact:
        if source_number is not None and source_number<1:raise HTTPException(422,'Use a one-based source number')
        return [source_number if source_number is not None else url,row[1]]
    return dict(url=url,section=row[0],passage=row[1])

@app.get('/search')
def search(query:str,url:str=''):
    hits=find(query)
    if not url and hits:url=hits[0]['url']
    if not url:return {}
    info=inspect(url,query)
    if not info['matches']:return {}
    result=open_slice(url,info['matches'][0]['slice_id'])
    return dict(**result,**info,slice_id=info["matches"][0]["slice_id"],count=tokens(json.dumps(result,ensure_ascii=False,separators=(',',':'))),excerpt=tokens(result['passage']))

@app.get('/sources')
def sources():
    with closing(sqlite3.connect(db)) as c:
        return c.execute('select url,title from pages order by title').fetchall()
@app.get('/source',response_class=PlainTextResponse)
def source(url:str):return page(url)[2]

class Document(BaseModel):
    title:str=Field(min_length=1,max_length=100)
    text:str=Field(min_length=1,max_length=300000)
@app.post('/index')
def add(doc:Document):
    url='local://'+hashlib.sha256(doc.text.encode()).hexdigest()[:12]
    index(url,doc.title,doc.text)
    return url
@app.get('/pitch.html')
def pitch():return FileResponse(root/'pitch.html')
@app.get('/')
def home():return FileResponse(root/'index.html')

from features import setup
setup(app,lambda:db,index,page,open_slice,tokens)

if __name__=='__main__':
    if len(sys.argv)>1:
        import urllib.request,urllib.parse
        from bs4 import BeautifulSoup
        url=sys.argv[1]
        if urllib.parse.urlsplit(url).scheme!='https':sys.exit('Use an HTTPS link')
        with urllib.request.urlopen(url,timeout=15) as response:
            data=response.read(4000001)
        if len(data)>4000000:sys.exit('Page too large')
        soup=BeautifulSoup(data,'html.parser')
        title=soup.title.get_text(strip=True) if soup.title else url
        for tag in soup.select('script,style,nav,footer,aside,noscript,[hidden]'):tag.decompose()
        content=soup.select_one('article,main') or soup
        lines=[('# ' if t.name.startswith('h') else '')+t.get_text(' ',strip=True) for t in content.select('h1,h2,h3,h4,p,li,pre') if not t.find_parent(['li','pre'])]
        index(url,title,'\n'.join(lines),str(date.fromisoformat(sys.argv[2])) if len(sys.argv)>2 else None)
        print('Indexed',title)
    else:
        import uvicorn
        uvicorn.run(app,host='127.0.0.1',port=8000)
