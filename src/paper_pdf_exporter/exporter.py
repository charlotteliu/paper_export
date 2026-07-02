from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import pdfplumber
from pypdf import PdfReader


TOKEN_RE = re.compile(r"[\w]+", re.UNICODE)
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


@dataclass(frozen=True)
class ExportOptions:
    min_token_coverage: float = 0.94
    min_page_chars: int = 24
    include_metadata: bool = True
    include_outline: bool = True


@dataclass(frozen=True)
class VerificationIssue:
    severity: str
    code: str
    message: str
    page: int | None = None

    def to_dict(self) -> dict[str, Any]:
        data = {"severity": self.severity, "code": self.code, "message": self.message}
        if self.page is not None:
            data["page"] = self.page
        return data


@dataclass
class PageExtraction:
    number: int
    text: str
    tables: list[list[list[str]]] = field(default_factory=list)
    image_count: int = 0
    annotation_count: int = 0
    secondary_text: str = ""


@dataclass
class ExportReport:
    status: str
    input_pdf: str
    output_txt: str
    pdf_sha256: str
    txt_sha256: str
    pages: int
    exported_characters: int
    primary_tokens: int
    secondary_tokens: int
    secondary_token_coverage: float
    table_count: int
    image_count: int
    annotation_count: int
    issues: list[VerificationIssue]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "input_pdf": self.input_pdf,
            "output_txt": self.output_txt,
            "pdf_sha256": self.pdf_sha256,
            "txt_sha256": self.txt_sha256,
            "pages": self.pages,
            "exported_characters": self.exported_characters,
            "primary_tokens": self.primary_tokens,
            "secondary_tokens": self.secondary_tokens,
            "secondary_token_coverage": self.secondary_token_coverage,
            "table_count": self.table_count,
            "image_count": self.image_count,
            "annotation_count": self.annotation_count,
            "issues": [issue.to_dict() for issue in self.issues],
        }


def export_pdf(input_pdf: Path, output_txt: Path, options: ExportOptions | None = None) -> ExportReport:
    options = options or ExportOptions()
    input_pdf = Path(input_pdf)
    output_txt = Path(output_txt)

    if not input_pdf.exists():
        raise FileNotFoundError(input_pdf)
    if input_pdf.suffix.lower() != ".pdf":
        raise ValueError(f"Expected a PDF file, got: {input_pdf}")

    reader = PdfReader(str(input_pdf))
    if reader.is_encrypted:
        raise ValueError("Encrypted PDFs are not supported unless decrypted before export.")

    pages = _extract_pages(input_pdf, reader)
    text = _render_txt(input_pdf, reader, pages, options)
    output_txt.parent.mkdir(parents=True, exist_ok=True)
    output_txt.write_text(text, encoding="utf-8", newline="\n")

    return _verify_export(input_pdf, output_txt, text, pages, options)


def _extract_pages(input_pdf: Path, reader: PdfReader) -> list[PageExtraction]:
    secondary_pages = []
    for page in reader.pages:
        secondary_pages.append(page.extract_text() or "")

    pages: list[PageExtraction] = []
    with pdfplumber.open(str(input_pdf)) as pdf:
        for index, page in enumerate(pdf.pages):
            text = page.extract_text(x_tolerance=1.5, y_tolerance=3) or ""
            tables = _clean_tables(page.extract_tables() or [])
            image_count = len(page.images or [])
            annotation_count = len(getattr(page, "annots", None) or [])
            pages.append(
                PageExtraction(
                    number=index + 1,
                    text=_clean_text(text),
                    tables=tables,
                    image_count=image_count,
                    annotation_count=annotation_count,
                    secondary_text=_clean_text(secondary_pages[index] if index < len(secondary_pages) else ""),
                )
            )
    return pages


