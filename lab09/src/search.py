"""CPU local-only E5 + TF-IDF + RRF; generic safe corpus adapter."""
import os,re,time
os.environ.setdefault('HF_HUB_OFFLINE','1');os.environ.setdefault('TRANSFORMERS_OFFLINE','1')
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from core import chunks_for,authorized,rrf
MODEL='intfloat/multilingual-e5-small'
REVISION='614241f622f53c4eeff9890bdc4f31cfecc418b3'
_model=None
def get_model():
    global _model
    if _model is None:
        import torch
        from sentence_transformers import SentenceTransformer
        torch.set_num_threads(2)
        _model=SentenceTransformer(MODEL,revision=REVISION,device='cpu',local_files_only=True)
    return _model
class Index:
    def __init__(self,docs,size=600,overlap=100,role='student'):
        self.chunks=[c for d in authorized(docs,role) for c in chunks_for(d,size,overlap)]
        if not self.chunks: raise ValueError('No authorized documents')
        self.model=get_model();texts=[c['text'] for c in self.chunks]
        self.dense=self.model.encode(['passage: '+x for x in texts],normalize_embeddings=True,batch_size=16,show_progress_bar=False)
        self.tfidf=TfidfVectorizer(analyzer='char',ngram_range=(3,5))
        self.lexical=self.tfidf.fit_transform(texts)
    def search(self,question,k=4,mode='hybrid',candidate_n=12,q_vector=None):
        started=time.perf_counter()
        if k<=0 or candidate_n<k: raise ValueError('0 < k <= candidate_n required')
        if mode not in ('dense','lexical','hybrid','rerank'):raise ValueError('Unknown mode')
        q=q_vector if q_vector is not None else self.model.encode(['query: '+question],normalize_embeddings=True,show_progress_bar=False)[0]
        ds=self.dense@q;ls=(self.lexical@self.tfidf.transform([question]).T).toarray().ravel()
        order_d=np.argsort(-ds,kind='stable');order_l=np.argsort(-ls,kind='stable')
        fused=np.asarray(rrf(order_d,order_l))
        score={'dense':ds,'lexical':ls,'hybrid':fused,'rerank':fused}[mode]
        order=np.argsort(-score,kind='stable')
        candidates=order[:candidate_n].copy();rerank_ms=0.0
        if mode=='rerank':
            rt=time.perf_counter();terms=set(re.findall(r'[\w-]{3,}',question.lower()))
            exact=np.asarray([len(terms.intersection(re.findall(r'[\w-]{3,}',self.chunks[i]['text'].lower())))/max(len(terms),1) for i in candidates])
            # Fixed feature model, not neural and not trained on the answer labels.
            rs=0.50*ds[candidates]+0.35*ls[candidates]+0.15*exact
            order=candidates[np.argsort(-rs,kind='stable')];score=score.copy();score[candidates]=rs
            rerank_ms=(time.perf_counter()-rt)*1000
        def row(i):return dict(self.chunks[int(i)],score=float(score[i]),dense_score=float(ds[i]),lexical_score=float(ls[i]))
        self.last_candidates=[row(i) for i in candidates]
        self.last_timing={'retrieval_ms':(time.perf_counter()-started)*1000-rerank_ms,'rerank_ms':rerank_ms}
        return [row(i) for i in order[:k]]
