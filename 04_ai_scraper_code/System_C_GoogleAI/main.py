import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
from extractor import fetch_tables, ExtractorModel, extract_data_with_model, save_to_csv

class App:
    def __init__(self, root):
        self.root = root
        self.root.title("GoogleAI Generated Scraper")
        self.root.geometry("900x700")
        
        self.model = ExtractorModel()
        self.fetched_tables = []
        self.selected_table_index = -1
        
        self.setup_ui()

    def setup_ui(self):
        self._build_identity_header()

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.tab_model = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_model, text="1. Create Extraction Model")
        self.setup_model_tab()

        self.tab_extract = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_extract, text="2. Run Extraction")
        self.setup_extract_tab()

    def _build_identity_header(self):
        header = tk.Frame(self.root, bg="#ffffff", height=44, highlightbackground="#dddddd", highlightthickness=1)
        header.pack(fill=tk.X)
        icon = tk.Canvas(header, width=32, height=28, bg="#ffffff", highlightthickness=0)
        icon.create_oval(2, 5, 14, 17, fill="#4285f4", outline="#4285f4")
        icon.create_oval(18, 5, 30, 17, fill="#ea4335", outline="#ea4335")
        icon.create_oval(2, 17, 14, 29, fill="#fbbc05", outline="#fbbc05")
        icon.create_oval(18, 17, 30, 29, fill="#34a853", outline="#34a853")
        icon.pack(side=tk.LEFT, padx=(12, 8), pady=7)
        tk.Label(
            header,
            text="GoogleAI Generated Scraper",
            bg="#ffffff",
            fg="#202124",
            font=("Segoe UI", 12, "bold"),
        ).pack(side=tk.LEFT, pady=9)
        
    def setup_model_tab(self):
        frame_input = ttk.Frame(self.tab_model)
        frame_input.pack(fill=tk.X, pady=5)
        ttk.Label(frame_input, text="Sample URL:").pack(side=tk.LEFT, padx=5)
        self.entry_sample_url = ttk.Entry(frame_input, width=70)
        self.entry_sample_url.pack(side=tk.LEFT, padx=5)
        self.btn_fetch = ttk.Button(frame_input, text="Fetch Tables", command=self.fetch_sample)
        self.btn_fetch.pack(side=tk.LEFT, padx=5)

        self.paned_model = ttk.PanedWindow(self.tab_model, orient=tk.HORIZONTAL)
        self.paned_model.pack(fill=tk.BOTH, expand=True, pady=5)
        
        frame_left = ttk.Frame(self.paned_model)
        self.paned_model.add(frame_left, weight=1)
        ttk.Label(frame_left, text="Detected Tables:").pack(anchor=tk.W, padx=5)
        self.list_tables = tk.Listbox(frame_left, height=10, exportselection=False)
        self.list_tables.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.list_tables.bind("<<ListboxSelect>>", self.on_table_selected)

        frame_right = ttk.Frame(self.paned_model)
        self.paned_model.add(frame_right, weight=3)
        ttk.Label(frame_right, text="Table Preview:").pack(anchor=tk.W, padx=5)
        
        self.tree_preview = ttk.Treeview(frame_right, show="headings")
        tree_scroll_y = ttk.Scrollbar(frame_right, orient="vertical", command=self.tree_preview.yview)
        tree_scroll_x = ttk.Scrollbar(frame_right, orient="horizontal", command=self.tree_preview.xview)
        self.tree_preview.configure(yscrollcommand=tree_scroll_y.set, xscrollcommand=tree_scroll_x.set)
        
        tree_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        tree_scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        self.tree_preview.pack(fill=tk.BOTH, expand=True, padx=5)
        
        frame_mapping = ttk.LabelFrame(self.tab_model, text="Column Configuration")
        frame_mapping.pack(fill=tk.X, padx=5, pady=10)
        
        ttk.Label(frame_mapping, text="Enter a label for columns to extract (leave empty to ignore):").pack(anchor=tk.W, padx=5, pady=5)
        
        self.frame_columns = ttk.Frame(frame_mapping)
        self.frame_columns.pack(fill=tk.X, padx=5, pady=5)
        self.col_entries = []

        frame_actions = ttk.Frame(self.tab_model)
        frame_actions.pack(fill=tk.X, pady=10)
        self.btn_save_model = ttk.Button(frame_actions, text="Save Model...", command=self.save_model, state=tk.DISABLED)
        self.btn_save_model.pack(side=tk.RIGHT, padx=10)
        
    def setup_extract_tab(self):
        frame_controls = ttk.Frame(self.tab_extract)
        frame_controls.pack(fill=tk.X, pady=5)
        
        self.btn_load_model = ttk.Button(frame_controls, text="Load Model...", command=self.load_model)
        self.btn_load_model.pack(side=tk.LEFT, padx=5)
        
        self.lbl_loaded_model = ttk.Label(frame_controls, text="No model loaded.")
        self.lbl_loaded_model.pack(side=tk.LEFT, padx=5)

        ttk.Label(self.tab_extract, text="Target URLs (one per line):").pack(anchor=tk.W, padx=5, pady=5)
        
        self.text_urls = tk.Text(self.tab_extract, height=10)
        self.text_urls.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        frame_run = ttk.Frame(self.tab_extract)
        frame_run.pack(fill=tk.X, pady=5)
        self.btn_start = ttk.Button(frame_run, text="Start Extraction", command=self.start_extraction, state=tk.DISABLED)
        self.btn_start.pack(side=tk.LEFT, padx=5)

        ttk.Label(self.tab_extract, text="Log:").pack(anchor=tk.W, padx=5)
        self.text_log = tk.Text(self.tab_extract, height=10, state=tk.DISABLED)
        self.text_log.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        frame_export = ttk.Frame(self.tab_extract)
        frame_export.pack(fill=tk.X, pady=10)
        self.btn_export = ttk.Button(frame_export, text="Export Results to CSV...", command=self.export_csv, state=tk.DISABLED)
        self.btn_export.pack(side=tk.RIGHT, padx=10)
        
        self.extracted_data = []

    def log(self, message):
        self.text_log.config(state=tk.NORMAL)
        self.text_log.insert(tk.END, message + "\n")
        self.text_log.see(tk.END)
        self.text_log.config(state=tk.DISABLED)
        self.root.update()

    def fetch_sample(self):
        url = self.entry_sample_url.get().strip()
        if not url:
            messagebox.showwarning("Warning", "Please enter a URL.")
            return

        self.btn_fetch.config(state=tk.DISABLED, text="Fetching...")
        self.root.update()
        
        def run_fetch():
            try:
                tables = fetch_tables(url)
                self.root.after(0, self.on_fetch_success, tables, url)
            except Exception as e:
                self.root.after(0, self.on_fetch_error, str(e))
                
        threading.Thread(target=run_fetch, daemon=True).start()

    def on_fetch_success(self, tables, url):
        self.btn_fetch.config(state=tk.NORMAL, text="Fetch Tables")
        self.fetched_tables = tables
        self.model.url = url
        
        self.list_tables.delete(0, tk.END)
        for i, table in enumerate(tables):
            row_count = len(table)
            col_count = len(table[0]) if row_count > 0 else 0
            self.list_tables.insert(tk.END, f"Table {i} ({row_count} rows, {col_count} cols)")
            
        if not tables:
            messagebox.showinfo("Info", "No tables found on this page.")
        
        self.clear_preview()

    def on_fetch_error(self, error_msg):
        self.btn_fetch.config(state=tk.NORMAL, text="Fetch Tables")
        messagebox.showerror("Error", f"Failed to fetch tables:\n{error_msg}")
        
    def clear_preview(self):
        self.tree_preview.delete(*self.tree_preview.get_children())
        self.tree_preview["columns"] = []
        for widget in self.frame_columns.winfo_children():
            widget.destroy()
        self.col_entries = []
        self.btn_save_model.config(state=tk.DISABLED)

    def on_table_selected(self, event):
        selection = self.list_tables.curselection()
        if not selection:
            return
            
        self.selected_table_index = selection[0]
        self.model.table_index = self.selected_table_index
        
        table_data = self.fetched_tables[self.selected_table_index]
        self.clear_preview()
        
        if not table_data:
            return
            
        col_count = len(table_data[0]) if table_data else 0
        col_ids = [str(i) for i in range(col_count)]
        self.tree_preview["columns"] = col_ids
        
        dummy_headers = table_data[0] if table_data else []
        for i, col_id in enumerate(col_ids):
            self.tree_preview.heading(col_id, text=f"Col {i}")
            self.tree_preview.column(col_id, width=100, stretch=tk.NO)
            
        for row in table_data[:50]:
            self.tree_preview.insert("", "end", values=row)
            
        for i in range(col_count):
            lbl_text = dummy_headers[i][:20] if i < len(dummy_headers) else f"Col {i}"
            lbl = ttk.Label(self.frame_columns, text=f"Col {i} ({lbl_text}):")
            lbl.grid(row=i//4, column=(i%4)*2, padx=5, pady=2, sticky=tk.E)
            
            entry = ttk.Entry(self.frame_columns, width=15)
            entry.grid(row=i//4, column=(i%4)*2+1, padx=5, pady=2, sticky=tk.W)
            self.col_entries.append((i, entry))
            
        self.btn_save_model.config(state=tk.NORMAL)
        
    def save_model(self):
        self.model.column_mapping = {}
        for col_idx, entry in self.col_entries:
            val = entry.get().strip()
            if val:
                self.model.column_mapping[col_idx] = val
                
        if not self.model.column_mapping:
            messagebox.showwarning("Warning", "Please assign a label to at least one column before saving.")
            return
            
        filepath = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON Files", "*.json")])
        if filepath:
            try:
                self.model.save(filepath)
                messagebox.showinfo("Success", "Model saved successfully!")
                self.load_model_from_file(filepath)
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save model:\n{e}")

    def load_model(self):
        filepath = filedialog.askopenfilename(filetypes=[("JSON Files", "*.json")])
        if filepath:
            self.load_model_from_file(filepath)
            
    def load_model_from_file(self, filepath):
        try:
            self.model.load(filepath)
            self.lbl_loaded_model.config(text=f"Loaded: {filepath}")
            self.btn_start.config(state=tk.NORMAL)
            self.log(f"Loaded model configured to extract {len(self.model.column_mapping)} columns from table at index {self.model.table_index}.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load model:\n{e}")

    def start_extraction(self):
        raw_urls = self.text_urls.get("1.0", tk.END).strip().split('\n')
        urls = [u.strip() for u in raw_urls if u.strip()]
        
        if not urls:
            messagebox.showwarning("Warning", "Please enter at least one URL.")
            return

        self.btn_start.config(state=tk.DISABLED)
        self.btn_export.config(state=tk.DISABLED)
        self.text_log.config(state=tk.NORMAL)
        self.text_log.delete("1.0", tk.END)
        self.text_log.config(state=tk.DISABLED)
        
        self.extracted_data = []
        
        def run():
            self.log(f"Starting extraction for {len(urls)} URLs...")
            for url in urls:
                self.log(f"Extracting {url}...")
                try:
                    results = extract_data_with_model(url, self.model)
                    self.extracted_data.extend(results)
                    self.log(f"  -> Extracted {len(results)} rows.")
                except Exception as e:
                    self.log(f"  -> Error: {str(e)}")
            
            self.log(f"Extraction complete! Total rows extracted: {len(self.extracted_data)}")
            
            self.root.after(0, self.on_extraction_complete)
            
        threading.Thread(target=run, daemon=True).start()
        
    def on_extraction_complete(self):
        self.btn_start.config(state=tk.NORMAL)
        if self.extracted_data:
            self.btn_export.config(state=tk.NORMAL)

    def export_csv(self):
        if not self.extracted_data:
            return
            
        filepath = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV Files", "*.csv")])
        if filepath:
            sorted_indices = sorted(self.model.column_mapping.keys())
            ordered_headers = [self.model.column_mapping[k] for k in sorted_indices]
            
            try:
                save_to_csv(self.extracted_data, filepath, ordered_headers)
                messagebox.showinfo("Success", f"Data exported successfully to {filepath}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to export CSV:\n{e}")

if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()
