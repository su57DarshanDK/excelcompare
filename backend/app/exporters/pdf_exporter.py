"""Professional A4-landscape ReportLab PDF comparison report exporter."""

from datetime import datetime, timezone
from io import BytesIO
import json
from typing import List, Sequence
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.exporters.excel_exporter import filter_comparison_records
from app.schemas.comparison import (
    ComparisonRecord,
    ComparisonResult,
    ExportFilter,
    RecordClassification,
)

_CRIMSON = colors.HexColor("#DC2626")
_OBSIDIAN = colors.HexColor("#18181B")
_SLATE_BG = colors.HexColor("#F4F4F5")
_BORDER = colors.HexColor("#D4D4D8")
_PREV_BG = colors.HexColor("#FEE2E2")
_CURR_BG = colors.HexColor("#DCFCE7")

# Sensible limit per detailed section to keep PDF generation fast on huge datasets
DEFAULT_PDF_SECTION_ROW_LIMIT = 350


class _NumberedReportCanvas(canvas.Canvas):
    """Canvas rendering consistent running footer with Page X of Y and timestamp."""

    def __init__(self, *args, comparison_id: str = "", generated_label: str = "", **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict] = []
        self._comparison_id = comparison_id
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
        self.line(14 * mm, 12 * mm, page_w - 14 * mm, 12 * mm)
        self.line(14 * mm, page_h - 11 * mm, page_w - 14 * mm, page_h - 11 * mm)

        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(_CRIMSON)
        self.drawString(14 * mm, page_h - 8.5 * mm, "EXCELCOMPARE")

        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#52525B"))
        self.drawRightString(
            page_w - 14 * mm,
            page_h - 8.5 * mm,
            f"Comparison ID: {self._comparison_id}",
        )
        self.drawString(14 * mm, 7.5 * mm, f"Generated: {self._generated_label}")
        self.drawRightString(
            page_w - 14 * mm,
            7.5 * mm,
            f"Page {self._pageNumber} of {total_pages}",
        )
        self.restoreState()


def _p(text: object, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(text if text is not None else "")), style)


def _styled_table(
    rows: List[List[object]],
    col_widths: List[float],
    *,
    repeat_rows: int = 1,
) -> Table:
    tbl = Table(rows, colWidths=col_widths, repeatRows=repeat_rows)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), _OBSIDIAN),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("TOPPADDING", (0, 0), (-1, 0), 6),
                ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _SLATE_BG]),
                ("GRID", (0, 0), (-1, -1), 0.4, _BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 1), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 4),
            ]
        )
    )
    return tbl