def _render_txt(input_pdf: Path, reader: PdfReader, pages: list[PageExtraction], options: ExportOptions) -> str:
    lines: list[str] = [
        f"Source PDF: {input_pdf.name}",
        f"Pages: {len(pages)}",
        f"PDF SHA256: {_sha256(input_pdf)}",
        "",
    ]

    if options.include_metadata:
        metadata = _metadata(reader)
        if metadata:
            lines.extend(["[PDF Metadata]"])
            for key, value in sorted(metadata.items()):
                lines.append(f"{key}: {value}")
            lines.append("")

    if options.include_outline:
        outline = _outline(reader)
        if outline:
            lines.extend(["[PDF Outline]"])
            lines.extend(outline)
            lines.append("")

    lines.append("[Export Notes]")
    lines.append("The body below preserves extractable text in page order.")
    lines.append("Tables are repeated in Markdown form to preserve cell boundaries.")
    lines.append("Images and figures that cannot be represented in TXT are recorded as placeholders.")
    lines.append("")

    for page in pages:
        lines.append(f"=== Page {page.number} ===")
        if page.text:
            lines.append(page.text)
        else:
            lines.append("[No embedded text was extractable on this page.]")
        lines.append("")

        if page.tables:
            lines.append(f"[Tables on page {page.number}]")
            for table_index, table in enumerate(page.tables, start=1):
                lines.append(f"Table {page.number}.{table_index}")
                lines.extend(_markdown_table(table))
                lines.append("")

        if page.image_count:
            lines.append(f"[Images/Figures on page {page.number}]")
            for image_index in range(1, page.image_count + 1):
                lines.append(
                    f"Image/Figure placeholder {page.number}.{image_index}: "
                    "visual content exists in the PDF and requires OCR/caption review for semantic parity."
                )
            lines.append("")

        if page.annotation_count:
            lines.append(f"[Annotations on page {page.number}]")
            lines.append(f"{page.annotation_count} annotation object(s) detected.")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _verify_export(
    input_pdf: Path,
    output_txt: Path,
    exported_text: str,
    pages: list[PageExtraction],
    options: ExportOptions,
) -> ExportReport:
    issues: list[VerificationIssue] = []
    table_count = sum(len(page.tables) for page in pages)
    image_count = sum(page.image_count for page in pages)
    annotation_count = sum(page.annotation_count for page in pages)

    normalized_export = _normalize_for_compare(exported_text)
    primary_text = "\n".join(page.text for page in pages)
    secondary_text = "\n".join(page.secondary_text for page in pages)
    primary_tokens = _tokens(primary_text)
    secondary_tokens = _tokens(secondary_text)
    exported_tokens = _tokens(exported_text)

    for page in pages:
        if len(page.text.strip()) < options.min_page_chars:
            issues.append(
                VerificationIssue(
                    severity="error",
                    code="low_text_page",
                    page=page.number,
                    message=(
                        "Page has little or no embedded text. "
                        "This is often a scanned page or a figure-only page, so TXT cannot be certified complete."
                    ),
                )
            )

        if "\ufffd" in page.text or CONTROL_RE.search(page.text):
            issues.append(
                VerificationIssue(
                    severity="error",
                    code="bad_glyphs",
                    page=page.number,
                    message="Extracted text contains replacement glyphs or control characters.",
                )
            )

        for table in page.tables:
            for cell in _iter_cells(table):
                if _normalize_for_compare(cell) and _normalize_for_compare(cell) not in normalized_export:
                    issues.append(
                        VerificationIssue(
                            severity="error",
                            code="missing_table_cell",
                            page=page.number,
                            message=f"Exported TXT is missing table cell content: {cell!r}",
                        )
                    )

    secondary_coverage = _coverage(secondary_tokens, exported_tokens)
    if secondary_tokens and secondary_coverage < options.min_token_coverage:
        issues.append(
            VerificationIssue(
                severity="error",
                code="secondary_extractor_mismatch",
                message=(
                    "Independent pypdf extraction found tokens not covered by the exported TXT "
                    f"({secondary_coverage:.3f} coverage, threshold {options.min_token_coverage:.3f})."
                ),
            )
        )

    if image_count:
        issues.append(
            VerificationIssue(
                severity="warning",
                code="visual_content_placeholder",
                message=(
                    "PDF contains images/figures. TXT includes placeholders, but visual semantics require "
                    "captions, OCR, or human review if the figure itself carries meaning."
                ),
            )
        )

    blocking = any(issue.severity == "error" for issue in issues)
    txt_sha = hashlib.sha256(exported_text.encode("utf-8")).hexdigest()
    return ExportReport(
        status="fail" if blocking else "pass",
        input_pdf=str(input_pdf),
        output_txt=str(output_txt),
        pdf_sha256=_sha256(input_pdf),
        txt_sha256=txt_sha,
        pages=len(pages),
        exported_characters=len(exported_text),
        primary_tokens=len(primary_tokens),
        secondary_tokens=len(secondary_tokens),
        secondary_token_coverage=secondary_coverage,
        table_count=table_count,
        image_count=image_count,
        annotation_count=annotation_count,
        issues=issues,
    )


def _metadata(reader: PdfReader) -> dict[str, str]:
    raw = reader.metadata or {}
    metadata = {}
    for key, value in raw.items():
        clean_key = str(key).lstrip("/")
        if value is not None:
            metadata[clean_key] = _clean_text(str(value))
    return metadata


def _outline(reader: PdfReader) -> list[str]:
    try:
        raw_outline = reader.outline
    except Exception:
        return []

    lines: list[str] = []

    def walk(items: Iterable[Any], depth: int = 0) -> None:
        for item in items:
            if isinstance(item, list):
                walk(item, depth + 1)
                continue
            title = getattr(item, "title", None)
            if title:
                lines.append(f"{'  ' * depth}- {_clean_text(str(title))}")

    walk(raw_outline)
    return lines


def _clean_tables(tables: list[list[list[Any]]]) -> list[list[list[str]]]:
    cleaned: list[list[list[str]]] = []
    for table in tables:
        rows: list[list[str]] = []
        for row in table:
            rows.append([_clean_text("" if cell is None else str(cell)) for cell in row])
        if any(any(cell for cell in row) for row in rows):
            cleaned.append(rows)
    return cleaned


def _markdown_table(table: list[list[str]]) -> list[str]:
    if not table:
        return []
    width = max(len(row) for row in table)
    rows = [row + [""] * (width - len(row)) for row in table]
    escaped = [[_escape_table_cell(cell) for cell in row] for row in rows]
    header = escaped[0]
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] * width) + " |",
    ]
    for row in escaped[1:]:
        lines.append("| " + " | ".join(row) + " |")
    return lines


def _iter_cells(table: list[list[str]]) -> Iterable[str]:
    for row in table:
        for cell in row:
            cell = cell.strip()
            if cell:
                yield cell


def _escape_table_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ").strip()


def _clean_text(value: str) -> str:
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = CONTROL_RE.sub("", value)
    value = re.sub(r"[ \t]+\n", "\n", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def _normalize_for_compare(value: str) -> str:
    return " ".join(value.casefold().split())


def _tokens(value: str) -> set[str]:
    return set(TOKEN_RE.findall(value.casefold()))


def _coverage(expected_tokens: set[str], actual_tokens: set[str]) -> float:
    if not expected_tokens:
        return 1.0
    return len(expected_tokens & actual_tokens) / len(expected_tokens)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def report_to_json(report: ExportReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n"
