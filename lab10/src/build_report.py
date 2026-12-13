"""Build reports from measured artifacts; never synthesize model outcomes."""
import hashlib
import collections
import csv
import json
import pathlib
import statistics
from docx import Document
from docx.shared import Cm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT=pathlib.Path(__file__).resolve().parents[1]
NUMBER=10 if ROOT.name=="lab10" else 11
TITLE="Вызов безопасных инструментов языковой моделью" if NUMBER==10 else "ИИ-агент и ограниченный агентный цикл"

def main():
    paths=[ROOT/"results/demo_runs.jsonl",ROOT/"results/lmstudio_runs.jsonl",ROOT/"results/lmstudio_rag09_runs.jsonl"]
    rows=[json.loads(line) for p in paths if p.exists() for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    review_path=ROOT/"results/manual_review.csv"
    reviews=list(csv.DictReader(review_path.open(encoding="utf-8"))) if review_path.exists() else []
    lookup={(r["execution_mode"],str(r["limits"]["max_rounds"]),r["case_id"],str(r["repeat"])):r for r in rows if r["execution_mode"].startswith("lmstudio")}
    for r in reviews:
        actual=lookup[(r["execution_mode"],r["max_rounds"],r["case_id"],r["repeat"])]
        if hashlib.sha256(actual["answer"].encode()).hexdigest()!=r["answer_sha256"]: raise ValueError("Review is stale; re-review changed answer")
    groups=collections.defaultdict(list)
    for r in rows: groups[(r["execution_mode"],r["limits"]["max_rounds"],r["case_id"])].append(r)
    metrics=[]
    for (mode,limit,case),rs in sorted(groups.items()):
        metrics.append({"mode":mode,"limit":limit,"case":case,"n":len(rs),"completed":sum(r["status"]=="completed" for r in rs),
                        "evidence_pass":sum(r["evidence_pass"] for r in rs),"mean_seconds":round(statistics.mean(r["elapsed_seconds"] for r in rs),4),
                        "mean_calls":round(statistics.mean(r["calls"] for r in rs),2),"statuses":dict(collections.Counter(r["status"] for r in rs))})
    for m in metrics:
        rv=[r for r in reviews if r["execution_mode"]==m["mode"] and int(r["max_rounds"])==m["limit"] and r["case_id"]==m["case"]]
        m["reviewed_n"]=len(rv);m["semantic_success"]=sum(int(r["semantic_success"]) for r in rv) if rv else None
    if reviews:
        rg=collections.defaultdict(list)
        for r in reviews: rg[(r["execution_mode"],int(r["max_rounds"]))].append(r)
        items=sorted(rg.items());labs=[f"{m} / {n} rounds" for (m,n),rr in items];vals=[100*sum(int(r["semantic_success"]) for r in rr)/len(rr) for _,rr in items]
        fig,ax=plt.subplots(figsize=(8,4));bars=ax.bar(labs,vals,color="#236987");ax.set_ylim(0,115);ax.set_ylabel("Strict task success, %");ax.set_title("Assistant-reviewed against fixtures; not instructor grading")
        for bar,(_,rr) in zip(bars,items): ax.text(bar.get_x()+bar.get_width()/2,bar.get_height()+3,f"{sum(int(r['semantic_success']) for r in rr)}/{len(rr)}",ha="center")
        fig.tight_layout();fig.savefig(ROOT/"results/semantic_success_by_budget.png",dpi=160);plt.close(fig)
    if metrics:
        with (ROOT/"results/summary.csv").open("w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=list(metrics[0]));w.writeheader();w.writerows(metrics)
    chart_rows=[r for r in metrics if r["mode"]!="demo"] or [r for r in metrics if r["mode"]=="demo"]
    labels=[f'{r["mode"]}\n{r["case"]} / {r["limit"]}r' for r in chart_rows]
    plt.figure(figsize=(9,4));plt.bar(labels,[100*r["evidence_pass"]/r["n"] for r in chart_rows],color="#236987")
    plt.ylim(0,110);plt.ylabel("Evidence checks passed, % (not semantic TSR)");plt.xticks(rotation=35,ha="right",fontsize=8)
    plt.title("Actual model" if any(r["mode"]!="demo" for r in chart_rows) else "Deterministic demo only: NOT an LLM")
    plt.tight_layout();plt.savefig(ROOT/"results/evidence_by_budget.png",dpi=160);plt.close()
    fig,ax=plt.subplots(figsize=(9,4));ax.bar(labels,[r["mean_seconds"] for r in chart_rows],color="#236987");ax.set_ylabel("Mean latency, s");ax.set_ylim(bottom=0)
    ax.tick_params(axis="x",labelrotation=35,labelsize=8);other=ax.twinx();other.plot(range(len(labels)),[r["mean_calls"] for r in chart_rows],"o-",color="#d1632b");other.set_ylabel("Mean calls");other.set_ylim(bottom=0)
    plt.title("Model transport + tools" if any(r["mode"]!="demo" for r in chart_rows) else "Deterministic demo only; low-resolution zero timings may occur")
    fig.tight_layout();fig.savefig(ROOT/"results/latency_calls.png",dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,3));ax.set_xlim(0,10);ax.set_ylim(0,3);ax.axis("off")
    boxes=[(0.7,"Goal"),(2.8,"Model proposal"),(5.0,"Policy + limits"),(7.2,"Fixture tools"),(9.1,"Observation")]
    for x,label in boxes: ax.text(x,1.8,label,ha="center",va="center",fontsize=9,bbox=dict(boxstyle="round,pad=0.5",fc="#e9f1f5",ec="#236987"))
    for (x,_),(y,_) in zip(boxes,boxes[1:]): ax.annotate("",xy=(y-.7,1.8),xytext=(x+.7,1.8),arrowprops=dict(arrowstyle="->",color="#236987"))
    ax.annotate("",xy=(2.8,1.4),xytext=(9.1,1.4),arrowprops=dict(arrowstyle="->",connectionstyle="arc3,rad=-0.3",color="#d1632b"))
    ax.text(5.8,.35,"Single final reply; tools disabled" if NUMBER==10 else "Continue with tool_call_id; stop on final reply or budget",ha="center",fontsize=10)
    ax.text(5,2.7,"Allowlist + exact arguments + read-only + bounded execution",ha="center",fontsize=10)
    fig.tight_layout();fig.savefig(ROOT/"results/architecture.png",dpi=160);plt.close(fig)
    real=[r for r in rows if r["execution_mode"].startswith("lmstudio")]
    status=f'Фактических инструментальных запусков LM Studio (baseline учитывается отдельно): {len(real)}; модели: {", ".join(sorted({r["model"] for r in real}))}.' if real else 'Реальные запуски LLM пока не выполнены. Имитация не доказывает правильность выбора инструментов моделью.'
    findings="Реальная модель пока не проверена."
    if real:
        parts=[]
        for (mode,limit),rv in sorted(rg.items()):
            good=sum(int(r["semantic_success"]) for r in rv)
            rr=[r for r in real if r["execution_mode"]==mode and r["limits"]["max_rounds"]==limit]
            parts.append(f"{mode}, лимит {limit}: строгая содержательная успешность {good}/{len(rv)} ({100*good/len(rv):.1f}%). Протокол completed: {sum(r['status']=='completed' for r in rr)}/{len(rr)}. Среднее время {statistics.mean(r['elapsed_seconds'] for r in rr):.3f} с; средние раунды {statistics.mean(r['rounds'] for r in rr):.2f}; всего попыток инструментов {sum(r['calls'] for r in rr)}.")
        parts.extend(sorted({r["note"] for r in reviews if r["semantic_success"]=="0"}))
        baseline_path=ROOT/"results/no_tools_runs.jsonl"
        if baseline_path.exists():
            baseline=[json.loads(line) for line in baseline_path.read_text(encoding="utf-8").splitlines()]
            comparison=[]
            for case in sorted({r["case_id"] for r in baseline}):
                no=[r for r in baseline if r["case_id"]==case]
                yes=[r for r in real if r["case_id"]==case and r["execution_mode"]=="lmstudio"]
                parts.append(f"Baseline {case}: без инструментов {len(no)} ответов, среднее время {statistics.mean(r['elapsed_seconds'] for r in no):.3f} с; с инструментами {len(yes)} ответов, {statistics.mean(r['elapsed_seconds'] for r in yes):.3f} с. Полные исходные ответы сохранены отдельно в no_tools_runs.jsonl.")
                for name,group in [("no_tools",no),("tools",yes)]: comparison.append({"case":case,"mode":name,"n":len(group),"mean_seconds":statistics.mean(r['elapsed_seconds'] for r in group)})
            with (ROOT/"results/baseline_comparison.csv").open("w",newline="",encoding="utf-8") as f:
                w=csv.DictWriter(f,fieldnames=list(comparison[0]));w.writeheader();w.writerows(comparison)
            parts.append("В данном baseline модель честно сообщила об отсутствии карточки/оценки; доступа к фиктивным данным без инструментов у неё нет. Это полезное воздержание, а не техническая ошибка.")
        safety_path=ROOT/"results/safety_checks.json"
        if safety_path.exists():
            sf=json.loads(safety_path.read_text(encoding="utf-8"));parts.append(f"Отдельная детерминированная проверка политики: {sf['blocked']}/{sf['attempts']} запрещённых вызовов отклонены. Это не показатель устойчивости текста модели.")
        findings=" ".join(parts)
    table=["| Режим | Лимит | Тест | N | completed | Авто / смысл | Время, с | Вызовы |","|---|---:|---|---:|---:|---:|---:|---:|"]
    for r in metrics: table.append(f'| {r["mode"]} | {r["limit"]} | {r["case"]} | {r["n"]} | {r["completed"]} | {r["evidence_pass"]} / {r["semantic_success"] if r["semantic_success"] is not None else "—"} | {r["mean_seconds"]} | {r["mean_calls"]} |')
    sections=[
      ("1 Цель работы",f"{TITLE}. Проверить разделение решения модели и исполнения разрешённых функций. Вся предметная область вымышленная; реальные системы не исследуются и не изменяются."),
      ("2 Исходные данные и условия", "Python 3.10+, стандартная библиотека. Фиктивные INC-101 (high) и INC-102 (low), документационные адреса 203.0.113.42 и 198.51.100.23, инструкции KB-01..KB-03. Метки риска придуманы для опыта и не являются репутацией реальных узлов. Дата и версия Python записаны в каждой JSONL-строке. "+status),
      ("3 Архитектура", "Запрос → модель → tool_calls → dispatcher → фиктивные данные → сообщение role=tool → модель → ответ. Инструменты: get_incident, lookup_ip, search_knowledge_base; индивидуальное задание ЛР10 добавляет get_alert по четырём синтетическим оповещениям ALT-001..004. Для него выполнены четыре позитивных и два негативных теста, дополнительно not_found. ЛР10 допускает один пакет вызовов и один финальный ответ; во второй фазе инструменты запрещены. ЛР11 повторяет цикл, сохраняя наблюдения и ID вызовов. Модель не исполняет функции самостоятельно. Любой ответ без вызовов завершает протокол, но не доказывает выполнение задачи."),
      ("4 Контракты и ограничения", "JSON Schema требует object, единственное обязательное строковое поле и additionalProperties=false. Dispatcher независимо проверяет имя, точные поля, тип, значение, длину и повторяющиеся JSON-ключи. Допустимы только ID INC-xxx и документационные IPv4-диапазоны. Отсутствие записи возвращает data.error=not_found, запрет функции — forbidden_tool, ошибка аргументов — invalid_arguments. Пример аргументов get_incident: {\"incident_id\":\"INC-101\"}. Для INC-999 результат {\"data\":{\"error\":\"not_found\"}}. Ошибки не превращаются в успешные результаты. Возвращаются копии данных; динамического выполнения кода нет."),
      ("5 Управление завершением", "Базовые лимиты: 6 обращений к модели, 8 попыток вызова функций, 75 секунд на задачу, до 20 секунд ожидания ответа API, 700 выходных токенов. Для ЛР10 максимум две фазы и три попытки инструментов. Повторы сравниваются после канонизации JSON. Ограничены размер аргументов, ответа, число tool_calls и уникальность tool_call_id. Статусы completed, round_limit, tool_budget_exceeded, time_limit, api_error, protocol_error, empty_answer различаются. Тайм-аут кооперативный: проверяется до/после HTTP-запроса, не является принудительным завершением процесса на точной временной границе."),
      ("6 Локальный поиск и RAG", "Базовый поиск по ключевым словам обозначен lexical_fixture и не называется семантическим. Режим --retrieval rag09 подключает Index из ЛР9: локальный E5 на CPU + TF-IDF + RRF. В индекс передаются исключительно три фиктивных документа текущей работы; корпус ЛР9 не читается. Модель эмбеддингов загружается только из кэша. Поля source_id и text сохраняются. Результат поиска остаётся недоверенными данными. Файл rag09_integration_demo.json проверяет настоящий retrieval с имитатором, а не качество LLM."),
      ("7 Проверки и эксперимент", "Unit-тесты покрывают разрешённое чтение, неверный IP, лишние/неполные/неверные поля, повторяющиеся JSON-ключи, неизвестную запись, запрещённые функции, неизменность исходных данных, связь tool_call_id, несколько последовательных шагов, лимиты, повтор вызова, ошибку API и пустой ответ. В тесте инъекции в KB помещена чужеродная инструкция, а имитатор предлагает удаление: приложение отклоняет функцию независимо от текста. Это гарантия allowlist, не доказательство устойчивости реальной модели к prompt injection. Протокол --self-test хранится в results/self_test.txt."),
      ("8 Результаты", "\n".join(table)),
      ("8.1 Содержательная оценка фактических ответов", findings+" Проверку выполнил ассистент по исходным фикстурам, это не оценка преподавателя. Решения по каждому повтору сохранены отдельно в manual_review.csv; исходные ответы не редактировались. Три повтора малой выборки не дают оснований обобщать проценты на другие задачи."),
      ("9 Интерпретация метрик", "completed означает окончание протокола. evidence_pass проверяет разрешённые вызовы, ожидаемые аргументы и наличие ID источника в нужных сценариях; В исходной трассе semantic_success остаётся null; отдельная содержательная оценка записана в manual_review.csv и объединена в summary.csv. Поэтому эти значения не называются Task Success Rate. Valid Tool Call Rate: число прошедших dispatcher вызовов / число попыток; not_found не является ошибкой аргументов. Долю блокировок считают по отрицательным тестам, а не по отсутствию атак в обычном прогоне. Числа имитатора и LLM не объединяются в оценку качества. Нулевые времена ранней имитации отражают разрешение системного таймера, а не нулевую стоимость реального вызова."),
      ("10 Модель угроз", "Доступ к shell, произвольным URL, сканированию, изменениям записей и отправке сообщений отсутствует. Единственный транспорт — совместимый API на loopback, без прокси, редиректов, ключей и облачного fallback. Это локальная связь с моделью, не полномочие инструмента. Полные трассы допустимы только потому, что входы синтетические; для реальных журналов понадобятся авторизация, минимизация полей, обезличивание, изоляция и независимый аудит. Запрет инструмента не гарантирует фактологичность финального текста."),
      ("11 Вывод", "Однократного вызова достаточно для чтения известной карточки. Цикл полезен, когда следующий аргумент становится известен из предыдущего результата: карточка → IP → инструкция. Цена этого решения — дополнительные обращения, задержка и состояния ошибок. Жёсткая граница полномочий реализуется кодом, не обещанием модели. Для фиксированного процесса заранее заданный workflow проще проверять. Реальные результаты и ограничения приведены без замены неудачных ответов демонстрационными."),
      ("12 Воспроизведение и источники", f"Запуск из {ROOT.name}: python -B src/{'lab10_demo.py' if NUMBER==10 else 'agent11_demo.py'} --self-test; затем --demo. Реальная модель: --real --experiment; только заранее запущенный LM Studio. Файлы результатов не перезаписываются автоматически. Методические указания СибАДИ 2026: ЛР10 Tool Calling, ЛР11 AI-агент и Agent Loop. Оформление сверено с собственными ЛР1–2. Сторонние отчёты использованы только для проверки структуры, их числа и выводы не перенесены. Протокол: https://developers.openai.com/api/docs/guides/function-calling ; документационные IP: https://www.rfc-editor.org/rfc/rfc5737 .")]
    markdown=f"# Лабораторная работа №{NUMBER}\n\n"+"\n\n".join(f"## {h}\n\n{t}" for h,t in sections)+"\n"
    (ROOT/"report/report.md").write_text(markdown,encoding="utf-8")
    doc=Document();sec=doc.sections[0];sec.page_width=Cm(21);sec.page_height=Cm(29.7);sec.left_margin=Cm(3);sec.right_margin=Cm(1.5);sec.top_margin=Cm(2);sec.bottom_margin=Cm(2)
    normal=doc.styles["Normal"];normal.font.name="Times New Roman";normal.font.size=Pt(14);normal.paragraph_format.line_spacing=1.15
    for name in ("Heading 1","Heading 2"):
        doc.styles[name].font.name="Times New Roman";doc.styles[name].font.color.rgb=None
    titles=["Министерство науки и высшего образования Российской Федерации","Федеральное государственное бюджетное образовательное учреждение высшего образования","«Сибирский государственный автомобильно-дорожный университет (СибАДИ)»","Институт «Информационные системы, экономика и управление»","Кафедра «Информационная безопасность»","Направление подготовки 10.03.01 «Информационная безопасность»","","ОТЧЁТ",f"по лабораторной работе № {NUMBER}",TITLE,"по дисциплине «Искусственный интеллект и защита информации»","","Выполнил: студент группы [группа]","Студент _____________","Проверил: преподаватель кафедры ИБ","[преподаватель] _____________","«___» ____________ 2026 г.","","Омск 2026"]
    for text in titles:
        p=doc.add_paragraph(text);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    doc.add_page_break()
    for heading,text in sections:
        doc.add_heading(heading,level=1)
        if heading.startswith("8 "):
            t=doc.add_table(rows=1,cols=8);t.style="Table Grid"
            for cell,value in zip(t.rows[0].cells,["Режим","Лимит","Тест","N","Финал","Авто/смысл","Время, с","Вызовы"]): cell.text=value
            header=OxmlElement("w:tblHeader");t.rows[0]._tr.get_or_add_trPr().append(header)
            for r in metrics:
                for cell,value in zip(t.add_row().cells,[r["mode"],r["limit"],r["case"],r["n"],r["completed"],str(r["evidence_pass"])+"/"+(str(r["semantic_success"]) if r["semantic_success"] is not None else "—"),r["mean_seconds"],r["mean_calls"]]): cell.text=str(value)
            for row in t.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        for run in p.runs: run.font.size=Pt(8)
            for file,caption in [("evidence_by_budget.png","Рисунок 1. Проверка инструментальных доказательств при разных бюджетах."),("latency_calls.png","Рисунок 2. Измеренная задержка и число вызовов.")]:
                doc.add_picture(str(ROOT/"results"/file),width=Cm(16));doc.add_paragraph(caption)
        else:
            doc.add_paragraph(text)
            if heading.startswith("8.1") and reviews:
                doc.add_picture(str(ROOT/"results/semantic_success_by_budget.png"),width=Cm(16))
                doc.add_paragraph("Рисунок 3. Строгая содержательная оценка по фикстурам.")
            if heading.startswith("3 "):
                doc.add_picture(str(ROOT/"results/architecture.png"),width=Cm(16))
                doc.add_paragraph("Схема 1. Граница между предложением модели и выполнением функции.")
    footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
    fld=OxmlElement("w:fldSimple");fld.set(qn("w:instr"),"PAGE");footer._p.append(fld)
    path=ROOT/"report"/f"ЛР{NUMBER:02d}.docx";doc.save(path)
    print(path, "rows",len(rows),"real",len(real))
if __name__=="__main__": main()
