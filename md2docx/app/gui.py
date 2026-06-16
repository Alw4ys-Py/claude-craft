"""
md2docx — iOS 深色原生风格 GUI
背景 #1C1C1E · 毛玻璃分层面板 · 弱化按钮 · SF Pro 字体
"""

import os
import sys
import subprocess
from pathlib import Path
from typing import Callable

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

_gui_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _gui_root not in sys.path:
    sys.path.insert(0, _gui_root)

from app.core import check_dependencies, convert_md_to_docx, ConversionOptions
from app.worker import BatchWorker, ConversionJob, ConversionResult

# ════════════════════════════════════════════════
#  深色模式色彩令牌 — iOS #1C1C1E 基底
# ════════════════════════════════════════════════

C = {
    # 背景层级
    "bg0":         "#1C1C1E",   # 最底层窗口背景
    "bg1":         "#232326",   # 卡片 / 面板（比背景略亮）
    "bg2":         "#2C2C2E",   # 更浅一层（hover/选中）
    "bg3":         "#3A3A3C",   # 输入框底色
    # 毛玻璃模拟（半透明叠加层）
    "glass":       "#2A2A2C",   # 半透明磨砂层
    "glass_border":"#3D3D3F",   # 磨砂层描边
    # 文字
    "text":        "#F5F5F0",   # 主文字（暖白）
    "text_sec":    "#98989D",   # 二级文字
    "text_tert":   "#636366",   # 三级 / 禁用
    # 主按钮（iOS 柔蓝）
    "btn_primary":     "#4A7CF7",   # 系统蓝-半透明效果
    "btn_primary_act": "#5A8CF7",   # hover 提亮
    "btn_primary_dis": "#3A5CAA",   # 禁用态
    # 次要按钮
    "btn_sec_bg":      "#333336",   # 半透明灰底
    "btn_sec_hover":   "#3D3D40",   # hover 提亮
    "btn_sec_border":  "#444446",   # 细描边
    "btn_sec_text":    "#C7C7CC",   # 按钮文字
    # 其他
    "accent":      "#5EACFF",   # 开关/链接 柔蓝强调
    "success":     "#6BAF8D",   # 成功
    "danger":      "#D97A7A",   # 错误
    "border":      "#38383A",   # 分割线 / 默认描边
    "focus":       "#4A7CF7",   # 聚焦描边
    "sep":         "#2C2C2E",   # 分割线
}


def _open_folder(path: str) -> None:
    folder = os.path.dirname(path)
    if sys.platform == "win32":
        os.startfile(folder)
    elif sys.platform == "darwin":
        subprocess.run(["open", folder], check=False)
    else:
        subprocess.run(["xdg-open", folder], check=False)


# ════════════════════════════════════════════════
#  自定义开关 — iOS 深色模式
# ════════════════════════════════════════════════

class Toggle(tk.Canvas):
    def __init__(self, master, variable: tk.BooleanVar, **kw):
        super().__init__(master, width=51, height=31,
                         highlightthickness=0, bg=C["bg1"], **kw)
        self._var = variable
        self.bind("<Button-1>", self._toggle)
        self.bind("<Configure>", lambda e: self._draw())
        self._draw()

    def _toggle(self, e=None):
        self._var.set(not self._var.get())
        self._draw()

    def _draw(self, e=None):
        self.delete("all")
        on = self._var.get()
        track = C["accent"] if on else "#636366"
        r = 15.5
        pts = (r, 0, 51-r, 0, 51, 0, 51, r, 51, 31-r, 51, 31,
               51-r, 31, r, 31, 0, 31, 0, 31-r, 0, r, 0, 0)
        self.create_polygon(pts, smooth=True, fill=track, outline="", tags="t")
        x = 27 if on else 4
        self.create_oval(x, 2, x+27, 29,
                         fill="#FFFFFF", outline="#555555", tags="d1")
        self.create_oval(x, 3, x+27, 28,
                         fill="#FFFFFF", outline="", tags="d2")


# ════════════════════════════════════════════════
#  拖放区
# ════════════════════════════════════════════════

