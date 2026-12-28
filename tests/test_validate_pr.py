"""Unit tests for scripts/sarvam_checks.py and scripts/validate_pr.py."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from sarvam_checks import (  # noqa: E402
    is_recipe_directory,
    notebook_cell_sources,
    scan_file_for_client_side_keys,
    scan_text_for_secrets,
)


class TestSecretScanning:
    def test_flags_hardcoded_key(self) -> None:
        # Use a non-Stripe-shaped fake key so GitHub push protection does not block CI tests.
        text = 'SARVAM_API_KEY = "sarvam_fake_key_abcdefghijklmnopqrst"'
        issues = scan_text_for_secrets(text, "app.py")
        assert any(i.check == "secrets" for i in issues)

    def test_ignores_placeholder(self) -> None:
        text = 'SARVAM_API_KEY = "your-sarvam-api-key"'
        issues = scan_text_for_secrets(text, "app.py")
        assert issues == []

    def test_flags_sk_prefix(self) -> None:
        fake_key = "sk_" + ("x" * 24)
        text = f"headers = {{'Authorization': 'Bearer {fake_key}'}}"
        issues = scan_text_for_secrets(text, "app.py")
        assert any(i.check == "secrets" for i in issues)

    def test_finding_never_repeats_the_key_value(self) -> None:
        # The finding is rendered by scripts/pr_comment.py and posted to the PR
        # with `gh pr comment`, so anything in the message becomes public. A
        # contributor can force-push the commit away; the comment stays.
        fake_key = "sk_" + ("z" * 24)
        text = f'SARVAM_API_KEY = "{fake_key}"'
        issues = scan_text_for_secrets(text, "app.py")

        assert issues, "expected the hardcoded key to be flagged"
        for issue in issues:
            assert fake_key not in issue.message
            assert fake_key not in (issue.suggestion or "")

    def test_finding_still_names_the_file(self) -> None:
        # Removing the value must not remove the contributor's ability to find it.
        fake_key = "sk_" + ("y" * 24)
        issues = scan_text_for_secrets(f'SARVAM_API_KEY = "{fake_key}"', "src/app.py")
        assert any("src/app.py" in i.message for i in issues)


class TestRecipeDetection:
    def test_recipe_with_env_example_and_notebook(self, tmp_path: Path) -> None:
        recipe = tmp_path / "examples" / "my-recipe"
        recipe.mkdir(parents=True)
        (recipe / ".env.example").write_text("SARVAM_API_KEY=your-sarvam-api-key\n")
        (recipe / "my_recipe.ipynb").write_text('{"cells": [], "nbformat": 4, "nbformat_minor": 5}\n')
        assert is_recipe_directory(recipe) is True

    def test_app_with_env_example_only(self, tmp_path: Path) -> None:
        app_dir = tmp_path / "examples" / "my-streamlit-app"
        app_dir.mkdir(parents=True)
        (app_dir / ".env.example").write_text("SARVAM_API_KEY=your-sarvam-api-key\n")
        (app_dir / "app.py").write_text("import streamlit as st\n")
        assert is_recipe_directory(app_dir) is False

    def test_legacy_example_with_spaces(self, tmp_path: Path) -> None:
        legacy = tmp_path / "examples" / "Indic Soundbox AI"
        legacy.mkdir(parents=True)
        assert is_recipe_directory(legacy) is False


class TestNotebookCellSources:
    def test_reads_notebook_with_utf8_bom(self, tmp_path: Path) -> None:
        # Some editors save notebooks with a UTF-8 BOM; json.loads on plain
        # utf-8-decoded text chokes on the leading U+FEFF, so this must not
        # silently return [] (which would hide that notebook from every check).
        nb_path = tmp_path / "bom.ipynb"
        content = '{"cells": [{"cell_type": "code", "source": ["model = \\"sarvam-m\\""]}], "nbformat": 4, "nbformat_minor": 5}\n'
        nb_path.write_bytes(b"\xef\xbb\xbf" + content.encode("utf-8"))
        sources = notebook_cell_sources(nb_path)
        assert sources == ['model = "sarvam-m"']


class TestClientSideKeyScan:
    """scan_file_for_client_side_keys: a NEXT_PUBLIC_ Sarvam reference is inlined
    into the browser bundle by Next.js whatever the file, so it is flagged in
    every JS/TS file. process.env.SARVAM_API_KEY is a server read, which is
    correct in a server file, so it is flagged only under "use client"."""

    @staticmethod
    def _write(tmp_path: Path, rel: str, body: str) -> Path:
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
        return path

    def test_flags_next_public_key_without_use_client(self, tmp_path: Path) -> None:
        # The case of the issue: a shared helper with no "use client" directive
        # returned [] before the NEXT_PUBLIC_ check ever ran.
        path = self._write(tmp_path, "config.ts", "export const k = process.env.NEXT_PUBLIC_SARVAM_API_KEY;")
        issues = scan_file_for_client_side_keys(path)
        assert [i.check for i in issues] == ["secrets"]

    @pytest.mark.parametrize("suffix", [".ts", ".tsx", ".js", ".jsx"])
    def test_flags_next_public_sarvam_reference_in_every_js_ts_file(
        self, tmp_path: Path, suffix: str
    ) -> None:
        # Any NEXT_PUBLIC_* name that mentions Sarvam, not only the key.
        path = self._write(tmp_path, f"lib/config{suffix}", "const url = process.env.NEXT_PUBLIC_SARVAM_BASE_URL;")
        assert len(scan_file_for_client_side_keys(path)) == 1

    def test_server_key_without_use_client_is_not_flagged(self, tmp_path: Path) -> None:
        # Reading the server key in a server file is the intended use.
        path = self._write(tmp_path, "api/route.ts", "export const k = process.env.SARVAM_API_KEY;")
        assert scan_file_for_client_side_keys(path) == []

    def test_flags_server_key_under_use_client(self, tmp_path: Path) -> None:
        # The scoping that "use client" still carries.
        path = self._write(tmp_path, "Panel.tsx", '"use client";\nconst k = process.env.SARVAM_API_KEY;')
        assert len(scan_file_for_client_side_keys(path)) == 1

    def test_flags_next_public_key_under_use_client(self, tmp_path: Path) -> None:
        path = self._write(tmp_path, "Panel.tsx", '"use client";\nconst k = process.env.NEXT_PUBLIC_SARVAM_API_KEY;')
        assert len(scan_file_for_client_side_keys(path)) == 1

    def test_ignores_other_next_public_variables(self, tmp_path: Path) -> None:
        # A NEXT_PUBLIC_ variable of another service is not this check's business.
        path = self._write(tmp_path, "config.ts", "const u = process.env.NEXT_PUBLIC_SITE_URL;")
        assert scan_file_for_client_side_keys(path) == []

    def test_does_not_scan_other_file_types(self, tmp_path: Path) -> None:
        path = self._write(tmp_path, "app.py", 'k = "process.env.NEXT_PUBLIC_SARVAM_API_KEY"')
        assert scan_file_for_client_side_keys(path) == []
