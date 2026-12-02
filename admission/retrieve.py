"""Rank descriptions of approved story uses with a pinned local sentence encoder."""
from pathlib import Path
import json
import numpy as np
from .store import entries

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
PIN = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
MIN_SIMILARITY = 0.39


class Encoder:
    def __init__(self):
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer
        import onnxruntime as ort
        def asset(name):
            return hf_hub_download(MODEL,filename=name,revision=PIN)
        self.tokenizer = Tokenizer.from_file(asset("tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(asset("onnx/model.onnx"),options,providers=["CPUExecutionProvider"])

    def embed(self,texts):
        encoded = self.tokenizer.encode_batch(texts)
        ids = np.array([e.ids for e in encoded],dtype=np.int64)
        mask = np.array([e.attention_mask for e in encoded],dtype=np.int64)
        inputs = {"input_ids":ids,"attention_mask":mask,"token_type_ids":np.zeros_like(ids)}
        vectors = self.session.run(None,{i.name:inputs[i.name] for i in self.session.get_inputs()})[0]
        pooled = (vectors * mask[:,:,None]).sum(axis=1) / mask.sum(axis=1)[:,None]
        return pooled / np.maximum(np.linalg.norm(pooled,axis=1,keepdims=True),1e-9)


def search(brief, *, encoder=None, records=None):
    records = [r for r in (entries() if records is None else records) if r["kind"]=="motion"]
    if not brief.strip():
        raise ValueError("A story beat is required")
    if not records:
        return {"brief":brief,"decision":"no-fit","ranking":[],"reason":"No approved motion revisions."}
    model = encoder or Encoder()
    texts = [brief]
    for item in records:
        texts.extend((item["description"],item["use"],item["avoid"]))
    v = model.embed(texts)
    ranked = []
    for i,item in enumerate(records):
        describe,use,avoid = v[1+3*i:4+3*i] @ v[0]
        support = float(max(describe,use))
        ranked.append({"id":item["id"],"family":item["family"],"revision":item["revision"],
                       "score":round(support,5),"excluded":float(avoid)>support,
                       "reason":item["use"],"clip":item["artifacts"]["clip"]})
    ranked.sort(key=lambda r:(r["excluded"],-r["score"],r["id"]))
    valid = [r for r in ranked if not r["excluded"] and r["score"]>=MIN_SIMILARITY]
    return {"brief":brief,"model":PIN,"decision":valid[0]["id"] if valid else "no-fit",
            "ranking":ranked[:3],"reason":valid[0]["reason"] if valid else "No sufficiently supported approved match."}
