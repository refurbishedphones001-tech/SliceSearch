# Run with Python 3.12 and Node 20+ from the project directory.
import csv,os,tempfile,json,subprocess
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
rows=list(csv.DictReader(open('SliceSearch-100.csv',encoding='utf-8-sig')))
urls=[r['Fetched URL'] for r in rows]
folder=Path('benchmark-cache')
folder.mkdir(exist_ok=True)
os.chdir(folder)
Path('pages').mkdir(exist_ok=True)
Path('questions.txt').write_text('\n'.join('site|'+r['Question']+'|'+r['Frozen answer pattern'] for r in rows))
Path("original.js").write_text("function webResult(query,hits){\n const terms=s=>s.toLowerCase().match(/[\\p{L}\\d]+/gu)||[]\n const keywords=[...new Set(terms(query).filter(t=>!('a an in the on who what why how is and of for are to at does'.split(' ').includes(t))))]\n let top=-1,chosen,passage\n for(const [i,hit] of hits.entries()){\n  for(const line of hit.text.split(/\\n+|(?<=[.!?])\\s+(?=[A-Z0-9])/).map(x=>x.trim()).filter(x=>x.length>8)){\n   const words=new Set(terms(line))\n   const score=keywords.filter(t=>words.has(t)).length*3+1/(1+i)+(line.length>45?1:0)+(line.length<500?1:0)-(/^(https?:|\\[|#|\\|)/i.test(line)?1.5:0)\n   if(score>top){top=score;chosen=hit;passage=line.split(/(?<=[.!?])<sup>/)[0].slice(0,1200)}\n  }\n }\n if(!chosen)return null\n const data={url:chosen.url,section:'Web excerpt',passage}\n return {...data,title:chosen.title,slice_id:'Web excerpt',total:0,count:countTokens(JSON.stringify(data)),excerpt:countTokens(data.passage),hits,chosen,data}\n}\n")
Path("verify.cjs").write_text("const fs=require('fs'),assert=require('node:assert/strict'),crypto=require('crypto')\nglobal.window=global;require('../demo/token.js')\nconst get=p=>fs.readFileSync(p,'utf8'),fn=s=>new Function(s+';return webResult')()\nconst original=fn(get('original.js')),source=get('../demo/index.html')\nconst current=fn(source.slice(source.indexOf('function webResult'),source.indexOf('function listWeb')))\nlet out=[]\nfor(const [i,line] of get('questions.txt').trim().split('\\n').entries()){\n const [site,q,...answer]=line.split('|'),id=i+1,path='pages/'+String(id).padStart(3,'0')+'.json'\n const h=JSON.parse(get(path)),a=original(q,[h]),b=current(q,[h])\n const matches=p=>new RegExp('(?:^|\\\\b)(?:'+answer.join('|')+')(?:\\\\b|$)','i').test(p)\n assert.equal(a.passage,b.passage);assert.equal(b.linked[1],a.passage);assert.equal(b.linked[0],1);assert.ok(h.text.includes(b.passage))\n assert.deepEqual(b.wire,[a.url,a.passage])\n const row={id,q,url:h.url,key:answer.join('|'),tokens:countTokens(h.text),old:a.count,compact:b.count,open:b.linkedCount,hit:matches(b.passage),hash:crypto.createHash('sha256').update(h.text).digest('hex'),matched:crypto.createHash('sha256').update(b.passage).digest('hex')}\n out.push(row)\n}\nassert.equal(out.length,100)\nfs.writeFileSync('verified.json',JSON.stringify(out))\n")
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess,json,re,hashlib
from bs4 import BeautifulSoup
def one(pair):
 i,line=pair
 path=Path('pages/%03d.json'%i)
 if path.exists():return
 url=line
 f=path.with_suffix('.tmp')
 res=subprocess.run(['curl','-sSL','--proto','=https','--max-time','55','--max-filesize','5000000','-w','%{http_code} %{url_effective}','-o',str(f),url],capture_output=True,text=True)
 if res.returncode or not res.stdout.startswith('200 '):print(i,res.stdout,flush=True);return
 soup=BeautifulSoup(f.read_bytes(),'html.parser');f.unlink()
 title=soup.title.get_text(' ',strip=True) if soup.title else url
 for t in soup.select('script,style,svg,template,noscript,[hidden],head'):t.decompose()
 for t in soup.select('p,li,h1,h2,h3,h4,h5,div,tr,br,section,article,header,footer,blockquote,pre'):
  t.insert_before('\n');t.insert_after('\n')
 text='\n'.join(' '.join(l.split()) for l in soup.get_text(' ').splitlines() if l.strip())
 if len(text)<40 or re.search('Just a moment|Access Denied|Attention Required|Robot Check|verify you are human',title,re.I):print(i,title[:60],flush=True);return
 path.write_text(json.dumps(dict(title=title,url=res.stdout.split(' ',1)[1],text=text)))
with ThreadPoolExecutor(4) as pool:list(pool.map(one,enumerate(urls,1)))

missing=[i for i in range(1,101) if not Path('pages/%03d.json'%i).exists()]
if missing:raise SystemExit('Unavailable page IDs (rerun to retry): '+str(missing))
subprocess.run(['node','verify.cjs'],check=True)
data=json.loads(Path('verified.json').read_text())
print('Changed pages:',sum(r['hash']!=b['Page SHA256'] for r,b in zip(data,rows)))
for g in [data,[r for r in data if r['tokens']<=500]]:
 print('Queries',len(g),'pattern hits',sum(r['hit'] for r in g),'at least 70% saved',sum(r['compact']<=.3*r['tokens'] for r in g))
