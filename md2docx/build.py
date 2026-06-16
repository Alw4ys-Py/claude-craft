#!/usr/bin/env python3
"""
md2docx 打包脚本 — 生成 macOS .app 可执行应用 + 可选 DMG

用法:
    python3 build.py              # 生成 .app
    python3 build.py --dmg        # 生成 .app + .dmg 安装包

前提:
    pip install py2app
"""

import os
import sys
import shutil
import subprocess
import tempfile
from pathlib import Path

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
APP_NAME = "md2docx"
APP_SCRIPT = os.path.join(PROJECT_ROOT, "run.py")
DIST_DIR = os.path.join(PROJECT_ROOT, "dist")
BUILD_DIR = os.path.join(PROJECT_ROOT, "build")
APP_BUNDLE = os.path.join(DIST_DIR, f"{APP_NAME}.app")
ICON_FILE = os.path.join(PROJECT_ROOT, "app", "icon.icns")


def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    print(f"  $ {' '.join(cmd)}")
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


# ── 生成 Claude 风格图标（纯代码绘制 PNG → icns）──

def _create_icon_set() -> str | None:
    """如果 icon.icns 不存在则生成一个"""
    if os.path.isfile(ICON_FILE):
        print(f"  ✓ 使用已有图标: {ICON_FILE}")
        return ICON_FILE

    print("  ⏳ 生成图标…")
    try:
        import struct, zlib

        # 在系统临时目录生成
        tmp = Path(tempfile.mkdtemp())
        png_path = tmp / "icon.png"

        # 用 Python 生成一个简单的 256x256 赤陶色圆角方块图标
        width, height = 256, 256
        import struct, zlib

        def write_png(filename, w, h, pixels):
            def chunk(chunk_type, data):
                c = chunk_type + data
                return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

            with open(filename, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n")
                f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)))
                raw = b""
                for row in pixels:
                    raw += b"\x00" + bytes(row)
                f.write(chunk(b"IDAT", zlib.compress(raw)))
                f.write(chunk(b"IEND", b""))

        # 渲染圆角矩形
        pixels = []
        r = 50  # 圆角半径
        accent = (184, 106, 76)  # Claude 赤陶色
        for y in range(height):
            row = []
            for x in range(width):
                # 简单圆角判断
                dx = min(x, width - x)
                dy = min(y, height - y)
                if dx < r and dy < r:
                    dist = ((dx - r) ** 2 + (dy - r) ** 2) ** 0.5
                    if dist > r:
                        row.extend([245, 243, 240])  # 暖白背景
                        continue
                row.extend(accent)
            pixels.append(row)

        write_png(str(png_path), width, height, pixels)

        # 用 sips 转 icns（macOS 内置）
        iconset = tmp / "icon.iconset"
        iconset.mkdir()
        sizes = [16, 32, 64, 128, 256]
        for s in sizes:
            out = iconset / f"icon_{s}x{s}.png"
            _run(["sips", "-z", str(s), str(s), str(png_path), "--out", str(out)], timeout=30)
            out2 = iconset / f"icon_{s}x{s}@2x.png"
            _run(["sips", "-z", str(s * 2), str(s * 2), str(png_path), "--out", str(out2)], timeout=30)

        _run(["iconutil", "-c", "icns", str(iconset), "-o", ICON_FILE], timeout=30)
        shutil.rmtree(tmp)
        print(f"  ✓ 图标已生成: {ICON_FILE}")
        return ICON_FILE
    except Exception as e:
        print(f"  ⚠ 图标生成失败（不影响打包）: {e}")
        return None


# ── py2app 配置 ──

