import logging
import os
import sys
import uuid
from pathlib import Path

DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-v4-flash"
DEEPSEEK_MODEL_PRO = "deepseek-v4-pro"

# v2 dialectical/empirical routing
DEEPSEEK_MODEL_DIALECTICAL = "deepseek-v4-pro"   # thinking=True for dialectical layers
DEEPSEEK_MODEL_EMPIRICAL = "deepseek-v4-flash"    # lighter model for empirical layers

MODEL_ROUTING = {
    "dialectical": DEEPSEEK_MODEL_DIALECTICAL,
    "empirical": DEEPSEEK_MODEL_EMPIRICAL,
}

# 独立站（格物）的数据输出目录；默认写回仓库内的数据目录。
_repo_root = Path(__file__).resolve().parent.parent
WEB_DATA_DIR = Path(os.environ.get(
    "WEB_DATA_DIR", str(_repo_root / "web" / "src" / "data" / "weekly"),
))

RUN_ID = uuid.uuid4().hex[:12]


def setup_logging(verbose: bool = False) -> None:
    """Configure structured logging to stdout."""
    level = logging.DEBUG if verbose else logging.INFO
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(
        "[%(levelname)s] %(asctime)s [%(name)s] %(message)s",
        datefmt="%H:%M:%S",
    ))
    root = logging.getLogger("weekly")
    root.setLevel(level)
    root.handlers = [handler]


def get_logger(name: str) -> logging.Logger:
    """Get a child logger under the 'weekly' namespace."""
    return logging.getLogger(f"weekly.{name}")
