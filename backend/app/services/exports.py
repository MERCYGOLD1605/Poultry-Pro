from __future__ import annotations

import csv
import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer


def export_csv(report: dict[str, Any]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([f"PoultryPro — {report['title']}"])
    writer.writerow([f"Period: {report['start_date']} to {report['end_date']}", f"Generated: {report['generated_at']}"])
    writer.writerow([])
    writer.writerow(["Summary KPI", "Value"])
    for k, v in report["summary"].items():
        writer.writerow([k.replace("_", " ").title(), v])
    writer.writerow([])
    cols = report["columns"]
    writer.writerow(cols)
    for row in report["rows"]:
        writer.writerow([row.get(c, "") for c in cols])
    return buf.getvalue().encode("utf-8-sig")


def export_xlsx(report: dict[str, Any]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = report["report_type"].capitalize()[:31]

    header_fill = PatternFill(start_color="0F5132", end_color="0F5132", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    title_font = Font(color="0F5132", bold=True, size=14)
    sub_font = Font(color="4B5563", italic=True, size=10)
    bold_font = Font(bold=True)

    ws.append([f"PoultryPro — {report['title']}"])
    ws.cell(row=1, column=1).font = title_font
    ws.append([f"Period: {report['start_date']} to {report['end_date']} | Currency: {report['currency']}"])
    ws.cell(row=2, column=1).font = sub_font
    ws.append([])

    # Summary block
    ws.append(["Summary Metric", "Value"])
    sum_hdr_row = ws.max_row
    for col_idx in (1, 2):
        cell = ws.cell(row=sum_hdr_row, column=col_idx)
        cell.fill = PatternFill(start_color="E6F4EA", end_color="E6F4EA", fill_type="solid")
        cell.font = bold_font
    for k, v in report["summary"].items():
        ws.append([k.replace("_", " ").title(), v if v is not None else "N/A"])

    ws.append([])
    cols = report["columns"]
    ws.append(cols)
    tbl_hdr_row = ws.max_row
    for idx in range(1, len(cols) + 1):
        cell = ws.cell(row=tbl_hdr_row, column=idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center" if idx > 1 else "left")

    for row in report["rows"]:
        ws.append([row.get(c, "") if row.get(c, "") is not None else "N/A" for c in cols])

    # Auto-width columns
    for col in ws.columns:
        max_len = 0
        col_letter = col[0].column_letter
        for cell in col:
            if cell.value is not None:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 45)

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def export_pdf(report: dict[str, Any]) -> bytes:
    out = io.BytesIO()
    cols = report["columns"]
    pagesize = landscape(letter) if len(cols) > 6 else letter
    doc = SimpleDocTemplate(
        out,
        pagesize=pagesize,
        leftMargin=0.45 * inch,
        rightMargin=0.45 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "PPTitle",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#0F5132"),
        spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        "PPMeta",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#4B5563"),
        spaceAfter=10,
    )

    elements = [
        Paragraph(f"PoultryPro — {report['title']}", title_style),
        Paragraph(
            f"Period: {report['start_date']} to {report['end_date']} | Currency: {report['currency']} | Generated: {report['generated_at'][:19]}Z",
            meta_style,
        ),
    ]

    # Summary KPI table
    summary_data = [["Summary Metric", "Value"]]
    for k, v in report["summary"].items():
        summary_data.append([k.replace("_", " ").title(), "N/A" if v is None else str(v)])

    sum_table = Table(summary_data, colWidths=[2.8 * inch, 2.2 * inch], hAlign="LEFT")
    sum_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E6F4EA")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0F5132")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(sum_table)
    elements.append(Spacer(1, 14))

    # Data table
    table_data = [cols]
    for row in report["rows"][:500]:
        table_data.append([str(row.get(c, "")) if row.get(c, "") is not None else "N/A" for c in cols])

    if len(table_data) == 1:
        elements.append(Paragraph("No records found for the selected period.", styles["Normal"]))
    else:
        avail_w = pagesize[0] - 0.9 * inch
        col_w = avail_w / max(len(cols), 1)
        data_table = Table(table_data, colWidths=[col_w] * len(cols), repeatRows=1)
        data_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F5132")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D1D5DB")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("PADDING", (0, 0), (-1, -1), 3.5),
                ]
            )
        )
        elements.append(data_table)

    doc.build(elements)
    return out.getvalue()
