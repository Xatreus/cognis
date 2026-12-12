"""Keep the test process independent of operator configuration and persistent data."""

import os

import pytest

_TEST_FLAGS = {
    "COGNIS_SCREENSHOTS",
    "COGNIS_TEST_POSTGRES_URL",
    "COGNIS_BROWSER_TEST",
    "COGNIS_CHROMIUM",
}


def pytest_configure(config):
    # These imports can happen during collection, before function fixtures run.
    environment = pytest.MonkeyPatch()
    config.add_cleanup(environment.undo)
    for name in list(os.environ):
        if (
            name.startswith(("COGNIS_", "GEMINI_", "GROQ_", "NVIDIA_", "COHERE_", "CLOUDFLARE_"))
            and name not in _TEST_FLAGS
        ):
            environment.delenv(name)
    environment.setenv("PYTHON_DOTENV_DISABLED", "1")
    environment.setenv("COGNIS_MODE", "demo")
    environment.setenv("COGNIS_FREE_ONLY", "true")


@pytest.fixture(autouse=True)
def temporary_store(tmp_path, monkeypatch):
    monkeypatch.setenv("COGNIS_DATABASE_PATH", str(tmp_path / "isolated-test.db"))