class PdfComparisonExporter:
    """Generates a structured multi-section A4 landscape PDF audit report."""

    def __init__(self, max_rows_per_section: int = DEFAULT_PDF_SECTION_ROW_LIMIT) -> None:
        self._max_rows = max(10, max_rows_per_section)

    def export_bytes(
        self,
        result: ComparisonResult,
        export_filter: ExportFilter = ExportFilter.ALL,
    ) -> bytes:
        buf = BytesIO()
        generated_at = datetime.now(timezone.utc)
        generated_label = generated_at.strftime("%Y-%m-%d %H:%M:%S UTC")

        doc = SimpleDocTemplate(
            buf,
            pagesize=landscape(A4),
            leftMargin=14 * mm,
            rightMargin=14 * mm,
            topMargin=16 * mm,
            bottomMargin=16 * mm,
            title=f"EXCELCOMPARE Report - {result.comparison_id}",
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "EC_Title",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=18,
            textColor=_OBSIDIAN,
            spaceAfter=4,
        )
        subtitle_style = ParagraphStyle(
            "EC_Sub",
            parent=styles["Normal"],
            fontSize=9.5,
            textColor=colors.HexColor("#52525B"),
            spaceAfter=10,
        )
        h2_style = ParagraphStyle(
            "EC_H2",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            textColor=_CRIMSON,
            spaceBefore=10,
            spaceAfter=6,
        )
        cell_style = ParagraphStyle(
            "EC_Cell",
            parent=styles["Normal"],
            fontSize=8,
            leading=10,
            textColor=_OBSIDIAN,
        )
        note_style = ParagraphStyle(
            "EC_Note",
            parent=styles["Normal"],
            fontSize=8.5,
            textColor=colors.HexColor("#71717A"),
            spaceAfter=6,
        )

        filtered = filter_comparison_records(result.results, export_filter)
        story: List[object] = []

        # 1..4 Branding, Title, Source Filenames, Timestamp
        story.append(Paragraph("EXCELCOMPARE — Period Comparison Audit Report", title_style))
        story.append(
            Paragraph(
                escape(
                    f"Baseline (November / File A): {result.baseline_filename or 'File A'}   |   "
                    f"Target (December / File B): {result.target_filename or 'File B'}   |   "
                    f"Executed: {result.created_at.strftime('%Y-%m-%d %H:%M:%S UTC')}   |   "
                    f"Scope: {export_filter.value}"
                ),
                subtitle_style,
            )
        )

        # 5 & 6 Executive Summary & Classification Counts
        story.append(Paragraph("1. Executive Summary & Classification Counts", h2_style))
        s = result.summary
        summary_rows: List[List[object]] = [
            ["Metric", "Count", "Metric", "Count"],
            ["Total File A Records", f"{s.total_file_a_records:,}", "Total File B Records", f"{s.total_file_b_records:,}"],
            ["Matched Records", f"{s.matched_records:,}", "Changed Records", f"{s.changed_records:,}"],
            ["Missing Records (File A Only)", f"{s.missing_records:,}", "New Records (File B Only)", f"{s.new_records:,}"],
            ["Duplicate Key Groups", f"{s.duplicate_groups:,}", "Duplicate Result Rows", f"{s.duplicate_rows:,}"],
            ["Invalid Key Rows (File A)", f"{s.invalid_file_a_records:,}", "Invalid Key Rows (File B)", f"{s.invalid_file_b_records:,}"],
        ]
        story.append(_styled_table(summary_rows, [72 * mm, 45 * mm, 72 * mm, 45 * mm]))
        story.append(Spacer(1, 5 * mm))

        # 11 & 12 Selected Comparison Fields & Configuration Snapshot
        story.append(Paragraph("2. Configuration Snapshot & Comparison Fields", h2_style))
        cfg = result.configuration
        enabled_fields = ", ".join(cfg.get("compared_fields", [])) or "None"
        disabled_fields = ", ".join(result.disabled_comparison_fields) or "None"
        cfg_rows: List[List[object]] = [
            ["Setting", "Value"],
            [_p("Worksheets", cell_style), _p(f"File A: {cfg.get('file_a_sheet', '')}  |  File B: {cfg.get('file_b_sheet', '')}", cell_style)],
            [_p("Identification Mode & Keys", cell_style), _p(f"{cfg.get('identifier_mode', '')}: {', '.join(cfg.get('identifier_columns', []))}", cell_style)],
            [_p("Enabled Comparison Fields", cell_style), _p(enabled_fields, cell_style)],
            [_p("Disabled Comparison Fields", cell_style), _p(disabled_fields, cell_style)],
            [_p("Field Comparison Rules", cell_style), _p(json.dumps(result.field_rules.model_dump(mode="json")), cell_style)],
            [_p("Algorithm & Performance", cell_style), _p(f"v{result.algorithm_version} · {result.diagnostics.execution_time_ms:.1f} ms ({result.diagnostics.records_per_second:,.1f} rec/s)", cell_style)],
        ]
        story.append(_styled_table(cfg_rows, [62 * mm, 207 * mm]))
        story.append(Spacer(1, 4 * mm))

        # 13 Methodology & Audit Provenance
        story.append(Paragraph("3. Methodology & Audit Provenance", h2_style))
        story.append(Paragraph(escape(result.diagnostics.pairing_strategy), note_style))
        story.append(
            Paragraph(
                escape(
                    "Active Normalization Rules: "
                    + ", ".join(result.diagnostics.normalization_rules_applied)
                ),
                note_style,
            )
        )

        # 9 Changed Records (Previous vs Current side-by-side)
        changed = [r for r in filtered if r.classification == RecordClassification.CHANGED]
        if export_filter in (ExportFilter.ALL, ExportFilter.CHANGED, ExportFilter.DUPLICATE):
            story.append(PageBreak())
            story.append(Paragraph(f"4. Changed Records Summary ({len(changed):,})", h2_style))
            self._append_changed_table(story, changed, cell_style, note_style)

        # 7 Missing Records
        missing = [r for r in filtered if r.classification == RecordClassification.MISSING]
        if export_filter in (ExportFilter.ALL, ExportFilter.MISSING, ExportFilter.DUPLICATE):
            story.append(Spacer(1, 5 * mm))
            story.append(Paragraph(f"5. Missing Records Summary ({len(missing):,})", h2_style))
            self._append_single_side_table(story, missing, "File A", cell_style, note_style)

        # 8 New Records
        new_recs = [r for r in filtered if r.classification == RecordClassification.NEW]
        if export_filter in (ExportFilter.ALL, ExportFilter.NEW, ExportFilter.DUPLICATE):
            story.append(Spacer(1, 5 * mm))
            story.append(Paragraph(f"6. New Records Summary ({len(new_recs):,})", h2_style))
            self._append_single_side_table(story, new_recs, "File B", cell_style, note_style)

        # 10 Duplicate & Invalid Records Summary
        invalid = [r for r in filtered if r.classification == RecordClassification.INVALID]
        story.append(Spacer(1, 5 * mm))
        story.append(
            Paragraph(
                f"7. Duplicate Groups ({len(result.duplicate_groups):,}) & Invalid Key Rows ({len(invalid):,})",
                h2_style,
            )
        )
        self._append_duplicates_and_invalid(
            story, result.duplicate_groups, invalid, cell_style, note_style
        )

        doc.build(
            story,
            canvasmaker=lambda *args, **kwargs: _NumberedReportCanvas(
                *args,
                comparison_id=result.comparison_id,
                generated_label=generated_label,
                **kwargs,
            ),
        )
        return buf.getvalue()

    def _append_changed_table(
        self,
        story: List[object],
        records: Sequence[ComparisonRecord],
        cell_style: ParagraphStyle,
        note_style: ParagraphStyle,
    ) -> None:
        if not records:
            story.append(Paragraph("No changed records in this scope.", note_style))
            return

        rows: List[List[object]] = [
            ["Key", "Rows (A/B)", "Field", "Previous (File A)", "Current (File B)"]
        ]
        slice_recs = records[: self._max_rows]
        for rec in slice_recs:
            for diff in rec.field_differences:
                rows.append(
                    [
                        _p(rec.original_key_display, cell_style),
                        _p(f"{rec.file_a_row or '-'} / {rec.file_b_row or '-'}", cell_style),
                        _p(diff.field_name, cell_style),
                        _p(diff.previous_value or "<empty>", cell_style),
                        _p(diff.current_value or "<empty>", cell_style),
                    ]
                )
        if len(rows) == 1:
            story.append(Paragraph("No field differences found.", note_style))
            return

        tbl = _styled_table(rows, [52 * mm, 26 * mm, 45 * mm, 73 * mm, 73 * mm])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (3, 1), (3, -1), _PREV_BG),
                    ("BACKGROUND", (4, 1), (4, -1), _CURR_BG),
                ]
            )
        )
        story.append(tbl)
        if len(records) > self._max_rows:
            story.append(
                Paragraph(
                    f"Showing first {self._max_rows} of {len(records):,} changed records. Download the full Excel workbook for all rows.",
                    note_style,
                )
            )

    def _append_single_side_table(
        self,
        story: List[object],
        records: Sequence[ComparisonRecord],
        side_label: str,
        cell_style: ParagraphStyle,
        note_style: ParagraphStyle,
    ) -> None:
        if not records:
            story.append(Paragraph(f"No {side_label.lower()} delta records in this scope.", note_style))
            return

        rows: List[List[object]] = [
            ["Key", f"{side_label} Row", "Duplicate Flag", "Source Snapshot / Reason"]
        ]
        for rec in records[: self._max_rows]:
            row_num = rec.file_a_row if side_label == "File A" else rec.file_b_row
            orig = rec.file_a_original if side_label == "File A" else rec.file_b_original
            preview_kv = ", ".join(f"{k}: {v}" for k, v in list((orig or {}).items())[:4])
            rows.append(
                [
                    _p(rec.original_key_display, cell_style),
                    _p(str(row_num or "-"), cell_style),
                    _p("Duplicate" if rec.duplicate_flags.is_duplicate else "No", cell_style),
                    _p(f"{preview_kv} — {rec.reason}", cell_style),
                ]
            )
        story.append(_styled_table(rows, [55 * mm, 24 * mm, 28 * mm, 162 * mm]))
        if len(records) > self._max_rows:
            story.append(
                Paragraph(
                    f"Showing first {self._max_rows} of {len(records):,} records. Download the full Excel workbook for all rows.",
                    note_style,
                )
            )

    def _append_duplicates_and_invalid(
        self,
        story: List[object],
        dup_groups: Sequence[object],
        invalid_records: Sequence[ComparisonRecord],
        cell_style: ParagraphStyle,
        note_style: ParagraphStyle,
    ) -> None:
        if dup_groups:
            dup_rows: List[List[object]] = [["Key", "File A Rows", "File B Rows", "Summary"]]
            for grp in dup_groups[: self._max_rows]:
                dup_rows.append(
                    [
                        _p(grp.original_key_display, cell_style),
                        _p(", ".join(map(str, grp.file_a_rows)) or "-", cell_style),
                        _p(", ".join(map(str, grp.file_b_rows)) or "-", cell_style),
                        _p(grp.summary, cell_style),
                    ]
                )
            story.append(_styled_table(dup_rows, [55 * mm, 42 * mm, 42 * mm, 130 * mm]))
            story.append(Spacer(1, 3 * mm))
        else:
            story.append(Paragraph("No duplicate identification key groups detected.", note_style))

        if invalid_records:
            inv_rows: List[List[object]] = [["Source", "Excel Row", "Original Key", "Invalidity Reason"]]
            for rec in invalid_records[: self._max_rows]:
                src = "File A" if rec.file_a_row is not None else "File B"
                row_num = rec.file_a_row if rec.file_a_row is not None else rec.file_b_row
                inv_rows.append(
                    [
                        _p(src, cell_style),
                        _p(str(row_num or "-"), cell_style),
                        _p(rec.original_key_display or "<blank>", cell_style),
                        _p(rec.reason, cell_style),
                    ]
                )
            story.append(_styled_table(inv_rows, [24 * mm, 24 * mm, 65 * mm, 156 * mm]))
        else:
            story.append(Paragraph("No invalid or blank identification key rows detected.", note_style))
