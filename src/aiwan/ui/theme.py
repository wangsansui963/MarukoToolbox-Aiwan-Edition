"""主题系统：明 / 暗两套配色、字体与界面缩放，统一配置 ttk 样式。

设计原则：
- 只用 ``clam`` 作为基础主题（Windows 原生主题不允许改色）。
- 所有颜色集中在本文件，页面代码不写死颜色。
- 缩放通过 ``tk scaling`` 与字体尺寸共同实现，三档：small / medium / large。
"""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Dict

# --------------------------------------------------------------------------- 配色


class Palette:
    """一套语义化颜色。"""

    def __init__(self, **kwargs: str) -> None:
        self.__dict__.update(kwargs)

    def get(self, name: str, default: str = "#000000") -> str:
        return getattr(self, name, default)


LIGHT = Palette(
    bg="#f4f5f7",
    surface="#ffffff",
    surface_alt="#fafbfc",
    sidebar="#eceef2",
    sidebar_active="#ffffff",
    border="#dcdfe4",
    border_strong="#c3c8d0",
    text="#1f2329",
    text_muted="#6b7280",
    text_faint="#9aa1ac",
    accent="#2f6fed",
    accent_hover="#245cd4",
    accent_pressed="#1d4bb0",
    accent_soft="#e6efff",
    on_accent="#ffffff",
    success="#16a34a",
    success_soft="#e7f7ee",
    warning="#d97706",
    warning_soft="#fdf1e0",
    danger="#dc2626",
    danger_soft="#fdeaea",
    info="#0891b2",
    info_soft="#e3f6fa",
    input_bg="#ffffff",
    input_border="#cfd4dc",
    input_focus="#2f6fed",
    tree_bg="#ffffff",
    tree_alt="#f7f8fa",
    tree_selected="#e6efff",
    scrollbar="#c9ced6",
    scrollbar_hover="#aab1bc",
    shadow="#000000",
)

DARK = Palette(
    bg="#16181d",
    surface="#1e2128",
    surface_alt="#23262e",
    sidebar="#1a1d23",
    sidebar_active="#262a33",
    border="#2f343d",
    border_strong="#3d434e",
    text="#e6e8eb",
    text_muted="#9aa1ac",
    text_faint="#6b7280",
    accent="#4c8dff",
    accent_hover="#6aa2ff",
    accent_pressed="#3b7bec",
    accent_soft="#22304d",
    on_accent="#ffffff",
    success="#34d399",
    success_soft="#17322a",
    warning="#fbbf24",
    warning_soft="#3a2e15",
    danger="#f87171",
    danger_soft="#3b1f1f",
    info="#38bdf8",
    info_soft="#16303d",
    input_bg="#1a1d23",
    input_border="#363c46",
    input_focus="#4c8dff",
    tree_bg="#1e2128",
    tree_alt="#23262e",
    tree_selected="#22304d",
    scrollbar="#3a404a",
    scrollbar_hover="#4d5562",
    shadow="#000000",
)

PALETTES: Dict[str, Palette] = {"light": LIGHT, "dark": DARK}

# --------------------------------------------------------------------------- 缩放

SCALES: Dict[str, float] = {"small": 0.9, "medium": 1.0, "large": 1.15}
BASE_FONT_SIZE = 10
MONO_FONT_SIZE = 9

_FONT_CANDIDATES = ["Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", "SimHei", "TkDefaultFont"]
_MONO_CANDIDATES = ["Consolas", "Cascadia Mono", "Courier New", "TkFixedFont"]


def _pick_family(root: tk.Misc, candidates: list) -> str:
    try:
        available = set(tkfont.families(root))
    except tk.TclError:
        return candidates[-1]
    for name in candidates:
        if name in available:
            return name
    return candidates[-1]


