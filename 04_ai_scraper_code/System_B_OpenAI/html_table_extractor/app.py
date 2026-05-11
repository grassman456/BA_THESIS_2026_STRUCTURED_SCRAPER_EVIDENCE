from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from .core import (
    ModelMismatchError,
    TableExtractorError,
    build_extraction_model,
    export_rows_to_csv,
    extract_from_url,
    fetch_html,
    load_model,
    normalize_header,
    parse_tables_from_html,
    parse_url_list,
    save_model,
    validate_url,
)
from .models import ColumnMapping, ExtractionModel, TableData


class TableExtractorApp:
    def __init__(self, root: tk.Tk | None = None) -> None:
        self.root = root or tk.Tk()
        self.root.title("OpenAI Generated Scraper")
        self.root.geometry("1200x780")
        self.root.minsize(980, 700)

        self.event_queue: queue.Queue[dict[str, object]] = queue.Queue()
        self.worker_thread: threading.Thread | None = None

        self.current_tables: list[TableData] = []
        self.current_table: TableData | None = None
        self.current_model: ExtractionModel | None = None
        self.current_sample_url: str | None = None
        self.extracted_rows: list[dict[str, str]] = []
        self.mapping_controls: list[dict[str, object]] = []

        self.sample_url_var = tk.StringVar()
        self.builder_status_var = tk.StringVar(value="Load a sample page to begin.")
        self.runner_status_var = tk.StringVar(value="Load a model and add URLs.")
        self.loaded_model_var = tk.StringVar(value="No model loaded.")
        self.results_summary_var = tk.StringVar(value="No extraction results yet.")

        self._build_ui()
        self.root.after(100, self._process_events)

    def run(self) -> None:
        self.root.mainloop()

    def _build_ui(self) -> None:
        self._build_identity_header()

        container = ttk.Frame(self.root, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        notebook = ttk.Notebook(container)
        notebook.pack(fill=tk.BOTH, expand=True)

        self.builder_tab = ttk.Frame(notebook, padding=10)
        self.runner_tab = ttk.Frame(notebook, padding=10)

        notebook.add(self.builder_tab, text="Model Builder")
        notebook.add(self.runner_tab, text="Extraction Runner")

        self._build_builder_tab()
        self._build_runner_tab()

    def _build_identity_header(self) -> None:
        header = tk.Frame(self.root, bg="#111111", height=44)
        header.pack(fill=tk.X)
        icon = tk.Canvas(header, width=28, height=28, bg="#111111", highlightthickness=0)
        icon.create_rectangle(4, 4, 24, 24, fill="#ffffff", outline="#ffffff")
        icon.create_rectangle(9, 9, 19, 19, fill="#111111", outline="#111111")
        icon.pack(side=tk.LEFT, padx=(12, 8), pady=8)
        tk.Label(
            header,
            text="OpenAI Generated Scraper",
            bg="#111111",
            fg="#ffffff",
            font=("Segoe UI", 12, "bold"),
        ).pack(side=tk.LEFT, pady=9)

    def _build_builder_tab(self) -> None:
        controls = ttk.Frame(self.builder_tab)
        controls.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(controls, text="Sample URL:").grid(row=0, column=0, sticky="w")
        ttk.Entry(
            controls,
            textvariable=self.sample_url_var,
            width=80,
        ).grid(row=0, column=1, sticky="ew", padx=(8, 8))

        self.fetch_button = ttk.Button(
            controls,
            text="Load Sample Page",
            command=self._load_sample_page,
        )
        self.fetch_button.grid(row=0, column=2, padx=(0, 8))

        self.builder_load_model_button = ttk.Button(
            controls,
            text="Load Model",
            command=self._load_model_from_dialog,
        )
        self.builder_load_model_button.grid(row=0, column=3, padx=(0, 8))

        self.save_model_button = ttk.Button(
            controls,
            text="Save Model",
            command=self._save_model_from_builder,
        )
        self.save_model_button.grid(row=0, column=4)
        controls.columnconfigure(1, weight=1)

        status_frame = ttk.Frame(self.builder_tab)
        status_frame.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(
            status_frame,
            textvariable=self.builder_status_var,
            foreground="#1f4b7a",
        ).pack(anchor="w")
        ttk.Label(status_frame, textvariable=self.loaded_model_var).pack(anchor="w")

        builder_pane = ttk.Panedwindow(self.builder_tab, orient=tk.HORIZONTAL)
        builder_pane.pack(fill=tk.BOTH, expand=True)

        table_list_frame = ttk.LabelFrame(builder_pane, text="Detected Tables", padding=8)
        preview_and_mapping = ttk.Frame(builder_pane)
        builder_pane.add(table_list_frame, weight=1)
        builder_pane.add(preview_and_mapping, weight=3)

        self.table_listbox = tk.Listbox(table_list_frame, exportselection=False, height=18)
        table_scrollbar = ttk.Scrollbar(
            table_list_frame,
            orient=tk.VERTICAL,
            command=self.table_listbox.yview,
        )
        self.table_listbox.configure(yscrollcommand=table_scrollbar.set)
        self.table_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        table_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.table_listbox.bind("<<ListboxSelect>>", self._on_table_selection)

        preview_frame = ttk.LabelFrame(preview_and_mapping, text="Table Preview", padding=8)
        preview_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        self.preview_tree = ttk.Treeview(preview_frame, show="headings", height=14)
        preview_x_scroll = ttk.Scrollbar(
            preview_frame,
            orient=tk.HORIZONTAL,
            command=self.preview_tree.xview,
        )
        preview_y_scroll = ttk.Scrollbar(
            preview_frame,
            orient=tk.VERTICAL,
            command=self.preview_tree.yview,
        )
        self.preview_tree.configure(
            xscrollcommand=preview_x_scroll.set,
            yscrollcommand=preview_y_scroll.set,
        )

        self.preview_tree.grid(row=0, column=0, sticky="nsew")
        preview_y_scroll.grid(row=0, column=1, sticky="ns")
        preview_x_scroll.grid(row=1, column=0, sticky="ew")
        preview_frame.columnconfigure(0, weight=1)
        preview_frame.rowconfigure(0, weight=1)

        mapping_frame = ttk.LabelFrame(
            preview_and_mapping,
            text="Column Mapping",
            padding=8,
        )
        mapping_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            mapping_frame,
            text="Select the columns to keep and adjust the output labels.",
        ).pack(anchor="w", pady=(0, 6))

        self.mapping_canvas = tk.Canvas(mapping_frame, highlightthickness=0, height=220)
        mapping_scrollbar = ttk.Scrollbar(
            mapping_frame,
            orient=tk.VERTICAL,
            command=self.mapping_canvas.yview,
        )
        self.mapping_inner = ttk.Frame(self.mapping_canvas)

        self.mapping_inner.bind(
            "<Configure>",
            lambda _event: self.mapping_canvas.configure(
                scrollregion=self.mapping_canvas.bbox("all")
            ),
        )
        self.mapping_canvas_window = self.mapping_canvas.create_window(
            (0, 0),
            window=self.mapping_inner,
            anchor="nw",
        )
        self.mapping_canvas.bind(
            "<Configure>",
            lambda event: self.mapping_canvas.itemconfigure(
                self.mapping_canvas_window,
                width=event.width,
            ),
        )
        self.mapping_canvas.configure(yscrollcommand=mapping_scrollbar.set)
        self.mapping_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        mapping_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._clear_mapping_controls()
        self._show_tree_placeholder(self.preview_tree, "No table selected.")

    def _build_runner_tab(self) -> None:
        model_frame = ttk.Frame(self.runner_tab)
        model_frame.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(model_frame, textvariable=self.loaded_model_var).grid(
            row=0, column=0, sticky="w"
        )
        self.runner_load_model_button = ttk.Button(
            model_frame,
            text="Load Model",
            command=self._load_model_from_dialog,
        )
        self.runner_load_model_button.grid(row=0, column=1, sticky="e")
        model_frame.columnconfigure(0, weight=1)

        url_frame = ttk.LabelFrame(self.runner_tab, text="Target URLs", padding=8)
        url_frame.pack(fill=tk.BOTH, expand=False, pady=(0, 10))

        url_controls = ttk.Frame(url_frame)
        url_controls.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(url_controls, text="Paste one URL per line or import a .txt file.").pack(
            side=tk.LEFT
        )
        self.import_urls_button = ttk.Button(
            url_controls,
            text="Import .txt",
            command=self._import_urls,
        )
        self.import_urls_button.pack(side=tk.RIGHT)

        self.urls_text = scrolledtext.ScrolledText(url_frame, height=8, wrap=tk.WORD)
        self.urls_text.pack(fill=tk.BOTH, expand=True)

        runner_controls = ttk.Frame(self.runner_tab)
        runner_controls.pack(fill=tk.X, pady=(0, 10))

        self.start_button = ttk.Button(
            runner_controls,
            text="Start Extraction",
            command=self._start_extraction,
        )
        self.start_button.grid(row=0, column=0, padx=(0, 8))

        self.export_button = ttk.Button(
            runner_controls,
            text="Export CSV",
            command=self._export_csv,
            state=tk.DISABLED,
        )
        self.export_button.grid(row=0, column=1, padx=(0, 12))

        self.progress_bar = ttk.Progressbar(
            runner_controls,
            orient=tk.HORIZONTAL,
            mode="determinate",
        )
        self.progress_bar.grid(row=0, column=2, sticky="ew")

        ttk.Label(
            runner_controls,
            textvariable=self.runner_status_var,
            foreground="#1f4b7a",
        ).grid(row=0, column=3, sticky="w", padx=(12, 0))
        runner_controls.columnconfigure(2, weight=1)

        ttk.Label(self.runner_tab, textvariable=self.results_summary_var).pack(
            anchor="w",
            pady=(0, 8),
        )

        results_pane = ttk.Panedwindow(self.runner_tab, orient=tk.VERTICAL)
        results_pane.pack(fill=tk.BOTH, expand=True)

        results_frame = ttk.LabelFrame(results_pane, text="Results Preview", padding=8)
        log_frame = ttk.LabelFrame(results_pane, text="Execution Log", padding=8)
        results_pane.add(results_frame, weight=3)
        results_pane.add(log_frame, weight=2)

        self.results_tree = ttk.Treeview(results_frame, show="headings", height=12)
        results_x_scroll = ttk.Scrollbar(
            results_frame,
            orient=tk.HORIZONTAL,
            command=self.results_tree.xview,
        )
        results_y_scroll = ttk.Scrollbar(
            results_frame,
            orient=tk.VERTICAL,
            command=self.results_tree.yview,
        )
        self.results_tree.configure(
            xscrollcommand=results_x_scroll.set,
            yscrollcommand=results_y_scroll.set,
        )

        self.results_tree.grid(row=0, column=0, sticky="nsew")
        results_y_scroll.grid(row=0, column=1, sticky="ns")
        results_x_scroll.grid(row=1, column=0, sticky="ew")
        results_frame.columnconfigure(0, weight=1)
        results_frame.rowconfigure(0, weight=1)

        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            height=10,
            wrap=tk.WORD,
            state=tk.DISABLED,
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

        self._show_tree_placeholder(self.results_tree, "No extraction results yet.")

    def _load_sample_page(self) -> None:
        sample_url = self.sample_url_var.get().strip()
        try:
            validate_url(sample_url)
        except TableExtractorError as exc:
            messagebox.showerror("Invalid URL", str(exc))
            return

        if not self._start_worker():
            return

        self.builder_status_var.set("Loading sample page...")

        def worker() -> None:
            try:
                html = fetch_html(sample_url)
                tables = parse_tables_from_html(html)
                if not tables:
                    raise TableExtractorError(
                        "No top-level HTML tables were detected on the sample page."
                    )

                self.event_queue.put(
                    {
                        "type": "sample_loaded",
                        "sample_url": sample_url,
                        "tables": tables,
                    }
                )
            except Exception as exc:
                self.event_queue.put({"type": "worker_error", "message": str(exc)})

        self.worker_thread = threading.Thread(target=worker, daemon=True)
        self.worker_thread.start()

    def _save_model_from_builder(self) -> None:
        if self.current_table is None or self.current_sample_url is None:
            messagebox.showerror(
                "No Table Selected",
                "Load a sample page and select a table before saving a model.",
            )
            return

        try:
            selected_columns = self._collect_selected_columns()
            model = build_extraction_model(
                self.current_sample_url,
                self.current_table,
                selected_columns,
            )
        except TableExtractorError as exc:
            messagebox.showerror("Model Error", str(exc))
            return

        destination = filedialog.asksaveasfilename(
            title="Save Extraction Model",
            defaultextension=".json",
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")],
        )
        if not destination:
            return

        save_model(model, destination)
        self.current_model = model
        self._refresh_model_status(Path(destination).name)
        self.builder_status_var.set(f"Saved extraction model to {destination}.")
        messagebox.showinfo("Model Saved", f"Model saved to:\n{destination}")

    def _load_model_from_dialog(self) -> None:
        model_path = filedialog.askopenfilename(
            title="Load Extraction Model",
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")],
        )
        if not model_path:
            return

        try:
            self.current_model = load_model(model_path)
        except TableExtractorError as exc:
            messagebox.showerror("Load Failed", str(exc))
            return

        self._refresh_model_status(Path(model_path).name)
        self.runner_status_var.set("Model loaded. Ready to extract.")
        self.builder_status_var.set("Model loaded.")

        if self.current_tables:
            preferred_index = min(
                self.current_model.sample_table_index,
                max(len(self.current_tables) - 1, 0),
            )
            self.table_listbox.selection_clear(0, tk.END)
            self.table_listbox.selection_set(preferred_index)
            self.table_listbox.event_generate("<<ListboxSelect>>")

        messagebox.showinfo("Model Loaded", f"Loaded model from:\n{model_path}")

    def _refresh_model_status(self, source_name: str) -> None:
        if self.current_model is None:
            self.loaded_model_var.set("No model loaded.")
            return

        selected_count = len(self.current_model.selected_columns)
        self.loaded_model_var.set(
            f"Loaded model: {source_name} | {selected_count} mapped columns | "
            f"sample table #{self.current_model.sample_table_index + 1}"
        )

    def _collect_selected_columns(self) -> list[ColumnMapping]:
        selected_columns: list[ColumnMapping] = []
        seen_labels: set[str] = set()

        for mapping_control in self.mapping_controls:
            use_var = mapping_control["use_var"]
            label_var = mapping_control["label_var"]

            if not isinstance(use_var, tk.BooleanVar) or not isinstance(
                label_var, tk.StringVar
            ):
                continue

            if not use_var.get():
                continue

            output_label = label_var.get().strip()
            if not output_label:
                raise TableExtractorError("Selected columns must have an output label.")
            if output_label in seen_labels:
                raise TableExtractorError("Output labels must be unique.")

            seen_labels.add(output_label)
            selected_columns.append(
                ColumnMapping(
                    source_index=int(mapping_control["source_index"]),
                    source_name=str(mapping_control["source_name"]),
                    output_label=output_label,
                )
            )

        if not selected_columns:
            raise TableExtractorError("Select at least one column before saving a model.")

        return selected_columns

    def _on_table_selection(self, _event: tk.Event | None = None) -> None:
        selection = self.table_listbox.curselection()
        if not selection:
            return

        selected_index = selection[0]
        if selected_index >= len(self.current_tables):
            return

        self.current_table = self.current_tables[selected_index]
        self._render_preview(self.current_table)
        self._render_mapping_controls(self.current_table)
        self.builder_status_var.set(
            f"Selected {self.current_table.summary}. Preview shows up to 20 rows."
        )

    def _render_preview(self, table: TableData) -> None:
        self._populate_treeview(
            self.preview_tree,
            table.headers,
            table.rows,
            max_rows=20,
        )

    def _render_mapping_controls(self, table: TableData) -> None:
        self._clear_mapping_controls()

        ttk.Label(self.mapping_inner, text="Use").grid(
            row=0, column=0, sticky="w", padx=(0, 8), pady=(0, 6)
        )
        ttk.Label(self.mapping_inner, text="Source Column").grid(
            row=0, column=1, sticky="w", padx=(0, 8), pady=(0, 6)
        )
        ttk.Label(self.mapping_inner, text="Output Label").grid(
            row=0, column=2, sticky="w", pady=(0, 6)
        )

        model_lookup = self._current_model_lookup_for_table(table)

        for index, header in enumerate(table.headers):
            use_var = tk.BooleanVar(value=model_lookup is None or index in model_lookup)
            label_var = tk.StringVar(
                value=(
                    model_lookup[index].output_label
                    if model_lookup and index in model_lookup
                    else header
                )
            )

            ttk.Checkbutton(self.mapping_inner, variable=use_var).grid(
                row=index + 1,
                column=0,
                sticky="w",
                padx=(0, 8),
                pady=2,
            )
            ttk.Label(
                self.mapping_inner,
                text=f"{index + 1}. {header}",
            ).grid(row=index + 1, column=1, sticky="w", padx=(0, 8), pady=2)
            ttk.Entry(
                self.mapping_inner,
                textvariable=label_var,
                width=32,
            ).grid(row=index + 1, column=2, sticky="ew", pady=2)

            self.mapping_controls.append(
                {
                    "source_index": index,
                    "source_name": header,
                    "use_var": use_var,
                    "label_var": label_var,
                }
            )

        self.mapping_inner.columnconfigure(2, weight=1)

    def _current_model_lookup_for_table(
        self,
        table: TableData,
    ) -> dict[int, ColumnMapping] | None:
        if self.current_model is None:
            return None

        if any(
            mapping.source_index >= len(table.headers)
            for mapping in self.current_model.selected_columns
        ):
            return None

        table_headers = {normalize_header(header) for header in table.headers}
        overlap = len(set(self.current_model.header_signature) & table_headers)
        fallback_match = (
            self.current_model.has_inferred_headers
            and len(table.headers) == self.current_model.column_count
        )

        if overlap <= 0 and not fallback_match:
            return None

        return {
            mapping.source_index: mapping for mapping in self.current_model.selected_columns
        }

    def _clear_mapping_controls(self) -> None:
        self.mapping_controls.clear()
        for child in self.mapping_inner.winfo_children():
            child.destroy()
        ttk.Label(
            self.mapping_inner,
            text="Load a table to configure column mappings.",
        ).grid(row=0, column=0, sticky="w")

    def _start_extraction(self) -> None:
        if self.current_model is None:
            messagebox.showerror(
                "No Model Loaded",
                "Save or load an extraction model before running extraction.",
            )
            return

        urls = parse_url_list(self.urls_text.get("1.0", tk.END))
        if not urls:
            messagebox.showerror(
                "No URLs",
                "Paste one or more target URLs or import a .txt file before starting.",
            )
            return

        if not self._start_worker():
            return

        self.extracted_rows = []
        self.progress_bar.configure(maximum=len(urls), value=0)
        self.export_button.configure(state=tk.DISABLED)
        self.runner_status_var.set("Running extraction...")
        self.results_summary_var.set("Running extraction...")
        self._clear_log()
        self._show_tree_placeholder(self.results_tree, "Extraction is running...")

        model = self.current_model

        def worker() -> None:
            combined_rows: list[dict[str, str]] = []
            for index, url in enumerate(urls, start=1):
                self.event_queue.put(
                    {
                        "type": "extract_log",
                        "message": f"[{index}/{len(urls)}] Processing {url}",
                    }
                )
                try:
                    rows = extract_from_url(url, model)
                    combined_rows.extend(rows)
                    self.event_queue.put(
                        {
                            "type": "extract_log",
                            "message": (
                                f"[{index}/{len(urls)}] Success: extracted "
                                f"{len(rows)} row(s) from {url}"
                            ),
                        }
                    )
                except (TableExtractorError, ModelMismatchError) as exc:
                    self.event_queue.put(
                        {
                            "type": "extract_log",
                            "message": f"[{index}/{len(urls)}] Skipped {url}: {exc}",
                        }
                    )
                except Exception as exc:
                    self.event_queue.put(
                        {
                            "type": "extract_log",
                            "message": f"[{index}/{len(urls)}] Unexpected error for {url}: {exc}",
                        }
                    )
                finally:
                    self.event_queue.put(
                        {
                            "type": "extract_progress",
                            "current": index,
                            "total": len(urls),
                        }
                    )

            self.event_queue.put(
                {
                    "type": "extract_done",
                    "rows": combined_rows,
                    "total": len(urls),
                }
            )

        self.worker_thread = threading.Thread(target=worker, daemon=True)
        self.worker_thread.start()

    def _import_urls(self) -> None:
        import_path = filedialog.askopenfilename(
            title="Import URL List",
            filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")],
        )
        if not import_path:
            return

        try:
            imported_text = Path(import_path).read_text(encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Import Failed", f"Could not read {import_path}: {exc}")
            return

        existing = self.urls_text.get("1.0", tk.END).strip()
        content = imported_text.strip()
        if not content:
            messagebox.showinfo("Import URLs", "The selected file did not contain any URLs.")
            return

        if existing:
            self.urls_text.insert(tk.END, "\n")
        self.urls_text.insert(tk.END, content)
        self.runner_status_var.set(f"Imported URLs from {import_path}.")

    def _export_csv(self) -> None:
        if self.current_model is None:
            messagebox.showerror("No Model Loaded", "Load a model before exporting results.")
            return

        if not self.extracted_rows:
            messagebox.showerror(
                "No Results",
                "Run extraction first so there are rows to export.",
            )
            return

        destination = filedialog.asksaveasfilename(
            title="Export Results To CSV",
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")],
        )
        if not destination:
            return

        try:
            export_rows_to_csv(
                self.extracted_rows,
                [mapping.output_label for mapping in self.current_model.selected_columns],
                destination,
            )
        except TableExtractorError as exc:
            messagebox.showerror("Export Failed", str(exc))
            return

        self.runner_status_var.set(f"Exported CSV to {destination}.")
        messagebox.showinfo("CSV Exported", f"Results exported to:\n{destination}")

    def _start_worker(self) -> bool:
        if self.worker_thread is not None and self.worker_thread.is_alive():
            messagebox.showinfo(
                "Busy",
                "Please wait for the current task to finish before starting another one.",
            )
            return False

        self.fetch_button.configure(state=tk.DISABLED)
        self.builder_load_model_button.configure(state=tk.DISABLED)
        self.runner_load_model_button.configure(state=tk.DISABLED)
        self.save_model_button.configure(state=tk.DISABLED)
        self.start_button.configure(state=tk.DISABLED)
        self.import_urls_button.configure(state=tk.DISABLED)
        return True

    def _finish_worker(self) -> None:
        self.fetch_button.configure(state=tk.NORMAL)
        self.builder_load_model_button.configure(state=tk.NORMAL)
        self.runner_load_model_button.configure(state=tk.NORMAL)
        self.save_model_button.configure(state=tk.NORMAL)
        self.start_button.configure(state=tk.NORMAL)
        self.import_urls_button.configure(state=tk.NORMAL)
        self.worker_thread = None

    def _process_events(self) -> None:
        while True:
            try:
                event = self.event_queue.get_nowait()
            except queue.Empty:
                break

            event_type = event.get("type")

            if event_type == "sample_loaded":
                tables = event["tables"]
                sample_url = event["sample_url"]

                self.current_tables = list(tables) if isinstance(tables, list) else []
                self.current_sample_url = str(sample_url)
                self.current_table = None

                self.table_listbox.delete(0, tk.END)
                for table in self.current_tables:
                    self.table_listbox.insert(tk.END, table.summary)

                preferred_index = 0
                if self.current_model is not None:
                    preferred_index = min(
                        self.current_model.sample_table_index,
                        max(len(self.current_tables) - 1, 0),
                    )

                if self.current_tables:
                    self.table_listbox.selection_set(preferred_index)
                    self.table_listbox.event_generate("<<ListboxSelect>>")

                self.builder_status_var.set(
                    f"Loaded {len(self.current_tables)} table(s) from {sample_url}."
                )
                self._finish_worker()

            elif event_type == "worker_error":
                messagebox.showerror("Operation Failed", str(event["message"]))
                self.builder_status_var.set("Operation failed. Review the error and try again.")
                self.runner_status_var.set("Operation failed.")
                self._finish_worker()

            elif event_type == "extract_log":
                self._append_log(str(event["message"]))

            elif event_type == "extract_progress":
                current = int(event["current"])
                total = int(event["total"])
                self.progress_bar.configure(maximum=total, value=current)
                self.runner_status_var.set(f"Processed {current} of {total} URL(s).")

            elif event_type == "extract_done":
                rows = event["rows"]
                total = int(event["total"])
                self.extracted_rows = list(rows) if isinstance(rows, list) else []
                self._render_results_preview()
                self.results_summary_var.set(
                    f"Completed {total} URL(s). Extracted {len(self.extracted_rows)} row(s)."
                )
                self.runner_status_var.set("Extraction finished.")
                self.export_button.configure(
                    state=tk.NORMAL if self.extracted_rows else tk.DISABLED
                )
                self._finish_worker()

        self.root.after(100, self._process_events)

    def _render_results_preview(self) -> None:
        if self.current_model is None:
            self._show_tree_placeholder(self.results_tree, "No model loaded.")
            return

        if not self.extracted_rows:
            self._show_tree_placeholder(self.results_tree, "No rows extracted.")
            return

        headers = [mapping.output_label for mapping in self.current_model.selected_columns]
        rows = [[row.get(header, "") for header in headers] for row in self.extracted_rows]
        self._populate_treeview(self.results_tree, headers, rows, max_rows=200)

    def _populate_treeview(
        self,
        tree: ttk.Treeview,
        headers: list[str],
        rows: list[list[str]],
        max_rows: int | None = None,
    ) -> None:
        tree.delete(*tree.get_children())
        columns = [f"col_{index}" for index in range(len(headers))]
        tree.configure(columns=columns)

        for column_id, header in zip(columns, headers):
            tree.heading(column_id, text=header)
            tree.column(column_id, width=160, stretch=True, anchor="w")

        displayed_rows = rows[:max_rows] if max_rows is not None else rows
        for row in displayed_rows:
            tree.insert("", tk.END, values=row)

    def _show_tree_placeholder(self, tree: ttk.Treeview, message: str) -> None:
        self._populate_treeview(tree, ["Status"], [[message]], max_rows=1)

    def _append_log(self, message: str) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _clear_log(self) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)


def main() -> None:
    app = TableExtractorApp()
    app.run()
