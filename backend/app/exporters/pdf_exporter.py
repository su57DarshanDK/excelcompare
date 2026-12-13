"""A4-landscape ReportLab PDF exporter for File A Missing records with SL No. & File A Row No."""

from datetime import datetime, timezone
from io import BytesIO
from typing import List, Sequence
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.exporters.excel_exporter import (
    extract_ordered_file_a_columns,
    filter_comparison_records,
)
from app.schemas.comparison import ComparisonRecord, ComparisonResult, ExportFilter

_CRIMSON = colors.HexColor("#DC2626")
_OBSIDIAN = colors.HexColor("#18181B")
_SLATE_BG = colors.HexColor("#F4F4F5")
_BORDER = colors.HexColor("#D4D4D8")

DEFAULT_PDF_SECTION_ROW_LIMIT = 5000


class _NumberedReportCanvas(canvas.Canvas):
    """Canvas rendering running header & footer with sequential Page X of Y."""

    def __init__(self, *args, generated_label: str = "", **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict] = []
        self._generated_label = generated_label

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int) -> None:
        page_w, page_h = self._pagesize
        self.saveState()
        self.setStrokeColor(_BORDER)
        self.setLineWidth(0.5)
        self.line(12 * mm, 12 * mm, page_w - 12 * mm, 12 * mm)
        self.line(12 * mm, page_h - 11 * mm, page_w - 12 * mm, page_h - 11 * mm)

        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(_CRIMSON)
        self.drawString(12 * mm, page_h - 8.5 * mm, "EXCELCOMPARE — Missing Records Report")

        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#52525B"))
        self.drawString(12 * mm, 7.5 * mm, f"Generated: {self._generated_label}")
        self.drawRightString(
            page_w - 12 * mm,
            7.5 * mm,
            f"Page {self._pageNumber} of {total_pages}",
        )
        self.restoreState()


def _p(text: object, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(text if text is not None else "")), style)


def _compute_column_widths(col_count: int, total_width: float) -> List[float]:
    """Allocate fixed readable widths for SL No. & File A Row No. and proportional widths for data."""
    sl_w = 14 * mm
    row_w = 22 * mm
    if col_count <= 2:
        return [sl_w, row_w][:col_count]
    remaining = max(60 * mm, total_width - sl_w - row_w)
    data_col_count = col_count - 2
    per_data_w = remaining / data_col_count
    return [sl_w, row_w, *([per_data_w] * data_col_count)]


class PdfComparisonExporter:
    """Generates a multi-page A4 landscape PDF exporting ONLY missing records from File A."""

    def __init__(self, max_rows_per_section: int = DEFAULT_PDF_SECTION_ROW_LIMIT) -> None:
        self._max_rows = max(10, max_rows_per_section)

    def export_bytes(
        self,
        result: ComparisonResult,
        export_filter: ExportFilter = ExportFilter.MISSING,
        records_override: Sequence[ComparisonRecord] | None = None,
    ) -> bytes:
        buf = BytesIO()
        generated_at = datetime.now(timezone.utc)
        generated_label = generated_at.strftime("%Y-%m-%d %H:%M:%S UTC")

        doc = SimpleDocTemplate(
            buf,
            pagesize=landscape(A4),
            leftMargin=12 * mm,
            rightMargin=12 * mm,
            topMargin=16 * mm,
            bottomMargin=16 * mm,
            title=f"EXCELCOMPARE Missing Records - {result.comparison_id}",
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "EC_Title",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=16,
            textColor=_OBSIDIAN,
            spaceAfter=3,
        )
        subtitle_style = ParagraphStyle(
            "EC_Sub",
            parent=styles["Normal"],
            fontSize=8.5,
            textColor=colors.HexColor("#52525B"),
            spaceAfter=6,
        )
        header_cell_style = ParagraphStyle(
            "EC_HdrCell",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.5,
            leading=9.5,
            textColor=colors.white,
        )
        cell_style = ParagraphStyle(
            "EC_Cell",
            parent=styles["Normal"],
            fontSize=7.5,
            leading=9.5,
            textColor=_OBSIDIAN,
            wordWrap="CJK",
        )
        note_style = ParagraphStyle(
            "EC_Note",
            parent=styles["Normal"],
            fontSize=8.5,
            textColor=colors.HexColor("#71717A"),
            spaceAfter=4,
        )

        if records_override is not None:
            missing = list(records_override)
        else:
            missing = filter_comparison_records(result.results, ExportFilter.MISSING)

        ordered_cols = extract_ordered_file_a_columns(result, missing)
        id_cols = ", ".join(result.configuration.get("identifier_columns", [])) or "Auto"
        file1_name = result.baseline_filename or "File A (Master)"
        file2_name = result.target_filename or "File B (Secondary)"
        found_in_both = result.summary.matched_records + result.summary.changed_records

        usable_w = landscape(A4)[0] - 24 * mm
        story: List[object] = []

        story.append(Paragraph("EXCELCOMPARE — Missing Records Report", title_style))
        story.append(
            Paragraph(
                escape(
                    f"File A (Master): {file1_name}   |   File B (Secondary): {file2_name}   |   "
                    f"Matching Column: {id_cols}   |   Compared: {result.created_at.strftime('%Y-%m-%d %H:%M UTC')}"
                ),
                subtitle_style,
            )
        )

        summary_rows: List[List[object]] = [
            ["Total Records in File A", "Total Records in File B", "Found in Both Files", "Missing from File B"],
            [
                f"{result.summary.total_file_a_records:,}",
                f"{result.summary.total_file_b_records:,}",
                f"{found_in_both:,}",
                f"{len(missing):,}",
            ],
        ]
        kpi_tbl = Table(summary_rows, colWidths=[usable_w / 4] * 4)
        kpi_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), _OBSIDIAN),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 8),
                    ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 1), (-1, 1), 10),
                    ("TEXTCOLOR", (3, 1), (3, 1), _CRIMSON),
                    ("GRID", (0, 0), (-1, -1), 0.4, _BORDER),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(kpi_tbl)
        story.append(Spacer(1, 5 * mm))

        if not missing:
            story.append(
                Paragraph(
                    "All records from File A exist in File B. Zero missing records found.",
                    note_style,
                )
            )
        else:
            headers = ["SL No.", "File A Row No.", *ordered_cols]
            table_rows: List[List[object]] = [
                [_p(h, header_cell_style) for h in headers]
            ]

            for sl_no, rec in enumerate(missing[: self._max_rows], start=1):
                raw = rec.file_a_original or {}
                row_cells: List[object] = [
                    _p(sl_no, cell_style),
                    _p(rec.file_a_row if rec.file_a_row is not None else "—", cell_style),
                    *[_p(raw.get(col, ""), cell_style) for col in ordered_cols],
                ]
                table_rows.append(row_cells)

            col_widths = _compute_column_widths(len(headers), usable_w)
            tbl = Table(table_rows, colWidths=col_widths, repeatRows=1)
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), _OBSIDIAN),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _SLATE_BG]),
                        ("GRID", (0, 0), (-1, -1), 0.35, _BORDER),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("ALIGN", (0, 1), (1, -1), "RIGHT"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 4),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            story.append(tbl)

            if len(missing) > self._max_rows:
                story.append(Spacer(1, 3 * mm))
                story.append(
                    Paragraph(
                        f"Showing first {self._max_rows:,} of {len(missing):,} missing records.",
                        note_style,
                    )
                )

        doc.build(
            story,
            canvasmaker=lambda *args, **kwargs: _NumberedReportCanvas(
                *args,
                generated_label=generated_label,
                **kwargs,
            ),
        )
        return buf.getvalue()
