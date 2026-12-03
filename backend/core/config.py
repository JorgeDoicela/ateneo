import os
from pathlib import Path
from typing import List
from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator

BASE_DIR = Path(__file__).resolve().parent.parent

# Cargar .env con prioridad a la raíz del repositorio, luego local
root_env = BASE_DIR.parent / ".env"
backend_env = BASE_DIR / ".env"
if root_env.exists():
    load_dotenv(root_env, override=True)
elif backend_env.exists():
    load_dotenv(backend_env, override=True)
else:
    load_dotenv(override=False)


class AppSettings(BaseModel):
    """
    Configuración centralizada y tipada del sistema Ateneo+.
    Valida variables de entorno al arranque (Fail-Fast) según el estándar 12-Factor App.
    """
    # Identidad y Metadatos del Sistema
    app_name: str = Field(default_factory=lambda: os.getenv("APP_NAME", "Ateneo+"))
    app_version: str = Field(default_factory=lambda: os.getenv("APP_VERSION", "1.0.0"))

    # LLM & IA Resilient Gateway
    gemini_api_key: str = Field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    gemini_primary_model: str = Field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3.8-flash"))
    gemini_fallback_models_raw: str = Field(
        default_factory=lambda: os.getenv(
            "GEMINI_FALLBACK_MODELS",
            "gemini-3.7-flash,gemini-3.5-flash,gemini-flash-latest,gemini-flash-lite-latest"
        )
    )
    gemini_circuit_cooldown_seconds: int = Field(
        default_factory=lambda: int(os.getenv("GEMINI_CIRCUIT_COOLDOWN_SECONDS", "300"))
    )

    # Proveedor de Inferencia LLM Agnóstico (gemini | openai_compatible)
    llm_provider: str = Field(
        default_factory=lambda: os.getenv("LLM_PROVIDER", "gemini").lower()
    )
    custom_llm_base_url: str = Field(
        default_factory=lambda: os.getenv("CUSTOM_LLM_BASE_URL", "http://localhost:11434/v1")
    )
    custom_llm_api_key: str = Field(
        default_factory=lambda: os.getenv("CUSTOM_LLM_API_KEY", "not-needed")
    )
    custom_llm_timeout_seconds: int = Field(
        default_factory=lambda: int(os.getenv("CUSTOM_LLM_TIMEOUT_SECONDS", "60"))
    )

    # Feature Flags Funcionales (Release v1.0.0)
    enable_student_multimodal_uploads: bool = Field(
        default_factory=lambda: os.getenv("ENABLE_STUDENT_MULTIMODAL_UPLOADS", "false").lower() in ("true", "1", "yes")
    )

    # Persistencia de Datos Agnóstica (SQLite en dev / PostgreSQL en prod)
    database_url: str = Field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL",
            f"sqlite:///{BASE_DIR / 'data' / 'ateneo_clinical.db'}"
        )
    )

    # Rutas del Core (Prioridad v4 -> v3 -> v2 -> v1 para activación automática post-A100)
    # TODO(v4-a100): Ejecutar backend/ingestion_v2/colab_v4_a100_train_and_publish.ipynb en Colab A100
    # y luego `python scripts/finalize_v4_release.py` para aprovisionar chroma_db_v4 (9,082 chunks / 51 docs).
    chroma_persist_path: str = Field(
        default_factory=lambda: str(
            BASE_DIR / os.getenv(
                "CHROMA_PERSIST_PATH",
                "./data/chroma_db_v4"
                if (BASE_DIR / "data" / "chroma_db_v4" / "chroma.sqlite3").exists()
                else (
                    "./data/chroma_db_v3"
                    if (BASE_DIR / "data" / "chroma_db_v3" / "chroma.sqlite3").exists()
                    else ("./data/chroma_db_v2" if (BASE_DIR / "data" / "chroma_db_v2" / "chroma.sqlite3").exists() else "./data/chroma_db")
                )
            )
        )
    )
    chroma_collection_name: str = Field(
        default_factory=lambda: os.getenv(
            "CHROMA_COLLECTION_NAME",
            "gpc_msp_v4"
            if (BASE_DIR / "data" / "chroma_db_v4" / "chroma.sqlite3").exists()
            else (
                "gpc_msp_v3"
                if (BASE_DIR / "data" / "chroma_db_v3" / "chroma.sqlite3").exists()
                else ("gpc_msp_v2" if (BASE_DIR / "data" / "chroma_db_v2" / "chroma.sqlite3").exists() else "gpc_msp")
            )
        )
    )
    bm25_index_path: str = Field(
        default_factory=lambda: str(
            BASE_DIR / os.getenv(
                "BM25_INDEX_PATH",
                "./data/extracted/bm25_index_v3.pkl"
                if (BASE_DIR / "data" / "extracted" / "bm25_index_v3.pkl").exists()
                else ("./data/extracted/bm25_index_v2.pkl" if (BASE_DIR / "data" / "extracted" / "bm25_index_v2.pkl").exists() else "./data/extracted/bm25_index.pkl")
            )
        )
    )
    raw_pdfs_path: str = Field(
        default_factory=lambda: str(BASE_DIR / os.getenv("RAW_PDFS_PATH", "./data/raw_pdfs"))
    )
    cases_file_path: str = Field(
        default_factory=lambda: str(BASE_DIR / os.getenv("CASES_FILE_PATH", "./cases_data/cases.json"))
    )

    # Seguridad & Auth
    jwt_secret_key: str = Field(
        default_factory=lambda: os.getenv("JWT_SECRET_KEY", "ateneo_secret_key_2026_msp_ecuador")
    )
    access_token_expire_minutes: int = Field(
        default_factory=lambda: int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "120"))
    )
    allowed_origins_raw: str = Field(
        default_factory=lambda: os.getenv(
            "ALLOWED_ORIGINS",
            "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"
        )
    )

    # Rate Limiting & Cuotas Defensivas
    rate_limit_enabled: bool = Field(
        default_factory=lambda: os.getenv("RATE_LIMIT_ENABLED", "true").lower() in ("true", "1", "yes")
    )
    rate_limit_requests_per_minute: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "60"))
    )
    rate_limit_inference_per_minute: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_INFERENCE_PER_MINUTE", "20"))
    )

    # Caché Semántica y Léxica RAG
    rag_cache_enabled: bool = Field(
        default_factory=lambda: os.getenv("RAG_CACHE_ENABLED", "true").lower() in ("true", "1", "yes")
    )
    rag_cache_max_entries: int = Field(
        default_factory=lambda: int(os.getenv("RAG_CACHE_MAX_ENTRIES", "2000"))
    )
    rag_cache_ttl_seconds: int = Field(
        default_factory=lambda: int(os.getenv("RAG_CACHE_TTL_SECONDS", "3600"))
    )
    rag_cache_similarity_threshold: float = Field(
        default_factory=lambda: float(os.getenv("RAG_CACHE_SIMILARITY_THRESHOLD", "0.98"))
    )

    # Propiedades calculadas / validadas
    @property
    def fallback_models(self) -> List[str]:
        return [m.strip() for m in self.gemini_fallback_models_raw.split(",") if m.strip()]

    @property
    def allowed_origins(self) -> List[str]:
        if self.allowed_origins_raw.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.allowed_origins_raw.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    def get_models_cascade(self) -> List[str]:
        models = [self.gemini_primary_model]
        for m in self.fallback_models:
            if m not in models:
                models.append(m)
        return models