PY2APP_OPTIONS = {
    "argv_emulation": True,
    "includes": [
        # app 模块
        "app.core", "app.cli", "app.server",
        # Python 标准库
        "os", "sys", "json", "uuid", "shutil", "threading",
        "http.server", "webbrowser", "urllib.parse", "urllib.request",
        "base64", "argparse", "tempfile", "io", "pathlib",
        # 第三方
        "docx",
        "docx.shared", "docx.enum.text", "docx.oxml.ns", "docx.oxml",
    ],
    "excludes": [
        "PyQt5", "PyQt6", "PySide2", "PySide6",
        "matplotlib", "notebook", "jupyter",
        "scipy", "sympy", "pandas", "numpy",
        "tkinter",
    ],
    "plist": {
        "CFBundleName": APP_NAME,
        "CFBundleDisplayName": "md2docx",
        "CFBundleIdentifier": "com.md2docx.converter",
        "CFBundleVersion": "1.0.0",
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleExecutable": APP_NAME,
        "CFBundleIconFile": "icon.icns",
        "NSHighResolutionCapable": True,
        "NSHumanReadableCopyright": "MIT License, built with Claude",
        "LSMinimumSystemVersion": "11.0",
    },
    "iconfile": str(ICON_FILE),
    "site_packages": True,
}


def check_prerequisites() -> None:
    print("\n  ── 检查打包环境 ──")
    try:
        import py2app  # noqa: F401
        print("  ✓ py2app 已安装")
    except ImportError:
        print("  ✗ py2app 未安装，运行: pip install py2app")
        sys.exit(1)

    pandoc = shutil.which("pandoc")
    if pandoc is None:
        print("  ⚠ 未检测到 pandoc（转换引擎）")
        print("    生成的 .app 需要用户在系统上安装 pandoc")
        print("    安装: brew install pandoc")
    else:
        print(f"  ✓ pandoc: {pandoc}")


def build_app() -> None:
    print(f"\n  ── 构建 {APP_NAME}.app ──\n")

    # 清理
    for d in (BUILD_DIR, DIST_DIR):
        if os.path.isdir(d):
            shutil.rmtree(d)

    # 写 setup.py
    setup_py = os.path.join(PROJECT_ROOT, "setup.py")
    with open(setup_py, "w", encoding="utf-8") as f:
        f.write(f"""\
from setuptools import setup

APP = ['{APP_SCRIPT}']
DATA_FILES = []
OPTIONS = {repr(PY2APP_OPTIONS)}

setup(
    app=APP,
    data_files=DATA_FILES,
    options={{"py2app": OPTIONS}},
    setup_requires=["py2app"],
)
""")

    # 执行
    env = os.environ.copy()
    env["PYTHONPATH"] = PROJECT_ROOT

    result = subprocess.run(
        [sys.executable, setup_py, "py2app", "--packages", PROJECT_ROOT],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )

    # 清理 setup.py
    if os.path.isfile(setup_py):
        os.remove(setup_py)

    if result.returncode != 0:
        print("  ✗ 打包失败:")
        print(result.stderr[-2000:] if len(result.stderr) > 2000 else result.stderr)
        sys.exit(1)

    print(f"  ✓ .app 已生成: {APP_BUNDLE}")


def build_dmg() -> None:
    dmg_path = os.path.join(DIST_DIR, f"{APP_NAME}.dmg")
    print(f"\n  ── 生成 DMG ──\n")

    result = subprocess.run(
        ["hdiutil", "create",
         "-volname", APP_NAME,
         "-srcfolder", APP_BUNDLE,
         "-ov", "-format", "UDZO",
         dmg_path],
        capture_output=True, text=True, timeout=120,
    )

    if result.returncode != 0:
        print(f"  ⚠ DMG 生成失败: {result.stderr}")
        return

    print(f"  ✓ DMG 已生成: {dmg_path}")


def main() -> None:
    print()
    print(f"  ╔══════════════════════════════╗")
    print(f"  ║   md2docx 打包工具           ║")
    print(f"  ╚══════════════════════════════╝")

    build_dmg_flag = "--dmg" in sys.argv

    check_prerequisites()
    _create_icon_set()
    build_app()

    if build_dmg_flag:
        build_dmg()

    print(f"\n  ── 完成 ──")
    print(f"     .app: {APP_BUNDLE}")
    if build_dmg_flag:
        print(f"     .dmg: {os.path.join(DIST_DIR, f'{APP_NAME}.dmg')}")
    print()


if __name__ == "__main__":
    main()
