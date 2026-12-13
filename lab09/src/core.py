"""Pure, deterministic RAG primitives. Text offsets are Unicode characters."""
import re

def chunks_for(doc,size=600,overlap=100):
    if size<=0 or not 0<=overlap<size: raise ValueError('0 <= overlap < size required')
    text=doc['text']; result=[]; start=0
    while start<len(text):
        end=min(start+size,len(text))
        result.append({'doc_id':doc['doc_id'],'chunk_id':f"{doc['doc_id']}:{size}:{overlap}:{len(result)}",'start':start,'end':end,'text':text[start:end]})
        if end==len(text): break
        start=end-overlap
    return result

def metrics(found,gold_ids):
    gold=set(gold_ids)
    if not gold: return None
    ids=list(dict.fromkeys(x['doc_id'] for x in found)); hits=gold.intersection(ids)
    rank=next((i for i,x in enumerate(ids,1) if x in gold),None)
    return {'hit':int(bool(hits)),'recall':len(hits)/len(gold),'rr':1/rank if rank else 0.0}

def rrf(dense_order,lexical_order,c=60):
    scores=[0.0]*len(dense_order)
    for order in (dense_order,lexical_order):
        for rank,i in enumerate(order,1): scores[int(i)]+=1/(c+rank)
    return scores

def authorized(docs,role):
    return [d for d in docs if role in d.get('roles',[])]

def build_context(chunks,budget=12000):
    context='';refs={}
    for c in chunks:
        sid=f'S{len(refs)+1}'; block=f"[{sid}] {c['doc_id']} {c['chunk_id']}\n{c['text']}\n"
        if len(context)+len(block)>budget: continue
        context+=block;refs[sid]=c
    return context,refs

def citations_valid(answer,refs):
    ids=re.findall(r'\[(S\d+)\]',answer)
    return bool(ids) and all(x in refs for x in ids)
