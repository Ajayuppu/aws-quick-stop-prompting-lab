#!/usr/bin/env python3
"""Build formatted .docx versions (Blurred + Unblurred) of blog.md with all 20 images inline."""
import os, re, sys
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = "/workspace/blog_aws_quick_stop_prompting"
MD = open(os.path.join(BASE, "blog.md"), encoding="utf-8").read()
OUT = os.path.join(BASE, "publish", "docs")
os.makedirs(OUT, exist_ok=True)

INLINE = re.compile(r"(\*\*\*[^*]+\*\*\*|\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")

def add_hyperlink(paragraph, text, url):
    part = paragraph.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    h = OxmlElement("w:hyperlink"); h.set(qn("r:id"), r_id)
    r = OxmlElement("w:r"); rPr = OxmlElement("w:rPr")
    c = OxmlElement("w:color"); c.set(qn("w:val"), "1155CC"); rPr.append(c)
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); rPr.append(u)
    r.append(rPr)
    t = OxmlElement("w:t"); t.text = text; t.set(qn("xml:space"), "preserve"); r.append(t)
    h.append(r); paragraph._p.append(h)

def add_inline(p, text):
    for tok in INLINE.split(text):
        if not tok:
            continue
        if tok.startswith("***") and tok.endswith("***"):
            r = p.add_run(tok[3:-3]); r.bold = True; r.italic = True
        elif tok.startswith("**") and tok.endswith("**"):
            p.add_run(tok[2:-2]).bold = True
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            p.add_run(tok[1:-1]).italic = True
        elif tok.startswith("`") and tok.endswith("`"):
            r = p.add_run(tok[1:-1]); r.font.name = "Consolas"; r.font.size = Pt(9.5)
            r.font.color.rgb = RGBColor(0xB0, 0x30, 0x60)
        elif tok.startswith("[") and "](" in tok:
            m = re.match(r"\[([^\]]+)\]\(([^)]+)\)", tok)
            add_hyperlink(p, m.group(1), m.group(2))
        else:
            p.add_run(tok)

def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hexcolor)
    tcPr.append(shd)

def shade_par(p, hexcolor):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hexcolor)
    pPr.append(shd)

def split_row(line):
    s = line.strip()
    if s.startswith("|"): s = s[1:]
    if s.endswith("|"): s = s[:-1]
    return [c.strip() for c in s.split("|")]

def build(variant):
    doc = Document()
    st = doc.styles["Normal"]; st.font.name = "Arial"; st.font.size = Pt(11)
    for s in doc.sections:
        s.left_margin = s.right_margin = Inches(0.9)
    lines = MD.split("\n")
    i, n = 0, len(lines)
    imgs = tables = 0
    list_kind = None
    while i < n:
        ln = lines[i]
        if ln.startswith("```"):
            i += 1; buf = []
            while i < n and not lines[i].startswith("```"):
                buf.append(lines[i]); i += 1
            i += 1
            for code in buf:
                p = doc.add_paragraph()
                p.paragraph_format.space_after = Pt(0); p.paragraph_format.space_before = Pt(0)
                r = p.add_run(code if code else " ")
                r.font.name = "Consolas"; r.font.size = Pt(8.5)
                shade_par(p, "F3F4F6")
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
            continue
        m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", ln)
        if m:
            rel = m.group(2)
            if variant == "unblurred":
                rel = rel.replace("screenshots/blurred/", "screenshots/raw/")
            path = os.path.join(BASE, rel)
            assert os.path.exists(path), path
            p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run().add_picture(path, width=Inches(6.6))
            imgs += 1
            i += 1; continue
        if ln.startswith("|"):
            rows = []
            while i < n and lines[i].startswith("|"):
                cells = split_row(lines[i])
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            cols = max(len(r) for r in rows)
            t = doc.add_table(rows=len(rows), cols=cols); t.style = "Table Grid"
            for ri, row in enumerate(rows):
                for ci in range(cols):
                    cell = t.cell(ri, ci); cell.text = ""
                    p = cell.paragraphs[0]
                    add_inline(p, row[ci] if ci < len(row) else "")
                    for r in p.runs:
                        r.font.size = Pt(9)
                        if ri == 0: r.bold = True
                    if ri == 0: shade(cell, "D9E2F3")
            tables += 1
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
            continue
        if ln.strip() == "---":
            i += 1; continue
        if ln.strip() == "":
            i += 1; continue
        m = re.match(r"^(#{1,4})\s+(.*)$", ln)
        if m:
            level = len(m.group(1))
            if level == 1:
                p = doc.add_paragraph(style="Title")
            else:
                p = doc.add_heading(level=level - 1)
            add_inline(p, m.group(2))
            i += 1; continue
        if ln.startswith(">"):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.3)
            add_inline(p, ln.lstrip("> "))
            for r in p.runs: r.italic = True
            i += 1; continue
        m = re.match(r"^(\s*)(\d+)\.\s+(.*)$", ln)
        if m:
            p = doc.add_paragraph(style="List Number" if not m.group(1) else "List Number 2")
            # keep explicit numbering text to avoid restart issues across separate lists
            p.style = doc.styles["List Paragraph"]
            p.paragraph_format.left_indent = Inches(0.5 if not m.group(1) else 0.9)
            p.add_run(f"{m.group(2)}. ")
            add_inline(p, m.group(3))
            i += 1; continue
        m = re.match(r"^(\s*)[-*]\s+(.*)$", ln)
        if m:
            p = doc.add_paragraph(style="List Bullet" if not m.group(1) else "List Bullet 2")
            add_inline(p, m.group(2))
            i += 1; continue
        p = doc.add_paragraph()
        if ln.startswith("*Figure") and ln.rstrip().endswith("*"):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(ln.strip().strip("*")); r.italic = True; r.font.size = Pt(9.5)
            r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
        else:
            add_inline(p, ln)
        i += 1
    name = f"Stop Prompting, Start Bundling — AWS Quick Verifiable AI Pipelines ({variant.capitalize()}).docx"
    path = os.path.join(OUT, name)
    doc.save(path)
    print(variant, path, "images", imgs, "tables", tables)

for v in ("blurred", "unblurred"):
    build(v)
