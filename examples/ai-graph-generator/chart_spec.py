import io
import json
import math
import re
from typing import Literal

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import is_color_like
from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, StrictStr, field_validator, model_validator


ChartType = Literal["bar", "line", "scatter", "pie", "stacked_bar", "area"]


class SeriesSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    values: list[float] = Field(min_length=1)
    color: str | None = None

    @field_validator("values", mode="before")
    @classmethod
    def validate_values(cls, values):
        if not isinstance(values, list):
            raise ValueError("Series values must be a list of numbers")
        normalized = []
        for value in values:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("Series values must be finite numbers, not booleans")
            try:
                numeric_value = float(value)
            except OverflowError as error:
                raise ValueError("Series values must be finite numbers") from error
            if not math.isfinite(numeric_value):
                raise ValueError("Series values must be finite numbers")
            normalized.append(numeric_value)
        return normalized

    @field_validator("color")
    @classmethod
    def validate_color(cls, color):
        if color is not None and not re.fullmatch(r"(?:#[0-9a-fA-F]{6}|[a-zA-Z]{1,25})", color):
            raise ValueError("Color must be a six-digit hex value or an alphabetic name")
        # Matplotlib does not know every color name ("saffron"). Use its default
        # color then, rather than failing the whole chart.
        return color if is_color_like(color) else None


def _number_or_text(label):
    """Turn a quoted number like "150" into 150.0; leave anything else as is."""
    if isinstance(label, str):
        try:
            number = float(label)
        except ValueError:
            return label
        if math.isfinite(number):
            return number
    return label


class ChartSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chart_type: ChartType
    title: str = ""
    x_label: str = ""
    y_label: str = ""
    labels: list[StrictStr | StrictInt | StrictFloat] = Field(min_length=1)
    series: list[SeriesSpec] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_chart_data(self):
        if any(len(series.values) != len(self.labels) for series in self.series):
            raise ValueError("Each series must have the same number of values as labels")

        for label in self.labels:
            if isinstance(label, (int, float)) and not isinstance(label, bool):
                try:
                    is_finite = math.isfinite(float(label))
                except OverflowError:
                    is_finite = False
                if not is_finite:
                    raise ValueError("Labels must contain finite numbers")

        if self.chart_type == "scatter":
            # The model sometimes quotes x values ("150"); accept real numbers.
            self.labels = [_number_or_text(label) for label in self.labels]
        if self.chart_type == "scatter" and any(
            isinstance(label, bool) or not isinstance(label, (int, float))
            for label in self.labels
        ):
            raise ValueError("Scatter chart labels must be numeric x-axis values")

        if self.chart_type == "pie":
            if len(self.series) != 1:
                raise ValueError("Pie charts require exactly one data series")
            values = self.series[0].values
            if any(value < 0 for value in values) or sum(values) <= 0:
                raise ValueError("Pie chart values must be non-negative with a positive sum")

        return self


def parse_chart_spec(raw_response: str) -> ChartSpec:
    """Parse a JSON chart specification, optionally wrapped in a JSON fence."""
    if not isinstance(raw_response, str):
        raise ValueError("Chart specification response must be text")

    content = raw_response.strip()
    if content.startswith("```"):
        match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", content, flags=re.DOTALL | re.IGNORECASE)
        if not match:
            raise ValueError("Response contains an invalid JSON code fence")
        content = match.group(1)

    payload = json.loads(content)
    if not isinstance(payload, dict):
        raise ValueError("Chart specification must be a JSON object")
    return ChartSpec.model_validate(payload)


def _configure_axes(spec: ChartSpec, ax, categorical: bool = True) -> None:
    ax.set_title(spec.title)
    ax.set_xlabel(spec.x_label)
    ax.set_ylabel(spec.y_label)
    if categorical:
        ax.set_xticks(range(len(spec.labels)), [str(label) for label in spec.labels])
    if len(spec.series) > 1 or spec.chart_type in {"line", "scatter", "area", "stacked_bar"}:
        ax.legend()


def render_bar(spec: ChartSpec):
    figure, ax = plt.subplots()
    group_width = 0.8 / len(spec.series)
    for series_index, series in enumerate(spec.series):
        positions = [
            label_index + (series_index - (len(spec.series) - 1) / 2) * group_width
            for label_index in range(len(spec.labels))
        ]
        ax.bar(positions, series.values, width=group_width, color=series.color, label=series.name)
    _configure_axes(spec, ax)
    return figure


def render_stacked_bar(spec: ChartSpec):
    figure, ax = plt.subplots()
    bottoms = [0.0] * len(spec.labels)
    for series in spec.series:
        ax.bar(
            range(len(spec.labels)),
            series.values,
            bottom=bottoms,
            color=series.color,
            label=series.name,
        )
        bottoms = [bottom + value for bottom, value in zip(bottoms, series.values)]
    _configure_axes(spec, ax)
    return figure


def render_line(spec: ChartSpec):
    figure, ax = plt.subplots()
    positions = range(len(spec.labels))
    for series in spec.series:
        ax.plot(positions, series.values, marker="o", color=series.color, label=series.name)
    _configure_axes(spec, ax)
    return figure


def render_area(spec: ChartSpec):
    figure, ax = plt.subplots()
    positions = range(len(spec.labels))
    for series in spec.series:
        ax.fill_between(positions, series.values, alpha=0.4, color=series.color, label=series.name)
    _configure_axes(spec, ax)
    return figure


def render_scatter(spec: ChartSpec):
    figure, ax = plt.subplots()
    for series in spec.series:
        ax.scatter(spec.labels, series.values, color=series.color, label=series.name)
    _configure_axes(spec, ax, categorical=False)
    return figure


def render_pie(spec: ChartSpec):
    figure, ax = plt.subplots()
    series = spec.series[0]
    colors = [series.color] * len(series.values) if series.color else None
    ax.pie(series.values, labels=[str(label) for label in spec.labels], colors=colors, autopct="%1.1f%%")
    ax.set_title(spec.title)
    return figure


def render_chart(spec: ChartSpec) -> bytes:
    """Render a validated specification using only the trusted chart functions."""
    renderers = {
        "bar": render_bar,
        "stacked_bar": render_stacked_bar,
        "line": render_line,
        "area": render_area,
        "scatter": render_scatter,
        "pie": render_pie,
    }
    figure = renderers[spec.chart_type](spec)
    output = io.BytesIO()
    try:
        figure.savefig(output, format="png", bbox_inches="tight", dpi=150)
        return output.getvalue()
    finally:
        plt.close(figure)