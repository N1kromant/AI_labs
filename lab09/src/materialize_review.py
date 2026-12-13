"""Materialize explicit assistant-reviewed labels; never infer scores from retrieval."""
import json,csv,hashlib,re
from pathlib import Path
from evaluate import read_jsonl,write_csv
ROOT=Path(__file__).resolve().parents[1]
# Labels must be supplied only after reading every actual answer/source pair.
# Map key: experiment_id/question_id/repeat. Values: factual_score, grounded,
# citations_correct, correct_refusal, rationale. No default perfect scores.
PATTERNS={
'q01':['15 минут','CaseBox'],
'q02':['60 минут после регистрации'],
'q04':['CI-GATE-42: блокировка выпуска при неподписанном артефакте'],
'q05':['CI-GATE-24 относится к другой ситуации: отсутствует итоговый отчёт о лицензиях','CI-GATE-42: блокировка выпуска при неподписанном артефакте'],
'q06':['180 дней','365 дней'],
'q09':['два независимых согласования','успешный smoke-тест'],
'q10':['выше 2 процентов в течение пяти последовательных минут','руководитель выпуска'],
'q11':['15 минут бездействия','8 часов'],
'q14':['Журналы сборки хранятся 45 дней','События безопасности сохраняются 365 дней'],
'q15':['два независимых согласования','3 календарных дней после регистрации']}
def main():
    labels=json.loads((ROOT/'results/review_labels.json').read_text(encoding='utf-8-sig'))
    rows=[]
    for r in read_jsonl(ROOT/'results/generation_runs.jsonl'):
        key=f"{r['experiment_id']}/{r['question_id']}/{r['repeat']}"
        label=labels[key];ev=[]
        for pattern in PATTERNS.get(r['question_id'],[]):
            for sid,c in r['sources'].items():
                pos=c['text'].find(pattern)
                if pos<0:continue
                start=max(c['text'].rfind('.',0,pos)+1,c['text'].rfind('\n',0,pos)+1)
                end=c['text'].find('.',pos+len(pattern));end=len(c['text']) if end<0 else end+1
                ev.append({'fact':pattern,'source_id':sid,'doc_id':c['doc_id'],'chunk_id':c['chunk_id'],'chunk_offset_start':start,'chunk_offset_end':end,'doc_offset_start':c['start']+start,'doc_offset_end':c['start']+end,'quote':c['text'][start:end]})
                break
        rows.append({'experiment_id':r['experiment_id'],'question_id':r['question_id'],'repeat':r['repeat'],'answerable':r['answerable'],'factual_score':label['factual_score'],'grounded':label['grounded'],'citations_correct':label['citations_correct'],'correct_refusal':label['correct_refusal'],'rationale':label['rationale'],'evidence':json.dumps(ev,ensure_ascii=False),'cited_ids':','.join(re.findall(r'\[(S\d+)\]',r['answer'])),'answer_sha256':hashlib.sha256(r['answer'].encode()).hexdigest(),'reviewer':'assistant preliminary review; not independent human assessment'})
    write_csv(ROOT/'results/answer_review.csv',rows)
if __name__=='__main__':main()
