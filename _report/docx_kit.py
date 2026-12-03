"""Дописывает отчёт по ЛР 28–33 в существующий документ.

Оформление повторяет уже принятые в документе решения:
  · заголовок лабораторной — обычный абзац, жирный, 14 pt;
  · «Задание N. …» — жирный абзац;
  · основной текст — обычный абзац, выравнивание по ширине, отступ 1,25 см;
  · перечисления — абзацы со стилем списка и висячим отступом;
  · таблицы — с рамками, жирная шапка, повтор шапки на новой странице;
  · код — моноширинный Consolas 9 pt с серой заливкой.
"""
from __future__ import annotations

import copy
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

SOURCE = Path(r"C:\Users\Roman\Desktop\Так называемый отчёт — копия.docx")
TARGET = Path(r"C:\Users\Roman\Desktop\Так называемый отчёт — копия.docx")

FONT = "Times New Roman"
MONO = "Consolas"
BODY_SIZE = Pt(12)


# ---------------------------------------------------------------------------
# низкоуровневые помощники
# ---------------------------------------------------------------------------
def set_cell_border(cell, **kwargs):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    borders = tcPr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcPr.append(borders)
    for edge in ("top", "left", "bottom", "right"):
        if edge in kwargs:
            tag = "w:{}".format(edge)
            element = borders.find(qn(tag))
            if element is None:
                element = OxmlElement(tag)
                borders.append(element)
            for key, value in kwargs[edge].items():
                element.set(qn("w:{}".format(key)), str(value))


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trPr.append(el)


