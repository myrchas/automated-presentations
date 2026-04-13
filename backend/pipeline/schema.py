from __future__ import annotations

from enum import Enum
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, model_validator


class SlideType(str, Enum):
    executive_summary = "executive_summary"
    chart = "chart"
    table = "table"
    text = "text"
    kpi_grid = "kpi_grid"


class ChartType(str, Enum):
    bar = "bar"
    horizontal_bar = "horizontal_bar"
    line = "line"
    pie = "pie"
    scatter = "scatter"
    area = "area"


class KPI(BaseModel):
    label: str
    value: str
    delta: str | None = None  # e.g. "+12% vs last quarter"


# --- Slide variants ---

class ExecutiveSummarySlide(BaseModel):
    type: Literal[SlideType.executive_summary]
    headline: str = Field(description="One bold sentence, the single most important takeaway")
    bullets: list[str] = Field(min_length=2, max_length=6)


class ChartSlide(BaseModel):
    type: Literal[SlideType.chart]
    title: str
    chart_type: ChartType
    x_column: str = Field(description="Column name from the CSV for the x-axis / categories")
    y_column: str = Field(description="Column name from the CSV for the y-axis / values")
    # Optional: group/color dimension
    hue_column: str | None = None
    # Optional: aggregate function to apply before plotting
    agg_func: Literal["sum", "mean", "count", "max", "min"] = "sum"
    # LLM-written analytical sentence shown below the chart
    insight: str


class TableSlide(BaseModel):
    type: Literal[SlideType.table]
    title: str
    columns: list[str] = Field(description="Column names from the CSV to include")
    max_rows: int = Field(default=10, ge=1, le=30)
    sort_by: str | None = None
    sort_ascending: bool = False
    insight: str | None = None


class TextSlide(BaseModel):
    type: Literal[SlideType.text]
    title: str
    body: str = Field(description="Markdown-like body text, up to ~200 words")


class KPIGridSlide(BaseModel):
    type: Literal[SlideType.kpi_grid]
    title: str
    kpis: list[KPI] = Field(min_length=2, max_length=6)


# The discriminator must be applied to the union type, not the list field.
AnySlide = Annotated[
    Union[
        ExecutiveSummarySlide,
        ChartSlide,
        TableSlide,
        TextSlide,
        KPIGridSlide,
    ],
    Field(discriminator="type"),
]


class ReportPlan(BaseModel):
    title: str = Field(description="Short, specific report title")
    subtitle: str = Field(description="One-liner describing the data source and scope")
    slides: list[AnySlide] = Field(
        min_length=3,
        max_length=15,
        description="Ordered list of slides. Must start with executive_summary.",
    )

    @model_validator(mode="after")
    def first_slide_is_summary(self) -> "ReportPlan":
        if self.slides and self.slides[0].type != SlideType.executive_summary:
            raise ValueError("The first slide must be of type 'executive_summary'.")
        return self
