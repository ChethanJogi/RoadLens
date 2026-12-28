"""Backend configuration from environment variables. No secrets are hardcoded."""
from __future__ import annotations

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _flag(name: str, default: str = '0') -> bool:
    return os.environ.get(name, default).strip().lower() in ('1', 'true', 'yes', 'on')


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


class Settings:
    """Read on each call so tests and deployment scripts can change the environment."""

    @property
    def env(self) -> str:
        return os.environ.get('ROADLENS_ENV', 'development').strip().lower()

    @property
    def production(self) -> bool:
        return self.env == 'production'

    @property
    def demo_mode(self) -> bool:
        return not self.production and _flag('ROADLENS_DEMO_MODE', '0')

    @property
    def db_path(self) -> str:
        return os.environ.get('ROADLENS_DB_PATH', os.path.join(ROOT, 'data', 'roadlens.db'))

    @property
    def static_dir(self) -> str:
        return os.environ.get('ROADLENS_STATIC_DIR', os.path.join(ROOT, 'files', 'roadlens-site'))

    @property
    def uploads_dir(self) -> str:
        return os.environ.get('ROADLENS_UPLOADS_DIR', os.path.join(ROOT, 'data', 'uploads'))

    @property
    def session_hours(self) -> int:
        return _int('ROADLENS_SESSION_HOURS', 8)

    @property
    def session_cookie(self) -> str:
        return 'roadlens_session'

    @property
    def cookie_secure(self) -> bool:
        return _flag('ROADLENS_COOKIE_SECURE', '1' if self.production else '0')

    @property
    def cors_origins(self) -> list[str]:
        raw = os.environ.get('ROADLENS_CORS_ORIGINS', '').strip()
        return [o.strip() for o in raw.split(',') if o.strip()]

    @property
    def login_max_attempts(self) -> int:
        return _int('ROADLENS_LOGIN_MAX_ATTEMPTS', 8)

    @property
    def login_window_seconds(self) -> int:
        return _int('ROADLENS_LOGIN_WINDOW_SECONDS', 300)

    @property
    def admin_email(self) -> str:
        return os.environ.get('ROADLENS_ADMIN_EMAIL', '').strip().lower()

    @property
    def admin_password(self) -> str:
        return os.environ.get('ROADLENS_ADMIN_PASSWORD', '')

    @property
    def max_upload_bytes(self) -> int:
        return _int('ROADLENS_MAX_UPLOAD_BYTES', 5 * 1024 * 1024)

    @property
    def trust_proxy_headers(self) -> bool:
        return _flag('ROADLENS_TRUST_PROXY', '0')

    @property
    def gemini_api_key(self) -> str:
        return os.environ.get('GEMINI_API_KEY', '').strip()

    @property
    def openai_api_key(self) -> str:
        return os.environ.get('OPENAI_API_KEY', '').strip()

    @property
    def llm_model(self) -> str:
        return os.environ.get('ROADLENS_LLM_MODEL', '').strip()

    @property
    def llm_timeout(self) -> int:
        return _int('ROADLENS_LLM_TIMEOUT', 20)


settings = Settings()
