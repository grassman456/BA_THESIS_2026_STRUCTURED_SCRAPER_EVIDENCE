from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

MODEL_VERSION = 1


@dataclass(slots=True)
class TableData:
    headers: list[str]
    rows: list[list[str]]
    table_index: int
    summary: str
    has_inferred_headers: bool = False


@dataclass(slots=True)
class ColumnMapping:
    source_index: int
    source_name: str
    output_label: str


@dataclass(slots=True)
class ExtractionModel:
    version: int = MODEL_VERSION
    sample_url: str = ""
    sample_table_index: int = 0
    header_signature: list[str] = field(default_factory=list)
    column_count: int = 0
    has_inferred_headers: bool = False
    selected_columns: list[ColumnMapping] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExtractionModel":
        selected_columns = [
            ColumnMapping(
                source_index=int(item["source_index"]),
                source_name=str(item["source_name"]),
                output_label=str(item["output_label"]),
            )
            for item in data["selected_columns"]
        ]

        return cls(
            version=int(data.get("version", MODEL_VERSION)),
            sample_url=str(data["sample_url"]),
            sample_table_index=int(data["sample_table_index"]),
            header_signature=[str(item) for item in data["header_signature"]],
            column_count=int(data["column_count"]),
            has_inferred_headers=bool(data["has_inferred_headers"]),
            selected_columns=selected_columns,
        )
