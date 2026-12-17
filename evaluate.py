"""Run from the project folder. Only local loopback sockets are permitted."""
import os,sys
attempts=[]
def offline(event,args):
    if event in ('socket.connect','socket.getaddrinfo'):
        host=args[1][0] if event=='socket.connect' else args[0]
        if host in ('127.0.0.1','::1','localhost'):
            return
        attempts.append(event)
        raise PermissionError('Local evaluation only')
sys.addaudithook(offline)
os.environ['LITELLM_LOCAL_MODEL_COST_MAP']='True'
os.environ['DO_NOT_TRACK']='1'
os.environ['HF_HUB_OFFLINE']='1'
os.environ['ANONYMIZED_TELEMETRY']='False'
from fi.evals.metrics.heuristics.string_metrics import Equals
from fi.evals.types import TextMetricInput
metric=Equals(config={'case_sensitive':True})
def score(actual,expected):
    return metric.compute_one(TextMetricInput(response=actual,expected_response=expected))['output']

import csv
import json
from pathlib import Path
from app import live, BY_ID
from receiving import assess
from model_io import Ranker

def key(x):
    return json.dumps([x['disposition'],x['short'],x['damaged']],separators=(',',':'))

def main():
    if not __debug__:
        raise SystemExit("Run without -O")
    assert score('SHORT','SHORT')==1 and score('SHORT','short')==0
    model=Ranker()
    results=[]
    with Path('examples.csv').open(encoding='utf8',newline='') as f:
        for row in csv.DictReader(f):
            doc=BY_ID[row['load']]
            args=(doc,int(row['count']),row['note'],model)
            expected={'disposition':row['status'],'short':int(row['short']) if row['short'] else None,
                      'damaged':int(row['damaged']) if row['damaged'] else None}
            before=assess(*args,old=True)
            after=live(*args)
            truth=key(expected)
            old=score(key(before),truth)
            new=score(key(after),truth)
            assert bool(after['draft'])==(row['status'] in ('SHORT','BOTH','DAMAGE'))
            assert all(s['status']=='OK' for s in after['spans'])
            assert len(after['spans'])==len(after['steps'])+1
            if after['draft']:
                assert doc['docket']['reference'] in after['draft']
                assert doc['order']['reference'] in after['draft']
                if expected['short']:
                    assert f"trace the {expected['short']} missing" in after['draft']
                if expected['damaged']:
                    assert f"received, {expected['damaged']} " in after['draft']
            r=dict(name=row['case'],docket=doc['docket']['boxes'],ordered=doc['order']['ordered'],
                   count=int(row['count']),note=row['note'],before=key(before),after=key(after),
                   expected=truth,old=old,new=new,draft=bool(after['draft']))
            results.append(r)
            if row['case']=='Two issues':
                trace=after
            if not new:
                print('Mismatch',r)
    out=dict(rows=results,baseline=sum(r['old'] for r in results),current=sum(r['new'] for r in results),
             total=len(results),held=sum(not r['draft'] for r in results),trace=trace,
             external_requests_blocked=len(attempts),metric='Future AGI ai-evaluation 1.1.0 / Equals (case sensitive)')
    print({k:v for k,v in out.items() if k not in ('rows','trace')})
    assert not attempts
    Path('results.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    if out['current']!=out['total']:
        raise SystemExit(1)

if __name__=='__main__':
    main()
