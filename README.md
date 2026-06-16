# Claude Craft

> 个人工坊 · 用 Claude 打磨实用的小工具

这个仓库是我用 [Claude](https://claude.ai)（Anthropic 的 AI 助手）协作产出的各种实用学习工具合集。每个项目都解决一个具体问题，偏向学生 / 开发者日常场景。

---

## 目录

| 项目 | 描述 | 状态 |
|------|------|------|
| [md2docx](/md2docx) | Markdown → Word 转换器 · iOS 深色风格 Web 界面 | ✅ 可用 |

---

## 项目说明

### md2docx

将 Markdown 文档转换为排版精美的 `.docx` 文件。

- Pandoc + python-docx 转换引擎
- 浏览器提供 iOS 深色原生风格交互界面
- 支持表格、LaTeX 数学公式、目录、页码、代码高亮
- 拖拽操作，批量转换
- macOS / Windows / Linux 均可用

**快速使用：**

```bash
pip install python-docx     # 安装依赖（需先安装 pandoc）
python3 md2docx/run.py      # 启动浏览器界面
```

---

## 关于

这个仓库里的代码不完全是我独立完成的，而是在 Claude 的协助下迭代出来的。目标是：**AI 效率工具 → 自己真正用得上的成品**。

如果你发现某个项目对你有帮助，欢迎 star 或随意取用。
