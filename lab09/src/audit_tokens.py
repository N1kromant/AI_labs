"""Audit whether the E5 tokenizer truncates any character chunks."""
import json,csv
from pathlib import Path
from search import get_model
from evaluate import read_jsonl,write_csv
from core import chunks_for
ROOT=Path(__file__).resolve().parents[1]
m=get_model();docs=read_jsonl(ROOT/'data/corpus.jsonl');rows=[]
for size,ov in [(300,100),(600,100),(1200,100),(600,0),(600,200)]:
    chunks=[c for d in docs for c in chunks_for(d,size,ov)]
    lens=[len(m.tokenizer('passage: '+c['text'],truncation=False)['input_ids']) for c in chunks]
    rows.append({'size_chars':size,'overlap_chars':ov,'n_chunks':len(chunks),'max_e5_tokens':max(lens),'n_truncated_at_512':sum(n>m.max_seq_length for n in lens)})
write_csv(ROOT/'results/tokenization.csv',rows)
print(json.dumps(rows))
