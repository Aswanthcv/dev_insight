"""Django settings for DevInsight.

Configuration is environment driven (see ``.env.example``). Defaults are tuned
for local development: SQLite database, synchronous Celery tasks and a private
data directory inside the repository checkout.
"""
from __future__ import annotations

from pathlib import Path

from .env import BASE_DIR, env_bool, env_float, env_int, env_list, env_str, load_dotenv

load_dotenv()

# --------------------------------------------------------------------------- #
# Core
# --------------------------------------------------------------------------- #
SECRET_KEY = env_str(
    "DJANGO_SECRET_KEY",
    "dev-insecure-secret-key-change-me-before-production",
)
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")
# UI preview at /demo/ (sample data only, no database access). Off by default in
# production unless explicitly enabled; views still return 404 when disabled.
DEMO_UI_ENABLED = env_bool("DEVINSIGHT_DEMO_UI", DEBUG)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # DevInsight applications
    "apps.accounts",
    "apps.projects",
    "apps.ingestion",
    "apps.digital_twin",
    "apps.intelligence",
    "apps.memory",
    "apps.dashboard",
    "apps.demo.apps.DemoConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Serves collected static files in production (gunicorn/Docker); the dev
    # server still serves them directly while DEBUG=True.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.projects.context_processors.workspace",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# --------------------------------------------------------------------------- #
# Authentication
# --------------------------------------------------------------------------- #
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "projects:list"
LOGOUT_REDIRECT_URL = "accounts:login"

