from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

from paper_pdf_exporter import ExportOptions, export_pdf


class ExporterTests(unittest.TestCase):
    def test_exports_and_verifies_academic_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            pdf_path = tmp / "sample-paper.pdf"
            txt_path = tmp / "sample-paper.txt"
            _write_sample_paper(pdf_path)

            report = export_pdf(pdf_path, txt_path, ExportOptions(min_token_coverage=0.90))
            exported = txt_path.read_text(encoding="utf-8")

            self.assertEqual(report.status, "pass")
            self.assertEqual(report.pages, 2)
            self.assertIn("A Verified PDF Export Method for Research Papers", exported)
            self.assertIn("Abstract", exported)
            self.assertIn("Method", exported)
            self.assertIn("Token coverage", exported)
            self.assertIn("References", exported)
            self.assertIn("=== Page 1 ===", exported)
            self.assertIn("=== Page 2 ===", exported)
            self.assertGreaterEqual(report.table_count, 1)
            self.assertGreaterEqual(report.secondary_token_coverage, 0.90)

    def test_flags_visual_only_page_as_not_certified(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            pdf_path = tmp / "visual-only.pdf"
            txt_path = tmp / "visual-only.txt"
            _write_visual_only_pdf(pdf_path)

            report = export_pdf(pdf_path, txt_path)

            self.assertEqual(report.status, "fail")
            self.assertTrue(any(issue.code == "low_text_page" for issue in report.issues))


def _write_sample_paper(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=letter)
    width, height = letter
    x = 0.9 * inch
    y = height - inch

    lines = [
        "A Verified PDF Export Method for Research Papers",
        "Abstract",
        "This paper describes a conservative exporter that converts embedded PDF text to plain text.",
        "The design preserves section order, page boundaries, references, and table values.",
        "1. Introduction",
        "Scientific PDFs often mix paragraphs, equations, references, captions, and tables.",
        "A correct export should fail loudly when the source cannot be certified.",
        "2. Method",
        "The exporter compares pdfplumber output with an independent pypdf extraction.",
        "Table 1. Verification checks",
    ]
    c.setFont("Helvetica", 10)
    for line in lines:
        c.drawString(x, y, line)
        y -= 14
    _draw_table(
        c,
        x,
        y,
        [
            ["Check", "Purpose"],
            ["Token coverage", "Detect dropped prose"],
            ["Table cells", "Preserve structured values"],
        ],
    )
    c.drawString(x, 0.55 * inch, "Page 1")
    c.showPage()

    y = height - inch
    lines = [
        "3. Results",
        "The generated TXT includes the abstract, method, table labels, and references.",
        "4. Limitations",
        "Image-only figures require OCR or human review because plain text cannot encode pixels.",
        "References",
        "[1] A. Researcher, Verified extraction for scholarly archives, 2026.",
        "[2] B. Engineer, Completeness checks for document conversion, 2026.",
    ]
    c.setFont("Helvetica", 10)
    for line in lines:
        c.drawString(x, y, line)
        y -= 14
    c.drawString(x, 0.55 * inch, "Page 2")
    c.save()


def _write_visual_only_pdf(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=letter)
    c.rect(1 * inch, 3 * inch, 4 * inch, 2 * inch, fill=1)
    c.save()


def _draw_table(c: canvas.Canvas, x: float, top: float, rows: list[list[str]]) -> None:
    col_widths = [1.7 * inch, 2.9 * inch]
    row_height = 0.28 * inch
    x_positions = [x, x + col_widths[0], x + sum(col_widths)]
    y_positions = [top - i * row_height for i in range(len(rows) + 1)]
    c.grid(x_positions, y_positions)
    for row_index, row in enumerate(rows):
        for col_index, cell in enumerate(row):
            c.drawString(x_positions[col_index] + 4, y_positions[row_index] - 14, cell)


if __name__ == "__main__":
    unittest.main()
