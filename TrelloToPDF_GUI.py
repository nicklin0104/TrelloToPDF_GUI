import json
import os
from tkinter import filedialog, messagebox

import customtkinter as ctk

from html_renderer import RenderOptions, write_html
from trello_parser import load_board

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    class _BaseWindow(ctk.CTk, TkinterDnD.DnDWrapper):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.TkdndVersion = TkinterDnD._require(self)

    HAS_DND = True
except Exception:  # 沒裝 tkinterdnd2 或 tkdnd 載入失敗 → 只能點選檔案
    _BaseWindow = ctk.CTk
    HAS_DND = False

APP_TITLE = "Trello 看板轉換工具"
FONT_FAMILY = "Microsoft JhengHei"
SETTINGS_PATH = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), 'TrelloToPDF', 'settings.json')

# 匯出選項：設定檔 key → (顯示文字, 預設值)
OPTION_SWITCHES = {
    'include_desc': ("含簡介", True),
    'include_labels': ("含標籤", True),
    'include_comments': ("含心得筆記", True),
    'page_break_per_list': ("每個列表從新的一頁開始（列印用）", True),
    'include_closed': ("含已封存項目", False),
}
ORDER_OLDEST, ORDER_NEWEST = "舊 → 新", "新 → 舊"


def load_settings():
    try:
        with open(SETTINGS_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def save_settings(settings):
    try:
        os.makedirs(os.path.dirname(SETTINGS_PATH), exist_ok=True)
        with open(SETTINGS_PATH, 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


class App(_BaseWindow):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("system")
        self.title(APP_TITLE)
        # 高 DPI 筆電上 780 會超出螢幕：依可用高度（扣工作列）縮小，geometry 用的是縮放前的邏輯尺寸
        scaling = ctk.ScalingTracker.get_window_scaling(self)
        height = min(780, int(self.winfo_screenheight() / scaling) - 90)
        self.geometry(f"620x{height}+{max(0, int(self.winfo_screenwidth() / scaling / 2) - 310)}+10")
        self.minsize(540, min(600, height))

        self.settings = load_settings()
        self.json_path = None
        self.board = None
        self.output_path = None
        self.last_output = None
        self.list_vars = {}
        self._known_lists = set()  # 上次載入時看過的列表，重新載入時新出現的列表預設勾選

        self.font =ctk.CTkFont(family=FONT_FAMILY, size=13)
        self.font_bold = ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold")
        self.font_title = ctk.CTkFont(family=FONT_FAMILY, size=20, weight="bold")
        self.font_small = ctk.CTkFont(family=FONT_FAMILY, size=12)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)
        self._build_header()
        self._build_drop_zone()
        self._build_warning()
        self._build_lists()
        self._build_options()
        self._build_output()
        self._build_footer()
        self._set_loaded_state(False)

        if HAS_DND:
            self.drop_target_register(DND_FILES)
            self.dnd_bind('<<Drop>>', self._on_drop)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- 版面 ----------
    def _build_header(self):
        ctk.CTkLabel(self, text="🗂️ " + APP_TITLE, font=self.font_title).grid(
            row=0, column=0, sticky="w", padx=20, pady=(16, 4))

    def _build_drop_zone(self):
        self.drop_zone = ctk.CTkFrame(self, height=96, corner_radius=12, border_width=2,
                                      border_color=("#b6c2cf", "#454f59"), cursor="hand2")
        self.drop_zone.grid(row=1, column=0, sticky="ew", padx=20, pady=8)
        self.drop_zone.grid_columnconfigure(0, weight=1)
        hint = "📂 拖曳 Trello 匯出的 JSON 到這裡，或點擊選擇檔案" if HAS_DND else "📂 點擊選擇 Trello 匯出的 JSON 檔案"
        self.drop_title = ctk.CTkLabel(self.drop_zone, text=hint, font=self.font_bold, cursor="hand2")
        self.drop_title.grid(row=0, column=0, padx=16, pady=(18, 2))
        self.drop_info = ctk.CTkLabel(self.drop_zone, text="Trello 看板 → 選單 → 列印、匯出與分享 → 匯出為 JSON",
                                      font=self.font_small, text_color=("gray40", "gray65"), cursor="hand2")
        self.drop_info.grid(row=1, column=0, padx=16, pady=(0, 16))
        for w in (self.drop_zone, self.drop_title, self.drop_info):
            w.bind("<Button-1>", lambda e: self._choose_file())

    def _build_warning(self):
        self.warning = ctk.CTkFrame(self, corner_radius=8, fg_color=("#fff7d6", "#3b2f00"))
        self.warning.grid_columnconfigure(0, weight=1)
        self.warning_label = ctk.CTkLabel(self.warning, text="", font=self.font_small, justify="left",
                                          text_color=("#7f5f01", "#f8e6a0"), anchor="w", wraplength=440)
        self.warning_label.grid(row=0, column=0, sticky="ew", padx=12, pady=6)
        ctk.CTkButton(self.warning, text="查看明細", width=80, font=self.font_small,
                      fg_color="transparent", border_width=1, text_color=("#7f5f01", "#f8e6a0"),
                      border_color=("#f5cd47", "#946f00"), hover_color=("#f8e6a0", "#533f04"),
                      command=self._show_missing_detail).grid(row=0, column=1, padx=8, pady=6)

    def _build_lists(self):
        box = ctk.CTkFrame(self, corner_radius=12)
        box.grid(row=3, column=0, sticky="nsew", padx=20, pady=8)
        box.grid_columnconfigure(0, weight=1)
        box.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(box, text="要匯出的列表", font=self.font_bold).grid(row=0, column=0, sticky="w", padx=14, pady=(10, 4))
        self.btn_none = ctk.CTkButton(box, text="全不選", width=64, font=self.font_small, fg_color="transparent",
                                      border_width=1, text_color=("gray20", "gray85"),
                                      command=lambda: self._select_all(False))
        self.btn_none.grid(row=0, column=2, padx=(4, 12), pady=(10, 4))
        self.btn_all = ctk.CTkButton(box, text="全選", width=64, font=self.font_small, fg_color="transparent",
                                     border_width=1, text_color=("gray20", "gray85"),
                                     command=lambda: self._select_all(True))
        self.btn_all.grid(row=0, column=1, padx=4, pady=(10, 4))
        self.list_frame = ctk.CTkScrollableFrame(box, corner_radius=8, fg_color=("gray97", "gray17"))
        self.list_frame.grid(row=1, column=0, columnspan=3, sticky="nsew", padx=10, pady=(0, 10))
        self.list_empty = ctk.CTkLabel(self.list_frame, text="尚未載入檔案", font=self.font_small,
                                       text_color=("gray50", "gray60"))
        self.list_empty.pack(pady=20)

    def _build_options(self):
        box = ctk.CTkFrame(self, corner_radius=12)
        box.grid(row=4, column=0, sticky="ew", padx=20, pady=8)
        box.grid_columnconfigure((0, 1, 2), weight=1)
        ctk.CTkLabel(box, text="匯出選項", font=self.font_bold).grid(row=0, column=0, sticky="w", padx=14, pady=(10, 2))

        saved = self.settings.get('options', {})
        self.option_vars = {}
        for key, (label, default) in OPTION_SWITCHES.items():
            self.option_vars[key] = ctk.BooleanVar(value=saved.get(key, default))
        self.option_vars['include_closed'].trace_add('write', lambda *a: self._reload_board())

        for col, key in enumerate(('include_desc', 'include_labels', 'include_comments')):
            ctk.CTkSwitch(box, text=OPTION_SWITCHES[key][0], variable=self.option_vars[key],
                          font=self.font).grid(row=1, column=col, sticky="w", padx=14, pady=4)

        order_row = ctk.CTkFrame(box, fg_color="transparent")
        order_row.grid(row=2, column=0, columnspan=3, sticky="w", padx=14, pady=4)
        ctk.CTkLabel(order_row, text="心得筆記排序", font=self.font).pack(side="left", padx=(0, 10))
        self.order_var = ctk.StringVar(value=ORDER_NEWEST if saved.get('comments_newest_first') else ORDER_OLDEST)
        ctk.CTkSegmentedButton(order_row, values=[ORDER_OLDEST, ORDER_NEWEST], variable=self.order_var,
                               font=self.font).pack(side="left")

        for col, span, key in ((0, 2, 'page_break_per_list'), (2, 1, 'include_closed')):
            ctk.CTkSwitch(box, text=OPTION_SWITCHES[key][0], variable=self.option_vars[key],
                          font=self.font).grid(row=3, column=col, columnspan=span, sticky="w", padx=14, pady=(4, 12))

    def _build_output(self):
        box = ctk.CTkFrame(self, fg_color="transparent")
        box.grid(row=5, column=0, sticky="ew", padx=20, pady=(4, 0))
        box.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(box, text="輸出到", font=self.font).grid(row=0, column=0, padx=(0, 8))
        self.output_entry = ctk.CTkEntry(box, font=self.font_small, state="disabled")
        self.output_entry.grid(row=0, column=1, sticky="ew")
        self.btn_output = ctk.CTkButton(box, text="變更…", width=70, font=self.font, command=self._choose_output)
        self.btn_output.grid(row=0, column=2, padx=(8, 0))

    def _build_footer(self):
        box = ctk.CTkFrame(self, fg_color="transparent")
        box.grid(row=6, column=0, sticky="ew", padx=20, pady=(12, 16))
        box.grid_columnconfigure(0, weight=1)
        self.btn_convert = ctk.CTkButton(box, text="轉換成 HTML", height=40, font=self.font_title,
                                         command=self._convert)
        self.btn_convert.grid(row=0, column=0, columnspan=3, sticky="ew")
        self.status = ctk.CTkLabel(box, text="", font=self.font_small, anchor="w", justify="left",
                                   text_color=("gray35", "gray70"), wraplength=380)
        self.status.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self.btn_open = ctk.CTkButton(box, text="開啟 HTML", width=90, font=self.font,
                                      command=lambda: os.startfile(self.last_output))
        self.btn_folder = ctk.CTkButton(box, text="開啟資料夾", width=90, font=self.font, fg_color="transparent",
                                        border_width=1, text_color=("gray20", "gray85"),
                                        command=lambda: os.startfile(os.path.dirname(self.last_output)))

    # ---------- 狀態 ----------
    def _set_loaded_state(self, loaded):
        state = "normal" if loaded else "disabled"
        for btn in (self.btn_convert, self.btn_output, self.btn_all, self.btn_none):
            btn.configure(state=state)

    def _set_status(self, text, ok=None):
        color = {True: ("#1f845a", "#4bce97"), False: ("#c9372c", "#f87168")}.get(ok, ("gray35", "gray70"))
        self.status.configure(text=text, text_color=color)

    def _show_result_buttons(self, show):
        if show:
            self.btn_open.grid(row=1, column=1, padx=(8, 0), pady=(8, 0))
            self.btn_folder.grid(row=1, column=2, padx=(8, 0), pady=(8, 0))
        else:
            self.btn_open.grid_remove()
            self.btn_folder.grid_remove()

    def _set_output_path(self, path):
        self.output_path = path
        self.output_entry.configure(state="normal")
        self.output_entry.delete(0, "end")
        self.output_entry.insert(0, path)
        self.output_entry.configure(state="disabled")

    # ---------- 載入 ----------
    def _choose_file(self):
        path = filedialog.askopenfilename(
            title="請選擇 Trello 匯出的 JSON 檔案",
            initialdir=self.settings.get('last_dir') or None,
            filetypes=[("JSON 檔案", "*.json"), ("所有檔案", "*.*")])
        if path:
            self._load_file(path)

    def _on_drop(self, event):
        paths = self.tk.splitlist(event.data)
        if paths:
            self._load_file(paths[0])

    def _load_file(self, path):
        try:
            board = load_board(path, include_closed=self.option_vars['include_closed'].get())
        except Exception as e:
            self._set_status(f"讀取失敗：{e}", ok=False)
            messagebox.showerror("讀取失敗", f"無法讀取這個 JSON 檔案：\n{path}\n\n{e}")
            return
        self.json_path = path
        self.settings['last_dir'] = os.path.normpath(os.path.dirname(path))
        base = os.path.splitext(os.path.basename(path))[0]
        self._set_output_path(os.path.normpath(os.path.join(os.path.dirname(path), f"{base}_轉換結果.html")))
        self._apply_board(board, keep_selection=False)
        self._show_result_buttons(False)
        self._set_status("")

    def _reload_board(self):
        if not self.json_path:
            return
        try:
            board = load_board(self.json_path, include_closed=self.option_vars['include_closed'].get())
        except Exception as e:
            self._set_status(f"讀取失敗：{e}", ok=False)
            return
        self._apply_board(board, keep_selection=True)

    def _apply_board(self, board, keep_selection):
        self.board = board
        cards = board.cards
        comments = sum(len(c.comments) for c in cards)
        self.drop_title.configure(text=f"🗂️ {board.name}")
        self.drop_info.configure(
            text=f"{os.path.basename(self.json_path)}　·　{len(board.lists)} 個列表、{len(cards)} 張卡片、"
                 f"{comments} 則心得　（點擊或拖曳可換檔）")

        missing = board.cards_missing_comments
        if missing:
            total = sum(c.missing_comments for c in missing)
            self.warning_label.configure(
                text=f"⚠️ {len(missing)} 張卡片共缺 {total} 則較舊的留言：Trello 匯出 JSON 最多只帶"
                     f"最近 1000 筆動作，更舊的留言不在檔案裡，HTML 會在該卡片標註。")
            self.warning.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 4))
        else:
            self.warning.grid_remove()

        previous = {lid for lid, var in self.list_vars.items() if var.get()} if keep_selection else None
        for w in self.list_frame.winfo_children():
            w.destroy()
        self.list_vars = {}
        for lst in board.lists:
            text = f"{lst.name}（{len(lst.cards)} 張卡片）" + ("　[已封存]" if lst.closed else "")
            checked = bool(lst.cards) and (previous is None or lst.id in previous or lst.id not in self._known_lists)
            var = ctk.BooleanVar(value=checked)
            cb = ctk.CTkCheckBox(self.list_frame, text=text, variable=var, font=self.font,
                                 state="normal" if lst.cards else "disabled")
            cb.pack(anchor="w", padx=8, pady=4)
            self.list_vars[lst.id] = var
        self._known_lists = set(self.list_vars)
        if not board.lists:
            ctk.CTkLabel(self.list_frame, text="這個檔案裡沒有任何可用的列表", font=self.font_small,
                         text_color=("gray50", "gray60")).pack(pady=20)
        self._set_loaded_state(bool(board.lists))

    def _select_all(self, value):
        for lst in self.board.lists:
            if lst.cards:
                self.list_vars[lst.id].set(value)

    # ---------- 輸出 ----------
    def _choose_output(self):
        path = filedialog.asksaveasfilename(
            title="另存 HTML",
            initialdir=os.path.dirname(self.output_path),
            initialfile=os.path.basename(self.output_path),
            defaultextension=".html",
            filetypes=[("HTML 檔案", "*.html")])
        if path:
            self._set_output_path(os.path.normpath(path))

    def _current_options(self):
        values = {key: var.get() for key, var in self.option_vars.items()}
        values['comments_newest_first'] = self.order_var.get() == ORDER_NEWEST
        return values

    def _convert(self):
        selected = {lid for lid, var in self.list_vars.items() if var.get()}
        if not selected:
            self._set_status("請至少勾選一個列表", ok=False)
            return
        opts = self._current_options()
        render_opts = RenderOptions(**{k: v for k, v in opts.items() if k != 'include_closed'})
        try:
            write_html(self.board, self.output_path, selected, render_opts)
        except Exception as e:
            self._set_status(f"轉換失敗：{e}", ok=False)
            messagebox.showerror("轉換失敗", f"轉換過程中發生錯誤：\n{e}")
            return
        self.last_output = self.output_path
        self.settings['options'] = opts
        save_settings(self.settings)
        card_count = sum(len(lst.cards) for lst in self.board.lists if lst.id in selected)
        self._set_status(f"✅ 已輸出 {len(selected)} 個列表、{card_count} 張卡片\n"
                         f"在瀏覽器按「列印 / 存 PDF」即可另存 PDF", ok=True)
        self._show_result_buttons(True)

    def _show_missing_detail(self):
        lines = [f"・{c.name}：缺 {c.missing_comments} 則（匯出檔有 {len(c.comments)}／Trello 記錄 {c.expected_comments}）"
                 for c in self.board.cards_missing_comments]
        shown = lines[:30] + ([f"…另有 {len(lines) - 30} 張"] if len(lines) > 30 else [])
        messagebox.showinfo("缺少舊留言的卡片", "\n".join(shown) +
                            "\n\n要補齊的話，只能在 Trello 上開啟該卡片手動複製舊留言。")

    def _on_close(self):
        self.settings['options'] = self._current_options()
        save_settings(self.settings)
        self.destroy()


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
