"""Behaviour tests for examples/ai-graph-generator.

They import the example itself, so they need its requirements
(pip install -r examples/ai-graph-generator/requirements.txt) and are skipped
otherwise, e.g. in CI, which installs only requirements-dev.txt. The check that
the example never executes model output lives in
test_ai_graph_generator_no_exec.py and always runs.
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

for _module in ("pydantic", "matplotlib", "streamlit", "openai", "dotenv"):
    pytest.importorskip(_module)

from pydantic import ValidationError  # noqa: E402


REPO_ROOT = Path(__file__).resolve().parents[1]
GENERATOR_DIR = REPO_ROOT / "examples" / "ai-graph-generator"
sys.path.insert(0, str(GENERATOR_DIR))

import chart
from chart_spec import ChartSpec, parse_chart_spec, render_chart


def _spec(chart_type="bar", **updates):
    data = {
        "chart_type": chart_type,
        "title": "Example chart",
        "x_label": "Category",
        "y_label": "Value",
        "labels": ["A", "B", "C"],
        "series": [
            {"name": "First", "values": [1, 2, 3], "color": "#336699"},
            {"name": "Second", "values": [2, 3, 4], "color": "red"},
        ],
    }
    if chart_type == "pie":
        data["series"] = [{"name": "Share", "values": [3, 2, 1]}]
    if chart_type == "scatter":
        data["labels"] = [1, 2, 3]
    data.update(updates)
    return data


@pytest.mark.parametrize(
    "response",
    [
        'import os; os.system("echo blocked")',
        '__import__("pathlib").Path("blocked").touch()',
        'exec("print(1)")',
        'eval("1 + 1")',
        json.dumps({"__builtins__": {}, **_spec()}),
        json.dumps(_spec(chart_type="invalid")),
        json.dumps(_spec(series=[{"name": "Bad", "values": ["__import__('os')"]}])),
        json.dumps(_spec(series=[{"name": "Bad", "values": [1, 2, 3], "color": "__import__('os')"}])),
    ],
    ids=["os-system", "import", "exec", "eval", "builtins", "chart-type", "values-code", "color-code"],
)
def test_malicious_or_invalid_model_output_is_rejected(response):
    with pytest.raises(ValueError):
        parse_chart_spec(response)


@pytest.mark.parametrize("chart_type", ["bar", "stacked_bar", "line", "area", "scatter", "pie"])
def test_all_chart_types_render_png(chart_type):
    spec = ChartSpec.model_validate(_spec(chart_type))

    image = render_chart(spec)

    assert image.startswith(b"\x89PNG\r\n\x1a\n")


def test_parse_chart_spec_accepts_json_fence():
    raw = json.dumps(_spec())
    assert parse_chart_spec(f"```json\n{raw}\n```").chart_type == "bar"


def test_mismatched_label_and_series_lengths_fail_validation():
    with pytest.raises(ValidationError, match="same number"):
        ChartSpec.model_validate(_spec(series=[{"name": "Short", "values": [1, 2]}]))


@pytest.mark.parametrize(
    "values",
    [[True, 2, 3], [1, float("nan"), 3], [1, float("inf"), 3], ["1", 2, 3], [10**1000, 2, 3]],
)
def test_series_values_must_be_finite_json_numbers(values):
    with pytest.raises(ValidationError):
        ChartSpec.model_validate(_spec(series=[{"name": "Invalid", "values": values}]))


def test_pie_requires_one_nonnegative_positive_sum_series():
    for values in ([1, -1, 2], [0, 0, 0]):
        with pytest.raises(ValidationError):
            ChartSpec.model_validate(_spec(chart_type="pie", series=[{"name": "Share", "values": values}]))
    with pytest.raises(ValidationError, match="exactly one"):
        ChartSpec.model_validate(_spec(chart_type="pie", series=[{"name": "A", "values": [1, 2, 3]}, {"name": "B", "values": [1, 2, 3]}]))


def test_scatter_requires_numeric_x_labels():
    with pytest.raises(ValidationError, match="numeric"):
        ChartSpec.model_validate(_spec(chart_type="scatter", labels=["one", "two", "three"]))


def test_scatter_accepts_quoted_numbers_but_not_other_text():
    spec = ChartSpec.model_validate(_spec(chart_type="scatter", labels=["150", "160.5", "170"]))
    assert spec.labels == [150.0, 160.5, 170.0]
    for bad in (["150", "nan", "170"], ["150", "1e400", "170"], ["150", "abc", "170"]):
        with pytest.raises(ValidationError, match="numeric"):
            ChartSpec.model_validate(_spec(chart_type="scatter", labels=bad))


def test_visualization_agent_rejects_malicious_model_output(monkeypatch):
    malicious_response = 'import os; os.system("echo blocked")'
    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content=malicious_response))]
                )
            )
        )
    )
    monkeypatch.setattr(chart.openai, "OpenAI", lambda **kwargs: fake_client)
    monkeypatch.setattr(chart.st, "error", lambda message: None)

    agent = chart.VisualizationAgent()

    assert agent.generate_visualization("Make a chart") is None
    assert agent.last_generated_spec is None


@pytest.mark.parametrize("chart_type", ["bar", "stacked_bar", "line", "area", "scatter", "pie"])
def test_color_name_matplotlib_does_not_know_falls_back_to_default(chart_type):
    spec = ChartSpec.model_validate(
        _spec(chart_type, series=[{"name": "Share", "values": [3, 2, 1], "color": "saffron"}])
    )

    assert spec.series[0].color is None
    assert render_chart(spec).startswith(b"\x89PNG\r\n\x1a\n")
