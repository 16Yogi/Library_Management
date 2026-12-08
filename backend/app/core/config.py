import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


def _config_path() -> Path | None:
    candidates = [
        Path("config/settings.json"),
        Path("../config/settings.json"),
        Path(__file__).resolve().parents[3] / "config" / "settings.json",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def _load_json() -> dict:
    path = _config_path()
    if path is None:
        return {}
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _database_url(data: dict) -> str | None:
    block = (data.get("databases") or {}).get("lms")
    if not block:
        return None
    user = quote_plus(str(block["db_user"]))
    password = quote_plus(str(block.get("db_password") or ""))
    host = block.get("db_ip") or "127.0.0.1"
    port = block.get("db_port") or 3306
    name = block["db_name"]
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}"


def _redis_url(data: dict) -> str | None:
    redis = data.get("redis") or {}
    if redis.get("celery_broker_url"):
        return redis["celery_broker_url"]
    if not redis:
        return None
    password = redis.get("redis_password") or ""
    auth = f":{quote_plus(password)}@" if password else ""
    host = redis.get("redis_host") or "127.0.0.1"
    port = redis.get("redis_port") or 6379
    db = redis.get("redis_db") or 0
    return f"redis://{auth}{host}:{port}/{db}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Library Management System"
    environment: str = "development"
    secret_key: str = "change-me-in-production"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    reset_token_minutes: int = 30
    database_url: str = "mysql+pymysql://lms:lms@127.0.0.1:3306/lms"
    redis_url: str = "redis://127.0.0.1:6379/0"
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    upload_dir: str = "uploads"
    admin_email: str = "admin@library.local"
    admin_password: str = "ChangeMe123!"
    admin_name: str = "Library Admin"
    login_max_attempts: int = 5
    login_lock_minutes: int = 15
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "library@localhost"
    server_port: int = 8000
    api_version: str = "v1"
    debug_mode: bool = True
    frontend_url: str = "http://localhost:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


def _apply_json(settings: Settings, data: dict) -> Settings:
    if not data:
        return settings
    database_url = _database_url(data)
    redis_url = _redis_url(data)
    jwt = data.get("jwt") or {}
    email = data.get("email") or {}
    admin = data.get("admin") or {}
    origins = data.get("cors_origins")
    updates = {
        "database_url": database_url or settings.database_url,
        "redis_url": redis_url or settings.redis_url,
        "secret_key": jwt.get("jwt_secret_key") or settings.secret_key,
        "access_token_minutes": int(jwt.get("jwt_access_token_expire_minutes") or settings.access_token_minutes),
        "smtp_host": email.get("smtp_server") or "",
        "smtp_port": int(email.get("smtp_port") or settings.smtp_port),
        "smtp_user": email.get("smtp_username") or "",
        "smtp_password": email.get("smtp_password") or "",
        "smtp_from": email.get("from_email") or settings.smtp_from,
        "server_port": int(data.get("port") or settings.server_port),
        "api_version": str(data.get("api_version") or settings.api_version),
        "debug_mode": str(data.get("Debug_mode", settings.debug_mode)).lower() == "true",
        "frontend_url": data.get("frontend_url") or settings.frontend_url,
        "admin_email": admin.get("email") or settings.admin_email,
        "admin_password": admin.get("password") or settings.admin_password,
        "admin_name": admin.get("name") or settings.admin_name,
    }
    if isinstance(origins, list) and origins:
        updates["cors_origins"] = ",".join(origins)
    return settings.model_copy(update=updates)


@lru_cache
def get_settings() -> Settings:
    return _apply_json(Settings(), _load_json())
