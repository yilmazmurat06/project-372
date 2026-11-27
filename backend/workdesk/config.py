from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

POOLS = ("app", "hr", "finance", "assets", "cafeteria", "management", "reporting", "chatbot")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="WORKDESK_", env_file=".env", extra="ignore")

    jwt_secret: SecretStr = SecretStr("")
    jwt_issuer: str = "workdesk"
    jwt_audience: str = "workdesk-web"
    token_minutes: int = Field(default=30, ge=1, le=120)
    login_max_attempts: int = Field(default=20, ge=1, le=1000)
    login_window_seconds: int = Field(default=60, ge=1, le=3600)
    # Separate credentials, never a migration/superuser connection.
    odbc_app: SecretStr = SecretStr("")
    odbc_hr: SecretStr = SecretStr("")
    odbc_finance: SecretStr = SecretStr("")
    odbc_assets: SecretStr = SecretStr("")
    odbc_cafeteria: SecretStr = SecretStr("")
    odbc_management: SecretStr = SecretStr("")
    odbc_reporting: SecretStr = SecretStr("")
    odbc_chatbot: SecretStr = SecretStr("")
    pool_size: int = Field(default=5, ge=1, le=30)
    pool_timeout: float = Field(default=10, gt=0)
    storage_dir: Path = Path("storage")
    # Şirket saat dilimi: CURRENT_DATE (izin, vekâlet, menü) ve API zaman damgaları buna göredir.
    timezone: str = "Europe/Istanbul"
    cors_origins: list[str] = ["http://localhost:5173"]
    ollama_url: str = "http://127.0.0.1:11434"
    chat_model: str = "qwen3.5:4b"
    embedding_model: str = "nomic-embed-text"
    ai_timeout: float = Field(default=90, gt=0)
    # Aynı anda modele giden mevzuat sorusu sayısı. Her bekleyen soru bir istek iş parçacığını tutar; sınırsız
    # bırakılınca yaklaşık 40 soru bütün API'yi yanıtsız bırakıyordu.
    ai_concurrency: int = Field(default=4, ge=1, le=30)

    def secret(self) -> str:
        secret = self.jwt_secret.get_secret_value()
        if len(secret.encode()) < 32:
            from fastapi import HTTPException

            raise HTTPException(503, "WORKDESK_JWT_SECRET en az 32 bayt olarak yapılandırılmalı.")
        return secret
