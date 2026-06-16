#!/usr/bin/env python3
"""
md2docx - Markdown to Word Converter

Usage:
    python3 -m md2docx              → launch GUI
    python3 -m md2docx input.md     → CLI mode
"""

import sys
import os

_pkg_dir = os.path.dirname(os.path.abspath(__file__))
_parent = os.path.dirname(_pkg_dir)
if _parent not in sys.path:
    sys.path.insert(0, _parent)


def gui_main() -> None:
    from app.gui import App as ConverterApp
    import tkinter as tk
    root = tk.Tk()
    app = ConverterApp()
    app.build(root)
    root.mainloop()


if __name__ == "__main__":
    # If a positional arg is present (not a flag), go CLI
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        from app.cli import cli_main
        cli_main()
    else:
        gui_main()
