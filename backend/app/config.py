from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    database_url: str = ""
    database_url_unpooled: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    cors_origin_regex: str = ""

    # Import de fichiers / OCR
    tesseract_cmd: str = ""
    tessdata_dir: str = ""
    ocr_langues: str = "fra+eng"
    taille_max_fichier_mo: int = 20

    # Les routes de démonstration sont désactivées par défaut : elles créent et
    # suppriment des données et ne doivent jamais être exposées en production.
    mode_demo: bool = False

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

DATA_DIR = BASE_DIR / "data"
