"""Сборка отчёта .docx по ГОСТ 7.32-2017 из простого текстового исходника.

Формат исходника (UTF-8):
  первая строка  — номер ЛР;  вторая — тема (как в методичке)
  ---            — конец титульных данных
  # Заголовок    — раздел;  ## Заголовок — подраздел
  - пункт        — маркированный список;  1. пункт — нумерованный
  Таблица: подпись   затем markdown-таблица | a | b |
  Листинг: подпись   затем блок ``` ... ```
  ![подпись](путь к картинке) [ширина в см]
  обычный текст  — абзац; **жирный** внутри абзаца поддерживается

Запуск: python make_report.py source.txt out.docx
"""
import re
import sys
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

AUTHOR = "Студент"
FONT = "Times New Roman"


def set_font(run, size=14, bold=None, italic=None, name=FONT):
    run.font.name = name
    run.font.size = Pt(size)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), name)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def fmt(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=1.25, spacing=1.5, before=0, after=0, keep_next=False):
    pf = p.paragraph_format
    pf.alignment = align
    pf.first_line_indent = Cm(indent) if indent else Cm(0)
    pf.line_spacing = spacing
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.keep_with_next = keep_next
    pf.widow_control = True
    return p


def add_runs(p, text, size=14, bold=False):
    # **жирный** и `код` внутри абзаца
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text):
        if not part:
            continue
        if part.startswith("**"):
            set_font(p.add_run(part[2:-2]), size, bold=True)
        elif part.startswith("`"):
            set_font(p.add_run(part[1:-1]), size - 1, bold=bold, name="Courier New")
        else:
            set_font(p.add_run(part), size, bold=bold)


def page_number_field(paragraph):
    run = paragraph.add_run()
    set_font(run, 12)
    for tag, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if tag:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        run._element.append(el)


def set_cell_borders(table):
    tbl = table._tbl
    borders = OxmlElement("w:tblBorders")
    for b in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{b}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tbl.tblPr.append(borders)


