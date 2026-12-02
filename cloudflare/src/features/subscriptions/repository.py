import json

from shared.database import db_rows, d1_run, value


async def get_state(db, user_id: int) -> dict | None:
    rows = await db_rows(
        db,
        "SELECT step, data_json FROM user_states WHERE telegram_user_id = ?",
        user_id,
    )
    if not rows:
        return None
    return {"step": rows[0]["step"], "data": json.loads(rows[0]["data_json"])}


async def save_state(db, user_id: int, step: str, data: dict):
    await d1_run(
        db,
        """INSERT INTO user_states (telegram_user_id, step, data_json)
           VALUES (?, ?, ?)
           ON CONFLICT(telegram_user_id) DO UPDATE SET
             step = excluded.step, data_json = excluded.data_json""",
        user_id,
        step,
        json.dumps(data, ensure_ascii=False),
    )


async def clear_state(db, user_id: int):
    await d1_run(db, "DELETE FROM user_states WHERE telegram_user_id = ?", user_id)


async def list_subscriptions(db, user_id: int) -> list[dict]:
    return await db_rows(
        db,
        """SELECT id, origin_name, destination_name, travel_date
           FROM subscriptions WHERE telegram_user_id = ? AND active = 1
           ORDER BY travel_date, id""",
        user_id,
    )


async def create_subscription(db, user_id: int, route: dict, mode: str):
    await d1_run(
        db,
        """INSERT INTO subscriptions (
             telegram_user_id, origin_code, origin_name, destination_code,
             destination_name, travel_date, track_availability, track_price
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        user_id,
        route["origin_code"],
        route["origin_name"],
        route["destination_code"],
        route["destination_name"],
        route["travel_date"],
        int(mode in ("both", "availability")),
        int(mode in ("both", "price")),
    )


async def delete_subscription(db, user_id: int, subscription_id: int) -> bool:
    result = await d1_run(
        db,
        "DELETE FROM subscriptions WHERE id = ? AND telegram_user_id = ?",
        subscription_id,
        user_id,
    )
    return value(value(result, "meta"), "changes") > 0
