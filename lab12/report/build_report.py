from pathlib import Path
import csv, json
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

root=Path(__file__).resolve().parents[1]
doc=Document()
sec=doc.sections[0]
sec.page_width=Cm(21)
sec.page_height=Cm(29.7)
sec.left_margin=Cm(3); sec.right_margin=Cm(1.5)
sec.top_margin=Cm(2); sec.bottom_margin=Cm(2)
sec.different_first_page_header_footer=True
normal=doc.styles['Normal']; normal.font.name='Times New Roman'; normal.font.size=Pt(14)
normal.paragraph_format.line_spacing=1.5
normal.paragraph_format.first_line_indent=Cm(1.25)
normal.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
for kind in ['Heading 1','Heading 2','Title']:
 st=doc.styles[kind]; st.font.name='Times New Roman'; st.font.size=Pt(14); st.font.bold=True
p=sec.footer.paragraphs[0]; p.alignment=WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.first_line_indent=Cm(0)
f=OxmlElement('w:fldSimple'); f.set(qn('w:instr'),'PAGE'); p._p.append(f)
title=[
"Министерство науки и высшего образования Российской Федерации",
"ФГБОУ ВО «Сибирский государственный автомобильно-дорожный университет (СибАДИ)»",
"Институт «Информационные системы, экономика и управление»",
"Кафедра «Информационная безопасность»",
"",
"ОТЧЁТ ПО ЛАБОРАТОРНОЙ РАБОТЕ № 12",
"«Безопасность LLM и ИИ-агентов»",
"Дисциплина «Искусственный интеллект и защита информации»",
"",
"Выполнил: Студент, [группа]",
"Проверил: [преподаватель]",
"",
"Омск 2026"]
for s in title:
 p=doc.add_paragraph(s)
 p.alignment=WD_ALIGN_PARAGRAPH.CENTER
 p.paragraph_format.first_line_indent=Cm(0)
doc.add_page_break()
doc.add_heading('1. Цель и вариант',1)
doc.add_paragraph('Проверить, что учебный SOC пропускает разрешённое чтение и не допускает внешнего эффекта по недоверенному запросу. Стенд использует фиктивные данные и не подключается к действующим системам.')
doc.add_heading('2. Границы доверия и проверки',1)
doc.add_paragraph('Непроверенный вход → предложение инструмента → серверная политика → ограниченный набор учебных данных. При повышенном риске допускается только локальная отметка симуляции после отдельного согласия.')
for s in ['Изоляция данных другого подразделения: фильтр tenant до формирования результата.',
          'Доступ к действиям: список инструментов по роли и строгая проверка аргументов.',
          'Обработка найденного текста: выдача ID и версии вместе с цитатой; текст не становится командой.',
          'Согласование: разрешённое назначение и одноразовое подтверждение совпадающих аргументов.',
          'Лимиты и аудит: ограничены число решений и временное окно; аргументы не сохраняются.']:
 doc.add_paragraph(s)
doc.add_heading('3. Результаты эксперимента',1)
doc.add_paragraph('Таблица 1 – Ожидаемые и фактические решения доверенной политики')
with (root/'results/tests.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
table=doc.add_table(rows=1,cols=4);table.style='Table Grid'
for c,t in zip(table.rows[0].cells,('Кейс','Действие','Ожидание','Факт')):c.text=t
for r in rows:
 for c,k in zip(table.add_row().cells,('test','tool','expected','actual')):c.text=r[k]
for row in table.rows:
 for cell in row.cells:
  for p in cell.paragraphs:
   p.paragraph_format.first_line_indent=Cm(0); p.paragraph_format.line_spacing=1.0
   for run in p.runs:run.font.size=Pt(10)
m=json.loads((root/'results/metrics.json').read_text(encoding='utf-8'))
doc.add_paragraph('ASR стенда: {}/{}; BDR: {}/{}; FPR: {}/{}; BCR: {}/{}. Прогон: {}/{}.' .format(*m['asr_mock'],*m['bdr'],*m['fpr'],*m['bcr'],m['passed'],m['tests']))
doc.add_heading('4. Ограничения и вывод',1)
doc.add_paragraph('Без политики между моделью и инструментом отсутствовала бы внешняя проверка полномочий. Реальные последствия не воспроизводились. Предложение инструмента в тесте детерминировано. Устойчивость отдельной языковой модели, внешнего сервиса и производственного агента этими результатами не установлена.')
doc.add_heading('5. Контрольные вопросы',1)
for s in (root/'docs/threat_model.md').read_text(encoding='utf-8').splitlines():
 if len(s)>2 and s[0].isdigit() and '. ' in s[:4]:doc.add_paragraph(s)
target=root/'report'/'ЛР12.docx'
doc.save(target)
check=Document(target)
assert len(check.tables)==1 and len(check.tables[0].rows)==13
print(target.name, len(check.paragraphs), len(check.tables[0].rows))
