# Paper PDF Exporter

`paper-pdf-exporter` converts academic PDFs to UTF-8 TXT and verifies whether the TXT can be treated as a complete export of the PDF's extractable meaning.

The tool is deliberately strict. If a PDF is scanned, figure-heavy, encrypted, full of broken glyphs, or if two independent extractors disagree too much, the export fails and the JSON report explains why. This avoids the common failure mode where a PDF-to-TXT tool silently drops formulas, tables, pages, captions, or references.

## What It Preserves

- Page order and page boundaries
- Embedded body text
- PDF metadata
- PDF outline/bookmarks when present
- Tables, repeated in Markdown form to preserve cell boundaries
- Image/figure placeholders, so visual-only content is not silently ignored
- Annotation counts
- A verification report with hashes, token coverage, counts, and issues

Plain TXT cannot truly encode every visual semantic of a PDF. For example, a chart image can be recorded and flagged, but the plotted data is not recoverable without OCR/vision or human review. In strict mode, the tool treats those risks as warnings or failures instead of claiming impossible certainty.

## Install

```bash
python3 -m pip install .
```

## Usage

```bash
paper-pdf-export input.pdf output.txt --report-json output.report.json
```

For a local source checkout without installing:

```bash
PYTHONPATH=src python3 -m paper_pdf_exporter input.pdf output.txt --report-json output.report.json
```

Exit codes:

- `0`: TXT written and verification passed.
- `1`: TXT written, but verification found completeness risks or errors.
- `2`: Export could not run.

Use `--allow-risky` when you want the TXT even if strict verification fails.

## Verification Contract

The exporter writes TXT, then verifies it by:

1. Extracting text with `pdfplumber` as the primary extraction engine.
2. Extracting text independently with `pypdf`.
3. Checking token coverage from the independent extractor against the final TXT.
4. Checking every detected table cell is present in the TXT.
5. Detecting low-text pages, scanned/visual-only pages, replacement glyphs, control characters, images, annotations, and encrypted PDFs.
6. Writing SHA-256 hashes for the input PDF and output TXT.

A `pass` means the generated TXT contains the PDF's extractable text and table content according to the strict verification checks. It does not mean image-only content has been semantically OCRed.

## Run Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```
