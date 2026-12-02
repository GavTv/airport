from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite


@asynccontextmanager
async def connect(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(path) as db:
        yield db


async def init_database(path: Path) -> None:
    async with connect(path) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_user_id INTEGER NOT NULL,
                origin_code TEXT NOT NULL,
                origin_name TEXT NOT NULL,
                destination_code TEXT NOT NULL,
                destination_name TEXT NOT NULL,
                travel_date TEXT NOT NULL,
                track_availability INTEGER NOT NULL,
                track_price INTEGER NOT NULL,
                last_price_rub INTEGER,
                last_available INTEGER,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        await db.commit()