# --------------------------------------------------------------------------- #
# Database — SQLite by default, PostgreSQL when POSTGRES_* variables exist
# --------------------------------------------------------------------------- #
if env_str("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env_str("POSTGRES_DB"),
            "USER": env_str("POSTGRES_USER", "devinsight"),
            "PASSWORD": env_str("POSTGRES_PASSWORD", ""),
            "HOST": env_str("POSTGRES_HOST", "localhost"),
            "PORT": env_str("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": env_int("POSTGRES_CONN_MAX_AGE", 60),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "data" / "db.sqlite3",
            "OPTIONS": {"timeout": 30},
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --------------------------------------------------------------------------- #
# Static files / private storage
# --------------------------------------------------------------------------- #
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = Path(env_str("DJANGO_STATIC_ROOT", str(BASE_DIR / "staticfiles")))

# Private repository content is stored outside of any public URL space and is
# only served through authenticated, ownership-checked views.
DATA_ROOT = Path(env_str("DEVINSIGHT_DATA_ROOT", str(BASE_DIR / "data")))
PRIVATE_ROOT = DATA_ROOT / "private"
CHROMA_DIR = Path(env_str("DEVINSIGHT_CHROMA_DIR", str(DATA_ROOT / "chroma")))

# --------------------------------------------------------------------------- #
# Background processing (Celery + Redis, with an explicit synchronous mode)
# --------------------------------------------------------------------------- #
CELERY_BROKER_URL = env_str("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = env_str("CELERY_RESULT_BACKEND", "")
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", True)
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_TASK_TIME_LIMIT = env_int("CELERY_TASK_TIME_LIMIT_SECONDS", 900)
CELERY_TASK_SOFT_TIME_LIMIT = env_int("CELERY_TASK_SOFT_TIME_LIMIT_SECONDS", 840)
CELERY_WORKER_PREFETCH_MULTIPLIER = 1

# --------------------------------------------------------------------------- #
# Ingestion limits (all configurable, all enforced)
# --------------------------------------------------------------------------- #
INGEST_MAX_UPLOAD_BYTES = env_int("INGEST_MAX_UPLOAD_BYTES", 50 * 1024 * 1024)
INGEST_MAX_ARCHIVE_BYTES = env_int("INGEST_MAX_ARCHIVE_BYTES", 200 * 1024 * 1024)
INGEST_MAX_FILES = env_int("INGEST_MAX_FILES", 5000)
INGEST_MAX_FILE_BYTES = env_int("INGEST_MAX_FILE_BYTES", 1_000_000)
INGEST_GIT_HISTORY_LIMIT = env_int("INGEST_GIT_HISTORY_LIMIT", 100)
INGEST_GIT_TIMEOUT = env_int("INGEST_GIT_TIMEOUT_SECONDS", 120)
INGEST_JOB_TIMEOUT = env_int("INGEST_JOB_TIMEOUT_SECONDS", 900)

# --------------------------------------------------------------------------- #
# Embeddings and vector storage
# --------------------------------------------------------------------------- #
EMBEDDING_PROVIDER = env_str("EMBEDDING_PROVIDER", "sentence-transformers")
EMBEDDING_MODEL = env_str("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
EMBEDDING_DIM = env_int("EMBEDDING_DIM", 384)
EMBEDDING_BATCH_SIZE = env_int("EMBEDDING_BATCH_SIZE", 32)
VECTOR_BACKEND = env_str("VECTOR_BACKEND", "chroma")  # chroma | local

# --------------------------------------------------------------------------- #
# LLM provider (OpenAI-compatible chat completions API)
# --------------------------------------------------------------------------- #
LLM_PROVIDER = env_str("LLM_PROVIDER", "disabled")  # disabled | openai-compatible
LLM_API_KEY = env_str("LLM_API_KEY", "")
# Endpoint and model are explicit: OpenRouter, OpenAI and local OpenAI-compatible
# servers all use different base URLs and model identifiers.
LLM_BASE_URL = env_str("LLM_BASE_URL", "")
LLM_MODEL = env_str("LLM_MODEL", "")
LLM_TIMEOUT = env_int("LLM_TIMEOUT_SECONDS", 60)
LLM_MAX_TOKENS = env_int("LLM_MAX_TOKENS", 1200)
LLM_MAX_RETRIES = env_int("LLM_MAX_RETRIES", 2)
LLM_EVIDENCE_CHAR_BUDGET = env_int("LLM_EVIDENCE_CHAR_BUDGET", 7000)
LLM_TEMPERATURE = float(env_str("LLM_TEMPERATURE", "0.1"))

# --------------------------------------------------------------------------- #
# Retrieval / agent behaviour
# --------------------------------------------------------------------------- #
RETRIEVAL_TOP_K = env_int("RETRIEVAL_TOP_K", 8)
RETRIEVAL_MAX_CONTEXT_CHARS = env_int("RETRIEVAL_MAX_CONTEXT_CHARS", 8000)
IMPACT_MAX_DEPTH = env_int("IMPACT_MAX_DEPTH", 3)
GRAPH_MAX_NODES = env_int("GRAPH_MAX_NODES", 400)
CHAT_HISTORY_LIMIT = env_int("CHAT_HISTORY_LIMIT", 12)
MEMORY_RETRIEVAL_LIMIT = env_int("MEMORY_RETRIEVAL_LIMIT", 5)
AI_RATE_LIMIT_PER_MINUTE = env_int("AI_RATE_LIMIT_PER_MINUTE", 30)
# Minimum retrieval score for a chunk to count as evidence for a QA answer.
# Below this the agent reports insufficient evidence instead of guessing.
QA_MIN_RELEVANCE = env_float("QA_MIN_RELEVANCE", 0.25)

# --------------------------------------------------------------------------- #
# i18n / time
# --------------------------------------------------------------------------- #
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# --------------------------------------------------------------------------- #
# Sessions / security hardening
# --------------------------------------------------------------------------- #
SESSION_COOKIE_HTTPONLY = True
# The CSRF cookie must be readable by the vanilla-JS modules (chat, explain):
# they send it back as the X-CSRFToken header. The cookie carries no secret
# beyond the token itself, which is exactly what it is meant for.
CSRF_COOKIE_HTTPONLY = False
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", False)
SESSION_COOKIE_SECURE = env_bool("DJANGO_SESSION_COOKIE_SECURE", False)
CSRF_COOKIE_SECURE = env_bool("DJANGO_CSRF_COOKIE_SECURE", False)
SECURE_HSTS_SECONDS = env_int("DJANGO_SECURE_HSTS_SECONDS", 0)
if not DEBUG:
    # Fail fast in production when the placeholder secret is still in use.
    _secret = SECRET_KEY.strip()
    _placeholder_markers = ("dev-insecure", "change-me", "changeme", "replace-me")
    if len(_secret) < 32 or any(
        marker in _secret.lower() for marker in _placeholder_markers
    ):
        raise RuntimeError(
            "DJANGO_SECRET_KEY must be a unique random value (32+ characters) "
            "when DEBUG is off."
        )

# --------------------------------------------------------------------------- #
# Logging — avoid leaking repository content or credentials
# --------------------------------------------------------------------------- #
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    "root": {"handlers": ["console"], "level": env_str("DJANGO_LOG_LEVEL", "INFO")},
    "loggers": {
        "django.request": {"level": "WARNING", "propagate": True},
        "devinsight": {"level": env_str("DJANGO_LOG_LEVEL", "INFO"), "propagate": True},
    },
}

# Cache used for lightweight rate limiting / job locks.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "devinsight",
    }
}

# Data upload guards (request body size for ZIP uploads).
DATA_UPLOAD_MAX_MEMORY_SIZE = env_int("DATA_UPLOAD_MAX_MEMORY_SIZE", 60 * 1024 * 1024)
FILE_UPLOAD_MAX_MEMORY_SIZE = env_int("FILE_UPLOAD_MAX_MEMORY_SIZE", 10 * 1024 * 1024)

# Parser version recorded on every snapshot produced by this build.
PARSER_VERSION = "1.0.0"

# --------------------------------------------------------------------------- #
# Test mode — fast, offline and isolated from the developer's data directory.
# Activated by ``manage.py test`` (``sys.argv`` contains "test").
# --------------------------------------------------------------------------- #
import sys as _sys

TESTING = "test" in _sys.argv

if TESTING:
    import tempfile

    # Deterministic hashing embeddings: no model download, no network.
    EMBEDDING_PROVIDER = "hashing"
    # The test suite is always offline and deterministic: a developer .env
    # with a real LLM key must never trigger paid network calls from tests.
    # Individual tests opt in with override_settings() and a mocked HTTP layer.
    LLM_PROVIDER = "disabled"
    LLM_API_KEY = ""
    LLM_BASE_URL = ""
    LLM_MODEL = ""
    # Local vector store instead of ChromaDB: no native service dependency.
    VECTOR_BACKEND = "local"
    # Uploaded source never touches the developer's data directory.
    _TEST_ROOT = Path(tempfile.mkdtemp(prefix="devinsight-test-"))
    DATA_ROOT = _TEST_ROOT
    PRIVATE_ROOT = _TEST_ROOT / "private"
    CHROMA_DIR = _TEST_ROOT / "chroma"
    # Rate limiting must not slow the suite down.
    AI_RATE_LIMIT_PER_MINUTE = 100_000
    # The hashing embedder has a higher baseline similarity than the
    # sentence-transformer model, so the QA relevance floor is raised to keep
    # unrelated questions from counting as evidence.
    QA_MIN_RELEVANCE = 0.40
    # Keep test output focused on failures.
    LOGGING["root"]["level"] = "WARNING"
