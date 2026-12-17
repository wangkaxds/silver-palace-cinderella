#!/usr/bin/env python3
"""Build a readable DOCX from the assembled Markdown (python-docx)."""
from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


def set_font(run, east="宋体", ascii_="Times New Roman", size=None, bold=None, color=None):
    run.font.name = ascii_
    r = run._element
    rPr = r.get_or_add_rPr()
    rFonts = rPr.rFonts
    if rFonts is None:
        rFonts = rPr._add_rFonts()
    rFonts.set(qn("w:ascii"), ascii_)
    rFonts.set(qn("w:hAnsi"), ascii_)
    rFonts.set(qn("w:eastAsia"), east)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)


def clean_inline(s: str) -> str:
    s = s.replace("**", "").replace("__", "")
    s = re.sub(r"`([^`]+)`", r"\1", s)
    return s.strip()


def add_text(p, s, *, east="宋体", size=11, bold=False, align=None, first_indent=True):
    if align is not None:
        p.alignment = align
    pf = p.paragraph_format
    pf.space_after = Pt(4)
    pf.line_spacing = 1.35
    if first_indent:
        pf.first_line_indent = Pt(size * 2)
    run = p.add_run(clean_inline(s))
    set_font(run, east=east, size=size, bold=bold)


def build(src: Path, dst: Path) -> None:
    md = src.read_text(encoding="utf-8")
    out = Document()
    sec = out.sections[0]
    sec.top_margin = Cm(2.3)
    sec.bottom_margin = Cm(2.1)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.3)

    styles = out.styles
    normal = styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    in_front = True
    in_toc = False
    first_h1 = True
    for raw in md.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.strip() == "---":
            continue
        if line.startswith("# "):
            title = line[2:].strip()
            if first_h1:
                p = out.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(110)
                p.paragraph_format.space_after = Pt(22)
                rr = p.add_run(title)
                set_font(rr, east="黑体", ascii_="SimHei", size=27, bold=True)
                first_h1 = False
                continue
            p = out.add_paragraph()
            p.paragraph_format.page_break_before = True
            p.paragraph_format.space_before = Pt(34)
            p.paragraph_format.space_after = Pt(18)
            p.paragraph_format.keep_with_next = True
            rr = p.add_run(title)
            set_font(rr, east="黑体", ascii_="SimHei", size=19, bold=True)
            in_front = False
            in_toc = False
            continue
        if line.startswith("### "):
            if first_h1 is False and in_front and not in_toc:
                p = out.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_after = Pt(20)
                rr = p.add_run(line[4:].strip())
                set_font(rr, east="楷体", ascii_="Georgia", size=15, color=(70, 70, 70))
                continue
            p = out.add_paragraph()
            p.paragraph_format.space_before = Pt(14)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.keep_with_next = True
            rr = p.add_run(clean_inline(line[4:]))
            set_font(rr, east="黑体", ascii_="SimHei", size=13.5, bold=True)
            continue
        if line.startswith("## "):
            if line.startswith("## 目录"):
                in_toc = True
                p = out.add_paragraph()
                p.paragraph_format.page_break_before = True
                p.paragraph_format.space_after = Pt(16)
                rr = p.add_run("目录")
                set_font(rr, east="黑体", ascii_="SimHei", size=17, bold=True)
                continue
            p = out.add_paragraph()
            p.paragraph_format.space_before = Pt(14)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.keep_with_next = True
            rr = p.add_run(clean_inline(line[3:]))
            set_font(rr, east="黑体", ascii_="SimHei", size=13, bold=True)
            continue
        if line.startswith(">"):
            p = out.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.8)
            p.paragraph_format.space_after = Pt(9)
            p.paragraph_format.line_spacing = 1.25
            rr = p.add_run(clean_inline(line[1:]))
            set_font(rr, east="楷体", ascii_="Camberia", size=10.5, color=(75, 75, 75))
            continue
        if in_toc:
            text = clean_inline(line)
            p = out.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.3 if not line.startswith("- ") else 0.6)
            p.paragraph_format.space_after = Pt(2)
            bullet = text.startswith("- ")
            if bullet:
                text = text[2:]
            rr = p.add_run(text)
            isvol = "**" in line or "别卷" in text or text.startswith("序幕")
            set_font(rr, east="黑体" if isvol else "宋体", ascii_="Times New Roman",
                     size=10.5, bold=isvol, color=(20, 20, 20) if isvol else (65, 65, 65))
            continue
        if first_h1 is False and in_front and not in_toc:
            # Cover credits, blurb and reading note: centered or compact.
            p = out.add_paragraph()
            text = clean_inline(line)
            strong = line.strip().startswith("**")
            if text.startswith("长篇改编小说") or strong:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                add_text(p, text, east="宋体", size=10.5, bold=strong, first_indent=False)
            else:
                p.paragraph_format.left_indent = Cm(0.7)
                p.paragraph_format.right_indent = Cm(0.7)
                add_text(p, text, east="宋体", size=10.5, first_indent=False)
        else:
            p = out.add_paragraph()
            add_text(p, line, east="宋体", size=11, first_indent=True)

    # Document metadata.
    out.core_properties.title = "白银之城：焚尽灰姑娘"
    out.core_properties.subject = "长篇改编小说（雾港小说公司）"
    out.core_properties.author = "雾港小说公司"
    out.core_properties.comments = "根据《白银之城》1.0 已解包中文本改编的非官方同人小说；详见随附制作档案。"
    out.save(dst)


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("deliverable/正文/白银之城：焚尽灰姑娘.md")
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix(".docx")
    build(src, dst)
    print("wrote", dst, dst.stat().st_size, "bytes")
