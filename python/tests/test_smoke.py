"""Smoke tests for the formalizelaw_kr package."""

import formalizelaw_kr


def test_package_import() -> None:
    """Verify that formalizelaw_kr imports cleanly and exposes __version__."""
    assert hasattr(formalizelaw_kr, "__version__")
    assert formalizelaw_kr.__version__ == "0.1.0"
