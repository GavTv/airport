from datetime import date
from pathlib import Path

import aiosqlite

from ticketbot.storage.database import connect


async def create_subscription(
    database_path: Path,
    *,
    user_id: int,
    origin_code: str,
    origin_name: str,
    destination_code: str,
    destination_name: str,
    travel_date: date,
    track_availability: bool,
    track_price: bool,
) -> int:
    async with connect(database_path) as db:
        cursor = await db.execute(
            """
            INSERT INTO subscriptions (
                telegram_user_id, origin_code, origin_name,
                destination_code, destination_name, travel_date,
                track_availability, track_price
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                origin_code,
                origin_name,
                destination_code,
                destination_name,
                travel_date.isoformat(),
                int(track_availability),
                int(track_price),
            ),
        )
        await db.commit()
        return cursor.lastrowid


async def list_subscriptions(database_path: Path, user_id: int) -> list[dict]:
    async with connect(database_path) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """SELECT * FROM subscriptions
               WHERE telegram_user_id = ? AND active = 1
               ORDER BY travel_date, id""",
            (user_id,),
        )
        return [dict(row) for row in await cursor.fetchall()]


async def list_monitoring_subscriptions(database_path: Path) -> list[dict]:
    async with connect(database_path) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """SELECT * FROM subscriptions
               WHERE active = 1 AND travel_date >= ?
               ORDER BY travel_date, id""",
            (date.today().isoformat(),),
        )
        return [dict(row) for row in await cursor.fetchall()]


async def update_subscription_snapshot(
    database_path: Path,
    subscription_id: int,
    *,
    price_rub: int | None,
    available: bool,
) -> tuple[int | None, int | None]:
    """Persist a successful provider result and return the previous values."""
    async with connect(database_path) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT last_price_rub, last_available FROM subscriptions WHERE id = ?",
            (subscription_id,),
        )
        row = await cursor.fetchone()
        if row is None:
            return None, None
        await db.execute(
            """UPDATE subscriptions
               SET last_price_rub = ?, last_available = ?
               WHERE id = ? AND active = 1""",
            (price_rub, int(available), subscription_id),
        )
        await db.commit()
        return row["last_price_rub"], row["last_available"]


async def delete_subscription(database_path: Path, user_id: int, subscription_id: int) -> bool:
    async with connect(database_path) as db:
        cursor = await db.execute(
            "DELETE FROM subscriptions WHERE id = ? AND telegram_user_id = ?",
            (subscription_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0
