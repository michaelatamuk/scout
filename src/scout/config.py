"""Configuration: the only module that reads the environment.

Resolution order: defaults < ``config.toml`` < ``SCOUT_*`` environment.
Secrets are never written to config.toml; they live in the encrypted store or env.
"""

from __future__ import annotations

import contextlib
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .domain.errors import ConfigError

APP_NAME = "scout"
DEFAULT_USER_AGENT = (
    "Scout/0.1 (personal job search; +https://github.com/michaelatamuk/scout)"
)


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default) or default


def _bool(value: str | bool | None, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None or value == "":
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True, slots=True)
class Settings:
    home: Path
    db_path: Path
    database_url: str = ""
    host: str = "127.0.0.1"
    port: int = 8765
    open_browser: bool = True
    api_token: str = ""
    access_user: str = ""
    access_password: str = ""
    access_token: str = ""
    allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost")
    worker_enabled: bool = True
    scan_interval_hours: int = 6
    brief_time: str = "07:30"
    followup_interval_minutes: int = 60
    email_interval_minutes: int = 15
    timezone: str = "Asia/Jerusalem"
    ai_provider: str = "DeepSeek"
    ai_base_url: str = "https://api.deepseek.com"
    ai_model: str = "deepseek-v4-flash"
    ai_max_output_tokens: int = 1200
    ai_temperature: float = 0.2
    agent_max_iterations: int = 12
    agent_max_tool_calls: int = 20
    agent_timeout_seconds: int = 300
    agent_daily_token_budget: int = 50000
    prompt_version: str = "1"
    email_enabled: bool = False
    imap_host: str = ""
    imap_port: int = 993
    imap_user: str = ""
    imap_folder: str = "INBOX"
    smtp_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    user_agent: str = DEFAULT_USER_AGENT
    max_jobs_per_source: int = 50
    request_timeout_seconds: int = 20
    stale_after_days: int = 21
    log_level: str = "INFO"
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def config_path(self) -> Path:
        return self.home / "config.toml"

    @property
    def files_dir(self) -> Path:
        return self.home / "files"

    @property
    def exports_dir(self) -> Path:
        return self.home / "exports"

    @property
    def backups_dir(self) -> Path:
        return self.home / "backups"

    @property
    def logs_dir(self) -> Path:
        return self.home / "logs"

    @property
    def key_path(self) -> Path:
        return self.home / "key"

    @property
    def static_dir(self) -> Path:
        return Path(__file__).resolve().parent / "interfaces" / "api" / "static" / "dist"

    @property
    def resources_dir(self) -> Path:
        return Path(__file__).resolve().parent / "resources"

    @property
    def remote_bind(self) -> bool:
        return self.host not in {"127.0.0.1", "localhost", "::1"}

    @property
    def access_protected(self) -> bool:
        return bool(self.access_token or (self.access_user and self.access_password))


def default_home() -> Path:
    raw = _env("SCOUT_HOME")
    return Path(raw).expanduser().resolve() if raw else (Path.home() / ".scout").resolve()


def _read_toml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Could not parse {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"Config {path} must be a TOML table")
    return data


def _section(data: dict[str, Any], name: str) -> dict[str, Any]:
    value = data.get(name, {})
    return value if isinstance(value, dict) else {}


