"""Run a new live browser test. Requires Playwright and Chromium. Writes raw results locally."""
import argparse, asyncio, csv, hashlib, json, time
from pathlib import Path
from playwright.async_api import async_playwright

ROOT=Path(__file__).parent
URL='https://refurbishedphones001-tech.github.io/SliceSearch-Demo/'

async def run(args):
    with args.questions.open(encoding='utf-8-sig') as f:
        queries=[row['question'] for row in csv.DictReader(f)]
    if len(set(queries))!=len(queries) or not queries:
        raise ValueError('Use a CSV containing distinct questions in a question column.')
    args.out.mkdir(exist_ok=False,parents=True)
    source=(ROOT/'demo/index.html').read_bytes()
    version=hashlib.sha1(b'blob '+str(len(source)).encode()+b'\0'+source).hexdigest()[:7]
    queue=iter(enumerate(queries,1))
    async with async_playwright() as pw:
        browser=await pw.chromium.launch()
        context=await browser.new_context()
        async def worker():
            page=await context.new_page()
            events=[]
            page.on('response',lambda r:events.append([r.url.split('/')[2],r.status]))
            response=await page.goto(URL+'?v='+version,timeout=120000)
            if await response.body()!=source:
                raise RuntimeError('Deployment differs from local demo. Check publication first.')
            await page.locator('#liveHints').uncheck()
            for i,question in queue:
                events.clear()
                await page.locator('#q').fill(question)
                start=time.monotonic()
                await page.locator('form button').click()
                try:
                    await page.wait_for_function("""document.querySelector('#pulse').hidden &&
                        document.querySelector('#skip').hidden &&
                        document.querySelector('#notice').textContent!=='Searching…'""",timeout=180000)
                    data=await page.evaluate("""()=>{
                        const text=id=>document.getElementById(id).textContent;
                        const row={status:text('notice')};
                        if(document.querySelector('#cards').style.display==='grid')
                            for(const key of ['quote','title','ref','total','count','pct','baseline','goal'])row[key]=text(key);
                        return row
                    }""")
                except Exception as error:
                    data={'status':str(error)[:150]}
                    if await page.locator('#stopWork').is_visible():
                        await page.locator('#stopWork').click()
                data.update(i=i,q=question,seconds=round(time.monotonic()-start,2),events=events)
                (args.out/f'{i}.json').write_text(json.dumps(data),encoding='utf8')
                print(i,data['status'],flush=True)
                await asyncio.sleep(1.5)
        await asyncio.gather(*(worker() for _ in range(args.tabs)))
        await browser.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('questions',type=Path,help='CSV with question column. Sends queries to live providers.')
    parser.add_argument('--out',type=Path,default=ROOT/'benchmark-cache'/'pages-run')
    parser.add_argument('--tabs',type=int,choices=[1,2,3,4],default=2)
    asyncio.run(run(parser.parse_args()))