# Instancia única de configuración
settings = AppSettings()

# Alias de compatibilidad a nivel de módulo
GEMINI_API_KEY = settings.gemini_api_key
GEMINI_MODEL = settings.gemini_primary_model
GEMINI_FALLBACK_MODELS = settings.gemini_fallback_models_raw
GEMINI_CIRCUIT_COOLDOWN_SECONDS = settings.gemini_circuit_cooldown_seconds
CHROMA_PERSIST_PATH = settings.chroma_persist_path
CHROMA_COLLECTION_NAME = settings.chroma_collection_name
BM25_INDEX_PATH = settings.bm25_index_path
RAW_PDFS_PATH = settings.raw_pdfs_path
CASES_FILE_PATH = settings.cases_file_path
DATABASE_URL = settings.database_url
# Autodetección de modelo de embeddings: v4 (51 docs A100) -> v3 (44 GPCs A100) -> v2 -> BAAI/bge-m3
_v4_model_path = BASE_DIR / "data" / "models" / "ateneo-bge-m3-ecuador-v4"
_has_valid_v4_model = _v4_model_path.is_dir() and (_v4_model_path / "config.json").exists()
_v3_model_path = BASE_DIR / "data" / "models" / "ateneo-bge-m3-ecuador-v3"
_has_valid_v3_model = _v3_model_path.is_dir() and (_v3_model_path / "config.json").exists()
_v2_model_path = BASE_DIR / "data" / "models" / "ateneo-bge-m3-ecuador-v2"
_has_valid_v2_model = _v2_model_path.is_dir() and (_v2_model_path / "config.json").exists()
EMBEDDING_MODEL_NAME = os.getenv(
    "EMBEDDING_MODEL_NAME",
    str(_v4_model_path)
    if _has_valid_v4_model
    else (str(_v3_model_path) if _has_valid_v3_model else (str(_v2_model_path) if _has_valid_v2_model else "BAAI/bge-m3"))
)
JWT_SECRET_KEY = settings.jwt_secret_key
ACCESS_TOKEN_EXPIRE_MINUTES = settings.access_token_expire_minutes
ALLOWED_ORIGINS = settings.allowed_origins_raw
LLM_PROVIDER = settings.llm_provider
CUSTOM_LLM_BASE_URL = settings.custom_llm_base_url
CUSTOM_LLM_API_KEY = settings.custom_llm_api_key
CUSTOM_LLM_TIMEOUT_SECONDS = settings.custom_llm_timeout_seconds
