import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    telegram_bot_token: str
    database_path: Path
    grok_api_key: str
    grok_base_url: str
    grok_model: str
    monitor_interval_minutes: int


def load_config() -> Config:
    load_dotenv()
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Заполни TELEGRAM_BOT_TOKEN в файле .env")

    database_path = Path(os.getenv("DATABASE_PATH", "data/subscriptions.sqlite3"))
    interval_minutes = int(os.getenv("MONITOR_INTERVAL_MINUTES", "12"))
    if not 10 <= interval_minutes <= 15:
        raise RuntimeError("MONITOR_INTERVAL_MINUTES должно быть от 10 до 15")
    return Config(
        telegram_bot_token=token,
        database_path=database_path,
        grok_api_key=os.getenv("GROK_API_KEY", "").strip(),
        grok_base_url=os.getenv(
            "GROK_BASE_URL", "https://api-ru.podpiski-neiroseti.shop/v1"
        ).strip().rstrip("/"),
        grok_model=os.getenv("GROK_MODEL", "grok-4.7").strip(),
        monitor_interval_minutes=interval_minutes,
    )
