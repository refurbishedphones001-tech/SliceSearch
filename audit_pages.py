"""Recount URL+passage tokens in a local pages_benchmark.py result directory."""
import csv, hashlib, json, sys
from pathlib import Path
import tiktoken

def audit(folder):
    encoding=tiktoken.get_encoding("cl100k_base")
    for file in sorted(folder.glob('*.json'),key=lambda f:int(f.stem)):
        data=json.loads(file.read_text())
        url=data.get("ref","").split(" • ")[0]
        passage=data.get("quote","")
        payload=json.dumps([url,passage],ensure_ascii=False,separators=(',',':'))
        n=len(encoding.encode_ordinary(payload)) if passage else 0
        baseline=str(data.get("total",""))
        total=int(baseline) if baseline.isdigit() else 0
        yield dict(id=data["i"],question=data["q"],source=url,provider=data["status"].split(" · ")[0],
            source_tokens=total or None,payload_tokens=n or None,
            matches_display=bool(n and str(n)==str(data.get('count'))),
            savings=round(100*(1-n/total),4) if total and n else None,
            meets_budget=bool(n and total and n*10<=3*total),
            passage_sha256=hashlib.sha256(passage.encode()).hexdigest())

if __name__=="__main__":
    rows=list(audit(Path(sys.argv[1])))
    if not rows:
        raise SystemExit("No results found")
    writer=csv.DictWriter(sys.stdout,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
