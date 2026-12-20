"""Tests for config.py — API key presence, path resolution safety."""
import os
import pytest
from pathlib import Path

import config


@pytest.mark.unit
def test_api_key_is_set():
    """DEEPSEEK_API_KEY must be set (injected by conftest or real env)."""
    assert config.DEEPSEEK_API_KEY
    assert len(config.DEEPSEEK_API_KEY) > 0


@pytest.mark.unit
def test_web_data_dir_defaults_to_site_data_dir():
    """Default output is the weekly data directory of the Astro site."""
    repo_root = Path(__file__).resolve().parent.parent
    expected = repo_root / "web" / "src" / "data" / "weekly"
    if "WEB_DATA_DIR" in os.environ:
        expected = Path(os.environ["WEB_DATA_DIR"])
    assert config.WEB_DATA_DIR == expected


@pytest.mark.unit
def test_base_url_is_deepseek():
    """Verify default API endpoint."""
    assert config.DEEPSEEK_BASE_URL == "https://api.deepseek.com"


@pytest.mark.unit
def test_models_configured():
    """Verify both flash and pro model names are set."""
    assert "flash" in config.DEEPSEEK_MODEL
    assert "pro" in config.DEEPSEEK_MODEL_PRO


@pytest.mark.unit
def test_blog_content_dir_is_not_configured():
    """Weekly output no longer targets Blog-mizuki content."""
    assert not hasattr(config, "BLOG_CONTENT_DIR")
