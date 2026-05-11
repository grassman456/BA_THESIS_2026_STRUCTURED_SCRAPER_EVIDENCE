from __future__ import annotations

import csv
import json
import re
from collections import OrderedDict
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, Tag

from .models import ColumnMapping, ExtractionModel, TableData

USER_AGENT = "StaticHtmlTableExtractor/1.0"


class TableExtractorError(Exception):
    """Base application error."""


class ModelMismatchError(TableExtractorError):
    """Raised when the saved model cannot be matched to a page."""


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def normalize_header(value: str) -> str:
    return normalize_text(value).lower()


def validate_url(url: str) -> str:
    cleaned_url = url.strip()
    parsed = urlparse(cleaned_url)

    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise TableExtractorError("Please enter a valid http or https URL.")

    return cleaned_url


def parse_url_list(raw_text: str) -> list[str]:
    return [line.strip() for line in raw_text.splitlines() if line.strip()]


def fetch_html(url: str, timeout: int = 15) -> str:
    validated_url = validate_url(url)

    try:
        response = requests.get(
            validated_url,
            timeout=timeout,
            headers={"User-Agent": USER_AGENT},
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise TableExtractorError(f"Could not fetch {validated_url}: {exc}") from exc

    return response.text


def parse_tables_from_html(html: str) -> list[TableData]:
    soup = BeautifulSoup(html, "html.parser")
    top_level_tables = [
        table for table in soup.find_all("table") if table.find_parent("table") is None
    ]

    parsed_tables: list[TableData] = []
    for table_index, table_tag in enumerate(top_level_tables):
        table_data = _parse_single_table(table_tag, table_index)
        if table_data is not None:
            parsed_tables.append(table_data)

    return parsed_tables


def _parse_single_table(table_tag: Tag, table_index: int) -> TableData | None:
    row_entries: list[dict[str, object]] = []

    for row in table_tag.find_all("tr"):
        if row.find_parent("table") is not table_tag:
            continue

        cells = row.find_all(["th", "td"], recursive=False)
        if not cells:
            continue

        texts = [normalize_text(cell.get_text(" ", strip=True)) for cell in cells]
        if not any(texts):
            continue

        row_entries.append(
            {
                "cells": texts,
                "has_th": any(cell.name == "th" for cell in cells),
            }
        )

    if not row_entries:
        return None

    header_row_index = next(
        (
            index
            for index, row_entry in enumerate(row_entries)
            if bool(row_entry["has_th"])
        ),
        None,
    )

    has_inferred_headers = header_row_index is None
    if has_inferred_headers:
        headers = list(row_entries[0]["cells"])
        data_rows = [list(entry["cells"]) for entry in row_entries[1:]]
    else:
        headers = list(row_entries[header_row_index]["cells"])
        data_rows = [
            list(entry["cells"])
            for index, entry in enumerate(row_entries)
            if index != header_row_index
        ]

    column_count = max(
        [len(headers)] + [len(row) for row in data_rows],
        default=0,
    )
    headers = _pad_headers(headers, column_count)
    padded_rows = [_pad_row(row, column_count) for row in data_rows]

    return TableData(
        headers=headers,
        rows=padded_rows,
        table_index=table_index,
        summary=(
            f"Table {table_index + 1} | {column_count} columns | "
            f"{len(padded_rows)} rows"
        ),
        has_inferred_headers=has_inferred_headers,
    )


def _pad_headers(headers: list[str], column_count: int) -> list[str]:
    padded_headers: list[str] = []

    for index in range(column_count):
        header = headers[index] if index < len(headers) else ""
        padded_headers.append(header or f"Column {index + 1}")

    return padded_headers


def _pad_row(row: list[str], column_count: int) -> list[str]:
    return row + [""] * (column_count - len(row))


def build_extraction_model(
    sample_url: str,
    table_data: TableData,
    selected_columns: Iterable[ColumnMapping],
) -> ExtractionModel:
    mappings = list(selected_columns)
    if not mappings:
        raise TableExtractorError("Select at least one column before saving a model.")

    return ExtractionModel(
        sample_url=sample_url,
        sample_table_index=table_data.table_index,
        header_signature=[normalize_header(header) for header in table_data.headers],
        column_count=len(table_data.headers),
        has_inferred_headers=table_data.has_inferred_headers,
        selected_columns=mappings,
    )


def save_model(model: ExtractionModel, path: str) -> None:
    model_path = Path(path)
    try:
        model_path.parent.mkdir(parents=True, exist_ok=True)
        model_path.write_text(json.dumps(model.to_dict(), indent=2), encoding="utf-8")
    except OSError as exc:
        raise TableExtractorError(f"Could not save model to {model_path}: {exc}") from exc


def load_model(path: str) -> ExtractionModel:
    model_path = Path(path)

    try:
        raw_data = json.loads(model_path.read_text(encoding="utf-8"))
        return ExtractionModel.from_dict(raw_data)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise TableExtractorError(f"Could not load model from {model_path}: {exc}") from exc


def choose_best_table(
    tables: list[TableData],
    model: ExtractionModel,
) -> TableData:
    if not tables:
        raise ModelMismatchError("No tables were detected on the target page.")

    required_columns = max(
        (mapping.source_index for mapping in model.selected_columns),
        default=-1,
    ) + 1
    model_headers = set(model.header_signature)

    scored_candidates: list[tuple[int, int, int, TableData]] = []
    for table in tables:
        if len(table.headers) < required_columns:
            continue

        table_headers = {normalize_header(header) for header in table.headers}
        overlap_count = len(model_headers & table_headers)
        if overlap_count <= 0:
            continue

        scored_candidates.append(
            (
                overlap_count,
                -abs(len(table.headers) - model.column_count),
                -abs(table.table_index - model.sample_table_index),
                table,
            )
        )

    if scored_candidates:
        return max(scored_candidates, key=lambda item: item[:3])[3]

    if model.has_inferred_headers:
        fallback_tables = [
            table
            for table in tables
            if len(table.headers) == model.column_count
            and len(table.headers) >= required_columns
        ]
        if fallback_tables:
            fallback_tables.sort(
                key=lambda table: (
                    table.table_index != model.sample_table_index,
                    abs(table.table_index - model.sample_table_index),
                )
            )
            return fallback_tables[0]

    raise ModelMismatchError(
        "Could not find a table that matches the saved extraction model."
    )


def extract_rows(table: TableData, model: ExtractionModel) -> list[OrderedDict[str, str]]:
    extracted_rows: list[OrderedDict[str, str]] = []

    for row in table.rows:
        extracted_row = OrderedDict()
        for mapping in model.selected_columns:
            extracted_row[mapping.output_label] = row[mapping.source_index]
        extracted_rows.append(extracted_row)

    return extracted_rows


def extract_from_url(url: str, model: ExtractionModel) -> list[OrderedDict[str, str]]:
    html = fetch_html(url)
    tables = parse_tables_from_html(html)
    matching_table = choose_best_table(tables, model)
    return extract_rows(matching_table, model)


def export_rows_to_csv(
    rows: list[OrderedDict[str, str]],
    fieldnames: list[str],
    path: str,
) -> None:
    if not rows:
        raise TableExtractorError("There are no extracted rows to export.")

    csv_path = Path(path)
    try:
        csv_path.parent.mkdir(parents=True, exist_ok=True)

        with csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    except OSError as exc:
        raise TableExtractorError(f"Could not export CSV to {csv_path}: {exc}") from exc
