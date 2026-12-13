"""ЛР6: автоматическая проверка, сводные метрики, стоимость и графики.

Запуск: python src/metrics.py
Нужны results/raw_results.csv, results/repeats.csv и ручные оценки results/manual_scores.csv
(для заданий типа «анализ» и «код/логика», шкала 0-2).
Результаты: results/summary.csv, results/summary_by_type.csv, results/cost.json, results/*.png
"""
import json
import re
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
RES = LAB / "results"
# тариф OpenRouter для z-ai/glm-5.3-flash на 25.10.2026, $ за 1 млн токенов
PRICE_IN, PRICE_OUT = 0.15, 0.50


def _norm(v):
    return str(v).strip().lower().replace("ё", "е")


def auto_check(test: dict, answer: str) -> dict:
    """Объективная проверка там, где есть эталон: метка или поля JSON. Балл 0-2."""
    if test["check"] == "label":
        got = _norm(re.sub(r"[^\w\s]", "", answer or ""))
        ok = got == _norm(test["expected"])
        partial = _norm(test["expected"]) in got  # метка верная, но с лишним текстом
        return {"auto_score": 2 if ok else (1 if partial else 0), "format_ok": ok}
    if test["check"] == "json_fields":
        text = (answer or "").strip()
        fenced = text.startswith("```")
        text = text.strip("`").removeprefix("json").strip()
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            return {"auto_score": 0, "format_ok": False}
        exp = test["expected"]
        if not isinstance(obj, dict):
            return {"auto_score": 0, "format_ok": False}
        def equal(got, expected):
            if isinstance(expected, bool):
                return type(got) is bool and got == expected
            if isinstance(expected, (int, float)):
                return type(got) in (int, float) and got == expected
            return isinstance(got, str) and _norm(got) == _norm(expected)
        correct = sum(equal(obj.get(k), v) for k, v in exp.items())
        score = 2 if correct == len(exp) else (1 if correct >= len(exp) / 2 else 0)
        return {"auto_score": score, "format_ok": not fenced, "fields_correct": f"{correct}/{len(exp)}"}
    return {"auto_score": None, "format_ok": None}


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    raw=pd.read_csv(RES/"raw_results.csv")
    man=pd.read_csv(RES/"manual_scores.csv")
    df=raw.merge(man,on=["test_id","backend"],how="left",validate="one_to_one")
    df["score"]=df["auto_score"].fillna(df["manual_score"])
    if df["score"].isna().any():raise ValueError("Missing assessment; do not silently average partial scores")
    df.to_csv(RES/"scored_results.csv",index=False,encoding="utf-8-sig")
    rows=[]
    for b,g in df.groupby("backend"):
        rows.append({"backend":b,"model":g["model"].iloc[0],"n":len(g),"mean_score_0_2":g["score"].mean(),"share_fully_correct":(g["score"]==2).mean(),"latency_mean_s":g["latency_s"].mean(),"latency_median_s":g["latency_s"].median(),"latency_p95_s":g["latency_s"].quantile(.95),"ttft_median_s":g["ttft_s"].median(),"tokens_per_s_median":g["tokens_per_s"].median(),"prompt_tokens":int(g["prompt_tokens"].sum()),"completion_tokens":int(g["completion_tokens"].sum()),"errors":int(g["error"].notna().sum()),"truncated":int((g["finish_reason"]=="length").sum())})
    summary=pd.DataFrame(rows);summary.to_csv(RES/"summary.csv",index=False,encoding="utf-8-sig")
    by_type=df.pivot_table(index="type",columns="backend",values="score",aggfunc="mean")
    by_type.to_csv(RES/"summary_by_type.csv",encoding="utf-8-sig")
    reps=pd.read_csv(RES/"repeats.csv")
    stab=reps.groupby(["backend","test_id"]).agg(n=("answer","size"),lat_mean=("latency_s","mean"),lat_std=("latency_s","std"),lat_min=("latency_s","min"),lat_max=("latency_s","max"),distinct_answers=("answer","nunique"))
    stab.to_csv(RES/"repeat_stability.csv",encoding="utf-8-sig")
    pricing=json.loads((RES/"pricing_snapshot.json").read_text(encoding="utf-8"))
    p=pricing["model"]["pricing"];c=df[df.backend=="cloud"]
    estimate=float(c.prompt_tokens.sum())*float(p["prompt"])+float(c.completion_tokens.sum())*float(p["completion"])
    all_cloud=[json.loads(line) for line in (RES/"cloud_runs.jsonl").read_text(encoding="utf-8").splitlines()]
    cost={"source":pricing["source"],"retrieved_at":pricing["retrieved_at"],"model":pricing["model"]["id"],"price_input_per_million":float(p["prompt"])*1e6,"price_output_per_million":float(p["completion"])*1e6,"main_requests":len(c),"main_input_tokens":int(c.prompt_tokens.sum()),"main_output_tokens":int(c.completion_tokens.sum()),"main_cost_list_usd":estimate,"main_reported_usd":float(c.cost_usd.sum()),"all_requests":len(all_cloud),"all_reported_usd":sum(x.get("cost_usd") or 0 for x in all_cloud),"per_request_usd":estimate/len(c),"per_1000_usd":estimate/len(c)*1000,"per_100000_usd":estimate/len(c)*100000,"assumptions":"Same mean token counts, no volume discount, no cache discount in list-price estimate. Reported API cost may include cache discounts. Local API fee=0, energy/hardware/admin not measured."}
    (RES/"cost.json").write_text(json.dumps(cost,ensure_ascii=False,indent=2),encoding="utf-8")
    labels={"local":"Qwen3.5-4B local","cloud":"GLM-5.3-Flash cloud"}
    ax=by_type.rename(columns=labels).plot.bar(figsize=(8,4),rot=0);ax.set_ylim(0,2.1);ax.set_ylabel("Score 0–2");ax.set_xlabel("");plt.tight_layout();plt.savefig(RES/"quality_by_type.png",dpi=160);plt.close()
    fig,ax=plt.subplots(figsize=(7,4));keys=list(summary.backend);ax.boxplot([df[df.backend==b].latency_s for b in keys],tick_labels=[labels[b] for b in keys]);ax.set_ylabel("Full response, seconds");plt.tight_layout();plt.savefig(RES/"latency_boxplot.png",dpi=160);plt.close()
    fig,ax=plt.subplots(figsize=(7,4));ax.bar([labels[b] for b in keys],[summary[summary.backend==b].ttft_median_s.iloc[0] for b in keys]);ax.set_ylabel("Median first visible content, seconds");plt.tight_layout();plt.savefig(RES/"ttft.png",dpi=160);plt.close()
    fig,ax=plt.subplots(figsize=(7,4))
    for b in keys:
        x=cost["per_1000_usd"] if b=="cloud" else 0;y=summary[summary.backend==b].mean_score_0_2.iloc[0]
        ax.scatter(x,y);ax.annotate(labels[b],(x,y),xytext=(0,12 if b=="cloud" else -20),textcoords="offset points",ha="center")
    ax.margins(x=.5,y=.7);ax.set_xlabel("API fee per 1,000 requests, USD (local excludes TCO)");ax.set_ylabel("Mean score 0–2");plt.tight_layout();plt.savefig(RES/"cost_quality.png",dpi=160);plt.close()
    print(summary.to_string(index=False));print(json.dumps(cost,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