class Theme:
    """主题控制器：持有调色板、字体并配置 ttk 样式。"""

    def __init__(self, root: tk.Misc, mode: str = "light", scale: str = "medium") -> None:
        self._root = root
        self._mode = mode if mode in PALETTES else "light"
        self._scale = scale if scale in SCALES else "medium"
        self._style = ttk.Style(root)
        self._family = _pick_family(root, _FONT_CANDIDATES)
        self._mono = _pick_family(root, _MONO_CANDIDATES)
        self._fonts: Dict[str, tkfont.Font] = {}

    # ------------------------------------------------------------------ 属性
    @property
    def mode(self) -> str:
        return self._mode

    @property
    def scale(self) -> float:
        return SCALES[self._scale]

    @property
    def scale_name(self) -> str:
        return self._scale

    @property
    def palette(self) -> Palette:
        return PALETTES[self._mode]

    @property
    def style(self) -> ttk.Style:
        return self._style

    @property
    def family(self) -> str:
        return self._family

    @property
    def mono_family(self) -> str:
        return self._mono

    def is_dark(self) -> bool:
        return self._mode == "dark"

    # ------------------------------------------------------------------ 字体
    def font(self, kind: str = "body") -> tkfont.Font:
        """按用途取字体：body / small / tiny / bold / title / h1 / mono / mono_bold。"""
        key = kind
        if key in self._fonts:
            return self._fonts[key]
        s = self.scale
        spec = {
            "body": (self._family, int(round(BASE_FONT_SIZE * s)), "normal"),
            "small": (self._family, int(round((BASE_FONT_SIZE - 1) * s)), "normal"),
            "tiny": (self._family, int(round((BASE_FONT_SIZE - 2) * s)), "normal"),
            "bold": (self._family, int(round(BASE_FONT_SIZE * s)), "bold"),
            "small_bold": (self._family, int(round((BASE_FONT_SIZE - 1) * s)), "bold"),
            "title": (self._family, int(round((BASE_FONT_SIZE + 2) * s)), "bold"),
            "h1": (self._family, int(round((BASE_FONT_SIZE + 6) * s)), "bold"),
            "mono": (self._mono, int(round(MONO_FONT_SIZE * s)), "normal"),
            "mono_bold": (self._mono, int(round(MONO_FONT_SIZE * s)), "bold"),
        }.get(kind, (self._family, int(round(BASE_FONT_SIZE * s)), "normal"))
        f = tkfont.Font(root=self._root, family=spec[0], size=spec[1], weight=spec[2])
        self._fonts[key] = f
        return f

    # ------------------------------------------------------------------ 应用
    def set_mode(self, mode: str) -> None:
        if mode in PALETTES:
            self._mode = mode
            self.apply()

    def set_scale(self, scale: str) -> None:
        if scale in SCALES:
            self._scale = scale
            self._fonts.clear()
            self.apply()

    def apply(self) -> None:
        """把当前配色与缩放写入 ttk 样式与根窗口。"""
        p = self.palette
        style = self._style
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        # 根窗口与 Tk 缩放
        try:
            self._root.configure(bg=p.bg)
        except tk.TclError:
            pass
        try:
            if sys.platform.startswith("win"):
                self._root.tk.call("tk", "scaling", 1.0)
        except tk.TclError:
            pass

        body = self.font("body")
        bold = self.font("bold")
        small = self.font("small")
        title = self.font("title")

        # 全局默认
        style.configure(".", font=body, foreground=p.text, background=p.bg, borderwidth=0)
        style.configure("TFrame", background=p.bg)
        style.configure("Surface.TFrame", background=p.surface)
        style.configure("Alt.TFrame", background=p.surface_alt)
        style.configure("Sidebar.TFrame", background=p.sidebar)
        style.configure("Card.TFrame", background=p.surface, relief="flat")
        style.configure("Toolbar.TFrame", background=p.surface_alt)
        style.configure("Separator.TFrame", background=p.border)

        # 文本
        style.configure("TLabel", background=p.bg, foreground=p.text, font=body)
        style.configure("Surface.TLabel", background=p.surface, foreground=p.text, font=body)
        style.configure("Alt.TLabel", background=p.surface_alt, foreground=p.text, font=body)
        style.configure("Sidebar.TLabel", background=p.sidebar, foreground=p.text, font=body)
        style.configure("Muted.TLabel", background=p.bg, foreground=p.text_muted, font=small)
        style.configure("SurfaceMuted.TLabel", background=p.surface, foreground=p.text_muted, font=small)
        style.configure("Faint.TLabel", background=p.bg, foreground=p.text_faint, font=small)
        style.configure("Title.TLabel", background=p.surface, foreground=p.text, font=title)
        style.configure("PageTitle.TLabel", background=p.bg, foreground=p.text, font=title)
        style.configure("Bold.TLabel", background=p.bg, foreground=p.text, font=bold)
        style.configure("SurfaceBold.TLabel", background=p.surface, foreground=p.text, font=bold)
        style.configure("Accent.TLabel", background=p.bg, foreground=p.accent, font=bold)
        style.configure("Success.TLabel", background=p.bg, foreground=p.success, font=small)
        style.configure("Warning.TLabel", background=p.bg, foreground=p.warning, font=small)
        style.configure("Danger.TLabel", background=p.bg, foreground=p.danger, font=small)
        style.configure("Mono.TLabel", background=p.surface, foreground=p.text, font=self.font("mono"))

        # 标签框（卡片）
        style.configure(
            "TLabelframe",
            background=p.surface,
            bordercolor=p.border,
            relief="solid",
            borderwidth=1,
            padding=10,
        )
        style.configure("TLabelframe.Label", background=p.surface, foreground=p.text, font=bold)
        style.configure(
            "Card.TLabelframe",
            background=p.surface,
            bordercolor=p.border,
            relief="solid",
            borderwidth=1,
            padding=12,
        )
        style.configure("Card.TLabelframe.Label", background=p.surface, foreground=p.text, font=bold)

        # 输入类
        style.configure(
            "TEntry",
            fieldbackground=p.input_bg,
            background=p.input_bg,
            foreground=p.text,
            bordercolor=p.input_border,
            lightcolor=p.input_border,
            darkcolor=p.input_border,
            insertcolor=p.text,
            borderwidth=1,
            padding=5,
        )
        style.map(
            "TEntry",
            bordercolor=[("focus", p.input_focus)],
            lightcolor=[("focus", p.input_focus)],
            darkcolor=[("focus", p.input_focus)],
        )
        style.configure(
            "TCombobox",
            fieldbackground=p.input_bg,
            background=p.input_bg,
            foreground=p.text,
            bordercolor=p.input_border,
            lightcolor=p.input_border,
            darkcolor=p.input_border,
            arrowcolor=p.text_muted,
            borderwidth=1,
            padding=4,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", p.input_bg), ("disabled", p.surface_alt)],
            foreground=[("disabled", p.text_faint)],
            bordercolor=[("focus", p.input_focus)],
            arrowcolor=[("disabled", p.text_faint)],
        )
        style.configure(
            "TSpinbox",
            fieldbackground=p.input_bg,
            background=p.input_bg,
            foreground=p.text,
            bordercolor=p.input_border,
            arrowcolor=p.text_muted,
            borderwidth=1,
            padding=4,
        )

        # 按钮
        pad = (14, 7)
        style.configure(
            "TButton",
            background=p.surface,
            foreground=p.text,
            bordercolor=p.border_strong,
            lightcolor=p.border_strong,
            darkcolor=p.border_strong,
            focuscolor=p.accent,
            borderwidth=1,
            padding=pad,
            font=body,
            relief="flat",
        )
        style.map(
            "TButton",
            background=[("pressed", p.surface_alt), ("active", p.surface_alt), ("disabled", p.surface_alt)],
            foreground=[("disabled", p.text_faint)],
            bordercolor=[("active", p.accent), ("disabled", p.border)],
        )
        style.configure(
            "Accent.TButton",
            background=p.accent,
            foreground=p.on_accent,
            bordercolor=p.accent,
            lightcolor=p.accent,
            darkcolor=p.accent,
            focuscolor=p.accent,
            borderwidth=1,
            padding=pad,
            font=bold,
            relief="flat",
        )
        style.map(
            "Accent.TButton",
            background=[("pressed", p.accent_pressed), ("active", p.accent_hover), ("disabled", p.border)],
            foreground=[("disabled", p.text_faint)],
            bordercolor=[("pressed", p.accent_pressed), ("active", p.accent_hover), ("disabled", p.border)],
        )
        style.configure(
            "Danger.TButton",
            background=p.danger,
            foreground="#ffffff",
            bordercolor=p.danger,
            lightcolor=p.danger,
            darkcolor=p.danger,
            borderwidth=1,
            padding=pad,
            font=bold,
            relief="flat",
        )
        style.map("Danger.TButton", background=[("pressed", "#b91c1c"), ("active", "#ef4444")])
        style.configure(
            "Ghost.TButton",
            background=p.bg,
            foreground=p.text_muted,
            bordercolor=p.bg,
            lightcolor=p.bg,
            darkcolor=p.bg,
            borderwidth=1,
            padding=(10, 6),
            font=body,
            relief="flat",
        )
        style.map(
            "Ghost.TButton",
            background=[("pressed", p.surface_alt), ("active", p.surface)],
            foreground=[("active", p.text), ("pressed", p.text)],
            bordercolor=[("active", p.border)],
        )
        style.configure(
            "Link.TButton",
            background=p.bg,
            foreground=p.accent,
            bordercolor=p.bg,
            lightcolor=p.bg,
            darkcolor=p.bg,
            borderwidth=0,
            padding=(4, 2),
            font=body,
            relief="flat",
        )
        style.map("Link.TButton", foreground=[("active", p.accent_hover), ("pressed", p.accent_pressed)])

        # 侧边栏导航
        style.configure(
            "Nav.TButton",
            background=p.sidebar,
            foreground=p.text_muted,
            bordercolor=p.sidebar,
            lightcolor=p.sidebar,
            darkcolor=p.sidebar,
            borderwidth=0,
            padding=(14, 9),
            font=body,
            anchor="w",
            relief="flat",
        )
        style.map(
            "Nav.TButton",
            background=[("pressed", p.sidebar_active), ("active", p.sidebar_active)],
            foreground=[("active", p.text), ("pressed", p.accent)],
        )
        style.configure(
            "NavActive.TButton",
            background=p.sidebar_active,
            foreground=p.accent,
            bordercolor=p.sidebar_active,
            lightcolor=p.sidebar_active,
            darkcolor=p.sidebar_active,
            borderwidth=0,
            padding=(14, 9),
            font=bold,
            anchor="w",
            relief="flat",
        )
        style.map("NavActive.TButton", background=[("active", p.sidebar_active), ("pressed", p.sidebar_active)])

        # 复选 / 单选
        style.configure("TCheckbutton", background=p.bg, foreground=p.text, font=body, focuscolor=p.bg)
        style.map(
            "TCheckbutton",
            background=[("active", p.bg)],
            foreground=[("disabled", p.text_faint)],
            indicatorcolor=[("selected", p.accent), ("!selected", p.input_bg)],
        )
        style.configure("Surface.TCheckbutton", background=p.surface, foreground=p.text, font=body, focuscolor=p.surface)
        style.map(
            "Surface.TCheckbutton",
            background=[("active", p.surface)],
            indicatorcolor=[("selected", p.accent), ("!selected", p.input_bg)],
        )
        style.configure("TRadiobutton", background=p.bg, foreground=p.text, font=body, focuscolor=p.bg)
        style.map("TRadiobutton", background=[("active", p.bg)], indicatorcolor=[("selected", p.accent)])
        style.configure("Surface.TRadiobutton", background=p.surface, foreground=p.text, font=body, focuscolor=p.surface)
        style.map("Surface.TRadiobutton", background=[("active", p.surface)], indicatorcolor=[("selected", p.accent)])

        # Notebook（备用）
        style.configure("TNotebook", background=p.bg, bordercolor=p.border, tabmargins=(0, 0, 0, 0))
        style.configure(
            "TNotebook.Tab",
            background=p.sidebar,
            foreground=p.text_muted,
            padding=(14, 7),
            font=body,
            borderwidth=0,
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", p.surface), ("active", p.surface_alt)],
            foreground=[("selected", p.accent), ("active", p.text)],
        )

        # 进度条
        style.configure(
            "TProgressbar",
            background=p.accent,
            troughcolor=p.surface_alt,
            bordercolor=p.border,
            lightcolor=p.accent,
            darkcolor=p.accent,
            borderwidth=1,
            thickness=10,
        )
        style.configure(
            "Success.TProgressbar",
            background=p.success,
            troughcolor=p.surface_alt,
            bordercolor=p.border,
            lightcolor=p.success,
            darkcolor=p.success,
            borderwidth=1,
            thickness=10,
        )
        style.configure(
            "Danger.TProgressbar",
            background=p.danger,
            troughcolor=p.surface_alt,
            bordercolor=p.border,
            lightcolor=p.danger,
            darkcolor=p.danger,
            borderwidth=1,
            thickness=10,
        )
        style.configure(
            "Thin.Horizontal.TProgressbar",
            background=p.accent,
            troughcolor=p.surface_alt,
            bordercolor=p.surface_alt,
            lightcolor=p.accent,
            darkcolor=p.accent,
            borderwidth=0,
            thickness=5,
        )

        # 滚动条
        style.configure(
            "Vertical.TScrollbar",
            background=p.scrollbar,
            troughcolor=p.bg,
            bordercolor=p.bg,
            arrowcolor=p.bg,
            lightcolor=p.scrollbar,
            darkcolor=p.scrollbar,
            borderwidth=0,
            arrowsize=12,
            width=12,
        )
        style.map("Vertical.TScrollbar", background=[("active", p.scrollbar_hover), ("pressed", p.scrollbar_hover)])
        style.configure(
            "Horizontal.TScrollbar",
            background=p.scrollbar,
            troughcolor=p.bg,
            bordercolor=p.bg,
            arrowcolor=p.bg,
            lightcolor=p.scrollbar,
            darkcolor=p.scrollbar,
            borderwidth=0,
            arrowsize=12,
            height=12,
        )
        style.map("Horizontal.TScrollbar", background=[("active", p.scrollbar_hover), ("pressed", p.scrollbar_hover)])

        # 表格
        style.configure(
            "Treeview",
            background=p.tree_bg,
            fieldbackground=p.tree_bg,
            foreground=p.text,
            bordercolor=p.border,
            borderwidth=1,
            rowheight=int(round(26 * self.scale)),
            font=body,
        )
        style.map(
            "Treeview",
            background=[("selected", p.tree_selected)],
            foreground=[("selected", p.text)],
        )
        style.configure(
            "Treeview.Heading",
            background=p.surface_alt,
            foreground=p.text_muted,
            bordercolor=p.border,
            relief="flat",
            padding=(8, 6),
            font=self.font("small_bold"),
        )
        style.map("Treeview.Heading", background=[("active", p.surface)])

        # 分隔线
        style.configure("TSeparator", background=p.border)
        style.configure("Thin.TSeparator", background=p.border)

        # 文本框（tk.Text 不受 ttk 控制，单独提供配色方法）
        self._apply_text_widgets()

    def _apply_text_widgets(self) -> None:
        """给已注册的 tk.Text / Listbox 应用配色。"""
        p = self.palette
        for widget in getattr(self, "_plain_widgets", []):
            try:
                if widget.winfo_exists():
                    self.configure_plain(widget)
            except tk.TclError:
                continue
        _ = p

    # ------------------------------------------------------------------ 非 ttk 组件
    def configure_plain(self, widget: tk.Misc, *, kind: str = "text") -> None:
        """给 tk.Text / tk.Listbox / tk.Canvas 这类非 ttk 组件上色。"""
        p = self.palette
        try:
            if kind == "text":
                widget.configure(
                    bg=p.input_bg,
                    fg=p.text,
                    insertbackground=p.text,
                    selectbackground=p.accent,
                    selectforeground=p.on_accent,
                    highlightbackground=p.input_border,
                    highlightcolor=p.input_focus,
                    highlightthickness=1,
                    relief="flat",
                    font=self.font("mono"),
                )
            elif kind == "listbox":
                widget.configure(
                    bg=p.input_bg,
                    fg=p.text,
                    selectbackground=p.accent_soft,
                    selectforeground=p.text,
                    highlightbackground=p.input_border,
                    highlightcolor=p.input_focus,
                    highlightthickness=1,
                    relief="flat",
                    font=self.font("body"),
                    activestyle="none",
                )
            elif kind == "canvas":
                widget.configure(bg=p.surface, highlightthickness=0)
        except tk.TclError:
            pass

    def register_plain(self, widget: tk.Misc, *, kind: str = "text") -> None:
        """登记非 ttk 组件，主题切换时自动重新上色。"""
        if not hasattr(self, "_plain_widgets"):
            self._plain_widgets = []
        self._plain_widgets.append(widget)
        self.configure_plain(widget, kind=kind)

    def unregister_plain(self, widget: tk.Misc) -> None:
        widgets = getattr(self, "_plain_widgets", [])
        if widget in widgets:
            widgets.remove(widget)

    # ------------------------------------------------------------------ 徽标
    def badge_colors(self, kind: str = "info") -> tuple:
        """返回 (背景, 前景) 用于特性指示灯。"""
        p = self.palette
        mapping = {
            "info": (p.info_soft, p.info),
            "accent": (p.accent_soft, p.accent),
            "success": (p.success_soft, p.success),
            "warning": (p.warning_soft, p.warning),
            "danger": (p.danger_soft, p.danger),
            "neutral": (p.surface_alt, p.text_muted),
        }
        return mapping.get(kind, mapping["info"])
