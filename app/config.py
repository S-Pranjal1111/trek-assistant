import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_fallback_model: str = "gemini-flash-lite-latest"
    admin_token: str = ""
    db_path: str = "data/assistant.db"
    whatsapp_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_verify_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_api_version: str = "v21.0"

    @property
    def whatsapp_enabled(self) -> bool:
        return bool(self.whatsapp_token and self.whatsapp_phone_number_id)

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()

        def env(name: str, default: str = "") -> str:
            return os.getenv(name, "").strip() or default

        return cls(
            gemini_api_key=env("GEMINI_API_KEY"),
            gemini_model=env("GEMINI_MODEL", cls.gemini_model),
            gemini_fallback_model=env("GEMINI_FALLBACK_MODEL", cls.gemini_fallback_model),
            admin_token=env("ADMIN_TOKEN"),
            db_path=env("DB_PATH", cls.db_path),
            whatsapp_token=env("WHATSAPP_TOKEN"),
            whatsapp_phone_number_id=env("WHATSAPP_PHONE_NUMBER_ID"),
            whatsapp_verify_token=env("WHATSAPP_VERIFY_TOKEN"),
            whatsapp_app_secret=env("WHATSAPP_APP_SECRET"),
            whatsapp_api_version=env("WHATSAPP_API_VERSION", cls.whatsapp_api_version),
        )
