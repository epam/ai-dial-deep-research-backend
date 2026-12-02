"""The prompt render script renders every LLM call from the committed template."""

import re
from pathlib import Path

import pytest
import render_prompts

# A Python format field such as `{query}`, but not a placeholder such as `{{QUERY}}`.
_FORMAT_FIELD = re.compile(r"(?<!\{)\{[A-Za-z_][A-Za-z0-9_]*\}(?!\})")


def test_every_call_renders_with_no_format_field_left(tmp_path: Path) -> None:
    render_prompts.render_all(
        properties_path=render_prompts.DEFAULT_PROPERTIES,
        deployment=None,
        values=render_prompts.Values(),
        out=tmp_path,
    )

    files = sorted(path.name for path in tmp_path.iterdir())
    assert len(files) == len(render_prompts.RENDERERS) + 1
    assert "index.md" in files
    for path in tmp_path.iterdir():
        text = path.read_text(encoding="utf-8")
        assert text.strip(), path.name
        assert _FORMAT_FIELD.findall(text) == [], path.name


def test_out_inside_the_checkout_is_refused() -> None:
    with pytest.raises(SystemExit, match="inside the git checkout"):
        render_prompts.render_all(
            properties_path=render_prompts.DEFAULT_PROPERTIES,
            deployment=None,
            values=render_prompts.Values(),
            out=render_prompts.REPO_ROOT / "rendered",
        )
