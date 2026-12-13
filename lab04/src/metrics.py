"""ЛР4, шаг 2: метрики классификации, формат, задержка, токены, стоимость, стабильность.

Запуск: python src/metrics.py
Результат: results/summary.csv, results/confusion_<модель>.png, results/repeat_stability.csv
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score)

LAB = Path(__file__).resolve().parents[1]
RES = LAB / "results"
CFG = json.loads((LAB / "config" / "experiment.json").read_text(encoding="utf-8"))
POS = CFG["positive_label"]
LABELS = ["phishing", "legitimate"]


def main():
    df = pd.read_csv(RES / "raw_results.csv")
    out = []
    for model, g in df.groupby("model", sort=False):
        y_true = g["expected"]
        # нераспарсенные ответы не выкидываем: для accuracy это ошибка,
        # для precision/recall — «фишинг не обнаружен» (как если бы система промолчала)
        y_pred = g["predicted"]
        t_bin, p_bin = y_true == POS, y_pred == POS
        y_pred_2 = p_bin.map({True: "phishing", False: "legitimate"})
        cm = confusion_matrix(y_true, y_pred_2, labels=LABELS)
        tp, fn, fp, tn = cm[0, 0], cm[0, 1], cm[1, 0], cm[1, 1]
        out.append({
            "model": model,
            "accuracy": accuracy_score(y_true, y_pred),
            "precision": precision_score(t_bin, p_bin, zero_division=0),
            "recall": recall_score(t_bin, p_bin, zero_division=0),
            "f1": f1_score(t_bin, p_bin, zero_division=0),
            "TP": tp, "FN": fn, "FP": fp, "TN": tn,
            "format_compliance": g["format_ok"].mean(),
            "parse_errors": int((~g["format_ok"]).sum()),
            "latency_mean": g["latency_s"].mean(),
            "latency_median": g["latency_s"].median(),
            "latency_p95": g["latency_s"].quantile(0.95),
            "prompt_tokens": int(g["prompt_tokens"].sum()),
            "completion_tokens": int(g["completion_tokens"].sum()),
            "reasoning_tokens": int(g["reasoning_tokens"].fillna(0).sum()),
        })
        for diff, gd in g.groupby("difficulty", sort=False):
            out[-1][f"acc_{diff}"] = accuracy_score(gd["expected"], gd["predicted"])

        fig, ax = plt.subplots(figsize=(4.2, 3.6), dpi=150)
        ax.imshow(cm, cmap="Blues")
        for i in range(2):
            for j in range(2):
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=14,
                        color="white" if cm[i, j] > cm.max() / 2 else "black")
        ax.set_xticks([0, 1], ["phishing", "legitimate"])
        ax.set_yticks([0, 1], ["phishing", "legitimate"])
        ax.set_xlabel("Предсказание модели")
        ax.set_ylabel("Эталон")
        ax.set_title(model)
        fig.tight_layout()
        fig.savefig(RES / f"confusion_{model}.png")
        plt.close(fig)

    summary = pd.DataFrame(out)
    summary.round(3).to_csv(RES / "summary.csv", index=False, encoding="utf-8-sig")
    print(summary.round(3).T.to_string())

    # стабильность: для каждого (модель, пример) сколько разных классов выдано в повторах
    reps = pd.read_csv(RES / "repeats.csv")
    base = df[df["id"].isin(CFG["repeat_ids"])][["model", "id", "predicted", "confidence"]]
    allruns = pd.concat([base.assign(repeat=0), reps[["model", "id", "predicted", "confidence", "repeat"]]])
    stab = allruns.groupby(["model", "id"]).agg(
        labels=("predicted", lambda s: "/".join(s.astype(str))),
        distinct_labels=("predicted", "nunique"),
        conf_min=("confidence", "min"), conf_max=("confidence", "max")).reset_index()
    stab.to_csv(RES / "repeat_stability.csv", index=False, encoding="utf-8-sig")
    print(stab.to_string())


if __name__ == "__main__":
    main()