class DropZone(tk.Frame):
    def __init__(self, master, command: Callable[[list[str]], None] | None = None, **kw):
        super().__init__(master, bg=C["bg1"], **kw)
        self._cmd = command
        self._paths: list[str] = []
        self._hover = False

        self._cv = tk.Canvas(self, bg=C["bg1"], highlightthickness=0)
        self._cv.pack(fill="both", expand=True)

        inner = tk.Frame(self._cv, bg=C["bg1"])
        self._cv.create_window(0, 0, window=inner, anchor="nw", tags="inner")

        tk.Label(inner, text="􀉭", font=("SF Pro Display", 28),
                 bg=C["bg1"], fg=C["text_sec"]).pack(pady=(32, 4))
        tk.Label(inner, text="拖放 Markdown 文件到此处",
                 font=("SF Pro Text", 13, "bold"),
                 bg=C["bg1"], fg=C["text"]).pack()
        tk.Label(inner, text="或点击选择文件",
                 font=("SF Pro Text", 11),
                 bg=C["bg1"], fg=C["text_sec"]).pack(pady=(2, 0))
        self._flbl = tk.Label(inner, text="",
                              font=("SF Pro Text", 10),
                              bg=C["bg1"], fg=C["accent"], wraplength=320)
        self._flbl.pack(pady=(10, 0))

        for w in (self, self._cv, inner):
            w.bind("<Button-1>", self._on_click, add="+")
            w.bind("<Enter>", lambda e: self._enter(True), add="+")
            w.bind("<Leave>", lambda e: self._enter(False), add="+")
        self.bind("<Configure>", lambda e: self._border())
        inner.bind("<Configure>", lambda e: self._cv.configure(
            scrollregion=self._cv.bbox("all")))

    def _enter(self, v: bool):
        self._hover = v
        self._border()

    def _border(self):
        self._cv.delete("brd")
        w = max(self.winfo_width(), 20)
        h = max(self.winfo_height(), 20)
        r = 12
        st = C["accent"] if self._hover else C["border"]
        sw = 2 if self._hover else 1.5
        fi = C["bg2"] if self._hover else C["bg1"]
        da = () if self._hover else (5, 4)
        p = 2
        pts = (p+r, p, w-p-r, p, w-p, p, w-p, p+r,
               w-p, h-p-r, w-p, h-p, w-p-r, h-p, p+r, h-p,
               p, h-p, p, h-p-r, p, p+r, p, p)
        self._cv.create_polygon(pts, smooth=True, fill=fi,
                                outline=st, width=sw, dash=da, tags="brd")
        self._cv.tag_lower("brd")

    def _on_click(self, e=None):
        paths = filedialog.askopenfilenames(
            title="选择 Markdown 文件",
            filetypes=[("Markdown", "*.md *.markdown"), ("所有文件", "*.*")])
        if paths:
            self._paths = list(paths)
            n = len(paths)
            if n == 1:
                self._flbl.configure(text="✓ " + os.path.basename(paths[0]))
            else:
                self._flbl.configure(text=f"✓ 已选择 {n} 个文件")
            if self._cmd:
                self._cmd(self._paths)

    def get_paths(self):
        return list(self._paths)

    def clear(self):
        self._paths = []
        self._flbl.configure(text="")
        self._border()


# ════════════════════════════════════════════════
#  主应用
# ════════════════════════════════════════════════

