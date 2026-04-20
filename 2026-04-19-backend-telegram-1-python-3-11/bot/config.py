from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(slots=True)
class Settings:
    bot_token: str
    database_path: Path
    bot_proxy: str | None


def load_settings() -> Settings:
    """Load bot settings from the environment."""
    load_dotenv()

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    bot_proxy = os.getenv("BOT_PROXY", "").strip() or None
    if not bot_token:
        raise RuntimeError("Переменная окружения BOT_TOKEN не найдена. Добавьте её в .env файл.")

    return Settings(
        bot_token=bot_token,
        database_path=BASE_DIR / "data" / "business_bot.sqlite3",
        bot_proxy=bot_proxy,
    )
