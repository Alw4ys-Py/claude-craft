#!/usr/bin/env python3
"""
md2docx - Markdown to Word Converter
Launcher script — run this to start the app.

Usage:
    python3 run.py              → launch Web UI (browser)
    python3 run.py input.md     → CLI mode
    python3 run.py --help       → CLI help
"""

import sys
import os

_project_root = os.path.dirname(os.path.abspath(__file__))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)


def main() -> None:
    if len(sys.argv) > 1:
        from app.cli import cli_main
        cli_main()
    else:
        # Launch web server + browser
        from app.core import check_dependencies
        from app.server import start_server, open_browser

        missing = check_dependencies()
        if missing:
            print(f"Error: missing dependencies: {', '.join(missing)}")
            sys.exit(1)

        server = start_server()
        open_browser()
        print(f"  md2docx 服务已启动 → http://127.0.0.1:18920")
        print(f"  按 Ctrl+C 停止服务")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n  服务已停止")
            server.shutdown()


if __name__ == "__main__":
    main()
