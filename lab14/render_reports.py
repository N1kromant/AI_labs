"""Render the two newly written reports without copying any peer material."""
import re
from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

def add_report(infile,outfile):
    d=Document()
    sec=d.sections[0]
    sec.top_margin=Cm(2); sec.bottom_margin=Cm(2); sec.left_margin=Cm(3); sec.right_margin=Cm(1.5)
    normal=d.styles["Normal"]
    normal.font.name="Times New Roman"; normal.font.size=Pt(14)
    normal.paragraph_format.line_spacing=1.5
    normal.paragraph_format.space_after=Pt(5)
    for n in ("Title","Heading 1","Heading 2"):
        d.styles[n].font.name="Times New Roman"; d.styles[n].font.size=Pt(14)
    line_list=Path(infile).read_text(encoding="utf-8").splitlines()
    def clean(s):return s.replace("**","").replace("`","")
    k=0
    while k<len(line_list):
        line=line_list[k].strip()
        if line.startswith("|"):
            cells=[]
            while k<len(line_list) and line_list[k].lstrip().startswith("|"):
                parts=[clean(x.strip()) for x in line_list[k].strip().strip("|").split("|")]
                if not all(re.fullmatch(r"[:\- ]+",x or "-") for x in parts):cells.append(parts)
                k+=1
            tb=d.add_table(rows=0,cols=len(cells[0]));tb.style="Table Grid"
            for row in cells:
                r=tb.add_row()
                for cell,text in zip(r.cells,row):cell.text=text
            continue
        if line.startswith("# "):
            d.add_heading(clean(line[2:]),0).alignment=WD_ALIGN_PARAGRAPH.CENTER
        elif line.startswith("## "): d.add_heading(clean(line[3:]),level=1)
        elif line: d.add_paragraph(clean(line))
        k+=1
    d.save(outfile)
    check=Document(outfile)
    assert len(check.paragraphs)>=5 and len(check.tables)>0

if __name__=="__main__":
    p=Path(__file__).resolve().parent
    lab12=p.parent/"lab12"/"report"
    add_report(p/"report"/"report.md",p/"report"/"ЛР14.docx")
    add_report(lab12/"Дополнение_ЛР12.md",lab12/"ЛР12_дополнение.docx")
