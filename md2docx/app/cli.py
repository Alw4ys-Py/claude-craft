"""md2docx - CLI entry point."""

import os
import sys
import argparse

_cli_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _cli_root not in sys.path:
    sys.path.insert(0, _cli_root)

from app.core import check_dependencies, convert_md_to_docx, ConversionOptions


def cli_main() -> None:
    missing = check_dependencies()
    if missing:
        print(f"Error: missing dependencies: {', '.join(missing)}")
        print("Install: brew install pandoc && pip install python-docx")
        sys.exit(1)

    ap = argparse.ArgumentParser(
        description="md2docx — Convert Markdown to Word",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  md2docx mydoc.md\n"
            "  md2docx mydoc.md -o report.docx --highlight breezedark\n"
        ),
    )
    ap.add_argument("input", nargs="?", help="Input Markdown file (.md)")
    ap.add_argument("-o", "--output", help="Output DOCX path")
    ap.add_argument("--no-toc", action="store_true", help="Skip table of contents")
    ap.add_argument("--toc-depth", type=int, default=3, help="TOC depth (1-6)")
    ap.add_argument("--highlight", default="tango",
                    choices=["tango", "pygments", "monochrome", "espresso",
                             "breezedark", "haddock", "kate", "zenburn"],
                    help="Code highlight theme")
    ap.add_argument("--no-page-num", action="store_true", help="Skip page numbers")

    args = ap.parse_args()

    md_path = args.input or ""
    if not md_path:
        ap.print_help()
        sys.exit(1)

    output = args.output or os.path.splitext(md_path)[0] + ".docx"

    if os.path.abspath(md_path) == os.path.abspath(output):
        print("Error: input and output cannot be the same file.")
        sys.exit(1)

    opts = ConversionOptions(
        toc=not args.no_toc,
        toc_depth=args.toc_depth,
        highlight_style=args.highlight,
        add_page_num=not args.no_page_num,
    )

    def log(msg: str) -> None:
        print(f"  {msg}")

    err = convert_md_to_docx(md_path, output, opts=opts, callback=log)
    if err:
        print(f"\nError:\n{err}")
        sys.exit(1)
    else:
        print(f"\nDone: {output}")
