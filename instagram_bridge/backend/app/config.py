"""Runtime configuration loaded from HA /data/options.json and environment variables."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AppConfig:
    data_dir: Path
    media_dir: Path
    db_path: Path
    static_dir: Path
    port: int
    log_level: str
    public_base_url: str
    api_key: str
    auto_refresh_days_threshold: int
    retention_days: int
    supervisor_token: str
    ha_core_url: str


def _load_options(data_dir: Path) -> dict[str, Any]:
    options_file = data_dir / "options.json"
    if not options_file.is_file():
        return {}
    try:
        return json.loads(options_file.read_text(encoding="utf-8"))
    except Exception:
        return {}


def load_config() -> AppConfig:
    raw_data_dir = os.environ.get("DATA_DIR", "/data")
    data_dir = Path(raw_data_dir)
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        import tempfile

        data_dir = Path(tempfile.gettempdir()) / "instagram_bridge_studio"
        data_dir.mkdir(parents=True, exist_ok=True)
    media_dir = data_dir / "media"
    media_dir.mkdir(parents=True, exist_ok=True)

    opts = _load_options(data_dir)
    static_dir = Path(os.environ.get("STATIC_DIR", "/app/static"))

    public_base_url = str(
        os.environ.get("PUBLIC_BASE_URL") or opts.get("public_base_url") or ""
    ).strip().rstrip("/")
    api_key = str(os.environ.get("API_KEY") or opts.get("api_key") or "").strip()
    log_level = str(
        os.environ.get("LOG_LEVEL") or opts.get("log_level") or "info"
    ).strip().lower()
    auto_refresh_days = int(
        os.environ.get("AUTO_REFRESH_DAYS_THRESHOLD")
        or opts.get("auto_refresh_days_threshold")
        or 15
    )
    retention_days = int(
        os.environ.get("RETENTION_DAYS") or opts.get("retention_days") or 30
    )
    port = int(os.environ.get("PORT", "8785"))
    supervisor_token = str(os.environ.get("SUPERVISOR_TOKEN", "")).strip()
    ha_core_url = str(
        os.environ.get("HA_CORE_URL", "http://supervisor/core")
    ).strip().rstrip("/")

    return AppConfig(
        data_dir=data_dir,
        media_dir=media_dir,
        db_path=data_dir / "instagram_studio.db",
        static_dir=static_dir,
        port=port,
        log_level=log_level,
        public_base_url=public_base_url,
        api_key=api_key,
        auto_refresh_days_threshold=auto_refresh_days,
        retention_days=retention_days,
        supervisor_token=supervisor_token,
        ha_core_url=ha_core_url,
    )
