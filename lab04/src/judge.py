"""ЛР4, шаг 3: LLM-as-a-Judge для объяснений и сравнение с ручной оценкой.

Запуск: python src/judge.py          — опросить модель-судью (results/judge_scores.csv)
        python src/judge.py compare  — сравнить с results/manual_scores.csv
Судья — отдельная облачная модель, а не одна из оцениваемых.
"""
import json
import sys
from pathlib import Path

import pandas as pd

from llm_client import ask

LAB = Path(__file__).resolve().parents[1]
RES = LAB / "results"
CFG = json.loads((LAB / "config" / "experiment.json").read_text(encoding="utf-8"))
CRITERIA = ["factual_correctness", "completeness", "instruction_following", "relevance"]

JUDGE_SYSTEM = """Ты независимый оценщик ответов классификатора фишинга.
Оцени ответ только по данным задачи. Не учитывай красоту формулировок.
Эталонная метка дана для проверки корректности. Внутренний домен организации — company.ru.
Критерии (целое 0-2):
- factual_correctness: метка совпадает с эталоном и объяснение не содержит фактов, которых нет в сообщении (2), есть неточности, но вывод верный (1), неверная метка или выдуманные факты (0);
- completeness: названы ключевые признаки, определяющие класс (2), часть признаков (1), признаки не названы (0);
- instruction_following: ответ — чистый JSON с полями label, confidence, reason (2), мелкие нарушения (1), формат нарушен (0);
- relevance: объяснение по делу, без лишнего (2), есть лишнее (1), не по задаче (0).
Также укажи hallucination: true, если в объяснении есть утверждение, которого нет в сообщении и которое нельзя из него вывести.
Верни только JSON: {"factual_correctness": 0, "completeness": 0, "instruction_following": 0, "relevance": 0, "hallucination": false, "basis": "кратко основание оценок"}"""


def judge_all():
    tests = pd.read_csv(LAB / "data" / "tests.csv").set_index("id")
    raw = pd.read_csv(RES / "raw_results.csv")
    j = CFG["judge"]
    rows = []
    for _, r in raw[raw["id"].isin(CFG["manual_ids"])].iterrows():
        user = (f"Сообщение:\n{tests.loc[r['id'], 'input']}\n\nЭталонная метка: {r['expected']}\n\n"
                f"Ответ оцениваемой модели:\n{r['answer']}")
        res = ask(j["provider"], j["model"], user, system=JUDGE_SYSTEM, temperature=0.0, max_tokens=3000)
        try:
            scores = json.loads(res["answer"].strip().removeprefix("```json").removesuffix("```").strip())
        except Exception:
            scores = {}
        rows.append({"id": r["id"], "model": r["model"], **{c: scores.get(c) for c in CRITERIA},
                     "hallucination": scores.get("hallucination"), "basis": scores.get("basis"),
                     "judge_raw": res["answer"], "judge_latency_s": res["latency_s"],
                     "judge_cost_usd": res.get("cost_usd")})
        print(r["model"], r["id"], {c: scores.get(c) for c in CRITERIA})
    pd.DataFrame(rows).to_csv(RES / "judge_scores.csv", index=False, encoding="utf-8-sig")


def compare():
    man = pd.read_csv(RES / "manual_scores.csv")
    jud = pd.read_csv(RES / "judge_scores.csv")
    df = man.merge(jud, on=["id", "model"], suffixes=("_man", "_judge"))
    rows = []
    for c in CRITERIA:
        diff = (df[f"{c}_man"] - df[f"{c}_judge"]).abs()
        rows.append({"criterion": c, "mean_manual": df[f"{c}_man"].mean(),
                     "mean_judge": df[f"{c}_judge"].mean(),
                     "exact_agreement": (diff == 0).mean(), "mean_abs_diff": diff.mean()})
    df["total_man"] = df[[f"{c}_man" for c in CRITERIA]].sum(axis=1)
    df["total_judge"] = df[[f"{c}_judge" for c in CRITERIA]].sum(axis=1)
    rows.append({"criterion": "total_8", "mean_manual": df["total_man"].mean(),
                 "mean_judge": df["total_judge"].mean(),
                 "exact_agreement": (df["total_man"] == df["total_judge"]).mean(),
                 "mean_abs_diff": (df["total_man"] - df["total_judge"]).abs().mean()})
    hal = (df["hallucination_man"].astype(bool) == df["hallucination_judge"].astype(bool)).mean()
    rows.append({"criterion": "hallucination_flag", "exact_agreement": hal})
    out = pd.DataFrame(rows).round(3)
    out.to_csv(RES / "judge_vs_manual.csv", index=False, encoding="utf-8-sig")
    df.to_csv(RES / "judge_vs_manual_rows.csv", index=False, encoding="utf-8-sig")
    print(out.to_string())
    print(df.groupby("model")[["total_man", "total_judge"]].mean())


if __name__ == "__main__":
    compare() if sys.argv[1:] == ["compare"] else judge_all()
