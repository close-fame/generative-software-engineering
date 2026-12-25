"""核心配置加载：读取 config.yaml + .env 环境变量。"""
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent          # assistant/
PROJECT_ROOT = ROOT.parent                              # 项目根（含 assistant/）

load_dotenv(ROOT / ".env")                              # 加载 .env


def _load_config() -> dict:
    with open(ROOT / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


CONFIG = _load_config()


def data_dir() -> Path:
    """数据根目录，支持相对路径解析到项目根。"""
    p = Path(CONFIG["project"]["data_dir"])
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    return p


def get_api_key() -> str:
    return os.environ.get("DEEPSEEK_API_KEY", "")


def get_mail_account() -> str:
    return os.environ.get("QQMAIL_ACCOUNT", "")


def get_mail_auth_code() -> str:
    return os.environ.get("QQMAIL_AUTH_CODE", "")


def model_cfg() -> dict:
    return CONFIG["model"]


def mail_cfg() -> dict:
    return CONFIG["mail"]


def effort_cfg(level: str) -> dict:
    return CONFIG["effort"].get(level, CONFIG["effort"]["normal"])
