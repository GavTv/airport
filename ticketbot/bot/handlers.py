from datetime import date
import os
from pathlib import Path

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from dotenv import load_dotenv

from ticketbot.bot.keyboards import (
    city_keyboard,
    main_menu,
    subscription_list_keyboard,
    tracking_keyboard,
)
from ticketbot.bot.states import SubscriptionFlow
from ticketbot.features.subscriptions.cities import city_by_code
from ticketbot.features.subscriptions.repository import (
    create_subscription,
    delete_subscription,
    list_subscriptions,
)


router = Router()
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")


def database_path() -> Path:
    load_dotenv()
    return Path(os.getenv("DATABASE_PATH", "data/subscriptions.sqlite3"))


@router.message(CommandStart())
async def start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "Привет! Я помогу следить за билетами на рейсы авиакомпании «Ямал».\n"
        "Выбери действие:", reply_markup=main_menu()
    )


@router.message(Command("cancel"))
async def cancel_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Создание подписки отменено.", reply_markup=main_menu())


@router.callback_query(F.data == "sub:menu")
async def menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("Выбери действие:", reply_markup=main_menu())
    await callback.answer()


@router.callback_query(F.data == "sub:cancel")
async def cancel_callback(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("Создание подписки отменено.", reply_markup=main_menu())
    await callback.answer()


@router.callback_query(F.data == "sub:new")
async def begin_subscription(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(SubscriptionFlow.origin)
    await callback.message.edit_text(
        "Выбери город вылета:", reply_markup=city_keyboard("sub:origin")
    )
    await callback.answer()


@router.callback_query(SubscriptionFlow.origin, F.data.startswith("sub:origin:"))
async def choose_origin(callback: CallbackQuery, state: FSMContext) -> None:
    city = city_by_code(callback.data.rsplit(":", 1)[1])
    if city is None:
        await callback.answer("Неизвестный город", show_alert=True)
        return
    await state.update_data(origin_code=city.code, origin_name=city.name)
    await state.set_state(SubscriptionFlow.destination)
    await callback.message.edit_text(
        f"Вылет из: {city.name}\nВыбери город прилёта:",
        reply_markup=city_keyboard("sub:destination"),
    )
    await callback.answer()


@router.callback_query(SubscriptionFlow.destination, F.data.startswith("sub:destination:"))
async def choose_destination(callback: CallbackQuery, state: FSMContext) -> None:
    city = city_by_code(callback.data.rsplit(":", 1)[1])
    if city is None:
        await callback.answer("Неизвестный город", show_alert=True)
        return
    data = await state.get_data()
    if city.code == data.get("origin_code"):
        await callback.answer("Город прилёта должен отличаться от вылета", show_alert=True)
        return
    await state.update_data(destination_code=city.code, destination_name=city.name)
    await state.set_state(SubscriptionFlow.travel_date)
    await callback.message.edit_text(
        f"Маршрут: {data['origin_name']} → {city.name}\n"
        "Введи дату вылета в формате ГГГГ-ММ-ДД, например 2026-12-03.\n"
        "Отмена: /cancel"
    )
    await callback.answer()


@router.message(SubscriptionFlow.travel_date, F.text)
async def choose_date(message: Message, state: FSMContext) -> None:
    try:
        travel_date = date.fromisoformat(message.text.strip())
    except ValueError:
        await message.answer("Не распознал дату. Пример правильного формата: 2026-12-03.")
        return
    if travel_date < date.today():
        await message.answer("Дата уже прошла. Введи сегодняшнюю или будущую дату.")
        return

    await state.update_data(travel_date=travel_date.isoformat())
    await message.answer("Что отслеживать?", reply_markup=tracking_keyboard())


@router.callback_query(F.data.startswith("sub:mode:"))
async def save_subscription(callback: CallbackQuery, state: FSMContext) -> None:
    if await state.get_state() != SubscriptionFlow.travel_date.state:
        await callback.answer("Начни создание подписки заново через меню.", show_alert=True)
        return

    data = await state.get_data()
    mode = callback.data.rsplit(":", 1)[1]
    await create_subscription(
        database_path(),
        user_id=callback.from_user.id,
        origin_code=data["origin_code"],
        origin_name=data["origin_name"],
        destination_code=data["destination_code"],
        destination_name=data["destination_name"],
        travel_date=date.fromisoformat(data["travel_date"]),
        track_availability=mode in ("both", "availability"),
        track_price=mode in ("both", "price"),
    )
    await state.clear()
    await callback.message.edit_text(
        f"Подписка сохранена: {data['origin_name']} → {data['destination_name']}\n"
        f"Дата: {date.fromisoformat(data['travel_date']):%d.%m.%Y}\n\n"
        "Буду проверять билеты примерно каждые 12 минут и сообщать об изменении "
        "наличия или цены.",
        reply_markup=main_menu(),
    )
    await callback.answer()


@router.callback_query(F.data == "sub:list")
async def show_subscriptions(callback: CallbackQuery) -> None:
    subscriptions = await list_subscriptions(database_path(), callback.from_user.id)
    if not subscriptions:
        await callback.message.edit_text("Активных подписок пока нет.", reply_markup=main_menu())
    else:
        lines = [
            f"{item['origin_name']} → {item['destination_name']} · "
            f"{date.fromisoformat(item['travel_date']):%d.%m.%Y}"
            for item in subscriptions
        ]
        await callback.message.edit_text(
            "Твои подписки:\n" + "\n".join(lines) + "\n\nВыбери подписку для удаления:",
            reply_markup=subscription_list_keyboard(subscriptions),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("sub:delete:"))
async def remove_subscription(callback: CallbackQuery) -> None:
    subscription_id = int(callback.data.rsplit(":", 1)[1])
    deleted = await delete_subscription(
        database_path(), callback.from_user.id, subscription_id
    )
    subscriptions = await list_subscriptions(database_path(), callback.from_user.id)
    if not subscriptions:
        text = "Подписка удалена." if deleted else "Подписка не найдена."
        await callback.message.edit_text(text, reply_markup=main_menu())
    else:
        lines = [
            f"{item['origin_name']} → {item['destination_name']} · "
            f"{date.fromisoformat(item['travel_date']):%d.%m.%Y}"
            for item in subscriptions
        ]
        await callback.message.edit_text(
            ("Подписка удалена.\n\n" if deleted else "Подписка не найдена.\n\n")
            + "Твои подписки:\n"
            + "\n".join(lines)
            + "\n\nВыбери подписку для удаления:",
            reply_markup=subscription_list_keyboard(subscriptions),
        )
    await callback.answer()