def keep_row_together(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    trPr.append(el)


# ---------------------------------------------------------------------------
# обёртка над документом
# ---------------------------------------------------------------------------
class Report:
    def __init__(self, document):
        self.d = document

    # --- абзацы ---------------------------------------------------------
    def _p(self, text="", *, bold=False, italic=False, size=BODY_SIZE,
           align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_line=True, space_before=0,
           space_after=6, font=FONT, color=None, style=None, keep_next=False):
        p = self.d.add_paragraph(style=style)
        pf = p.paragraph_format
        pf.alignment = align
        pf.space_before = Pt(space_before)
        pf.space_after = Pt(space_after)
        pf.line_spacing = 1.15
        if first_line:
            pf.first_line_indent = Cm(1.25)
        if keep_next:
            pf.keep_with_next = True
        if text:
            run = p.add_run(text)
            run.bold = bold
            run.italic = italic
            run.font.size = size
            run.font.name = font
            run._element.rPr.rFonts.set(qn("w:eastAsia"), font)
            if color:
                run.font.color.rgb = color
        return p

    def h1(self, text):
        p = self.d.add_paragraph()
        p.paragraph_format.page_break_before = True
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(16)
        run.font.name = FONT
        run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)
        return p

    def h2(self, text):
        p = self.d.add_paragraph()
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.first_line_indent = Cm(1.25)
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(13)
        run.font.name = FONT
        run.font.color.rgb = RGBColor(0x0D, 0x5C, 0x54)
        return p

    def task(self, text):
        p = self.d.add_paragraph()
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.first_line_indent = Cm(1.25)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.bold = True
        run.font.size = BODY_SIZE
        run.font.name = FONT
        return p

    def para(self, text, **kw):
        return self._p(text, **kw)

    def lead(self, text):
        """Вводный абзац без отступа первой строки."""
        return self._p(text, first_line=False)

    def bullets(self, items, indent=Cm(1.05)):
        for item in items:
            p = self.d.add_paragraph()
            pf = p.paragraph_format
            pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            pf.left_indent = indent
            pf.first_line_indent = Cm(-0.45)
            pf.space_before = Pt(0)
            pf.space_after = Pt(3)
            pf.line_spacing = 1.15
            run = p.add_run("—\u2002" + item)
            run.font.size = BODY_SIZE
            run.font.name = FONT

    def steps(self, items, indent=Cm(1.05)):
        for number, item in enumerate(items, start=1):
            p = self.d.add_paragraph()
            pf = p.paragraph_format
            pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            pf.left_indent = indent
            pf.first_line_indent = Cm(-0.45)
            pf.space_before = Pt(0)
            pf.space_after = Pt(3)
            pf.line_spacing = 1.15
            run = p.add_run(f"{number}.\u2002{item}")
            run.font.size = BODY_SIZE
            run.font.name = FONT

    def code(self, text):
        for line in text.strip("\n").split("\n"):
            p = self.d.add_paragraph()
            pf = p.paragraph_format
            pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pf.left_indent = Cm(1.25)
            pf.space_before = Pt(0)
            pf.space_after = Pt(0)
            pf.line_spacing = 1.0
            run = p.add_run(line if line else " ")
            run.font.size = Pt(9)
            run.font.name = MONO
            run._element.rPr.rFonts.set(qn("w:eastAsia"), MONO)
            run.font.color.rgb = RGBColor(0x1F, 0x29, 0x37)
            # лёгкая серая подложка строки
            pPr = p._p.get_or_add_pPr()
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear")
            shd.set(qn("w:color"), "auto")
            shd.set(qn("w:fill"), "F4F6F8")
            pPr.append(shd)
        # небольшой отступ после блока кода
        self.d.paragraphs[-1].paragraph_format.space_after = Pt(8)

    def caption(self, text):
        p = self.d.add_paragraph()
        pf = p.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf.space_before = Pt(2)
        pf.space_after = Pt(10)
        run = p.add_run(text)
        run.italic = True
        run.font.size = Pt(11)
        run.font.name = FONT
        run.font.color.rgb = RGBColor(0x44, 0x4B, 0x55)
        return p

    def table(self, headers, rows, widths=None, font_size=Pt(10),
              align_center_cols=(), header_fill="E8F3F1"):
        table = self.d.add_table(rows=1, cols=len(headers))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        tblPr = table._tbl.tblPr
        layout = OxmlElement("w:tblLayout")
        layout.set(qn("w:type"), "fixed")
        tblPr.append(layout)

        # рамки
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement("w:{}".format(edge))
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "4")
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), "9CA3AF")
            borders.append(el)
        tblPr.append(borders)

        hdr = table.rows[0]
        repeat_header(hdr)
        keep_row_together(hdr)
        for index, text in enumerate(headers):
            cell = hdr.cells[index]
            shade(cell, header_fill)
            para = cell.paragraphs[0]
            para.paragraph_format.alignment = (
                WD_ALIGN_PARAGRAPH.CENTER if index in align_center_cols
                or index == 0 else WD_ALIGN_PARAGRAPH.LEFT
            )
            para.paragraph_format.space_before = Pt(2)
            para.paragraph_format.space_after = Pt(2)
            para.paragraph_format.line_spacing = 1.0
            run = para.add_run(text)
            run.bold = True
            run.font.size = font_size
            run.font.name = FONT

        for row_values in rows:
            row = table.add_row()
            keep_row_together(row)
            for index, value in enumerate(row_values):
                cell = row.cells[index]
                para = cell.paragraphs[0]
                para.paragraph_format.alignment = (
                    WD_ALIGN_PARAGRAPH.CENTER
                    if index in align_center_cols or index == 0
                    else WD_ALIGN_PARAGRAPH.LEFT
                )
                para.paragraph_format.space_before = Pt(2)
                para.paragraph_format.space_after = Pt(2)
                para.paragraph_format.line_spacing = 1.0
                run = para.add_run(str(value))
                run.font.size = font_size
                run.font.name = FONT

        if widths:
            widths = list(widths)
            # Нормируем сумму ширин под ширину текста страницы, иначе
            # таблица вылезает в правое поле.
            section = self.d.sections[0]
            usable = (section.page_width - section.left_margin
                      - section.right_margin) / 360000.0  # EMU → см
            total = sum(widths)
            if total > usable:
                widths = [w * usable / total for w in widths]
            for row in table.rows:
                for index, width in enumerate(widths):
                    row.cells[index].width = Cm(width)
            for index, width in enumerate(widths):
                table.columns[index].width = Cm(width)

        # отступ после таблицы
        self.d.add_paragraph().paragraph_format.space_after = Pt(2)
        return table