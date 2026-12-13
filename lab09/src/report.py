"""Build figures and LR1-style report from measured results; no synthetic metrics."""
import csv,json,copy,statistics
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Cm,Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from evaluate import read_jsonl,write_csv
ROOT=Path(__file__).resolve().parents[1]
def read_csv(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def summarize_generation():
    p=ROOT/'results/answer_review.csv'
    if not p.exists():return []
    review=read_csv(p);runs=read_jsonl(ROOT/'results/generation_runs.jsonl');rows=[]
    for cfg in dict.fromkeys(r['experiment_id'] for r in runs):
        answers=[r for r in runs if r['experiment_id']==cfg and 'error' not in r];reviews=[r for r in review if r['experiment_id']==cfg]
        if len(answers)!=len(reviews):raise ValueError('Every actual answer must be reviewed')
        yes=[r for r in reviews if r['answerable']=='True'];no=[r for r in reviews if r['answerable']=='False']
        rows.append({'experiment_id':cfg,'n_runs':len(answers),'n_answerable_runs':len(yes),'n_unanswerable_runs':len(no),'mean_factual_0_2':statistics.mean(int(r['factual_score']) for r in yes),'fully_correct_fraction':statistics.mean(int(r['factual_score'])==2 for r in yes),'grounded_fraction':statistics.mean(int(r['grounded']) for r in yes),'citations_correct_fraction':statistics.mean(int(r['citations_correct']) for r in yes),'refusal_fraction':statistics.mean(int(r['correct_refusal']) for r in no),'mean_context_chars':statistics.mean(r['context_chars'] for r in answers),'mean_prompt_tokens':statistics.mean(r['usage']['prompt_tokens'] for r in answers),'mean_generation_s':statistics.mean(r['generation_s'] for r in answers)})
    write_csv(ROOT/'results/generation_summary.csv',rows);return rows

def figures(rows,gen):
    vals=[r for r in rows if r['experiment_id'] in ['dense_300_100_k4','dense_600_100_k4','dense_1200_100_k4']]
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
    fig,ax=plt.subplots(figsize=(7,3.8));xs=[int(r['chunk_size_chars']) for r in vals]
    ax.plot(xs,[float(r['hit_at_k']) for r in vals],marker='o',label='Hit@4');ax.plot(xs,[float(r['mrr_at_k']) for r in vals],marker='x',linestyle='--',label='MRR@4')
    ax.set(xlabel='Размер фрагмента, символы',ylabel='Метрика',ylim=(0,1.08),xticks=xs,title='Документные метрики: потолок на простом корпусе')
    ax.grid(alpha=.25);ax.legend();fig.tight_layout();fig.savefig(ROOT/'figures/metric_by_chunk_size.png',dpi=180);plt.close(fig)
    if gen:
        fig,ax=plt.subplots(figsize=(7,3.8))
        for r in gen:
            x=r['mean_context_chars'];y=r['mean_factual_0_2'];ax.scatter(x,y,s=70);ax.annotate(r['experiment_id'].replace('dense_',''),(x,y),xytext=(7,-14),textcoords='offset points')
        ax.set(xlabel='Средний контекст 15 вопросов, символы',ylabel='Оценка фактов, 0–2 (20 ответов)',ylim=(0,2.1),title='Реальная генерация: качество и размер контекста')
        ax.grid(alpha=.25);fig.tight_layout();fig.savefig(ROOT/'figures/quality_vs_context.png',dpi=180);plt.close(fig)
    vals=[r for r in rows if r['experiment_id'].startswith('budget_')]
    fig,ax=plt.subplots(figsize=(7,3.5));ax.bar([r['chunk_size_chars'] for r in vals],[float(r['recall_at_k']) for r in vals],color='#476f99');ax.set(xlabel='Размер фрагмента, символы',ylabel='Recall',ylim=(0,1.05),title='Бюджет контекста 1300 символов, k ≤ 8');fig.tight_layout();fig.savefig(ROOT/'figures/equal_budget.png',dpi=180);plt.close(fig)

def main():
    rows=read_csv(ROOT/'results/summary.csv');gen=summarize_generation();figures(rows,gen)
    manifest=json.loads((ROOT/'results/manifest.json').read_text(encoding='utf-8'));docs=read_jsonl(ROOT/'data/corpus.jsonl');questions=read_jsonl(ROOT/'data/questions.jsonl')
    template=Document(next((ROOT.parent/'lab01/report').glob('*.docx')));doc=Document()
    for child in list(doc.styles.element):doc.styles.element.remove(child)
    for child in template.styles.element:doc.styles.element.append(copy.deepcopy(child))
    sec=doc.sections[0];sec.top_margin=Cm(2);sec.bottom_margin=Cm(2);sec.left_margin=Cm(3);sec.right_margin=Cm(1.5)
    sec.page_width=Cm(21);sec.page_height=Cm(29.7)
    for p in template.paragraphs:
        if p.text.startswith('1 Цель'):break
        el=copy.deepcopy(p._p)
        for t in el.iter(qn('w:t')):
            if t.text:t.text=t.text.replace('лабораторной работе № 1','лабораторной работе № 9').replace('ПЕРВОЕ ЗНАКОМСТВО С БОЛЬШИМИ ЯЗЫКОВЫМИ МОДЕЛЯМИ ЧЕРЕЗ API','ПОВЫШЕНИЕ КАЧЕСТВА RAG-СИСТЕМЫ')
        doc._body._body.insert(len(doc._body._body)-1,el)
    doc.core_properties.title='Лабораторная работа 9 — оптимизация качества RAG';doc.core_properties.author='Студент';doc.core_properties.subject='Измеренный учебный эксперимент, 08.12.2026'
    def p(t):return doc.add_paragraph(t)
    def h(t):return doc.add_heading(t,level=1)
    def table(headers,vals):
        t=doc.add_table(rows=1,cols=len(headers));t.style='Table Grid'
        for c,s in zip(t.rows[0].cells,headers):c.text=str(s)
        for row in vals:
            for c,s in zip(t.add_row().cells,row):c.text=str(s)
        for row in t.rows:
            for c in row.cells:
                for pa in c.paragraphs:
                    pa.paragraph_format.first_line_indent=Cm(0);pa.paragraph_format.space_after=Pt(3);pa.paragraph_format.space_before=Pt(3)
                    for r in pa.runs:r.font.size=Pt(10)
        for c in t.rows[0].cells:
            for pa in c.paragraphs:
                for r in pa.runs:r.bold=True
        spacer=doc.add_paragraph();spacer.paragraph_format.space_after=Pt(3);spacer.paragraph_format.space_before=Pt(0)
        return t
    def image(name,caption):
        pic=doc.add_picture(str(ROOT/'figures'/name),width=Cm(15.7))
        pp=doc.paragraphs[-1];pp.paragraph_format.space_before=Pt(12);pp.paragraph_format.space_after=Pt(6);pp.paragraph_format.line_spacing=1.0
        pa=p(caption);pa.alignment=WD_ALIGN_PARAGRAPH.CENTER
    h('1 Цель и гипотеза')
    p('Цель — экспериментально исследовать качество RAG, разделяя поиск источника и генерацию ответа. Проверялась гипотеза: лексический компонент и гибридный поиск лучше находят точные обозначения CI-GATE-42 и CI-GATE-24, а уменьшение контекста снижает затраты без потери фактов. Отрицательный результат гипотезы допустим и не заменяется искусственным улучшением чисел.')
    p('Предметная область — учебный отдел безопасной разработки, продолжение архитектуры ЛР7–8. Раздел 8 методических указаний позволяет выбрать область. В таблице ЛР9 вариант 3 означает «Отдел кадров», поэтому данная работа не называется вариантом 3. Корпус создан заново и зафиксирован; идентичность его данным ЛР8 не заявляется. Все регламенты и числа вымышлены, не являются рабочими политиками организации.')
    h('2 Данные и устройство стенда')
    p(f'В корпусе {len(docs)} документов, {sum(len(d["text"]) for d in docs)} символов. Контрольный набор: 15 ответимых вопросов, включая два многодокументных, и 5 заведомо неответимых. Эталоны содержат устойчивые doc_id и проверяемые факты; вопросы без ответа исключены из метрик поиска. Корпус и эталоны подготовлены до измерений, их SHA-256 сохранены в results/manifest.json.')
    table(['doc_id','Содержание','Символы'],[(d['doc_id'],d['title'],len(d['text'])) for d in docs])
    p('Схема: корпус → ACL-фильтр → символьные фрагменты → E5/TF-IDF → RRF → дополнительное переранжирование → ограничение контекста → локальная LLM → независимая оценка фактов и ссылок. Поиск не выполняет внешних действий. Результаты всех 260 поисковых запусков сохраняют текст, chunk_id, doc_id, start/end, оценки, кандидатов и фактически переданный контекст.')
    p(f'Среда: Python {manifest["python"]}, Windows, CPU-поиск в 2 потока. Модель intfloat/multilingual-e5-small, revision {manifest["embedding_revision"]}. Эмбеддинги: 384 измерения, нормирование, префиксы query: и passage:. Токенизатор E5 ограничивает вход 512 токенами; единицы размера фрагмента — символы, не токены. Фактический максимум E5 — 297 токенов, ни один фрагмент не обрезан лимитом 512 (results/tokenization.csv). Все зависимости с версиями — requirements.txt; сетевое получение весов во время эксперимента отключено.')
    h('3 План и правила сравнения')
    p('База: 600 символов, overlap 100, dense, k=4. По одному фактору менялись размер (300/600/1200), перекрытие (0/100/200), k (2/4/8). Затем выполнены TF-IDF, hybrid и feature-rerank. Во всех сериях одинаковые документы и вопросы. Отдельно проверен контекстный бюджет 1300 символов при k≤8; это комбинированная серия, не однофакторный эксперимент.')
    p('Hit@k = наличие хотя бы одного эталона; Recall@k = доля найденных эталонных документов; MRR@k = обратный ранг первого эталона, усреднённый по вопросам. Повторные doc_id удаляются, сохраняя первое появление, но k означает число фрагментов. Метрики вычисляются по реально переданному контексту после бюджетного ограничения. Отказ и качество ответа не выводятся из этих метрик.')
    p('TF-IDF использует символьные 3–5-граммы. RRF суммирует 1/(60+rank) двух ранжирований. Второй этап ранжирует те же 12 hybrid-кандидатов фиксированным баллом 0.50·dense + 0.35·TF-IDF + 0.15·доля совпавших слов. Это учебная feature-based модель, не нейронный cross-encoder. Настройки не подгонялись по ответам LLM; нейронное переранжирование остаётся расширением.')
    h('4 Результаты поиска')
    p('Таблица 1 — Исходные измерения; обозначение: способ / размер / overlap / k.')
    table(['Конфигурация','N','Hit','Recall','MRR','Контекст'],[(r['experiment_id'].replace('_',' / '),r['n_chunks'],f"{float(r['hit_at_k']):.3f}",f"{float(r['recall_at_k']):.3f}",f"{float(r['mrr_at_k']):.3f}",f"{float(r['avg_context_chars']):.0f}") for r in rows])
    image('metric_by_chunk_size.png','Рисунок 1 — Метрики документа при разных размерах фрагментов, overlap=100, k=4')
    p('Основная серия упёрлась в потолок: все документные Hit/Recall/MRR равны 1.000. Следовательно, гипотеза преимущества hybrid на точных кодах на этом наборе не подтвердилась. Это не доказательство одинаковой точности ответов и не основание объявлять universal winner. На практике нужны более трудные документы, независимые вопросы и разметка диапазонов фактов.')
    p('Средний контекст базы 2294.5 символа; при размере 300 — 1265.7 (−44.8%), при k=2 — 1174.5 (−48.8%). При k=8 он возрастает до 4149.9 без улучшения документных метрик. Увеличение overlap повышает число фрагментов и дублирование: соответствующие значения N и среднего числа уникальных документов приведены в CSV. Большой фрагмент несёт несвязанные положения, поэтому равный k не означает равный бюджет.')
    image('equal_budget.png','Рисунок 2 — Сравнение при ограничении контекста 1300 символами')
    p('При размере 1200 и бюджете 1300 Recall уменьшается до 0.933: большой блок практически заполняет бюджет, а второй источник многодокументного вопроса не помещается. Hit при этом остаётся 1.000. Бюджет включает метки источников; целые блоки пропускаются, если не помещаются, а не обрезаются до произвольной длины.')
    p('Таблица 2 — Задержки CPU-поиска (мс). Encode — медиана трёх повторов на вопрос; ranking не включает encode. Фоновые процессы не изолировались, поэтому небольшие различия нельзя интерпретировать как устойчивую производительность.')
    table(['Конфигурация','Encode','Ranking','Rerank','Hit@12'],[(r['experiment_id'],f"{float(r['mean_query_encode_ms']):.2f}",f"{float(r['mean_retrieval_ms']):.2f}",f"{float(r['mean_rerank_ms']):.2f}",f"{float(r['candidate_hit_at_12']):.3f}") for r in rows if r['experiment_id'] in ['dense_600_100_k4','lexical_600_100_k4','hybrid_600_100_k4','rerank_600_100_k4']])
    h('5 Реальная генерация и оценка ответов')
    if gen:
        runs=read_jsonl(ROOT/'results/generation_runs.jsonl')
        p(f'Получено {len(runs)} реальных ответов локальной модели {runs[0]["model_reported"]}. Выбраны база, small300 (один из равных лидеров по документным метрикам) и k2 (минимальный контекст). Для каждой: 10 ответимых +5 неответимых вопросов, два повтора, seeds 1701/1702, temperature=0.1, max_tokens=220, reasoning_effort=none. Настройки и инструкция неизменны. Число токенов взято из usage API, а не оценено по символам.')
        p('Запросы выполнены 08.12.2026 с 18:54:17 до 18:57:08 UTC. Все 90 завершены с finish_reason=stop, reasoning_tokens=0; ошибок API и обрезанных ответов нет. API возвращает идентификатор qwen3.5-4b, контрольная сумма файла GGUF не снималась, поэтому побитовая воспроизводимость модели ограничена.')
        p('Оценки проставлены ассистентом при чтении реальных ответов и источников; они не выдаются за независимую проверку преподавателем. Факты: 0 — неверно, 1 — частично, 2 — все ожидаемые факты без существенных ошибок. Обоснованность и ссылки оценены отдельно по содержимому фактически переданных фрагментов. Одна лишь существующая метка [S1] не считается доказательством. Цитаты и смещения проверки доступны в answer_review.csv.')
        table(['Конфигурация','Факты 0–2','Обосн., %','Ссылки, %','Отказ, %'],[(r['experiment_id'],f"{r['mean_factual_0_2']:.2f}",f"{r['grounded_fraction']*100:.0f}",f"{r['citations_correct_fraction']*100:.0f}",f"{r['refusal_fraction']*100:.0f}") for r in gen])
        table(['Конфигурация','Контекст','Токены запроса','LLM, с'],[(r['experiment_id'],f"{r['mean_context_chars']:.0f}",f"{r['mean_prompt_tokens']:.1f}",f"{r['mean_generation_s']:.2f}") for r in gen])
        image('quality_vs_context.png','Рисунок 3 — Оценка фактов и средний реально переданный контекст')
        p('Полностью правильны 85% ответимых запусков базы, 65% small300 и 80% k2. Наличие меток источников не спасает от неверного цитирования: корректность ссылок 70%, 40% и 60%. Отказ сообщать отсутствующий факт корректен во всех 30 неответимых запусках, однако отдельные добавления к отказам содержат выдуманные обобщения (например, применение ротации ключей ко всем паролям); они отмечены в разметке. Отказ не означает безошибочность всего текста.')
        p('Дословно совпали 6 из 15 пар повторов базы, 5 пар small300 и 4 пары k2. Остальные ответы отличаются формулировками, а иногда фактическими дополнениями и ссылками. Оба повтора q15/k2 воспроизвели одну и ту же существенную ошибку.')
        p('Размер контекста усреднён по всем 15 вопросам, качество — по 10 ответимым ×2. Неответимые оцениваются отдельно. Два повтора позволяют заметить различия формулировок, но недостаточны для точной оценки статистической стабильности. Выбор оптимального режима на том же небольшом наборе не подтверждает обобщение на новые данные.')
    else:p('Генерация ещё не выполнена или не размечена. Таблица качества ответов и график качества не могут быть заменены поисковыми метриками. Этот документ — промежуточный отчёт, не завершённая ЛР9.')
    h('6 Разбор ошибок и демонстрация')
    p('Случай 1. q15: «Какие нужны согласования для срочного выпуска критического исправления и каков срок исправления?» Эталоны SD05+SD07. При dense_600_100_k2 переданы SD05:600:100:1 (символы 500–1100, раздел отката) и SD07:600:100:0 (0–600, срок исправления). Указание «два независимых согласования» находится в другом фрагменте SD05. Recall=1, но нужный факт не извлечён. Это ошибка фрагмента, скрытая документной метрикой; small300 включает SD05:300:100:1 с нужным условием.')
    if gen:
        for cfg in ['dense_600_100_k2','dense_300_100_k4']:
            r=next(r for r in runs if r['experiment_id']==cfg and r['question_id']=='q15' and r['repeat']==1)
            p(cfg+': '+r['answer'])
    if gen:
        p('Случай 2. q05: различие CI-GATE-24 и CI-GATE-42. База передала SD02:600:100:1 (лицензии) и SD02:600:100:0 (подпись), но модель дала ложный отказ. Small300 передал SD02:300:100:2 и :1 с обоими определениями: модель правильно различила коды, затем выдумала отличия обязательных проверок и исключительность переноса в реестр. Это генеративные ошибки при достаточном контексте, а не промах документного поиска.')
        for cfg in ['dense_600_100_k4','dense_300_100_k4']:
            r=next(r for r in runs if r['experiment_id']==cfg and r['question_id']=='q05' and r['repeat']==1);p(cfg+': '+r['answer'])
        p('В q15/k2 дополнительно наблюдается инверсия доступного отрицания: S1 буквально содержит «Срочность не позволяет пропустить обязательные проверки подписи и зависимостей», но оба ответа утверждают обратное. Ни уменьшенный контекст, ни корректный срок исправления не оправдывают эту существенную ошибку. Такое правило нельзя использовать в работе; требуется проверка человеком.')
    p('Дополнительный бюджетный случай. q14: «Сколько хранят логи сборки и события безопасности?» Эталоны SD02 (45 дней) и SD03 (365 дней). При budget_dense_1200 после ограничения 1300 символами передан только SD03:1200:100:0; SD02 не помещается. Hit=1, Recall=0.5. В обычной базе извлечены оба источника. Для этой бюджетной серии LLM отдельно не запускалась, поэтому ухудшение её ответа не заявляется как измеренное.')
    if gen:
        for qid in ['q14','q18']:
            r=next(r for r in runs if r['experiment_id']=='dense_600_100_k4' and r['question_id']==qid and r['repeat']==1);p('Демонстрация: '+r['question']);p(r['answer'])
    h('7 Мини-модель угроз и ограничения')
    table(['Актив / угроза','Реализованная мера','Ограничение'],[('Закрытые документы / утечка','ACL до индексации, deny-by-default; тест роли','Учебные роли, не промышленная IAM'),('Инструкция / чужеродные команды','Источники только данные; нет инструментов','Не доказана полная устойчивость к injection'),('Журналы / секреты','Полностью синтетические данные; loopback API','Для реальных данных нужны отдельные правила хранения'),('Ответ / ложная ссылка','Раздельная проверка факта и содержимого ссылки','Оценка ассистентом, нужен независимый рецензент'),('Ресурсы / чрезмерный контекст','Бюджет 12000 символов, ограниченные вопросы и токены','Контекст в символах не равен токенам')])
    p('Код не содержит процедур атаки, действующих секретов, внешних адресов целей или эксплуатационных полезных нагрузок. Предметная область ограничена защитными правилами. Все 11 тестов ACL, chunking, doc-metrics, бюджета, RRF и реального индекса выполнялись на CPU; исходный вывод сохранён в results/tests.txt.')
    h('8 Вывод и воспроизведение')
    if gen:
        best=max(gen,key=lambda r:(r['mean_factual_0_2'],-r['mean_context_chars']))
        p(f'На данном наборе лучшая оценка фактов с учётом длины контекста у {best["experiment_id"]}: {best["mean_factual_0_2"]:.2f}/2. Выбор остаётся предварительным. Если важна полнота условий безопасного выпуска, уменьшать k только ради экономии нельзя: q15 демонстрирует потерю нужного участка при безупречном Recall по документам. Гибрид и feature-rerank не улучшили документные метрики, поэтому их дополнительная сложность здесь не обоснована измеримым выигрышем.')
    p('Дальнейшая работа: разметить точные диапазоны фактов, расширить корпус сложными близкими документами, отделить настройку от независимой проверки, проверить нейронный reranker и провести больше повторов. Ценность эксперимента — не максимальные числа, а воспроизводимость и показанный разрыв между поиском документа, извлечением факта и генерацией.')
    p('Материалы расположены в neuro-labs/lab09. Команды: python lab09/src/evaluate.py; python lab09/src/generate.py; python lab09/src/report.py. Все входы, конфигурации, логи и рисунки сохранены. Удалённый git remote не был настроен; ссылку на опубликованный репозиторий не выдумывали, commit/push не выполнялись.')
    h('9 Ответы на контрольные вопросы')
    qa=[('Почему мелкие фрагменты не всегда лучше?','Они разделяют условие и факт, даже если doc_id найден верно.'),('Как влияет overlap?','Сохраняет границы ценой роста индекса и повторов в top-k.'),('Почему фиксированного k недостаточно?','Разные размеры дают разную длину контекста; нужен сопоставимый бюджет.'),('Чем dense отличается от TF-IDF?','Dense сопоставляет семантику векторов, TF-IDF — буквальные признаки; hybrid объединяет ранги.'),('Как работает RRF?','Суммирует обратные сглаженные ранги; оценка не является вероятностью.'),('Что может reranker?','Переставить кандидатов, но не восстановить отсутствующий документ.'),('Чем отличаются Hit, Recall, MRR?','Наличие хотя бы одного эталона, доля всех эталонов и обратный ранг первого соответственно.'),('Зачем стабильный doc_id?','Он не меняется при другом разбиении, в отличие от chunk_id.'),('Может Recall расти, а качество падать?','Да: лишний контекст может отвлекать, а правильный документ содержать неправильный участок.'),('Как проверить ссылку?','Сопоставить конкретное утверждение с текстом реально переданного фрагмента, а не только меткой.'),('Как снизить риск injection?','Не доверять документам как командам, ограничить инструменты и права; одного промпта недостаточно.'),('Что нужно для повторения?','Корпус, эталоны, хеши, версии моделей и пакетов, параметры, команды и исходные логи.')]
    for i,(q,a) in enumerate(qa,1):p(f'{i}. {q} {a}')
    h('10 Источники')
    for s in ['Методические указания СибАДИ к лабораторной работе №9, предоставленный DOCX.','intfloat/multilingual-e5-small: https://huggingface.co/intfloat/multilingual-e5-small','Sentence Transformers, Retrieve & Re-Rank: https://www.sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html','Scikit-learn, text feature extraction: https://scikit-learn.org/stable/modules/feature_extraction.html'] :p(s)
    p('Оформление титула и стилей взято из собственного отчёта ЛР1. Отчёт одногруппника из frank_ai.zip просмотрен только для сверки структуры; его приёмка не подтверждена, чужие измерения не использовались.')
    out=ROOT/'report/ЛР09.docx';doc.save(out);print(out)
if __name__=='__main__':main()
