# md2docx

**Markdown → Word 转换器**，将 `.md` 文件转换为排版精美的 `.docx` 文档。

基于 **Pandoc**（转换引擎）+ **python-docx**（样式后处理），浏览器提供 iOS 深色原生风格交互界面。

## 快速开始

### 前提

```bash
# 1. 安装转换引擎
brew install pandoc

# 2. 安装 Python 依赖
pip install python-docx
```

### 运行

```bash
cd md2docx
python3 run.py
```

自动弹出浏览器，显示 iOS 深色风格的交互界面。拖拽或选择 `.md` 文件 → 点击转换 → 输出到 `app/output/` 文件夹。

### 命令行模式

```bash
python3 run.py input.md -o output.docx
# 或带选项
python3 run.py input.md --highlight breezedark --no-toc
```

## 项目结构

```
md2docx/
├── run.py                ← 启动入口
├── app/
│   ├── core.py           ← 转换引擎（pandoc + python-docx）
│   ├── server.py         ← HTTP API 服务 + HTML 交互界面
│   ├── cli.py            ← 命令行模式
│   ├── worker.py         ← 批量转换线程
│   ├── gui.py            ← Tkinter GUI（旧版，保留备用）
│   └── output/           ← 转换好的 .docx 输出到这里
├── build.py              ← 打包脚本
├── 启动.command           ← macOS 双击启动器
├── index.html            ← UI 设计原型
├── DESIGN_SPEC.md        ← 设计规范书
├── requirements.txt
└── test/sample.md
```

## 打包指南

### 打包为 macOS .app（可双击运行）

> 注意：生成的 `.app` 仍依赖系统已安装的 pandoc，不是一个完全静态的独立应用。

#### 第一步：安装打包工具

```bash
pip install py2app
```

#### 第二步：执行打包

```bash
# 生成 .app
python3 build.py

# 如果还要生成 .dmg 安装包
python3 build.py --dmg
```

打包完成后产物在 `dist/` 目录：

- `dist/md2docx.app` — 可双击运行的 macOS 应用
- `dist/md2docx.dmg`（可选）— 可分发的安装包

#### 第三步：使用 .app

将 `md2docx.app` 拖到「应用程序」文件夹，双击即可运行（会自动打开浏览器界面）。

### 手动分发（更简单）

不需要打包，直接复制整个 `md2docx` 文件夹给其他人使用。对方只需：

1. 安装 pandoc：`brew install pandoc`
2. 安装 python-docx：`pip install python-docx`
3. 双击 `启动.command` 或运行 `python3 run.py`

## 技术栈

| 层 | 技术 |
|------|------|
| 转换引擎 | pandoc + python-docx |
| API 服务器 | Python http.server |
| 前端界面 | 原生 HTML + CSS + JavaScript |
| 设计规范 | iOS Human Interface Guidelines |
| 打包 | py2app（可选） |

## 功能

- 基础 Markdown 语法（标题、粗斜体、列表、引用、链接）
- 表格（Pipe Tables / Grid Tables）
- LaTeX 数学公式（`$...$` `$$...$$` `\(...\)` `\[...\]`）
- 目录（可选深度 1-6）
- 页码
- 代码高亮（8 种配色主题）
- 批量文件转换
- iOS 深色模式原生风格 UI
