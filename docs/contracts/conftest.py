"""pytest setup for the engine contract tests."""

import pytest


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "real_engine: needs the real engine's maths (EIG, stop order); skipped for StubEngine",
    )
