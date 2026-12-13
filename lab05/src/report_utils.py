"""Small course report writer; no network calls."""
from docx import Document
from docx.shared import Cm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

def report(number,title):
 d=Document();s=d.sections[0];s.page_height=Cm(29.7);s.page_width=Cm(21);s.top_margin=Cm(2);s.bottom_margin=Cm(2);s.left_margin=Cm(3);s.right_margin=Cm(1.5)
 for name in ['Normal','Heading 1','Heading 2']:
  st=d.styles[name];st.font.name='Times New Roman';st.font.size=Pt(12 if name=='Normal' else 14)
 d.styles['Normal'].paragraph_format.space_after=Pt(5);d.styles['Normal'].paragraph_format.line_spacing=1.08
 for line in ['Министерство науки и высшего образования Российской Федерации','Федеральное государственное бюджетное образовательное учреждение высшего образования','«Сибирский государственный автомобильно-дорожный университет (СибАДИ)»','Институт «Информационные системы, экономика и управление»','Кафедра «Информационная безопасность»','Направление 10.03.01 «Информационная безопасность»','','ОТЧЁТ',f'по лабораторной работе № {number}',title,'по дисциплине «Искусственный интеллект и защита информации»','']:
  p=d.add_paragraph(line);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
 for line in ['Выполнил: студент группы [группа]','Студент _____________','Проверил: преподаватель кафедры ИБ','[преподаватель] _____________','«___» ____________ 2026 г.']:
  p=d.add_paragraph(line);p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
 p=d.add_paragraph('Омск 2026');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
 footer=s.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
 field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
 d.add_page_break();return d

def para(d,text): return d.add_paragraph(str(text))
def heading(d,text):d.add_heading(text,level=1)
def table(d,headers,rows):
 t=d.add_table(rows=1,cols=len(headers));t.style='Table Grid'
 for c,v in zip(t.rows[0].cells,headers):c.text=str(v)
 for row in rows:
  for c,v in zip(t.add_row().cells,row):c.text=str(v)
 header=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(header)
 for p in t.rows[0].cells[0].paragraphs:p.paragraph_format.keep_with_next=True
 for row in t.rows:
  no_split=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(no_split)
  for cell in row.cells:
   for p in cell.paragraphs:
    for r in p.runs:r.font.size=Pt(10)
 d.add_paragraph();return t

def picture(d,path,caption):
 if path.exists():
  d.add_picture(str(path),width=Cm(15.7));d.paragraphs[-1].paragraph_format.keep_with_next=True;para(d,caption)
def code(d,text):
 for line in text.splitlines():
  p=d.add_paragraph();p.paragraph_format.space_after=Pt(0);r=p.add_run(line);r.font.name='Consolas';r.font.size=Pt(8)