class App:
    W, H = 880, 720

    def __init__(self):
        self.root: tk.Tk | None = None
        self._worker = None
        self._results: list[ConversionResult] = []
        self._toc = tk.BooleanVar(value=True)
        self._pg = tk.BooleanVar(value=True)
        self._td = tk.StringVar(value="3")
        self._hl = tk.StringVar(value="tango")
        self._out = tk.StringVar(value=str(Path.home() / "Desktop"))

    def build(self, root: tk.Tk):
        self.root = root
        root.title("md2docx")
        root.geometry(f"{self.W}x{self.H}")
        root.minsize(780, 640)
        root.configure(bg=C["bg0"])

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TProgressbar", background=C["accent"],
                        troughcolor="#2C2C2E", borderwidth=0,
                        lightcolor=C["accent"], darkcolor=C["accent"])
        style.configure("TCombobox", fieldbackground=C["bg3"],
                        background=C["bg2"], foreground=C["text"],
                        arrowcolor=C["text_sec"],
                        selectbackground=C["bg2"],
                        selectforeground=C["text"])

        self._build()
        self._center()
        self._update_dep()

    def _center(self):
        self.root.update_idletasks()
        w, h = self.root.winfo_width(), self.root.winfo_height()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

    def _build(self):
        r = self.root

        # ── 标题 ──
        tk.Label(r, text="md2docx",
                 font=("SF Pro Display", 26, "bold"),
                 bg=C["bg0"], fg=C["text"],
        ).pack(anchor="w", padx=32, pady=(28, 0))

        tk.Label(r, text="Markdown → Word 转换工具",
                 font=("SF Pro Text", 12),
                 bg=C["bg0"], fg=C["text_sec"],
        ).pack(anchor="w", padx=32, pady=(2, 0))

        # ── 分割 ──
        tk.Frame(r, height=1, bg=C["sep"]).pack(fill="x", padx=32, pady=(18, 0))

        # ── 主体 ──
        body = tk.Frame(r, bg=C["bg0"])
        body.pack(fill="both", expand=True, padx=32, pady=(18, 0))

        # ===== 左列 =====
        left = tk.Frame(body, bg=C["bg0"])
        left.pack(side="left", fill="both", expand=True)

        self._dz = DropZone(left, command=self._on_files, width=400, height=220)
        self._dz.pack(fill="x")

        self._fl = tk.Label(left, text="", font=("SF Pro Text", 10),
                            bg=C["bg0"], fg=C["text_sec"],
                            anchor="w", justify="left")
        self._fl.pack(fill="x", pady=(8, 0))

        # ===== 右列：选项卡片 =====
        right = tk.Frame(body, bg=C["bg0"], width=290)
        right.pack(side="right", fill="y", padx=(24, 0))
        right.pack_propagate(False)

        card = tk.Frame(right, bg=C["bg1"])
        card.pack(fill="x")

        tk.Label(card, text="转换选项",
                 font=("SF Pro Text", 14, "bold"),
                 bg=C["bg1"], fg=C["text"],
        ).pack(anchor="w", padx=18, pady=(18, 0))

        tk.Frame(card, height=1, bg=C["sep"]).pack(fill="x", padx=18, pady=(12, 10))

        # - 开关行 -
        self._tog_row(card, "生成目录", self._toc)
        self._depth_row(card)
        self._tog_row(card, "添加页码", self._pg)
        self._hl_row(card)

        # 输出
        tk.Frame(card, height=1, bg=C["sep"]).pack(fill="x", padx=18, pady=(14, 10))

        tk.Label(card, text="输出位置",
                 font=("SF Pro Text", 11),
                 bg=C["bg1"], fg=C["text_sec"]).pack(anchor="w", padx=18)

        od = tk.Frame(card, bg=C["bg1"])
        od.pack(fill="x", padx=18, pady=(6, 18))
        tk.Entry(od, textvariable=self._out,
                 font=("SF Pro Text", 11),
                 bg=C["bg3"], fg=C["text"],
                 relief="flat", bd=0,
                 highlightbackground=C["border"],
                 highlightthickness=1,
                 highlightcolor=C["focus"],
                 insertbackground=C["text"],
                 selectbackground=C["accent"],
                 selectforeground="#FFF",
        ).pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=2)
        tk.Button(od, text="浏览",
                  font=("SF Pro Text", 11),
                  bg=C["btn_sec_bg"], fg=C["btn_sec_text"],
                  relief="flat", bd=0,
                  activebackground=C["bg2"],
                  cursor="hand2",
                  command=self._browse_out).pack(side="right")

        # ── 按钮组容器（居中卡片）──
        btn_card = tk.Frame(r, bg=C["bg1"])
        btn_card.pack(fill="x", padx=32, pady=(16, 0))

        btn_row = tk.Frame(btn_card, bg=C["bg1"])
        btn_row.pack()

        # 次要按钮
        self._sec_btn(btn_row, "检查依赖", self._check_deps)
        self._sec_btn(btn_row, "清空", self._clear_all, padx=10)

        # 主按钮
        self._cnv = tk.Button(
            btn_row, text="开始转换",
            font=("SF Pro Text", 12, "bold"),
            bg=C["btn_primary"], fg="#FFFFFF",
            relief="flat", bd=0,
            activebackground=C["btn_primary_act"],
            activeforeground="#FFFFFF",
            cursor="hand2",
            padx=24, pady=5,
            command=self._start,
        )
        self._cnv.pack(side="left")

        # ── 进度 ──
        pf = tk.Frame(r, bg=C["bg0"])
        pf.pack(fill="x", padx=32, pady=(14, 0))

        self._prog = ttk.Progressbar(pf, mode="determinate", length=0)
        self._prog.pack(fill="x")

        self._st = tk.Label(pf, text="就绪",
                            font=("SF Pro Text", 10),
                            bg=C["bg0"], fg=C["text_sec"], anchor="w")
        self._st.pack(fill="x", pady=(4, 0))

        # ── 结果 ──
        res = tk.Frame(r, bg=C["bg1"])
        res.pack(fill="both", expand=True, padx=32, pady=(12, 0))

        tk.Label(res, text="转换结果",
                 font=("SF Pro Text", 13, "bold"),
                 bg=C["bg1"], fg=C["text"],
        ).pack(anchor="w", padx=18, pady=(14, 0))

        lf = tk.Frame(res, bg=C["bg1"])
        lf.pack(fill="both", expand=True, padx=18, pady=(8, 14))

        sb = tk.Scrollbar(lf)
        sb.pack(side="right", fill="y")

        self._lst = tk.Listbox(lf, yscrollcommand=sb.set,
                                font=("SF Mono", 11),
                                bg=C["bg2"], fg=C["text"],
                                selectbackground=C["accent"],
                                selectforeground="#FFF",
                                relief="flat", bd=0,
                                highlightthickness=0,
                                height=5)
        self._lst.pack(side="left", fill="both", expand=True)
        sb.config(command=self._lst.yview)
        self._lst.bind("<Double-Button-1>", self._on_dbl)

        # ── 依赖 ──
        self._dep = tk.Label(r, text="",
                             font=("SF Pro Text", 9),
                             bg=C["bg0"])
        self._dep.pack(anchor="w", padx=32, pady=(6, 14))

    # ── sub-builders ─────────────────────

    def _tog_row(self, parent, text, var):
        f = tk.Frame(parent, bg=C["bg1"])
        f.pack(fill="x", padx=18, pady=3)
        tk.Label(f, text=text, font=("SF Pro Text", 13),
                 bg=C["bg1"], fg=C["text"], anchor="w",
        ).pack(side="left", fill="x", expand=True)
        Toggle(f, var).pack(side="right")

    def _depth_row(self, parent):
        f = tk.Frame(parent, bg=C["bg1"])
        f.pack(fill="x", padx=18, pady=(4, 10))
        tk.Label(f, text="目录深度", font=("SF Pro Text", 11),
                 bg=C["bg1"], fg=C["text_sec"]).pack(side="left")
        sp = tk.Spinbox(f, from_=1, to=6, width=3,
                         textvariable=self._td,
                         font=("SF Pro Text", 11),
                         bg=C["bg3"], fg=C["text"],
                         relief="flat", bd=0,
                         buttonbackground=C["bg2"],
                         highlightbackground=C["border"],
                         highlightthickness=1,
                         justify="center")
        sp.pack(side="right")

    def _hl_row(self, parent):
        f = tk.Frame(parent, bg=C["bg1"])
        f.pack(fill="x", padx=18, pady=(10, 8))
        tk.Label(f, text="代码高亮", font=("SF Pro Text", 11),
                 bg=C["bg1"], fg=C["text_sec"]).pack(side="left")
        cmb = ttk.Combobox(f, textvariable=self._hl, width=12,
                            state="readonly",
                            values=["tango","pygments","monochrome",
                                    "espresso","breezedark","haddock",
                                    "kate","zenburn"])
        cmb.pack(side="right")

    def _sec_btn(self, parent, text, cmd, padx=0):
        tk.Button(parent, text=text,
                  font=("SF Pro Text", 11),
                  bg=C["btn_sec_bg"], fg=C["btn_sec_text"],
                  relief="flat", bd=0,
                  highlightbackground=C["btn_sec_border"],
                  highlightthickness=1,
                  activebackground=C["btn_sec_hover"],
                  activeforeground=C["text"],
                  cursor="hand2",
                  padx=12, pady=4,
                  command=cmd,
        ).pack(side="left", padx=(0, padx))

    # ── 业务 ─────────────────────────────

    def _on_files(self, paths):
        n = len(paths)
        if n > 0:
            lines = [f"  • {os.path.basename(p)}" for p in paths[:5]]
            if n > 5:
                lines.append(f"  …及另外 {n-5} 个文件")
            self._fl.configure(text="\n".join(lines))
        self._update_btn()

    def _browse_out(self):
        p = filedialog.askdirectory(title="选择输出目录",
                                     initialdir=self._out.get())
        if p:
            self._out.set(p)

    def _update_dep(self):
        m = check_dependencies()
        if m:
            self._dep.configure(text=f"⚠ 缺少: {', '.join(m)}", fg=C["danger"])
        else:
            self._dep.configure(text="✓ 所有依赖已就绪", fg=C["success"])

    def _check_deps(self):
        self._update_dep()
        m = check_dependencies()
        if m:
            messagebox.showerror("依赖检查", f"缺少: {', '.join(m)}\n运行: brew install pandoc")
        else:
            messagebox.showinfo("依赖检查", "一切就绪！")

    def _update_status(self, msg):
        self._st.configure(text=msg)
        if self.root:
            self.root.update_idletasks()

    def _update_btn(self):
        n = len(self._dz.get_paths())
        if n > 0:
            self._cnv.configure(state="normal", text=f"转换 {n} 个文件")
        else:
            self._cnv.configure(state="disabled", text="开始转换")

    def _clear_all(self):
        self._dz.clear()
        self._fl.configure(text="")
        self._lst.delete(0, "end")
        self._results.clear()
        self._update_status("已清空")
        self._update_btn()

    def _start(self):
        paths = self._dz.get_paths()
        if not paths:
            messagebox.showwarning("提示", "请先选择文件")
            return
        m = check_dependencies()
        if m:
            messagebox.showerror("缺少依赖", f"安装: {', '.join(m)}")
            return

        opts = ConversionOptions(
            toc=self._toc.get(), toc_depth=int(self._td.get()),
            highlight_style=self._hl.get(), add_page_num=self._pg.get())
        out_dir = self._out.get().strip() or str(Path.home() / "Desktop")
        os.makedirs(out_dir, exist_ok=True)

        jobs = [ConversionJob(p, os.path.join(out_dir,
                os.path.splitext(os.path.basename(p))[0]+".docx"), opts)
                for p in paths]

        self._cnv.configure(state="disabled", text="转换中…")
        self._lst.delete(0, "end")
        self._results.clear()
        self._prog.configure(maximum=len(jobs), value=0)

        def on_progress(m):
            self._update_status(m)

        def on_result(r):
            self._results.append(r)
            self._prog.step(1)
            tag = "✓" if not r.error else "✗"
            self._lst.insert("end", f"  {tag} {os.path.basename(r.docx_path)}")
            clr = C["success"] if (not r.error and os.path.exists(r.docx_path)) else C["danger"]
            self._lst.itemconfig("end", fg=clr)
            self._lst.see("end")
            self.root.update_idletasks()

        def on_finished():
            ok = sum(1 for r in self._results if not r.error)
            self._update_status(f"转换完成 — {ok}/{len(self._results)} 个成功")
            self._cnv.configure(state="normal", text="开始转换")

        w = BatchWorker(on_progress, on_result, on_finished)
        w.submit(*jobs)
        w.start()
        self._worker = w

    def _on_dbl(self, e=None):
        sel = self._lst.curselection()
        if not sel or sel[0] >= len(self._results):
            return
        r = self._results[sel[0]]
        if not r.error and os.path.exists(r.docx_path):
            _open_folder(r.docx_path)
