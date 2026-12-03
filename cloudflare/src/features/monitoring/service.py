import logging
from collections import defaultdict

from bot.telegram import send_message
from providers.yamal_websky import WebSkyProvider
from shared.database import db_rows, d1_run
from shared.dates import moscow_today
from features.monitoring.notifications import notification_text


logger = logging.getLogger(__name__)


async def run_monitor(env):
    rows = await db_rows(
        env.DB,
        """SELECT id, telegram_user_id, origin_code, origin_name,
                  destination_code, destination_name, travel_date,
                  track_availability, track_price, last_price_rub, last_available,
                  pending_missing_count, pending_available_count
           FROM subscriptions WHERE active = 1 AND travel_date >= ?
           ORDER BY travel_date, id""",
        moscow_today().isoformat(),
    )
    grouped = defaultdict(list)
    for row in rows:
        key = (row["origin_code"], row["destination_code"], row["travel_date"])
        grouped[key].append(row)
    logger.info(
        "Checking %s active subscriptions across %s route-date searches",
        len(rows),
        len(grouped),
    )

    for (origin, destination, travel_date), subscriptions in grouped.items():
        try:
            snapshot = await WebSkyProvider().search(origin, destination, travel_date)
        except Exception:
            logger.exception(
                "Ticket search failed for %s → %s on %s; keeping last snapshot",
                origin,
                destination,
                travel_date,
            )
            continue
        logger.info(
            "Ticket search completed for %s → %s on %s: available=%s, min_price_rub=%s",
            origin,
            destination,
            travel_date,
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
                continue
            if message:
                try:
                    await send_message(env, row["telegram_user_id"], message)
                except Exception:
                    logger.exception("Could not notify Telegram subscription %s", row["id"])
