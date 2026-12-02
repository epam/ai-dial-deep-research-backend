import os

# Required env vars must be set before settings.py is imported (it instantiates the
# Settings singleton at module load and pydantic-settings will raise if the required
# fields are missing). Tests that want to override these can do so via monkeypatch in
# their own scope.
os.environ.setdefault("DIAL_URL", "http://localhost:8080")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from dial_deep_research.app.factory import create_app  # noqa: E402
from dial_deep_research.settings import settings  # noqa: E402


@pytest.fixture(scope="module")
def client() -> TestClient:
    app = create_app()
    return TestClient(app)


@pytest.fixture
def debug_stages_shown(monkeypatch: pytest.MonkeyPatch) -> None:
    """Turn on the debug stages, which are hidden by default."""
    monkeypatch.setattr(settings, "show_debug_stages", True)


@pytest.fixture(autouse=True)
def no_added_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    """The added-scope call answers that the plan adds no scope, so a test's fake model serves
    only the calls the test is about. A test of the added scope patches the call itself."""
    from dial_deep_research.app.research import nodes

    async def none(*, query: str, plan: list[str]) -> nodes.AddedScopeOutcome:
        return nodes.AddedScopeOutcome(added_scope=None, duration_seconds=0.0)

    monkeypatch.setattr(nodes, "added_scope_call", none)
