"""
Desktop GUI for HTML Table Extractor.
Two-tab interface: Model Creation and Extraction.
"""

import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

from extractor import (
    DetectedTable, ExtractionModel,
    fetch_html, detect_tables, extract_from_urls, save_csv,
)


class ModelTab(ttk.Frame):
    """Tab for creating and saving extraction models from a sample page."""

    def __init__(self, parent):
        super().__init__(parent)
        self.detected_tables: list[DetectedTable] = []
        self.selected_table: DetectedTable | None = None
        # Stores (BooleanVar, StringVar) per column
        self.column_vars: list[tuple[tk.BooleanVar, tk.StringVar]] = []
        self._build_ui()

    def _build_ui(self):
        # -- URL input row --
        url_frame = ttk.Frame(self)
        url_frame.pack(fill="x", padx=8, pady=(8, 4))
        ttk.Label(url_frame, text="Sample URL:").pack(side="left")
        self.url_entry = ttk.Entry(url_frame)
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(4, 4))
        self.fetch_btn = ttk.Button(url_frame, text="Fetch", command=self._on_fetch)
        self.fetch_btn.pack(side="left")

        # -- Status label --
        self.status_var = tk.StringVar(value="Enter a URL and click Fetch.")
        ttk.Label(self, textvariable=self.status_var, foreground="gray").pack(
            anchor="w", padx=8)

        # -- Table selector --
        sel_frame = ttk.Frame(self)
        sel_frame.pack(fill="x", padx=8, pady=4)
        ttk.Label(sel_frame, text="Detected tables:").pack(side="left")
        self.table_combo = ttk.Combobox(sel_frame, state="readonly", width=50)
        self.table_combo.pack(side="left", padx=4)
        self.table_combo.bind("<<ComboboxSelected>>", self._on_table_selected)

        # -- Paned: left = preview, right = column config --
        pane = ttk.PanedWindow(self, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=8, pady=4)

        # Table preview
        preview_frame = ttk.LabelFrame(pane, text="Table Preview")
        self.preview_tree = ttk.Treeview(preview_frame, show="headings")
        vsb = ttk.Scrollbar(preview_frame, orient="vertical",
                            command=self.preview_tree.yview)
        hsb = ttk.Scrollbar(preview_frame, orient="horizontal",
                            command=self.preview_tree.xview)
        self.preview_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.preview_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        preview_frame.columnconfigure(0, weight=1)
        preview_frame.rowconfigure(0, weight=1)
        pane.add(preview_frame, weight=3)

        # Column config
        col_frame = ttk.LabelFrame(pane, text="Columns")
        self.col_canvas = tk.Canvas(col_frame, width=260)
        col_scroll = ttk.Scrollbar(col_frame, orient="vertical",
                                   command=self.col_canvas.yview)
        self.col_inner = ttk.Frame(self.col_canvas)
        self.col_inner.bind("<Configure>",
                            lambda e: self.col_canvas.configure(
                                scrollregion=self.col_canvas.bbox("all")))
        self.col_canvas.create_window((0, 0), window=self.col_inner, anchor="nw")
        self.col_canvas.configure(yscrollcommand=col_scroll.set)
        self.col_canvas.pack(side="left", fill="both", expand=True)
        col_scroll.pack(side="right", fill="y")
        pane.add(col_frame, weight=1)

        # -- Save / Load buttons --
        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill="x", padx=8, pady=(4, 8))
        ttk.Button(btn_frame, text="Save Model...", command=self._on_save).pack(
            side="left", padx=(0, 4))
        ttk.Button(btn_frame, text="Load Model...", command=self._on_load).pack(
            side="left")

    # -- Actions --

    def _on_fetch(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("Input needed", "Please enter a URL.")
            return
        self.fetch_btn.configure(state="disabled")
        self.status_var.set("Fetching...")
        threading.Thread(target=self._fetch_worker, args=(url,), daemon=True).start()

    def _fetch_worker(self, url: str):
        try:
            html = fetch_html(url)
            tables = detect_tables(html)
            self.after(0, self._fetch_done, tables, None)
        except Exception as e:
            self.after(0, self._fetch_done, [], str(e))

    def _fetch_done(self, tables: list[DetectedTable], error: str | None):
        self.fetch_btn.configure(state="normal")
        if error:
            self.status_var.set(f"Error: {error}")
            messagebox.showerror("Fetch failed", error)
            return
        self.detected_tables = tables
        if not tables:
            self.status_var.set("No tables found on this page.")
            self.table_combo.set("")
            self.table_combo["values"] = []
            self._clear_preview()
            return
        self.status_var.set(f"Found {len(tables)} table(s).")
        self.table_combo["values"] = [t.summary for t in tables]
        self.table_combo.current(0)
        self._on_table_selected(None)

    def _on_table_selected(self, _event):
        idx = self.table_combo.current()
        if idx < 0 or idx >= len(self.detected_tables):
            return
        self.selected_table = self.detected_tables[idx]
        self._show_preview(self.selected_table)
        self._show_columns(self.selected_table)

    def _clear_preview(self):
        self.preview_tree.delete(*self.preview_tree.get_children())
        self.preview_tree["columns"] = []
        for w in self.col_inner.winfo_children():
            w.destroy()
        self.column_vars.clear()
        self.selected_table = None

    def _show_preview(self, table: DetectedTable):
        self.preview_tree.delete(*self.preview_tree.get_children())
        col_count = table.column_count
        col_ids = [f"c{i}" for i in range(col_count)]
        self.preview_tree["columns"] = col_ids

        for i, cid in enumerate(col_ids):
            header = table.headers[i] if i < len(table.headers) else f"Col {i}"
            self.preview_tree.heading(cid, text=header)
            self.preview_tree.column(cid, width=120, minwidth=60)

        # Show up to 100 rows for preview
        for row in table.rows[:100]:
            padded = row + [""] * (col_count - len(row))
            self.preview_tree.insert("", "end", values=padded[:col_count])

    def _show_columns(self, table: DetectedTable):
        for w in self.col_inner.winfo_children():
            w.destroy()
        self.column_vars.clear()

        col_count = table.column_count
        for i in range(col_count):
            header = table.headers[i] if i < len(table.headers) else f"Col {i}"
            frame = ttk.Frame(self.col_inner)
            frame.pack(fill="x", pady=2, padx=4)

            sel_var = tk.BooleanVar(value=True)
            label_var = tk.StringVar(value=header)
            self.column_vars.append((sel_var, label_var))

            ttk.Checkbutton(frame, variable=sel_var).pack(side="left")
            ttk.Label(frame, text=f"{header}  ->").pack(side="left", padx=(0, 4))
            ttk.Entry(frame, textvariable=label_var, width=18).pack(
                side="left", fill="x", expand=True)

    def _build_model(self) -> ExtractionModel | None:
        if not self.selected_table:
            messagebox.showwarning("No table", "Fetch a page and select a table first.")
            return None
        selected = []
        labels = []
        for i, (sel_var, label_var) in enumerate(self.column_vars):
            if sel_var.get():
                selected.append(i)
                lab = label_var.get().strip()
                labels.append(lab if lab else f"Col {i}")
        if not selected:
            messagebox.showwarning("No columns", "Select at least one column.")
            return None
        return ExtractionModel(
            name="",
            selected_columns=selected,
            output_labels=labels,
            table_selector_hint=self.selected_table.selector_hint,
            original_headers=self.selected_table.headers,
            original_column_count=self.selected_table.column_count,
        )

    def _on_save(self):
        model = self._build_model()
        if not model:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            title="Save Extraction Model",
        )
        if not path:
            return
        try:
            model.name = path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
            model.save(path)
            self.status_var.set(f"Model saved to {path}")
        except Exception as e:
            messagebox.showerror("Save failed", str(e))

    def _on_load(self):
        path = filedialog.askopenfilename(
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            title="Load Extraction Model",
        )
        if not path:
            return
        try:
            model = ExtractionModel.load(path)
            self._apply_loaded_model(model)
            self.status_var.set(f"Model loaded: {model.name}")
        except Exception as e:
            messagebox.showerror("Load failed", str(e))

    def _apply_loaded_model(self, model: ExtractionModel):
        """Update column checkboxes to reflect a loaded model."""
        # If we have a table loaded, update the checkboxes
        if self.selected_table and self.column_vars:
            for i, (sel_var, label_var) in enumerate(self.column_vars):
                if i in model.selected_columns:
                    sel_var.set(True)
                    idx_in_model = model.selected_columns.index(i)
                    if idx_in_model < len(model.output_labels):
                        label_var.set(model.output_labels[idx_in_model])
                else:
                    sel_var.set(False)


