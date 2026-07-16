"""Hospital-style PDF report generation (ReportLab) plus Excel/CSV export
(OpenPyXL / pandas), shared by every module page."""

from __future__ import annotations

import io
from datetime import datetime
from typing import Any

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage,
    PageBreak,
)
from reportlab.platypus.flowables import HRFlowable


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(2 * cm, 1.2 * cm, f"Generated {datetime.now():%Y-%m-%d %H:%M}")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
    canvas.restoreState()


def build_pdf_report(
    module_title: str,
    institution_name: str,
    patient: dict[str, Any],
    calculation_rows: list[tuple[str, str]],
    equations: list[str],
    interpretation: str,
    recommendations: str,
    references: list[str],
    signature_line: str = "Reviewing Medical Physicist: ______________________  Date: __________",
) -> bytes:
    """Assemble a professional hospital-style PDF and return raw bytes."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        topMargin=2 * cm, bottomMargin=2 * cm, leftMargin=2 * cm, rightMargin=2 * cm,
        title=module_title,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("RTTitle", parent=styles["Title"], fontSize=18, spaceAfter=4)
    sub_style = ParagraphStyle("RTSub", parent=styles["Normal"], textColor=colors.grey, fontSize=10)
    h2 = ParagraphStyle("RTH2", parent=styles["Heading2"], spaceBefore=14, spaceAfter=6)
    body = styles["Normal"]

    story: list = []
    story.append(Paragraph(institution_name, sub_style))
    story.append(Paragraph(module_title, title_style))
    story.append(Paragraph(f"Report generated: {datetime.now():%Y-%m-%d %H:%M}", sub_style))
    story.append(HRFlowable(width="100%", color=colors.HexColor("#dde3ea"), spaceBefore=8, spaceAfter=12))

    story.append(Paragraph("Patient Information", h2))
    pt_rows = [[k.replace("_", " ").title(), str(v) if v else "-"] for k, v in patient.items()]
    pt_table = Table(pt_rows, colWidths=[5 * cm, 10 * cm])
    pt_table.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.grey),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#eef1f5")),
    ]))
    story.append(pt_table)

    story.append(Paragraph("Calculation Results", h2))
    calc_table = Table([["Parameter", "Value"]] + [[k, v] for k, v in calculation_rows], colWidths=[8 * cm, 7 * cm])
    calc_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a5fd6")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dde3ea")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f9fb")]),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(calc_table)

    if equations:
        story.append(Paragraph("Equations Used", h2))
        for eq in equations:
            story.append(Paragraph(eq, body))
            story.append(Spacer(1, 4))

    story.append(Paragraph("Clinical Interpretation", h2))
    story.append(Paragraph(interpretation or "-", body))

    story.append(Paragraph("Recommendations", h2))
    story.append(Paragraph(recommendations or "-", body))

    if references:
        story.append(Paragraph("References", h2))
        for ref in references:
            story.append(Paragraph(f"• {ref}", body))

    story.append(Spacer(1, 24))
    story.append(HRFlowable(width="100%", color=colors.HexColor("#dde3ea")))
    story.append(Spacer(1, 12))
    story.append(Paragraph(signature_line, body))

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()


def build_excel_report(
    module_title: str,
    patient: dict[str, Any],
    calculation_rows: list[tuple[str, str]],
    extra_sheets: dict[str, pd.DataFrame] | None = None,
) -> bytes:
    """Build a formatted multi-sheet Excel workbook and return raw bytes."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"

    header_fill = PatternFill("solid", fgColor="1A5FD6")
    header_font = Font(color="FFFFFF", bold=True)

    ws["A1"] = module_title
    ws["A1"].font = Font(bold=True, size=14)
    ws.merge_cells("A1:B1")

    row = 3
    ws.cell(row=row, column=1, value="Patient Information").font = Font(bold=True, size=12)
    row += 1
    for k, v in patient.items():
        ws.cell(row=row, column=1, value=k.replace("_", " ").title())
        ws.cell(row=row, column=2, value=str(v) if v else "-")
        row += 1

    row += 1
    ws.cell(row=row, column=1, value="Parameter").fill = header_fill
    ws.cell(row=row, column=1).font = header_font
    ws.cell(row=row, column=2, value="Value").fill = header_fill
    ws.cell(row=row, column=2).font = header_font
    row += 1
    for k, v in calculation_rows:
        ws.cell(row=row, column=1, value=k)
        ws.cell(row=row, column=2, value=v)
        row += 1

    for col in ("A", "B"):
        ws.column_dimensions[col].width = 36

    if extra_sheets:
        for name, df in extra_sheets.items():
            sheet = wb.create_sheet(title=name[:31])
            sheet.append(list(df.columns))
            for c in range(1, len(df.columns) + 1):
                cell = sheet.cell(row=1, column=c)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center")
            for _, r in df.iterrows():
                sheet.append(list(r.values))
            for c, col_name in enumerate(df.columns, start=1):
                sheet.column_dimensions[get_column_letter(c)].width = max(14, len(str(col_name)) + 4)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_csv_export(calculation_rows: list[tuple[str, str]]) -> bytes:
    df = pd.DataFrame(calculation_rows, columns=["Parameter", "Value"])
    return df.to_csv(index=False).encode("utf-8")
