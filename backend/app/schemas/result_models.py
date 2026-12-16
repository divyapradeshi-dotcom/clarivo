from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ColumnDataType = Literal[
    "numeric",
    "date",
    "datetime",
    "time",
    "boolean",
    "text",
    "json",
    "binary",
    "null",
]

ChartType = Literal["kpi", "line", "bar", "table"]


class FormattedColumn(BaseModel):
    """Column name and inferred JSON-safe data type."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1)
    data_type: ColumnDataType


class FormattedResult(BaseModel):
    """Structured JSON-safe tabular result produced from SQLExecutionResult."""

    model_config = ConfigDict(extra="forbid")

    columns: list[FormattedColumn] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = Field(..., ge=0)
    truncated: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class KPIData(BaseModel):
    """Single-value KPI visualization payload."""

    model_config = ConfigDict(extra="forbid")

    label: str = Field(..., min_length=1)
    value: int | float | None = None
    unit: str | None = None


class VisualizationConfig(BaseModel):
    """Generic frontend-agnostic visualization configuration."""

    model_config = ConfigDict(extra="forbid")

    chart_type: ChartType
    title: str = Field(..., min_length=1)
    x_field: str | None = None
    y_fields: list[str] = Field(default_factory=list)
    series: list[dict[str, Any]] = Field(default_factory=list)
    kpi: KPIData | None = None


class LLMSummaryOutput(BaseModel):
    """Structured LLM output for multi-row natural-language summarization."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(..., min_length=1)
    key_findings: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


class ResultSummary(BaseModel):
    """Natural-language summary with source attribution and applied assumptions."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(..., min_length=1)
    assumptions: list[str] = Field(default_factory=list)
    source: Literal["gemini", "deterministic"] = "deterministic"