class ExtractTab(ttk.Frame):
    """Tab for loading a model, entering URLs, running extraction, exporting CSV."""

    def __init__(self, parent):
        super().__init__(parent)
        self.model: ExtractionModel | None = None
        self.result_rows: list[list[str]] = []
        self._build_ui()

    def _build_ui(self):
        # -- Model load row --
        model_frame = ttk.Frame(self)
        model_frame.pack(fill="x", padx=8, pady=(8, 4))
        ttk.Label(model_frame, text="Model:").pack(side="left")
        self.model_label = ttk.Label(model_frame, text="(none loaded)",
                                     foreground="gray")
        self.model_label.pack(side="left", padx=4)
        ttk.Button(model_frame, text="Load Model...",
                    command=self._on_load_model).pack(side="right")

        # -- URL input --
        ttk.Label(self, text="Target URLs (one per line):").pack(
            anchor="w", padx=8, pady=(4, 0))
        self.url_text = scrolledtext.ScrolledText(self, height=6, width=80)
        self.url_text.pack(fill="x", padx=8, pady=4)

        # -- Controls row --
        ctrl_frame = ttk.Frame(self)
        ctrl_frame.pack(fill="x", padx=8, pady=4)
        self.start_btn = ttk.Button(ctrl_frame, text="Start Extraction",
                                     command=self._on_start)
        self.start_btn.pack(side="left")
        self.export_btn = ttk.Button(ctrl_frame, text="Export CSV...",
                                      command=self._on_export, state="disabled")
        self.export_btn.pack(side="left", padx=8)
        self.progress_var = tk.StringVar(value="")
        ttk.Label(ctrl_frame, textvariable=self.progress_var).pack(side="left", padx=8)

        # -- Progress bar --
        self.progress_bar = ttk.Progressbar(self, mode="determinate")
        self.progress_bar.pack(fill="x", padx=8, pady=(0, 4))

        # -- Results preview --
        result_frame = ttk.LabelFrame(self, text="Results Preview")
        result_frame.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        self.result_tree = ttk.Treeview(result_frame, show="headings")
        vsb = ttk.Scrollbar(result_frame, orient="vertical",
                            command=self.result_tree.yview)
        hsb = ttk.Scrollbar(result_frame, orient="horizontal",
                            command=self.result_tree.xview)
        self.result_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.result_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        result_frame.columnconfigure(0, weight=1)
        result_frame.rowconfigure(0, weight=1)

        # -- Log area --
        ttk.Label(self, text="Log:").pack(anchor="w", padx=8)
        self.log_text = scrolledtext.ScrolledText(self, height=5, width=80,
                                                   state="disabled")
        self.log_text.pack(fill="x", padx=8, pady=(0, 8))

    def _log(self, msg: str):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", msg + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _on_load_model(self):
        path = filedialog.askopenfilename(
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            title="Load Extraction Model",
        )
        if not path:
            return
        try:
            self.model = ExtractionModel.load(path)
            name = self.model.name or path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
            self.model_label.configure(
                text=f"{name}  ({len(self.model.selected_columns)} columns)",
                foreground="black")
            self._log(f"Loaded model: {name}")
        except Exception as e:
            messagebox.showerror("Load failed", str(e))

    def _get_urls(self) -> list[str]:
        raw = self.url_text.get("1.0", "end").strip()
        urls = [line.strip() for line in raw.splitlines() if line.strip()]
        return urls

    def _on_start(self):
        if not self.model:
            messagebox.showwarning("No model", "Load an extraction model first.")
            return
        urls = self._get_urls()
        if not urls:
            messagebox.showwarning("No URLs", "Enter at least one target URL.")
            return

        self.start_btn.configure(state="disabled")
        self.export_btn.configure(state="disabled")
        self.result_rows.clear()
        self.progress_bar["maximum"] = len(urls)
        self.progress_bar["value"] = 0

        threading.Thread(target=self._extract_worker, args=(urls, self.model),
                         daemon=True).start()

    def _extract_worker(self, urls: list[str], model: ExtractionModel):
        def progress(current, total, url):
            self.after(0, self._update_progress, current, total, url)

        rows, errors = extract_from_urls(urls, model, progress_cb=progress)
        self.after(0, self._extract_done, rows, errors)

    def _update_progress(self, current: int, total: int, url: str):
        self.progress_bar["value"] = current
        self.progress_var.set(f"{current}/{total}: {url}")

    def _extract_done(self, rows: list[list[str]], errors: list[str]):
        self.start_btn.configure(state="normal")
        self.result_rows = rows
        self.progress_bar["value"] = self.progress_bar["maximum"]

        for err in errors:
            self._log(f"ERROR: {err}")

        self._log(f"Extraction complete: {len(rows)} rows extracted, "
                   f"{len(errors)} error(s).")

        self._show_results(rows)

        if rows:
            self.export_btn.configure(state="normal")

    def _show_results(self, rows: list[list[str]]):
        self.result_tree.delete(*self.result_tree.get_children())
        if not self.model or not rows:
            self.result_tree["columns"] = []
            return

        labels = self.model.output_labels
        col_ids = [f"c{i}" for i in range(len(labels))]
        self.result_tree["columns"] = col_ids
        for i, cid in enumerate(col_ids):
            self.result_tree.heading(cid, text=labels[i])
            self.result_tree.column(cid, width=140, minwidth=60)

        for row in rows[:500]:  # cap preview at 500 rows
            self.result_tree.insert("", "end", values=row)

        if len(rows) > 500:
            self._log("(Preview limited to 500 rows; CSV export includes all rows.)")

    def _on_export(self):
        if not self.model or not self.result_rows:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            title="Export CSV",
        )
        if not path:
            return
        try:
            save_csv(path, self.model.output_labels, self.result_rows)
            self._log(f"CSV exported to {path}")
        except Exception as e:
            messagebox.showerror("Export failed", str(e))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Anthropic Generated Scraper")
        self.geometry("960x700")
        self.minsize(700, 500)

        self._build_identity_header()

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=4, pady=4)

        notebook.add(ModelTab(notebook), text="  Model Creation  ")
        notebook.add(ExtractTab(notebook), text="  Extraction  ")

    def _build_identity_header(self):
        header = tk.Frame(self, bg="#c65f2b", height=42)
        header.pack(fill="x")
        icon = tk.Canvas(header, width=28, height=28, bg="#c65f2b", highlightthickness=0)
        icon.create_oval(4, 4, 24, 24, fill="#f59e0b", outline="#ffffff", width=2)
        icon.pack(side="left", padx=(10, 8), pady=7)
        tk.Label(
            header,
            text="Anthropic Generated Scraper",
            bg="#c65f2b",
            fg="#ffffff",
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left", pady=8)


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
