"""The AI graph generator must never execute model output (issue #193).

Standard library only, so this runs in CI even without the example's
requirements installed.
"""
import ast
from pathlib import Path

GENERATOR_DIR = Path(__file__).resolve().parents[1] / "examples" / "ai-graph-generator"


def test_ast_contains_no_dynamic_execution_calls():
    forbidden_calls = {"exec", "eval", "compile", "__import__"}
    for path in (GENERATOR_DIR / "chart.py", GENERATOR_DIR / "chart_spec.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            function_name = node.func.id if isinstance(node.func, ast.Name) else None
            if isinstance(node.func, ast.Attribute):
                function_name = node.func.attr
            assert function_name not in forbidden_calls, f"{path.name} calls {function_name}"
