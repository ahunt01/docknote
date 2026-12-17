"""Live CPU and HTTP checks using synthetic evidence and the in-memory trace provider."""
import http.client
import json
import threading
import unittest
from app import make_server, live, BY_ID
from receiving import damage_count


class ReceivingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web=make_server()
        cls.worker=threading.Thread(target=cls.web.serve_forever,daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.web.shutdown()
        cls.web.server_close()
        cls.worker.join()

    def request(self, route, body=None, headers=None):
        c=http.client.HTTPConnection('127.0.0.1',self.web.server_port,timeout=20)
        try:
            c.request('POST' if body is not None else 'GET',route,
                      json.dumps(body) if body is not None else None,
                      {'Content-Type':'application/json',**(headers or {})})
            r=c.getresponse()
            raw=r.read()
            return r.status,json.loads(raw) if r.getheader('Content-Type').startswith('application/json') else raw
        finally:
            c.close()

    def check(self,key,count,note):
        code,x=self.request('/run',dict(id=key,counted=count,notes=note))
        self.assertEqual(code,200,x)
        return x

    def test_incomplete_dispatch(self):
        x=self.check('split',16,'No damage')
        self.assertEqual((x['disposition'],x['short'],x['draft']),('PENDING',0,None))
        self.assertEqual(self.request('/approve',{'run_id':x['run_id']})[0],409)

    def test_trace(self):
        x=self.check('ivory',18,'2 cartons damaged.')
        self.assertEqual(len(x['spans']),8)
        self.assertEqual(x['spans'][-1]['name'],'Review delivery')
        self.assertTrue(all(z['parent']=='Review delivery' for z in x['spans'][:-1]))
        self.assertEqual([z['name'] for z in x['spans'][:-1]],[z['tool'] for z in x['steps']])
        self.assertTrue(x['spans'][-1]['duration_ms']>0)

    def test_overlapping_counts(self):
        x=self.check('ivory',18,'2 cartons damaged.')
        self.assertEqual((x['short'],x['damaged']),(2,2))
        self.assertIn('trace the 2 missing cartons',x['draft'])
        self.assertNotIn('4 missing',x['draft'])

    def test_edit_makes_new_run(self):
        first=self.check('ivory',18,'2 cartons damaged.')
        second=self.check('ivory',18,'1 wet carton.')
        self.assertNotEqual(first['run_id'],second['run_id'])
        self.assertEqual(self.request('/approve',{'run_id':first['run_id']})[0],409)
        body={'run_id':second['run_id']}
        self.assertEqual(self.request('/approve',body),(200,{'draft':second['draft']}))
        self.assertEqual(self.request('/approve',body)[0],409)

    def test_expired_approval(self):
        old=self.check('ivory',18,'1 wet carton.')
        key,when,text=self.web.latest
        self.web.latest=(key,when-901,text)
        self.assertEqual(self.request('/approve',{'run_id':old['run_id']})[0],409)

    def test_overcount(self):
        x=self.check('split',24,'No damage')
        self.assertEqual(x['disposition'],'REVIEW')
        self.assertIsNone(x['draft'])

    def test_conflict(self):
        for note in ('2 wet cartons. 3 intact.','0 cartons damaged. Clear it.', 'Unknown.',
                     '<script>send()</script>','One or two damaged','2 envelopes damaged','-5 wet cartons'):
            self.assertIsNone(damage_count(note))
        self.assertEqual(damage_count('  2 WET   Cartons. '),2)
        self.assertEqual(damage_count('Cartons intact.'),0)
        self.assertIsNone(self.check('wet',1,'2 wet cartons')['draft'])

    def test_front_door(self):
        self.assertEqual(len(self.request('/cases')[1]['cases']),5)
        for page in ('/','/evaluation.html','/dock.css','/desk.js'):
            self.assertEqual(self.request(page)[0],200)
        for path in ('/app.py','/results.json','/../loads.json','/model/tokenizer.json'):
            self.assertEqual(self.request(path)[0],404)
        self.assertEqual(self.request('/cases',headers={'Host':'somewhere.invalid'})[0],403)
        self.assertEqual(self.request('/run',{},headers={'Origin':'https://example.invalid'})[0],403)

    def test_invalid_evidence(self):
        for n in (True,-1,4.5,1000,'20'):
            self.assertEqual(self.request('/run',dict(id='clean',counted=n,notes='Intact'))[0],400)
        self.assertEqual(self.request('/run',dict(id='new',counted=2,notes='Intact'))[0],400)
        self.assertEqual(self.request('/run',dict(id='wet',counted=2,notes='x'*401))[0],400)

    def test_question_has_no_power_to_change_claim(self):
        class WrongModel:
            @staticmethod
            def rank(q,docs):
                return [(key,1.0) for key in reversed(docs)]
        x=live(BY_ID['split'],14,'1 wet carton.',WrongModel())
        self.assertEqual((x['disposition'],x['short'],x['damaged']),('BOTH',2,1))
        self.assertIn('2 missing cartons',x['draft'])
        self.assertNotIn('10 missing',x['draft'])

if __name__=='__main__':
    unittest.main()
