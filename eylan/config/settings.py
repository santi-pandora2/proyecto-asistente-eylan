from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass
class Settings:
    user_title: str = "señor"
    language: str = "es"
    llm_provider: str = "ollama"
    ollama_model: str = "llama3.2"
    ollama_url: str = "http://localhost:11434"
    gmail_imap_host: str = "imap.gmail.com"
    gmail_imap_port: int = 993
    gmail_smtp_host: str = "smtp.gmail.com"
    gmail_smtp_port: int = 587
    save_gmail_in_keyring: str = "ask"  # ask|always|never
    news_region: str = "es-ES"
    news_api_key: str = ""  # API key para consultas de noticias (p. ej. NewsAPI)
    # Voz
    tts_engine: str = "auto"  # auto|edge|sapi|command
    tts_voice: str = "es-ES-ElviraNeural"
    tts_sapi_match: str = "Leonor"
    tts_rate: int = 175
    tts_command: str = ""  # plantilla con {text} y {out}, p. ej. mi_tts --text "{text}" --out "{out}"


def load_settings() -> Settings:
    base = Path(__file__).resolve().parents[1]
    _load_dotenv(base / ".env")
    return Settings(
        user_title=os.getenv("EYLAN_USER_TITLE", "señor"),
        language=os.getenv("EYLAN_LANGUAGE", "es"),
        llm_provider=os.getenv("EYLAN_LLM_PROVIDER", "ollama"),
        ollama_model=os.getenv("EYLAN_OLLAMA_MODEL", "llama3.2"),
        ollama_url=os.getenv("EYLAN_OLLAMA_URL", "http://localhost:11434"),
        gmail_imap_host=os.getenv("EYLAN_GMAIL_IMAP_HOST", "imap.gmail.com"),
        gmail_imap_port=int(os.getenv("EYLAN_GMAIL_IMAP_PORT", "993")),
        gmail_smtp_host=os.getenv("EYLAN_GMAIL_SMTP_HOST", "smtp.gmail.com"),
        gmail_smtp_port=int(os.getenv("EYLAN_GMAIL_SMTP_PORT", "587")),
        save_gmail_in_keyring=os.getenv("EYLAN_SAVE_GMAIL_IN_KEYRING", "ask"),
        news_region=os.getenv("EYLAN_NEWS_REGION", "es-ES"),
        news_api_key=os.getenv("EYLAN_NEWS_API_KEY", ""),
        tts_engine=os.getenv("EYLAN_TTS_ENGINE", "auto"),
        tts_voice=os.getenv("EYLAN_TTS_VOICE", "es-ES-ElviraNeural"),
        tts_sapi_match=os.getenv("EYLAN_TTS_SAPI_MATCH", "Leonor"),
        tts_rate=int(os.getenv("EYLAN_TTS_RATE", "175")),
        tts_command=os.getenv("EYLAN_TTS_COMMAND", ""),
    )
