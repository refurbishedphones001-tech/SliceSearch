import tempfile, app, json
from pathlib import Path
from fastapi.testclient import TestClient
cases={'How many uploads per minute?':'The API allows 100 uploads per minute per workspace.', 'maximum file size':'The maximum file size is 25 MB.', 'webhooks retried':'Failed webhooks are retried for 24 hours.', 'refund window':'The refund window is 14 days from purchase.', 'password reset links':'Password reset links expire after 15 minutes.', 'read requests':'Clients can make 600 read requests per minute.', 'archived files':'Archived files remain available for 30 days.', 'live chat':'Live chat opens at 9 AM on weekdays.'}
with tempfile.TemporaryDirectory() as d,TestClient(app.app) as c:
    app.db=Path(d)/'test.db'
    app.init()
    for q,answer in cases.items():
        url=c.get('/find',params=dict(query=q)).json()[0]['url']
        info=c.get('/inspect',params=dict(url=url,query=q)).json()
        result=c.get('/open',params=dict(url=url,slice_id=info['matches'][0]['slice_id']))
        assert result.json()['passage']==answer and answer in app.page(url)[2]
        for source in [None,1]:
            params=dict(url=url,slice_id=info['matches'][0]['slice_id'],compact=True)
            if source:params['source_number']=source
            packed=c.get('/open',params=params)
            assert packed.json()==[source or url,answer]
            assert app.tokens(packed.text)<=0.30*info['total']
        count=app.tokens(result.text)
        assert count==app.search(q)['count']
        assert count <= 0.3*info["total"]
        print(q,info['total'],count,round(100*(1-count/info['total']),1))
    assert app.search('xyzmissing')=={}
    assert c.get('/open',params=dict(url=url,slice_id='missing')).status_code==404
    assert c.post('/index',json=dict(title='Demo',text='The telescope weighs 52 kg.')).is_success
    assert app.search('telescope')['passage']=='The telescope weighs 52 kg.'
