import asyncio
import logging
from collections import defaultdict
from datetime import date
from pathlib import Path

from aiogram import Bot

from ticketbot.features.subscriptions.repository import (
    list_monitoring_subscriptions,
    update_subscription_snapshot,
)
from ticketbot.providers.yamal_websky import (
    TicketProviderError,
    TicketSnapshot,
    YamalWebSkyProvider,
)

logger = logging.getLogger(__name__)


def _build_notification(
    subscription: dict,
    snapshot: TicketSnapshot,
    previous_price: int | None,
    previous_available: int | None,
) -> str | None:
    route = f"{subscription['origin_name']} → {subscription['destination_name']}"
    travel_date = date.fromisoformat(subscription["travel_date"]).strftime("%d.%m.%Y")
    details: list[str] = []

    if previous_available is None:
        details.append("Начал отслеживать этот рейс.")
        if subscription["track_availability"]:
            availability = "места есть" if snapshot.available else "места не найдены"
            if snapshot.seats_left:
                availability += (
                    f" (в самом дешёвом тарифе найденного варианта: "
                    f"{snapshot.seats_left} мест)"
                )
            details.append(f"Сейчас: {availability}.")
        if subscription["track_price"]:
            if snapshot.min_price_rub is None:
                details.append("Цена пока не отображается: предложений нет.")
            else:
                details.append(f"Цена от {snapshot.min_price_rub:,} ₽.".replace(",", " "))
    else:
        if subscription["track_availability"] and previous_available != int(snapshot.available):
            if snapshot.available:
                seats = (
                    f" В самом дешёвом тарифе найденного варианта: "
                    f"{snapshot.seats_left} мест."
                    if snapshot.seats_left else ""
                )
                details.append(f"Появились билеты.{seats}")
            else:
                details.append("Билеты больше не отображаются в поиске.")
        if subscription["track_price"] and previous_price != snapshot.min_price_rub:
            if snapshot.min_price_rub is None:
                details.append("Предложения с ценой больше не отображаются.")
            elif previous_price is None:
                details.append(f"Появилась цена от {snapshot.min_price_rub:,} ₽.".replace(",", " "))
            else:
                details.append(
                    f"Цена изменилась: {previous_price:,} ₽ → "
                    f"{snapshot.min_price_rub:,} ₽.".replace(",", " ")
                )

    if not details:
        return None
    return f"✈️ {route}\nДата: {travel_date}\n\n" + "\n".join(details)


async def check_subscriptions(bot: Bot, database_path: Path) -> None:
    subscriptions = await list_monitoring_subscriptions(database_path)
    if not subscriptions:
        return

    grouped: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for item in subscriptions:
        key = (
            item["origin_code"],
            item["destination_code"],
            item["travel_date"],
        )
        grouped[key].append(item)

    async with YamalWebSkyProvider() as provider:
        for (origin, destination, travel_date), items in grouped.items():
            try:
                snapshot = await provider.search(
                    origin_code=origin,
                    destination_code=destination,
                    travel_date=date.fromisoformat(travel_date),
                )
            except TicketProviderError:
                logger.exception(
                    "Ticket search failed for %s → %s on %s; keeping last snapshot",
                    origin,
                    destination,
                    travel_date,
                )
                continue

            for item in items:
                previous_price, previous_available = await update_subscription_snapshot(
                    database_path,
                    item["id"],
                    price_rub=snapshot.min_price_rub,
                    available=snapshot.available,
                )
                message = _build_notification(
                    item, snapshot, previous_price, previous_available
                )
                if message:
                    try:
                        await bot.send_message(item["telegram_user_id"], message)
                    except Exception:
                        logger.exception(
                            "Could not notify Telegram user %s for subscription %s",
                            item["telegram_user_id"],
                            item["id"],
                        )


async def run_monitor(bot: Bot, database_path: Path, interval_minutes: int) -> None:
    while True:
        try:
            await check_subscriptions(bot, database_path)
        except Exception:
            logger.exception("Subscription monitoring cycle failed")
        await asyncio.sleep(interval_minutes * 60)
