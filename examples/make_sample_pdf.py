from __future__ import annotations

from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas


def main() -> None:
    out = Path(__file__).with_name("sample-paper.pdf")
    c = canvas.Canvas(str(out), pagesize=letter)
    width, height = letter
    del width
    x = 0.9 * inch
    y = height - inch
    c.setTitle("Sample Verified Export Paper")
    c.setAuthor("Paper PDF Exporter")
    c.setFont("Helvetica", 10)

    page_one = [
        "A Verified PDF Export Method for Research Papers",
        "Abstract",
        "This sample paper exists to validate complete PDF-to-TXT export.",
        "The exporter preserves headings, paragraphs, table content, page order, and references.",
        "1. Introduction",
        "PDF conversion is risky because tools may silently omit sections or structured values.",
        "2. Method",
        "The exporter cross-checks pdfplumber output against pypdf output before certification.",
        "Table 1. Completeness checks",
    ]
    for line in page_one:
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
    c.setFont("Helvetica", 10)
    page_two = [
        "3. Results",
        "The TXT output contains the abstract, method, results, limitations, and references.",
        "4. Limitations",
        "Visual-only figures require OCR or human review because TXT cannot encode pixels.",
        "References",
        "[1] A. Researcher, Verified extraction for scholarly archives, 2026.",
        "[2] B. Engineer, Completeness checks for document conversion, 2026.",
    ]
    for line in page_two:
        c.drawString(x, y, line)
        y -= 14
    c.drawString(x, 0.55 * inch, "Page 2")
    c.save()
    print(out)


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
    main()