class Report:
    def __init__(self, lab_no: str, topic: str):
        self.doc = Document()
        self.tables = self.figures = self.listings = 0
        sec = self.doc.sections[0]
        sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
        sec.left_margin, sec.right_margin = Cm(3.0), Cm(1.5)
        sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(2.0)
        sec.different_first_page_header_footer = True  # титульный лист без номера
        fp = sec.footer.paragraphs[0]
        fmt(fp, WD_ALIGN_PARAGRAPH.CENTER, indent=0, spacing=1)
        page_number_field(fp)
        normal = self.doc.styles["Normal"]
        normal.font.name, normal.font.size = FONT, Pt(14)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        self._title_page(lab_no, topic)

    def _center(self, text, bold=False, size=14, before=0, after=0, spacing=1.0, upper=False):
        p = fmt(self.doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, indent=0, spacing=spacing, before=before, after=after)
        set_font(p.add_run(text.upper() if upper else text), size, bold=bold)
        return p

    def _title_page(self, lab_no, topic):
        c = self._center
        c("Министерство науки и высшего образования Российской Федерации")
        c("Федеральное государственное бюджетное образовательное учреждение")
        c("высшего образования")
        c("«Сибирский государственный автомобильно-дорожный университет (СибАДИ)»", bold=True, after=18)
        c("Институт «Информационные системы, экономика и управление»")
        c("Кафедра «Информационная безопасность»")
        c("Направление подготовки 10.03.01 «Информационная безопасность»", after=80)
        c("ОТЧЁТ", bold=True, size=16)
        c(f"по лабораторной работе № {lab_no}", after=6)
        c(f"«{topic}»", bold=True, after=6)
        c("по дисциплине «Искусственный интеллект и защита информации»", after=70)
        for text, bold in (("Выполнил:", True), ("студент группы [группа]", False),
                           ("Студент _____________", False), ("", False),
                           ("Проверил:", True), ("преподаватель кафедры ИБ", False),
                           ("[преподаватель] _____________", False),
                           ("«___» ____________ 2026 г.", False)):
            p = fmt(self.doc.add_paragraph(), WD_ALIGN_PARAGRAPH.LEFT, indent=0, spacing=1.15)
            p.paragraph_format.left_indent = Cm(9.5)
            set_font(p.add_run(text), 14, bold=bold)
        # «Омск 2026» внизу листа, затем разрыв страницы в том же абзаце
        p = self._center("Омск 2026", before=60)
        p.runs[0].add_break(WD_BREAK.PAGE)

    def heading(self, text, level=1):
        p = fmt(self.doc.add_paragraph(), WD_ALIGN_PARAGRAPH.LEFT, indent=1.25, spacing=1.5,
                before=12 if level == 1 else 6, after=6, keep_next=True)
        set_font(p.add_run(text), 14, bold=True)

    def para(self, text):
        add_runs(fmt(self.doc.add_paragraph()), text)

    def list_item(self, text, marker):
        p = fmt(self.doc.add_paragraph(), indent=1.25)
        add_runs(p, f"{marker} {text}")

    def table(self, caption, rows):
        self.tables += 1
        p = fmt(self.doc.add_paragraph(), WD_ALIGN_PARAGRAPH.LEFT, indent=0, spacing=1.5, before=6, keep_next=True)
        set_font(p.add_run(f"Таблица {self.tables} – {caption}"), 14)
        ncols = len(rows[0])
        t = self.doc.add_table(rows=len(rows), cols=ncols)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_cell_borders(t)
        size = 12 if ncols <= 5 else (11 if ncols <= 7 else 10)
        # ширина колонок по содержимому: длинные текстовые шире, номера и числа узкие
        t.autofit = False
        total_w, char_cm = 16.5, 0.26 * size / 12
        mins, extra = [], []
        for j in range(ncols):
            cells = [r[j].strip().replace("**", "") for r in rows if j < len(r)]
            longest = max(len(c) for c in cells)
            word = max((len(w) for c in cells for w in c.split()), default=1)
            mins.append(max(1.0, word * char_cm + 0.45))  # самое длинное слово не переносится
            extra.append(max(min(longest, 70) - word, 0))
        if sum(mins) >= total_w:
            widths = [m * total_w / sum(mins) for m in mins]
        else:
            rest = total_w - sum(mins)
            widths = [m + (rest * e / sum(extra) if sum(extra) else rest / ncols) for m, e in zip(mins, extra)]
        for j, w in enumerate(widths):
            t.columns[j].width = Cm(w)  # Word берёт ширину из сетки таблицы (gridCol)
            for cell in t.columns[j].cells:
                cell.width = Cm(w)
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                cell = t.cell(i, j)
                cp = cell.paragraphs[0]
                fmt(cp, WD_ALIGN_PARAGRAPH.CENTER if i == 0 else WD_ALIGN_PARAGRAPH.LEFT, indent=0, spacing=1.0)
                add_runs(cp, val.strip(), size=size, bold=(i == 0))
                if len(rows) <= 8:
                    cp.paragraph_format.keep_with_next = i < len(rows) - 1
        # шапка повторяется на следующей странице
        trpr = t.rows[0]._tr.get_or_add_trPr()
        th = OxmlElement("w:tblHeader")
        th.set(qn("w:val"), "true")
        trpr.append(th)
        fmt(self.doc.add_paragraph(), indent=0, spacing=1.0)

    def listing(self, caption, code):
        self.listings += 1
        p = fmt(self.doc.add_paragraph(), WD_ALIGN_PARAGRAPH.LEFT, indent=0, spacing=1.5, before=6, keep_next=True)
        set_font(p.add_run(f"Листинг {self.listings} – {caption}"), 14)
        lines = code.rstrip("\n").split("\n")
        for i, line in enumerate(lines):
            lp = fmt(self.doc.add_paragraph(), WD_ALIGN_PARAGRAPH.LEFT, indent=0, spacing=1.0,
                     keep_next=i < 2)
            set_font(lp.add_run(line if line else " "), 10, name="Courier New")
        fmt(self.doc.add_paragraph(), indent=0, spacing=1.0)

    def figure(self, caption, path, width_cm=15.0):
        self.figures += 1
        p = fmt(self.doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, indent=0, spacing=1.0, before=6, keep_next=True)
        p.add_run().add_picture(str(path), width=Cm(width_cm))
        cp = fmt(self.doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, indent=0, spacing=1.5, after=6)
        set_font(cp.add_run(f"Рисунок {self.figures} – {caption}"), 14)

    def save(self, out, title):
        cp = self.doc.core_properties
        cp.author = cp.last_modified_by = AUTHOR
        cp.title, cp.subject = title, "Искусственный интеллект и защита информации"
        cp.comments = cp.keywords = cp.category = cp.content_status = ""
        cp.created = cp.modified = datetime.now()
        cp.revision = 1
        self.doc.save(out)
        # в шаблоне python-docx приложение указано как «Microsoft Macintosh Word» — меняем на обычное
        import shutil, zipfile
        tmp = Path(str(out) + ".tmp")
        with zipfile.ZipFile(out) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "docProps/app.xml":
                    data = data.replace(b"Microsoft Macintosh Word", b"Microsoft Office Word")
                zout.writestr(item, data)
        shutil.move(tmp, out)


def build(src: Path, out: Path):
    text = src.read_text(encoding="utf-8")
    head, body = text.split("\n---\n", 1)
    lab_no, topic = [l.strip() for l in head.strip().splitlines()[:2]]
    rep = Report(lab_no, topic)
    lines = body.split("\n")
    i, pending = 0, None
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
            continue
        if s.startswith("Таблица:"):
            pending = ("table", s.split(":", 1)[1].strip())
        elif s.startswith("Листинг:"):
            pending = ("listing", s.split(":", 1)[1].strip())
        elif s.startswith("```"):
            j = i + 1
            while not lines[j].strip().startswith("```"):
                j += 1
            rep.listing(pending[1] if pending else "", "\n".join(lines[i + 1:j]))
            pending, i = None, j
        elif s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r"\s*:?-{2,}:?\s*", c) for c in cells):
                    rows.append(cells)
                i += 1
            rep.table(pending[1] if pending else "", rows)
            pending = None
            continue
        elif m := re.match(r"!\[(.+?)\]\((.+?)\)\s*(\d+(?:\.\d+)?)?", s):
            rep.figure(m.group(1), (src.parent / m.group(2)).resolve(), float(m.group(3) or 15))
        elif s.startswith("## "):
            rep.heading(s[3:], 2)
        elif s.startswith("# "):
            rep.heading(s[2:], 1)
        elif s.startswith("- "):
            rep.list_item(s[2:], "–")
        elif m := re.match(r"(\d+)\.\s+(.*)", s):
            rep.list_item(m.group(2), f"{m.group(1)})")
        else:
            rep.para(s)
        i += 1
    rep.save(out, f"Отчёт по лабораторной работе № {lab_no}")


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
