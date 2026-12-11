import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    ollama_host: str = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    llm_model: str = os.getenv("LLM_MODEL", "llama3.1:8b")
    llm_fallback_model: str = os.getenv("LLM_FALLBACK_MODEL", "llama3.2:3b")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
    llm_temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.1"))
    llm_num_ctx: int = int(os.getenv("LLM_NUM_CTX", "8192"))

    chroma_persist_dir: Path = Path(os.getenv("CHROMA_PERSIST_DIR", "./data/chroma"))
    chroma_collection: str = os.getenv("CHROMA_COLLECTION", "medical_knowledge")
    sqlite_db_path: Path = Path(os.getenv("SQLITE_DB_PATH", "./data/app.db"))
    upload_dir: Path = Path(os.getenv("UPLOAD_DIR", "./data/uploads"))
    raw_data_dir: Path = Path(os.getenv("RAW_DATA_DIR", "./data/raw"))

    host: str = "127.0.0.1"
    port: int = int(os.getenv("PORT", "8000"))

    # Runtime state updated when switching models in UI or falling back
    active_model: str = ""
    fallback_notice: str = ""

    def __post_init__(self) -> None:
        if not self.active_model:
            self.active_model = self.llm_model


_SETTINGS = Settings()


def get_settings() -> Settings:
    return _SETTINGS


def set_active_model(model_name: str, notice: str = "") -> Settings:
    _SETTINGS.active_model = model_name.strip()
    _SETTINGS.fallback_notice = notice
    return _SETTINGS
