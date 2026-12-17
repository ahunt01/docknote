"""Check and load a pinned MiniLM cross-encoder. Network access is install-only."""
from hashlib import sha256
from pathlib import Path
import json
import re
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
MODEL = HERE/'model'
REV = '233902d25c440f23af6f7d6e94d2946bac0bee0a'
REPO = 'https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2'
FILES = {
    'tokenizer.json': (711396, 'd241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66'),
    'onnx/model_quint8_avx2.onnx': (23200716, 'c80a8b34256ea453093d612e3ac48d3d965a0c0a48c7906709af8b8e28461bf9'),
}


def check(download=False):
    for remote, (size, expected) in FILES.items():
        path = MODEL/Path(remote).name
        if not path.exists() and download:
            with urlopen(f'{REPO}/resolve/{REV}/{remote}',timeout=90) as r:
                raw = r.read(size+1)
            if len(raw)!=size or sha256(raw).hexdigest()!=expected:
                raise RuntimeError('File does not match pinned release.')
            MODEL.mkdir(exist_ok=True)
            path.write_bytes(raw)
        if not path.exists() or sha256(path.read_bytes()).hexdigest()!=expected:
            raise RuntimeError(f'Missing or changed file {path.name}. Run python model_io.py to install.')


class Ranker:
    def __init__(self):
        import onnxruntime as ort
        check()
        self.vocab=json.loads((MODEL/'tokenizer.json').read_bytes())['model']['vocab']
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=2
        opts.inter_op_num_threads=1
        ort.disable_telemetry_events()
        self.net=ort.InferenceSession(str(MODEL/'model_quint8_avx2.onnx'),opts,
                                     providers=['CPUExecutionProvider'])

    def tokens(self, text):
        # Only the closed English search phrases and handbook below are encoded.
        out=[]
        for word in re.findall(r"[a-z0-9]+|[^\s\wa-z0-9]",text.lower()):
            start=0
            while start<len(word):
                for j in range(len(word),start,-1):
                    token=('##' if start else '')+word[start:j]
                    if token in self.vocab:
                        out.append(self.vocab[token])
                        start=j
                        break
                else:
                    raise ValueError('Unrecognised handbook token')
        return out

    def rank(self,query,options):
        import numpy as np
        q=[101,*self.tokens(query),102]
        docs=[q+self.tokens(t)+[102] for t in options.values()]
        width=max(map(len,docs))
        ids=np.zeros((len(docs),width),dtype=np.int64)
        mask=np.zeros_like(ids)
        typ=np.zeros_like(ids)
        for i,d in enumerate(docs):
            ids[i,:len(d)]=d
            mask[i,:len(d)]=1
            typ[i,len(q):len(d)]=1
        inputs={'input_ids':ids,'attention_mask':mask,'token_type_ids':typ}
        logits=self.net.run(None,{x.name:inputs[x.name] for x in self.net.get_inputs()})[0].flatten()
        return sorted(((name,round(float(score),3)) for name,score in zip(options,logits,strict=True)),
                      key=lambda x:-x[1])


if __name__=='__main__':
    check(download=True)
    print('Verified both MiniLM files.')
