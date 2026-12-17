"""Docknote. Only local case data, static review files and in-memory draft approval."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from secrets import token_hex
from threading import Lock
from time import monotonic
import argparse
import json

from receiving import LOADS, assess
from model_io import Ranker

ROOT=Path(__file__).resolve().parent
STATIC={'/':'index.html','/index.html':'index.html','/desk.js':'desk.js','/dock.css':'dock.css',
        '/evaluation.html':'evaluation.html'}
MIME={'.html':'text/html','.css':'text/css','.js':'text/javascript'}
BY_ID={c['id']:c for c in LOADS}


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def local(self):
        address=f'127.0.0.1:{self.server.server_port}'
        return self.headers.get('Host')==address and self.headers.get('Origin','http://'+address)=='http://'+address

    def send(self,code,payload,mime='application/json'):
        raw=payload if isinstance(payload,bytes) else json.dumps(payload,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(raw)))
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if not self.local():
            return self.send(403,{'error':'Use the local address.'})
        if self.path=='/cases':
            return self.send(200,{'cases':LOADS})
        if self.path in STATIC:
            p=ROOT/STATIC[self.path]
            if p.is_file():
                return self.send(200,p.read_bytes(),MIME[p.suffix])
        if self.path=='/favicon.ico':
            return self.send(204,b'')
        return self.send(404,{'error':'No such page.'})

    def do_POST(self):
        if not self.local() or self.headers.get_content_type()!='application/json':
            return self.send(403,{'error':'Local JSON only.'})
        try:
            length=int(self.headers.get('Content-Length',0))
            if not 0<length<=4096:
                raise ValueError('Use a short note.')
            data=json.loads(self.rfile.read(length))
            if not isinstance(data,dict):
                raise ValueError('Invalid request.')
            with self.server.lock:
                if self.path=='/run':
                    self.server.latest=None
                    if set(data)!={'id','counted','notes'} or not isinstance(data['id'],str) or data['id'] not in BY_ID:
                        raise ValueError('Choose a known load.')
                    result=live(BY_ID[data['id']],data['counted'],data['notes'],self.server.ranker)
                    result['run_id']=token_hex(16)
                    if result['draft']:
                        self.server.latest=(result['run_id'],monotonic(),result['draft'])
                    return self.send(200,result)
                if self.path=='/approve':
                    last=self.server.latest
                    if not last or set(data)!={'run_id'} or data.get('run_id')!=last[0] or monotonic()-last[1]>900:
                        return self.send(409,{'error':'This draft expired. Review the delivery again.'})
                    self.server.latest=None
                    return self.send(200,{'draft':last[2]})
            return self.send(404,{'error':'Unknown action.'})
        except (ValueError,TypeError,RecursionError) as e:
            return self.send(400,{'error':str(e)[:130]})
        except Exception:
            return self.send(500,{'error':'Local review failed. Check installation and try again.'})


def live(case,counted,notes,ranker):
    from telemetry import traced
    record=traced(lambda call:assess(case,counted,notes,ranker,call=call))
    result=record["value"]
    result["spans"]=record["spans"]
    for step,span in zip(result["steps"],record["spans"][:-1],strict=True):
        if step["tool"]!=span["name"]:
            raise RuntimeError("Out-of-order step in trace")
        step["duration_ms"]=span["duration_ms"]
    return result


def make_server(port=0):
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.lock=Lock()
    server.ranker=Ranker()
    server.latest=None
    return server


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--port',type=int,default=8766)
    with make_server(arg.parse_args().port) as server:
        print('Docknote is ready at http://127.0.0.1:'+str(server.server_port)+'/',flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
