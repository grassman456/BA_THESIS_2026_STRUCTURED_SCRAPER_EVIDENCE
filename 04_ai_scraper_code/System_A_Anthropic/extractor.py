"""
Core extraction logic: fetch HTML, detect tables, save/load models, apply extraction.
Separated from GUI to keep concerns distinct.
"""

import csv
import io
import json
import re
from dataclasses import dataclass, field, asdict
from typing import Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup, Tag

# Timeout for HTTP requests in seconds
REQUEST_TIMEOUT = 15
USER_AGENT = "TableExtractor/1.0"


@dataclass
class DetectedTable:
    """A table found on a webpage."""
    index: int
    headers: list[str]
    rows: list[list[str]]
    # CSS selector or structural hint for relocating the table
    selector_hint: str = ""

    @property
    def summary(self) -> str:
        cols = len(self.headers) if self.headers else (len(self.rows[0]) if self.rows else 0)
        return f"Table {self.index}: {len(self.rows)} rows x {cols} cols"

    @property
    def column_count(self) -> int:
        if self.headers:
            return len(self.headers)
        return len(self.rows[0]) if self.rows else 0


@dataclass
class ExtractionModel:
    """Reusable extraction configuration."""
    name: str
    # Which columns to extract (by original index)
    selected_columns: list[int] = field(default_factory=list)
    # User-defined labels for each selected column
    output_labels: list[str] = field(default_factory=list)
    # Hint to identify the right table on target pages
    table_selector_hint: str = ""
    # Original headers for reference / matching
    original_headers: list[str] = field(default_factory=list)
    # Total column count of the original table
    original_column_count: int = 0

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=2, ensure_ascii=False)

    @classmethod
    def load(cls, path: str) -> "ExtractionModel":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls(**data)


def fetch_html(url: str) -> str:
    """Fetch the HTML source of a URL. Raises on failure."""
    headers = {"User-Agent": USER_AGENT}
    resp = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or "utf-8"
    return resp.text


def _clean_text(el: Tag) -> str:
    """Extract visible text from an element, collapsing whitespace."""
    return re.sub(r"\s+", " ", el.get_text(separator=" ", strip=True))


def _build_selector_hint(table: Tag) -> str:
    """Build a rough selector hint from id/class attributes."""
    parts = []
    tid = table.get("id")
    if tid:
        parts.append(f"#{ tid}")
    classes = table.get("class")
    if classes:
        parts.append("." + ".".join(classes))
    return " ".join(parts) if parts else ""


def detect_tables(html: str) -> list[DetectedTable]:
    """Parse HTML and return all detected tables."""
    soup = BeautifulSoup(html, "html.parser")
    tables = soup.find_all("table")
    results = []

    for idx, table in enumerate(tables):
        headers: list[str] = []
        rows: list[list[str]] = []

        # Try to extract headers from <thead> or first <tr> with <th>
        thead = table.find("thead")
        if thead:
            th_row = thead.find("tr")
            if th_row:
                headers = [_clean_text(th) for th in th_row.find_all(["th", "td"])]

        # Extract body rows
        tbody = table.find("tbody") or table
        for tr in tbody.find_all("tr", recursive=False if table.find("tbody") else True):
            cells = tr.find_all(["td", "th"])
            if not cells:
                continue
            row_data = [_clean_text(c) for c in cells]
            # If no headers yet and this row looks like a header (all <th>)
            if not headers and all(c.name == "th" for c in cells):
                headers = row_data
                continue
            rows.append(row_data)

        # Skip empty tables
        if not rows and not headers:
            continue

        results.append(DetectedTable(
            index=idx,
            headers=headers,
            rows=rows,
            selector_hint=_build_selector_hint(table),
        ))

    return results


def _find_best_table(tables: list[DetectedTable], model: ExtractionModel) -> Optional[DetectedTable]:
    """Find the table that best matches the model, or None."""
    if not tables:
        return None

    # Try matching by selector hint first
    if model.table_selector_hint:
        for t in tables:
            if t.selector_hint and t.selector_hint == model.table_selector_hint:
                if t.column_count >= model.original_column_count:
                    return t

    # Try matching by header similarity
    if model.original_headers:
        best, best_score = None, 0
        for t in tables:
            if t.column_count < model.original_column_count:
                continue
            overlap = len(set(model.original_headers) & set(t.headers))
            if overlap > best_score:
                best, best_score = t, overlap
        if best and best_score >= len(model.original_headers) // 2:
            return best

    # Fallback: pick first table with enough columns
    for t in tables:
        if t.column_count >= model.original_column_count:
            return t

    return tables[0] if tables else None


def apply_model(html: str, model: ExtractionModel) -> list[list[str]]:
    """
    Apply an extraction model to HTML content.
    Returns list of rows (each row is a list of extracted cell values).
    Raises ValueError on mismatch.
    """
    tables = detect_tables(html)
    if not tables:
        raise ValueError("No tables found on the page.")

    table = _find_best_table(tables, model)
    if table is None:
        raise ValueError("No matching table found for this model.")

    extracted = []
    for row in table.rows:
        extracted_row = []
        for col_idx in model.selected_columns:
            if col_idx < len(row):
                extracted_row.append(row[col_idx])
            else:
                extracted_row.append("")  # column missing in this row
        extracted.append(extracted_row)

    return extracted


def extract_from_urls(urls: list[str], model: ExtractionModel,
                      progress_cb=None) -> tuple[list[list[str]], list[str]]:
    """
    Apply model to multiple URLs.
    Returns (all_rows, errors) where errors is a list of error messages.
    progress_cb(current, total, url) is called for each URL if provided.
    """
    all_rows: list[list[str]] = []
    errors: list[str] = []

    for i, url in enumerate(urls):
        if progress_cb:
            progress_cb(i, len(urls), url)
        try:
            html = fetch_html(url)
            rows = apply_model(html, model)
            all_rows.extend(rows)
        except Exception as e:
            errors.append(f"{url}: {e}")

    if progress_cb:
        progress_cb(len(urls), len(urls), "Done")

    return all_rows, errors


def rows_to_csv(headers: list[str], rows: list[list[str]]) -> str:
    """Convert rows to a CSV string."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows(rows)
    return output.getvalue()


def save_csv(path: str, headers: list[str], rows: list[list[str]]) -> None:
    """Write rows to a CSV file with UTF-8 encoding."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)
