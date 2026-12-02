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
                  track_availability, track_price, last_price_rub, last_available
           FROM subscriptions WHERE active = 1 AND travel_date >= ?
           ORDER BY travel_date, id""",
        moscow_today().isoformat(),
    )
    grouped = defaultdict(list)
    for row in rows:
        key = (row["origin_code"], row["destination_code"], row["travel_date"])
        grouped[key].append(row)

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
        for row in subscriptions:
            message = notification_text(row, snapshot)
            await d1_run(
                env.DB,
                """UPDATE subscriptions SET last_price_rub = ?, last_available = ?
                   WHERE id = ? AND active = 1""",
                snapshot["min_price_rub"],
                int(snapshot["available"]),
                row["id"],
            )
            if message:
                try:
                    await send_message(env, row["telegram_user_id"], message)
                except Exception:
                    logger.exception("Could not notify Telegram subscription %s", row["id"])
