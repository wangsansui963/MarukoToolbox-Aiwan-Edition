"""通用组件：卡片、文件选择行、带标签的输入控件、徽标条、文件列表、提示条等。

所有组件都从 :class:`aiwan.ui.theme.Theme` 取色，不写死颜色。
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from .theme import Theme

# 常用文件类型过滤器
VIDEO_TYPES = [
    ("视频文件", "*.mp4 *.mkv *.avi *.mov *.flv *.wmv *.ts *.m2ts *.webm *.mpg *.mpeg *.m4v *.rmvb *.rm *.3gp"),
    ("所有文件", "*.*"),
]
AUDIO_TYPES = [
    ("音频文件", "*.mp3 *.aac *.flac *.wav *.m4a *.ogg *.opus *.ac3 *.eac3 *.wma *.ape *.alac"),
    ("所有文件", "*.*"),
]
IMAGE_TYPES = [
    ("图片文件", "*.png *.jpg *.jpeg *.bmp *.webp *.gif *.tiff"),
    ("所有文件", "*.*"),
]
SUBTITLE_TYPES = [
    ("字幕文件", "*.ass *.ssa *.srt *.sub *.idx *.vtt *.sup"),
    ("所有文件", "*.*"),
]
MEDIA_TYPES = [
    ("媒体文件", "*.mp4 *.mkv *.avi *.mov *.flv *.wmv *.ts *.m2ts *.webm *.mpg *.mpeg *.m4v *.mp3 *.aac *.flac *.wav *.m4a *.ogg *.opus"),
    ("所有文件", "*.*"),
]
ALL_TYPES = [("所有文件", "*.*")]


# --------------------------------------------------------------------------- 滚动容器


class ScrollFrame(ttk.Frame):
    """可垂直滚动的容器，内部放一个普通 Frame。"""

    def __init__(self, master: tk.Misc, theme: Theme, *, bg: Optional[str] = None, **kwargs) -> None:
        super().__init__(master, **kwargs)
        self._theme = theme
        p = theme.palette
        self._bg = bg or p.bg
        self.configure(style="TFrame")

        self._canvas = tk.Canvas(self, bg=self._bg, highlightthickness=0, borderwidth=0)
        self._scroll = ttk.Scrollbar(self, orient="vertical", command=self._canvas.yview, style="Vertical.TScrollbar")
        self._canvas.configure(yscrollcommand=self._on_scroll)

        self.inner = ttk.Frame(self._canvas, style="TFrame")
        self._window = self._canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self._canvas.grid(row=0, column=0, sticky="nsew")
        self._scroll.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.inner.bind("<Configure>", self._on_inner_configure)
        self._canvas.bind("<Configure>", self._on_canvas_configure)
        self._bind_wheel(self)
        self._bind_wheel(self._canvas)
        self._bind_wheel(self.inner)
        self._show_scroll = False

    def _on_scroll(self, first: str, last: str) -> None:
        self._scroll.set(first, last)
        need = not (float(first) <= 0.0 and float(last) >= 1.0)
        if need != self._show_scroll:
            self._show_scroll = need
            if need:
                self._scroll.grid()
            else:
                self._scroll.grid_remove()

    def _on_inner_configure(self, _event=None) -> None:
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_canvas_configure(self, event) -> None:
        self._canvas.itemconfigure(self._window, width=event.width)

    def _bind_wheel(self, widget: tk.Misc) -> None:
        widget.bind("<MouseWheel>", self._on_wheel, add="+")
        widget.bind("<Button-4>", self._on_wheel_linux, add="+")
        widget.bind("<Button-5>", self._on_wheel_linux, add="+")

    def _on_wheel(self, event) -> None:
        if not self._show_scroll:
            return
        delta = -1 if event.delta > 0 else 1
        self._canvas.yview_scroll(delta * 3, "units")

    def _on_wheel_linux(self, event) -> None:
        if not self._show_scroll:
            return
        self._canvas.yview_scroll(-3 if event.num == 4 else 3, "units")

    def bind_wheel_recursive(self, widget: tk.Misc) -> None:
        """给子组件补上滚轮绑定（新建控件后调用）。"""
        self._bind_wheel(widget)
        for child in widget.winfo_children():
            self.bind_wheel_recursive(child)

    def scroll_to_top(self) -> None:
        self._canvas.yview_moveto(0.0)


# --------------------------------------------------------------------------- 卡片


class Card(ttk.Labelframe):
    """带标题的卡片容器。"""

    def __init__(self, master: tk.Misc, title: str = "", *, style: str = "Card.TLabelframe", **kwargs) -> None:
        super().__init__(master, text=title, style=style, **kwargs)
        self.body = ttk.Frame(self, style="Surface.TFrame")
        self.body.pack(fill="both", expand=True)


class SectionTitle(ttk.Label):
    """页内小节标题。"""

    def __init__(self, master: tk.Misc, text: str, **kwargs) -> None:
        super().__init__(master, text=text, style="SurfaceBold.TLabel", **kwargs)


def hsep(master: tk.Misc, *, pady: int = 6) -> ttk.Separator:
    sep = ttk.Separator(master, orient="horizontal", style="Thin.TSeparator")
    sep.pack(fill="x", pady=pady)
    return sep


# --------------------------------------------------------------------------- 带标签的输入


class LabeledEntry(ttk.Frame):
    """标签 + 输入框。"""

    def __init__(
        self,
        master: tk.Misc,
        label: str,
        *,
        theme: Theme,
        width: int = 18,
        default: str = "",
        show: Optional[str] = None,
        surface: bool = True,
        **kwargs,
    ) -> None:
        super().__init__(master, style="Surface.TFrame" if surface else "TFrame", **kwargs)
        self._theme = theme
        self.label = ttk.Label(self, text=label, style="Surface.TLabel" if surface else "TLabel")
        self.label.pack(side="left", padx=(0, 8))
        self.var = tk.StringVar(value=default)
        self.entry = ttk.Entry(self, textvariable=self.var, width=width, show=show or "")
        self.entry.pack(side="left", fill="x", expand=True)

    def get(self) -> str:
        return self.var.get().strip()

    def set(self, value: str) -> None:
        self.var.set(value)

    def disable(self) -> None:
        self.entry.configure(state="disabled")

    def enable(self) -> None:
        self.entry.configure(state="normal")


class LabeledCombo(ttk.Frame):
    """标签 + 下拉框。"""

    def __init__(
        self,
        master: tk.Misc,
        label: str,
        values: Sequence[str],
        *,
        theme: Theme,
        default: str = "",
        width: int = 20,
        surface: bool = True,
        state: str = "readonly",
        on_change: Optional[Callable[[str], None]] = None,
        **kwargs,
    ) -> None:
        super().__init__(master, style="Surface.TFrame" if surface else "TFrame", **kwargs)
        self._theme = theme
        self._on_change = on_change
        self.label = ttk.Label(self, text=label, style="Surface.TLabel" if surface else "TLabel")
        self.label.pack(side="left", padx=(0, 8))
        self.var = tk.StringVar(value=default or (values[0] if values else ""))
        self.combo = ttk.Combobox(self, textvariable=self.var, values=list(values), width=width, state=state)
        self.combo.pack(side="left", fill="x", expand=True)
        if on_change:
            self.combo.bind("<<ComboboxSelected>>", lambda _e: on_change(self.var.get()))

    def get(self) -> str:
        return self.var.get().strip()

    def set(self, value: str) -> None:
        self.var.set(value)

    def set_values(self, values: Sequence[str], keep: bool = True) -> None:
        current = self.var.get()
        self.combo.configure(values=list(values))
        if keep and current in values:
            self.var.set(current)
        elif values:
            self.var.set(values[0])

    def disable(self) -> None:
        self.combo.configure(state="disabled")

    def enable(self, state: str = "readonly") -> None:
        self.combo.configure(state=state)


class LabeledSpin(ttk.Frame):
    """标签 + 数字框。"""

    def __init__(
        self,
        master: tk.Misc,
        label: str,
        *,
        theme: Theme,
        default: float = 0,
        frm: float = 0,
        to: float = 100,
        increment: float = 1,
        width: int = 10,
        decimals: int = 0,
        surface: bool = True,
        **kwargs,
    ) -> None:
        super().__init__(master, style="Surface.TFrame" if surface else "TFrame", **kwargs)
        self._decimals = decimals
        self.label = ttk.Label(self, text=label, style="Surface.TLabel" if surface else "TLabel")
        self.label.pack(side="left", padx=(0, 8))
        self.var = tk.StringVar(value=self._format(default))
        self.spin = ttk.Spinbox(
            self,
            textvariable=self.var,
            from_=frm,
            to=to,
            increment=increment,
            width=width,
            command=self._normalize,
        )
        self.spin.pack(side="left", fill="x", expand=True)
        self.spin.bind("<FocusOut>", lambda _e: self._normalize())

    def _format(self, value: float) -> str:
        if self._decimals <= 0:
            return str(int(round(value)))
        return f"{value:.{self._decimals}f}".rstrip("0").rstrip(".")

    def _normalize(self) -> None:
        try:
            value = float(self.var.get())
        except (TypeError, ValueError):
            return
        self.var.set(self._format(value))

    def get(self) -> float:
        try:
            return float(self.var.get())
        except (TypeError, ValueError):
            return 0.0

    def get_int(self) -> int:
        return int(round(self.get()))

    def set(self, value: float) -> None:
        self.var.set(self._format(value))

    def disable(self) -> None:
        self.spin.configure(state="disabled")

    def enable(self) -> None:
        self.spin.configure(state="normal")


class CheckRow(ttk.Frame):
    """复选框（可带说明文字）。"""

    def __init__(
        self,
        master: tk.Misc,
        text: str,
        *,
        theme: Theme,
        default: bool = False,
        hint: str = "",
        surface: bool = True,
        on_change: Optional[Callable[[bool], None]] = None,
        **kwargs,
    ) -> None:
        super().__init__(master, style="Surface.TFrame" if surface else "TFrame", **kwargs)
        self.var = tk.BooleanVar(value=default)
        style = "Surface.TCheckbutton" if surface else "TCheckbutton"
        self.check = ttk.Checkbutton(self, text=text, variable=self.var, style=style)
        self.check.pack(side="left")
        if hint:
            self.hint = ttk.Label(
                self,
                text=hint,
                style="SurfaceMuted.TLabel" if surface else "Muted.TLabel",
            )
            self.hint.pack(side="left", padx=(6, 0))
        if on_change:
            self.var.trace_add("write", lambda *_: on_change(self.var.get()))

    def get(self) -> bool:
        return bool(self.var.get())

    def set(self, value: bool) -> None:
        self.var.set(bool(value))


# --------------------------------------------------------------------------- 文件选择行


class FileRow(ttk.Frame):
    """文件 / 目录选择行：标签 + 只读输入框 + 浏览按钮。"""

    def __init__(
        self,
        master: tk.Misc,
        label: str,
        *,
        theme: Theme,
        mode: str = "open",  # open / save / dir
        filetypes: Optional[List[Tuple[str, str]]] = None,
        default: str = "",
        surface: bool = True,
        on_change: Optional[Callable[[Path], None]] = None,
        button_text: str = "浏览…",
        **kwargs,
    ) -> None:
        super().__init__(master, style="Surface.TFrame" if surface else "TFrame", **kwargs)
        self._theme = theme
        self._mode = mode
        self._filetypes = filetypes or ALL_TYPES
        self._on_change = on_change

        self.label = ttk.Label(self, text=label, style="Surface.TLabel" if surface else "TLabel")
        self.label.pack(side="left", padx=(0, 8))

        self.var = tk.StringVar(value=default)
        self.entry = ttk.Entry(self, textvariable=self.var)
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.button = ttk.Button(self, text=button_text, command=self.browse, width=8)
        self.button.pack(side="left")

        if on_change:
            self.var.trace_add("write", lambda *_: self._fire())

    def _fire(self) -> None:
        if not self._on_change:
            return
        raw = self.var.get().strip()
        if raw:
            try:
                self._on_change(Path(raw))
            except Exception:
                pass

    def browse(self) -> None:
        initial = self.var.get().strip()
        initial_dir = str(Path(initial).parent) if initial else ""
        if self._mode == "dir":
            chosen = filedialog.askdirectory(title=self.label.cget("text"), initialdir=initial_dir or None)
        elif self._mode == "save":
            chosen = filedialog.asksaveasfilename(
                title=self.label.cget("text"),
                initialdir=initial_dir or None,
                initialfile=Path(initial).name if initial else "",
                filetypes=self._filetypes,
                defaultextension=Path(initial).suffix or None,
            )
        else:
            chosen = filedialog.askopenfilename(
                title=self.label.cget("text"),
                initialdir=initial_dir or None,
                filetypes=self._filetypes,
            )
        if chosen:
            self.var.set(chosen)

    def get(self) -> str:
        return self.var.get().strip()

    def path(self) -> Optional[Path]:
        raw = self.get()
        return Path(raw) if raw else None

    def set(self, value: str | Path) -> None:
        self.var.set(str(value))

    def clear(self) -> None:
        self.var.set("")


# --------------------------------------------------------------------------- 徽标条


class BadgeBar(ttk.Frame):
    """特性指示灯条：4K / HDR / 高帧率 / 多音轨 等。"""

    def __init__(self, master: tk.Misc, theme: Theme, **kwargs) -> None:
        super().__init__(master, style="Surface.TFrame", **kwargs)
        self._theme = theme
        self._badges: List[tk.Label] = []

    def set_badges(self, badges: Iterable[str], kind: str = "info") -> None:
        for badge in self._badges:
            badge.destroy()
        self._badges.clear()
        bg, fg = self._theme.badge_colors(kind)
        for text in badges:
            label = tk.Label(
                self,
                text=f" {text} ",
                bg=bg,
                fg=fg,
                font=self._theme.font("small_bold"),
                padx=4,
                pady=1,
                bd=0,
                relief="flat",
            )
            label.pack(side="left", padx=(0, 5))
            self._badges.append(label)

    def clear(self) -> None:
        self.set_badges([])


# --------------------------------------------------------------------------- 文件列表


class FileListBox(ttk.Frame):
    """可增删排序的文件列表。"""

    def __init__(
        self,
        master: tk.Misc,
        theme: Theme,
        *,
        filetypes: Optional[List[Tuple[str, str]]] = None,
        height: int = 6,
        allow_multiple: bool = True,
        on_change: Optional[Callable[[List[Path]], None]] = None,
        **kwargs,
    ) -> None:
        super().__init__(master, style="Surface.TFrame", **kwargs)
        self._theme = theme
        self._filetypes = filetypes or MEDIA_TYPES
        self._allow_multiple = allow_multiple
        self._on_change = on_change

        left = ttk.Frame(self, style="Surface.TFrame")
        left.pack(side="left", fill="both", expand=True)

        self.listbox = tk.Listbox(left, height=height, selectmode="extended", exportselection=False)
        self.listbox.pack(side="left", fill="both", expand=True)
        theme.register_plain(self.listbox, kind="listbox")

        scroll = ttk.Scrollbar(left, orient="vertical", command=self.listbox.yview, style="Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")
        self.listbox.configure(yscrollcommand=scroll.set)

        side = ttk.Frame(self, style="Surface.TFrame")
        side.pack(side="left", fill="y", padx=(8, 0))
        ttk.Button(side, text="添加…", command=self.add_files, width=9).pack(fill="x", pady=(0, 4))
        ttk.Button(side, text="删除", command=self.remove_selected, width=9).pack(fill="x", pady=(0, 4))
        ttk.Button(side, text="上移", command=lambda: self.move(-1), width=9).pack(fill="x", pady=(0, 4))
        ttk.Button(side, text="下移", command=lambda: self.move(1), width=9).pack(fill="x", pady=(0, 4))
        ttk.Button(side, text="清空", command=self.clear, width=9).pack(fill="x")

    def _notify(self) -> None:
        if self._on_change:
            try:
                self._on_change(self.paths())
            except Exception:
                pass

    def add_files(self) -> None:
        if self._allow_multiple:
            chosen = filedialog.askopenfilenames(title="选择文件", filetypes=self._filetypes)
        else:
            single = filedialog.askopenfilename(title="选择文件", filetypes=self._filetypes)
            chosen = (single,) if single else ()
        for item in chosen:
            if item and item not in self.listbox.get(0, "end"):
                self.listbox.insert("end", item)
        if chosen:
            self._notify()

    def add_path(self, path: str | Path) -> None:
        text = str(path)
        if text not in self.listbox.get(0, "end"):
            self.listbox.insert("end", text)
            self._notify()

    def remove_selected(self) -> None:
        for index in reversed(self.listbox.curselection()):
            self.listbox.delete(index)
        self._notify()

    def move(self, delta: int) -> None:
        selection = list(self.listbox.curselection())
        if not selection:
            return
        index = selection[0]
        target = index + delta
        if target < 0 or target >= self.listbox.size():
            return
        text = self.listbox.get(index)
        self.listbox.delete(index)
        self.listbox.insert(target, text)
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(target)
        self._notify()

    def clear(self) -> None:
        self.listbox.delete(0, "end")
        self._notify()

    def paths(self) -> List[Path]:
        return [Path(p) for p in self.listbox.get(0, "end")]

    def count(self) -> int:
        return self.listbox.size()


# --------------------------------------------------------------------------- 提示条


class Toast(tk.Toplevel):
    """右下角自动消失的提示条。"""

    def __init__(self, master: tk.Misc, theme: Theme, message: str, *, kind: str = "info", duration: int = 2600) -> None:
        super().__init__(master)
        self._theme = theme
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        try:
            self.attributes("-alpha", 0.96)
        except tk.TclError:
            pass

        p = theme.palette
        bg, fg = theme.badge_colors(kind)
        frame = tk.Frame(self, bg=bg, highlightbackground=p.border, highlightthickness=1, bd=0)
        frame.pack(fill="both", expand=True)
        tk.Label(
            frame,
            text=message,
            bg=bg,
            fg=fg,
            font=theme.font("body"),
            padx=14,
            pady=9,
            justify="left",
            wraplength=380,
        ).pack(fill="both", expand=True)

        self.update_idletasks()
        width = self.winfo_reqwidth()
        height = self.winfo_reqheight()
        try:
            x = master.winfo_rootx() + master.winfo_width() - width - 22
            y = master.winfo_rooty() + master.winfo_height() - height - 56
        except tk.TclError:
            x, y = 100, 100
        self.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")

        self.bind("<Button-1>", lambda _e: self.destroy())
        self.after(duration, self._close)

    def _close(self) -> None:
        try:
            self.destroy()
        except tk.TclError:
            pass


def show_toast(master: tk.Misc, theme: Theme, message: str, *, kind: str = "info", duration: int = 2600) -> None:
    try:
        Toast(master, theme, message, kind=kind, duration=duration)
    except tk.TclError:
        pass


# --------------------------------------------------------------------------- 键值表


class KeyValueView(ttk.Frame):
    """两列键值展示（参数摘要、MediaInfo 概览）。"""

    def __init__(self, master: tk.Misc, theme: Theme, **kwargs) -> None:
        super().__init__(master, style="Surface.TFrame", **kwargs)
        self._theme = theme
        self._rows: List[Tuple[ttk.Label, ttk.Label]] = []

    def set_rows(self, rows: Sequence[Tuple[str, str]]) -> None:
        for key_label, value_label in self._rows:
            key_label.destroy()
            value_label.destroy()
        self._rows.clear()
        for index, (key, value) in enumerate(rows):
            key_label = ttk.Label(self, text=key, style="SurfaceMuted.TLabel", anchor="w")
            key_label.grid(row=index, column=0, sticky="w", padx=(0, 14), pady=2)
            value_label = ttk.Label(self, text=value, style="Surface.TLabel", anchor="w", wraplength=420)
            value_label.grid(row=index, column=1, sticky="w", pady=2)
            self._rows.append((key_label, value_label))
        self.columnconfigure(1, weight=1)

    def clear(self) -> None:
        self.set_rows([])


# --------------------------------------------------------------------------- 空状态


class EmptyState(ttk.Frame):
    """空列表时的占位提示。"""

    def __init__(self, master: tk.Misc, theme: Theme, text: str, *, sub: str = "", **kwargs) -> None:
        super().__init__(master, style="Surface.TFrame", **kwargs)
        self._theme = theme
        self.title_label = ttk.Label(self, text=text, style="Surface.TLabel", anchor="center")
        self.title_label.pack(pady=(18, 4))
        self.sub_label = ttk.Label(self, text=sub, style="SurfaceMuted.TLabel", anchor="center")
        self.sub_label.pack(pady=(0, 18))
        if not sub:
            self.sub_label.pack_forget()

    def set_text(self, text: str, sub: str = "") -> None:
        self.title_label.configure(text=text)
        self.sub_label.configure(text=sub)
        if sub:
            self.sub_label.pack(pady=(0, 18))
        else:
            self.sub_label.pack_forget()


# --------------------------------------------------------------------------- 工具函数


def grid_row(parent: tk.Misc, row: int, *widgets: tk.Misc, pady: int = 5, sticky: str = "ew") -> None:
    """把若干控件依次放到同一行。"""
    for column, widget in enumerate(widgets):
        widget.grid(row=row, column=column, sticky=sticky, padx=(0, 10), pady=pady)


def make_button_row(master: tk.Misc, buttons: Sequence[Tuple[str, Callable[[], None], str]], *, pady: int = 8) -> ttk.Frame:
    """生成一排按钮：[(文字, 回调, 样式)]。"""
    frame = ttk.Frame(master, style="Surface.TFrame")
    for index, (text, command, style) in enumerate(buttons):
        ttk.Button(frame, text=text, command=command, style=style).pack(side="left", padx=(0, 8))
    frame.pack(fill="x", pady=pady)
    return frame


def ask_confirm(master: tk.Misc, title: str, message: str, *, detail: str = "") -> bool:
    from tkinter import messagebox

    if detail:
        return bool(messagebox.askyesno(title, f"{message}\n\n{detail}", parent=master))
    return bool(messagebox.askyesno(title, message, parent=master))


def show_error(master: tk.Misc, title: str, message: str) -> None:
    from tkinter import messagebox

    messagebox.showerror(title, message, parent=master)


def show_info(master: tk.Misc, title: str, message: str) -> None:
    from tkinter import messagebox

    messagebox.showinfo(title, message, parent=master)


def copy_to_clipboard(widget: tk.Misc, text: str) -> None:
    try:
        widget.clipboard_clear()
        widget.clipboard_append(text)
        widget.update()
    except tk.TclError:
        pass


def parse_timecode(value: str) -> float:
    """把 HH:MM:SS(.mmm) / MM:SS / 秒数 解析成秒，失败返回 -1。"""
    raw = (value or "").strip()
    if not raw:
        return -1.0
    try:
        return float(raw)
    except ValueError:
        pass
    parts = raw.replace(",", ".").split(":")
    try:
        numbers = [float(p) for p in parts]
    except ValueError:
        return -1.0
    total = 0.0
    for number in numbers:
        total = total * 60 + number
    return total


def format_timecode(seconds: float) -> str:
    if seconds < 0:
        return "00:00:00"
    total = int(round(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


__all__ = [
    "ALL_TYPES",
    "AUDIO_TYPES",
    "BadgeBar",
    "Card",
    "CheckRow",
    "EmptyState",
    "FileListBox",
    "FileRow",
    "IMAGE_TYPES",
    "KeyValueView",
    "LabeledCombo",
    "LabeledEntry",
    "LabeledSpin",
    "MEDIA_TYPES",
    "SUBTITLE_TYPES",
    "ScrollFrame",
    "SectionTitle",
    "Toast",
    "VIDEO_TYPES",
    "ask_confirm",
    "copy_to_clipboard",
    "format_timecode",
    "grid_row",
    "hsep",
    "make_button_row",
    "parse_timecode",
    "show_error",
    "show_info",
    "show_toast",
]
