import logging
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


class ConfigError(ValueError):
    """Raised when environment configuration is invalid."""


def _load_dotenv_if_present() -> None:
    """Load key=value pairs from repo-root .env if present.

    Existing process environment variables always win over file values.
    """
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if not env_path.exists() or not env_path.is_file():
        return

    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue

            key, value = line.split("=", 1)
            key = key.strip()
            if not key or key in os.environ:
                continue

            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
                value = value[1:-1]
            os.environ[key] = value
    except Exception as exc:
        raise ConfigError(f"Failed to read .env file at {env_path}: {exc}") from exc


def _read_env(key: str, default: str) -> str:
    return os.getenv(key, default).strip()


def _parse_bool(key: str, default: bool) -> bool:
    raw = _read_env(key, "true" if default else "false").lower()
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(f"Invalid boolean for {key}: {raw}")


def _parse_int(key: str, default: int) -> int:
    raw = _read_env(key, str(default))
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"Invalid integer for {key}: {raw}") from exc


def _parse_float(key: str, default: float) -> float:
    raw = _read_env(key, str(default))
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigError(f"Invalid float for {key}: {raw}") from exc


def _host_is_local(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return host in {"127.0.0.1", "localhost", "::1"}


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    log_level: str

    db_url: str

    auth_enabled: bool
    api_token: str

    model_provider: str
    allow_remote_model: bool
    model_name: str

    ollama_base_url: str
    vllm_base_url: str

    chat_max_tokens: int
    chat_temperature: float
    chat_timeout_seconds: int

    ingest_max_body_mb: int
    ingest_require_schema_version: bool
    retrieval_enable_fts: bool

    @classmethod
    def from_env(cls) -> "Settings":
        _load_dotenv_if_present()
        settings = cls(
            host=_read_env("DRYRUNADVISOR_HOST", "127.0.0.1"),
            port=_parse_int("DRYRUNADVISOR_PORT", 8000),
            log_level=_read_env("DRYRUNADVISOR_LOG_LEVEL", "INFO").upper(),
            db_url=_read_env("DRYRUNADVISOR_DB_URL", "sqlite:///./data/dryrunadvisor.db"),
            auth_enabled=_parse_bool("DRYRUNADVISOR_AUTH_ENABLED", False),
            api_token=_read_env("DRYRUNADVISOR_API_TOKEN", ""),
            model_provider=_read_env("DRYRUNADVISOR_MODEL_PROVIDER", "ollama").lower(),
            allow_remote_model=_parse_bool("DRYRUNADVISOR_ALLOW_REMOTE_MODEL", False),
            model_name=_read_env("DRYRUNADVISOR_MODEL_NAME", "qwen2.5:14b-instruct-q4_K_M"),
            ollama_base_url=_read_env("DRYRUNADVISOR_OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
            vllm_base_url=_read_env("DRYRUNADVISOR_VLLM_BASE_URL", "http://127.0.0.1:8001"),
            chat_max_tokens=_parse_int("DRYRUNADVISOR_CHAT_MAX_TOKENS", 800),
            chat_temperature=_parse_float("DRYRUNADVISOR_CHAT_TEMPERATURE", 0.2),
            chat_timeout_seconds=_parse_int("DRYRUNADVISOR_CHAT_TIMEOUT_SECONDS", 20),
            ingest_max_body_mb=_parse_int("DRYRUNADVISOR_INGEST_MAX_BODY_MB", 10),
            ingest_require_schema_version=_parse_bool("DRYRUNADVISOR_INGEST_REQUIRE_SCHEMA_VERSION", True),
            retrieval_enable_fts=_parse_bool("DRYRUNADVISOR_RETRIEVAL_ENABLE_FTS", True),
        )
        settings._validate()
        settings._log_safe_startup_summary()
        return settings

    def _validate(self) -> None:
        if self.model_provider not in {"ollama", "vllm"}:
            raise ConfigError(
                "DRYRUNADVISOR_MODEL_PROVIDER must be one of: ollama, vllm"
            )

        if self.auth_enabled and not self.api_token:
            raise ConfigError(
                "DRYRUNADVISOR_AUTH_ENABLED=true requires DRYRUNADVISOR_API_TOKEN"
            )

        if self.port <= 0 or self.port > 65535:
            raise ConfigError("DRYRUNADVISOR_PORT must be between 1 and 65535")

        if self.chat_max_tokens <= 0:
            raise ConfigError("DRYRUNADVISOR_CHAT_MAX_TOKENS must be > 0")

        if self.chat_timeout_seconds <= 0:
            raise ConfigError("DRYRUNADVISOR_CHAT_TIMEOUT_SECONDS must be > 0")

        if self.ingest_max_body_mb <= 0:
            raise ConfigError("DRYRUNADVISOR_INGEST_MAX_BODY_MB must be > 0")

        if not self.allow_remote_model:
            provider_url = (
                self.ollama_base_url
                if self.model_provider == "ollama"
                else self.vllm_base_url
            )
            if not _host_is_local(provider_url):
                raise ConfigError(
                    "Remote model endpoint is blocked by policy: "
                    "set DRYRUNADVISOR_ALLOW_REMOTE_MODEL=true only with explicit approval"
                )

    def _log_safe_startup_summary(self) -> None:
        if self.host == "0.0.0.0":
            logger.warning(
                "Service host is 0.0.0.0. Ensure this is intended and network controls are in place."
            )

        logger.info(
            "Config loaded: provider=%s model=%s remote_model_allowed=%s auth_enabled=%s",
            self.model_provider,
            self.model_name,
            self.allow_remote_model,
            self.auth_enabled,
        )
