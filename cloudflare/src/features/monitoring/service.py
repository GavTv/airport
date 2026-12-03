import logging

from bot.telegram import send_message
from features.monitoring.notifications import notification_text
from shared.database import db_rows, d1_run
from shared.dates import moscow_today


logger = logging.getLogger(__name__)


async def list_monitor_searches(env) -> list[dict]:
    return await db_rows(
        env.DB,
        """SELECT DISTINCT origin_code, destination_code, travel_date
           FROM subscriptions
           WHERE active = 1 AND travel_date >= ?
           ORDER BY travel_date, origin_code, destination_code""",
        moscow_today().isoformat(),
    )


async def apply_monitor_snapshots(env, snapshots: list[dict]) -> int:
    processed = 0
    for snapshot in snapshots:
        rows = await db_rows(
            env.DB,
            """SELECT id, telegram_user_id, origin_code, origin_name,
                      destination_code, destination_name, travel_date,
                      track_availability, track_price, last_price_rub, last_available,
                      pending_missing_count, pending_available_count
               FROM subscriptions
               WHERE active = 1 AND origin_code = ? AND destination_code = ?
                 AND travel_date = ?""",
            snapshot["origin_code"],
            snapshot["destination_code"],
            snapshot["travel_date"],
        )
        if not rows:
            continue
        await _apply_snapshot(env, rows, snapshot)
        processed += 1
    return processed


async def _apply_snapshot(env, subscriptions: list[dict], snapshot: dict):
    logger.info(
        "Applying verified ticket snapshot for %s → %s on %s: available=%s, min_price_rub=%s",
        snapshot["origin_code"],
        snapshot["destination_code"],
        snapshot["travel_date"],
        snapshot["available"],
        snapshot["min_price_rub"],
    )
    for row in subscriptions:
        if row["last_available"] is not None and int(snapshot["available"]) != row["last_available"]:
            counter = (
                "pending_available_count"
                if snapshot["available"] else "pending_missing_count"
            )
            try:
                if row[counter] < 1:
                    await d1_run(
                        env.DB,
                        """UPDATE subscriptions
                           SET pending_missing_count = ?, pending_available_count = ?
                           WHERE id = ? AND active = 1""",
                        0 if snapshot["available"] else row["pending_missing_count"] + 1,
                        row["pending_available_count"] + 1 if snapshot["available"] else 0,
                        row["id"],
                    )
                    logger.info(
                        "Holding availability transition for subscription %s after first search",
                        row["id"],
                    )
                    continue
            except Exception:
                logger.exception(
                    "Could not confirm availability for subscription %s",
                    row["id"],
                )
                continue
        try:
            message = notification_text(row, snapshot)
        except Exception:
            logger.exception("Could not build notification for subscription %s", row["id"])
            continue
        if message:
            try:
                await send_message(env, row["telegram_user_id"], message)
            except Exception:
                logger.exception("Could not notify Telegram subscription %s", row["id"])
                continue
        try:
            if snapshot["min_price_rub"] is None:
                await d1_run(
                    env.DB,
                    """UPDATE subscriptions SET last_price_rub = NULL,
                       last_available = ?, pending_missing_count = 0,
                       pending_available_count = 0
                       WHERE id = ? AND active = 1""",
                    int(snapshot["available"]),
                    row["id"],
                )
            else:
                await d1_run(
                    env.DB,
                    """UPDATE subscriptions SET last_price_rub = ?, last_available = ?,
                       pending_missing_count = 0, pending_available_count = 0
                       WHERE id = ? AND active = 1""",
                    snapshot["min_price_rub"],
                    int(snapshot["available"]),
                    row["id"],
                )
        except Exception:
            logger.exception("Could not update subscription %s", row["id"])
