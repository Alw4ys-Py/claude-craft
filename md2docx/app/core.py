"""
md2docx - Markdown to Word Converter
Core conversion engine using pandoc + python-docx.
"""

import os
import shutil
import subprocess

from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn, nsdecls
from docx.oxml import parse_xml

__all__ = ["check_dependencies", "convert_md_to_docx", "ConversionOptions"]


class ConversionOptions:
    """Options controlling the conversion process."""

    __slots__ = (
        "toc", "toc_depth", "highlight_style",
        "add_page_num", "margin_top", "margin_bottom",
        "margin_left", "margin_right",
    )

    def __init__(
        self,
        toc: bool = True,
        toc_depth: int = 3,
        highlight_style: str = "tango",
        add_page_num: bool = True,
        margin_top: float = 2.54,
        margin_bottom: float = 2.54,
        margin_left: float = 3.18,
        margin_right: float = 3.18,
    ) -> None:
        self.toc = toc
        self.toc_depth = toc_depth
        self.highlight_style = highlight_style
        self.add_page_num = add_page_num
        self.margin_top = margin_top
        self.margin_bottom = margin_bottom
        self.margin_left = margin_left
        self.margin_right = margin_right


def check_dependencies() -> list[str]:
    """Check that pandoc and python-docx are available. Return list of missing items."""
    missing: list[str] = []
    if shutil.which("pandoc") is None:
        missing.append("pandoc")
    try:
        import docx  # noqa: F401
    except ImportError:
        missing.append("python-docx")
    return missing


def _run_pandoc(
    md_path: str,
    docx_path: str,
    opts: ConversionOptions,
) -> subprocess.CompletedProcess:
    cmd = [
        "pandoc",
        md_path,
        "-f", "markdown+tex_math_dollars+tex_math_single_backslash"
              "+pipe_tables+grid_tables+raw_tex"
              "+auto_identifiers+strikeout+fenced_code_blocks",
        "-t", "docx",
        "-o", docx_path,
        "--mathml",
    ]
    if opts.toc:
        cmd += ["--toc", f"--toc-depth={opts.toc_depth}"]
    cmd += [f"--highlight-style={opts.highlight_style}"]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=180)


def _add_page_numbers(docx_path: str) -> None:
    doc = Document(docx_path)
    for section in doc.sections:
        footer = section.footer
        footer.is_linked_to_previous = False
        p = footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for r in p.runs:
            r.clear()
        r1 = p.add_run()
        r1._r.append(
            parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
        )
        r2 = p.add_run()
        r2._r.append(
            parse_xml(
                f'<w:instrText {nsdecls("w")} '
                f'xml:space="preserve"> PAGE </w:instrText>'
            )
        )
        r3 = p.add_run()
        r3._r.append(
            parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')
        )
    doc.save(docx_path)


def _apply_styles(docx_path: str, opts: ConversionOptions) -> None:
    doc = Document(docx_path)

    for section in doc.sections:
        section.top_margin = Cm(opts.margin_top)
        section.bottom_margin = Cm(opts.margin_bottom)
        section.left_margin = Cm(opts.margin_left)
        section.right_margin = Cm(opts.margin_right)

    # Normal style
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    style.paragraph_format.space_after = Pt(6)
    style.paragraph_format.line_spacing = 1.15

    rPr = style.element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = parse_xml(f'<w:rFonts {nsdecls("w")} w:eastAsia="SimSun"/>')
        rPr.append(rFonts)
    else:
        rFonts.set(qn("w:eastAsia"), "SimSun")

    # Heading styles — lookup by name since style_id lookup is deprecated
    # and direct doc.styles[name] can fail on some python-docx / pandoc combos
    _heading_cfg = {
        "Heading 1": ("Calibri", Pt(18), True, RGBColor(0x1F, 0x38, 0x64), Pt(24), Pt(8)),
        "Heading 2": ("Calibri", Pt(15), True, RGBColor(0x2E, 0x75, 0xB6), Pt(18), Pt(6)),
        "Heading 3": ("Calibri", Pt(13), True, RGBColor(0x2E, 0x75, 0xB6), Pt(12), Pt(4)),
    }
    for hname, (font_name, font_size, bold, color, space_before, space_after) in _heading_cfg.items():
        hs = None
        for s in doc.styles:
            if s.name == hname and s.type is not None and s.type.name == "PARAGRAPH":
                hs = s
                break
        if hs is None:
            continue
        hs.font.name = font_name
        hs.font.size = font_size
        hs.font.bold = bold
        hs.font.color.rgb = color
        hs.paragraph_format.space_before = space_before
        hs.paragraph_format.space_after = space_after

    # Code style
    for css_name in ("Code", "VerbatimChar", "SourceCode"):
        if css_name in doc.styles:
            cs = doc.styles[css_name]
            cs.font.name = "Menlo"
            cs.font.size = Pt(9)

    doc.save(docx_path)


def convert_md_to_docx(
    md_path: str,
    docx_path: str,
    opts: ConversionOptions | None = None,
    callback=None,
) -> str:
    """
    Convert a Markdown file to a styled .docx file.

    Returns an empty string on success, or an error message on failure.
    """
    if opts is None:
        opts = ConversionOptions()

    def _log(msg: str) -> None:
        if callback:
            callback(msg)

    _log("Running pandoc…")
    result = _run_pandoc(md_path, docx_path, opts)
    if result.returncode != 0:
        err = result.stderr.strip() or result.stdout.strip()
        return f"Pandoc failed:\n{err}"
    if not os.path.exists(docx_path) or os.path.getsize(docx_path) == 0:
        return "Pandoc produced no output."

    _log("Applying styles…")
    try:
        _apply_styles(docx_path, opts)
    except Exception as exc:
        _log(f"  [warn] {exc}")

    if opts.add_page_num:
        _log("Adding page numbers…")
        try:
            _add_page_numbers(docx_path)
        except Exception as exc:
            _log(f"  [warn] {exc}")

    _log("Done!")
    return ""
