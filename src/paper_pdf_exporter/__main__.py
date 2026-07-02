from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .exporter import ExportOptions, export_pdf


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="paper-pdf-export",
        description="Convert an academic PDF to TXT and verify that the TXT preserves extractable content.",
    )
    parser.add_argument("input_pdf", type=Path, help="Path to the source PDF.")
    parser.add_argument("output_txt", type=Path, help="Path for the exported TXT file.")
    parser.add_argument(
        "--report-json",
        type=Path,
        help="Optional path for a JSON verification report. Defaults to OUTPUT_TXT.report.json.",
    )
    parser.add_argument(
        "--allow-risky",
        action="store_true",
        help="Write output even when verification finds high-risk completeness issues.",
    )
    parser.add_argument(
        "--min-token-coverage",
        type=float,
        default=0.94,
        help="Minimum token coverage required between the independent pypdf extractor and exported TXT.",
    )
    parser.add_argument(
        "--no-outline",
        action="store_true",
        help="Do not include PDF outline/bookmarks in the TXT preamble.",
    )
    parser.add_argument(
        "--no-metadata",
        action="store_true",
        help="Do not include PDF metadata in the TXT preamble.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report_path = args.report_json or args.output_txt.with_suffix(args.output_txt.suffix + ".report.json")

    options = ExportOptions(
        min_token_coverage=args.min_token_coverage,
        include_outline=not args.no_outline,
        include_metadata=not args.no_metadata,
    )

    try:
        report = export_pdf(args.input_pdf, args.output_txt, options)
    except Exception as exc:  # pragma: no cover - CLI guardrail
        print(f"Export failed: {exc}", file=sys.stderr)
        return 2

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"TXT written: {args.output_txt}")
    print(f"Verification report: {report_path}")
    print(f"Status: {report.status}")

    if report.status != "pass":
        for issue in report.issues:
            print(f"[{issue.severity}] {issue.code}: {issue.message}", file=sys.stderr)
        if not args.allow_risky:
            return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