def load_settings(home: Path | None = None, **overrides: Any) -> Settings:
    base = (home or default_home()).expanduser().resolve()
    data = _read_toml(base / "config.toml")
    server = _section(data, "server")
    worker = _section(data, "worker")
    ai = _section(data, "ai")
    email = _section(data, "email")
    sources = _section(data, "sources")

    database_url = overrides.get("database_url") or _env("SCOUT_DATABASE_URL") or ""
    db_path = base / "scout.db"
    if database_url and not database_url.startswith(("postgresql://", "postgres://", "sqlite:///")):
        raise ConfigError("SCOUT_DATABASE_URL must be sqlite:///... or postgresql://...")
    if database_url.startswith("sqlite:///"):
        db_path = Path(database_url.removeprefix("sqlite:///")).expanduser().resolve()
        database_url = ""

    host = overrides.get("host") or _env("SCOUT_HOST") or str(server.get("host", "127.0.0.1"))
    port = _int(overrides.get("port") or _env("SCOUT_PORT") or server.get("port", 8765), 8765)
    token = _env("SCOUT_API_TOKEN") or str(server.get("api_token", ""))
    allowed_hosts = [
        str(item)
        for item in server.get("allowed_hosts", ["127.0.0.1", "localhost", "::1", "testserver", host])
    ]
    allowed_hosts.extend(
        item.strip() for item in _env("SCOUT_ALLOWED_HOSTS").split(",") if item.strip()
    )
    if host not in {"127.0.0.1", "localhost", "::1"} and len(token) < 32:
        raise ConfigError(
            "Binding Scout to a non-loopback host requires SCOUT_API_TOKEN with at least 32 characters"
        )

    settings = Settings(
        home=base,
        db_path=db_path,
        database_url=database_url,
        host=host,
        port=port,
        open_browser=bool(server.get("open_browser", True)),
        api_token=token,
        access_user=_env("SCOUT_ACCESS_USER"),
        access_password=_env("SCOUT_ACCESS_PASSWORD"),
        access_token=_env("SCOUT_ACCESS_TOKEN"),
        allowed_hosts=tuple(dict.fromkeys(allowed_hosts)),
        worker_enabled=bool(worker.get("enabled", True)),
        scan_interval_hours=_int(worker.get("scan_interval_hours", 6), 6),
        brief_time=str(worker.get("brief_time", "07:30")),
        followup_interval_minutes=_int(worker.get("followup_interval_minutes", 60), 60),
        email_interval_minutes=_int(worker.get("email_interval_minutes", 15), 15),
        timezone=str(worker.get("timezone", "Asia/Jerusalem")),
        ai_provider=str(_env("SCOUT_AI_PROVIDER") or ai.get("provider", "DeepSeek")),
        ai_base_url=str(_env("SCOUT_LLM_BASE_URL") or ai.get("base_url", "https://api.deepseek.com")),
        ai_model=str(_env("SCOUT_LLM_MODEL") or ai.get("model", "deepseek-v4-flash")),
        ai_max_output_tokens=_int(ai.get("max_output_tokens", 1200), 1200),
        ai_temperature=float(ai.get("temperature", 0.2) or 0.2),
        agent_max_iterations=_int(ai.get("max_iterations", 12), 12),
        agent_max_tool_calls=_int(ai.get("max_tool_calls", 20), 20),
        agent_timeout_seconds=_int(ai.get("timeout_seconds", 300), 300),
        agent_daily_token_budget=_int(ai.get("daily_token_budget", 50000), 50000),
        prompt_version=str(ai.get("prompt_version", "1")),
        email_enabled=bool(email.get("enabled", False)),
        imap_host=str(email.get("imap_host", "")),
        imap_port=_int(email.get("imap_port", 993), 993),
        imap_user=str(email.get("imap_user", "")),
        imap_folder=str(email.get("imap_folder", "INBOX")),
        smtp_enabled=bool(email.get("smtp_enabled", False)),
        smtp_host=str(email.get("smtp_host", "")),
        smtp_port=_int(email.get("smtp_port", 587), 587),
        smtp_user=str(email.get("smtp_user", "")),
        user_agent=str(sources.get("user_agent", DEFAULT_USER_AGENT)),
        max_jobs_per_source=_int(sources.get("max_jobs_per_source", 50), 50),
        request_timeout_seconds=_int(sources.get("request_timeout_seconds", 20), 20),
        stale_after_days=_int(sources.get("stale_after_days", 21), 21),
        log_level=_env("SCOUT_LOG_LEVEL", "INFO").upper(),
        extra=data,
    )
    for key, value in overrides.items():
        if key in {"home", "database_url", "host", "port"}:
            continue
        if hasattr(settings, key):
            object.__setattr__(settings, key, value)
    return settings


def ensure_layout(settings: Settings) -> None:
    for directory in (
        settings.home,
        settings.files_dir,
        settings.exports_dir,
        settings.backups_dir,
        settings.logs_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)
    if not settings.config_path.exists():
        write_default_config(settings)
    ensure_key(settings)


def write_default_config(settings: Settings) -> None:
    text = f"""# Scout configuration. Secrets belong in the encrypted store or environment.
schema_version = 1

[server]
host = "{settings.host}"
port = {settings.port}
open_browser = true

[worker]
enabled = true
scan_interval_hours = {settings.scan_interval_hours}
brief_time = "{settings.brief_time}"
followup_interval_minutes = {settings.followup_interval_minutes}
email_interval_minutes = {settings.email_interval_minutes}
timezone = "{settings.timezone}"

[ai]
provider = "DeepSeek"
base_url = "https://api.deepseek.com"
model = "deepseek-v4-flash"
max_output_tokens = {settings.ai_max_output_tokens}
temperature = {settings.ai_temperature}
max_iterations = {settings.agent_max_iterations}
max_tool_calls = {settings.agent_max_tool_calls}
timeout_seconds = {settings.agent_timeout_seconds}
daily_token_budget = {settings.agent_daily_token_budget}
prompt_version = "{settings.prompt_version}"

[email]
enabled = false
imap_host = ""
imap_port = 993
imap_user = ""
imap_folder = "INBOX"
smtp_enabled = false
smtp_host = ""
smtp_port = 587
smtp_user = ""

[sources]
user_agent = "{settings.user_agent}"
max_jobs_per_source = {settings.max_jobs_per_source}
request_timeout_seconds = {settings.request_timeout_seconds}
stale_after_days = {settings.stale_after_days}
"""
    tmp = settings.config_path.with_suffix(".toml.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(settings.config_path)


def ensure_key(settings: Settings) -> bytes:
    if settings.key_path.exists():
        return settings.key_path.read_bytes()
    from cryptography.fernet import Fernet

    key = Fernet.generate_key()
    settings.key_path.write_bytes(key)
    with contextlib.suppress(OSError):
        os.chmod(settings.key_path, 0o600)
    return key


def secret_from_env(name: str) -> str:
    return _env(f"SCOUT_{name.upper()}")
