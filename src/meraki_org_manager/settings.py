from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from meraki_org_manager import __version__

DEFAULT_CALLER = f"MerakiOrgManager/{__version__} MerakiNewOrgDev"
TOKEN_PATTERN = re.compile(r"[^A-Za-z0-9]")
VERSION_PATTERN = re.compile(r"[^A-Za-z0-9.]")


def normalize_meraki_caller(raw_value: str | None) -> str:
    value = (raw_value or "").strip()
    parts = value.split()
    if len(parts) != 2:
        return DEFAULT_CALLER

    application = _sanitize_application(parts[0])
    vendor = _sanitize_vendor(parts[1])
    if not application or not vendor:
        return DEFAULT_CALLER
    return f"{application} {vendor}"


def _sanitize_application(value: str) -> str:
    if "/" not in value:
        return TOKEN_PATTERN.sub("", value)
    name, version = value.split("/", 1)
    clean_name = TOKEN_PATTERN.sub("", name)
    clean_version = VERSION_PATTERN.sub("", version)
    if not clean_name:
        return ""
    if not clean_version:
        return clean_name
    return f"{clean_name}/{clean_version}"


def _sanitize_vendor(value: str) -> str:
    return TOKEN_PATTERN.sub("", value)


@dataclass(frozen=True)
class AppSettings:
    api_key: str | None
    caller: str
    api_base_url: str | None
    log_level: str
    web_host: str
    web_port: int
    config_path: Path
    log_path: Path

    @classmethod
    def from_env(cls, env_file: str | Path = ".env") -> "AppSettings":
        load_dotenv(env_file)
        api_key = os.getenv("MERAKI_DASHBOARD_API_KEY", "").strip() or None
        api_base_url = os.getenv("MERAKI_API_BASE_URL", "").strip() or None
        caller = normalize_meraki_caller(os.getenv("MERAKI_CALLER"))
        log_level = os.getenv("MERAKI_LOG_LEVEL", "INFO").strip().upper() or "INFO"
        web_host = os.getenv("MERAKI_WEB_HOST", "127.0.0.1").strip() or "127.0.0.1"
        web_port = int(os.getenv("MERAKI_WEB_PORT", "8000"))
        return cls(
            api_key=api_key,
            caller=caller,
            api_base_url=api_base_url,
            log_level=log_level,
            web_host=web_host,
            web_port=web_port,
            config_path=Path("config/organizations.yaml"),
            log_path=Path("logs/deployments.log"),
        )
