import app,tempfile
from pathlib import Path
from fastapi.testclient import TestClient
with tempfile.TemporaryDirectory() as d,TestClient(app.app) as c:
 app.db=Path(d)/'test.db'
 app.init()
 for claim,want in [('The refund window is 14 days from purchase.', True),('The refund window is 40 days from purchase.', False)]:
    assert c.post('/verify',json={'url':'sample://beacon-support-handbook','claim':claim}).json()['matched']==want
 print('Quote checks passed')
 for q in ['How do I get my money back?', 'forgotten login credentials','How large can my attachment be?']:
    print(q,c.get('/semantic',params={'query':q}).text[:180],flush=True)
 print(c.get('/web',params={'query':'Earth'}).text[:250])
