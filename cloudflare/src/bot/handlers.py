from datetime import date

from bot.keyboards import (
    city_keyboard,
    main_menu,
    subscription_keyboard,
    tracking_keyboard,
)
from bot.telegram import answer_callback, edit_message, send_message
from features.subscriptions.cities import CITIES, CITY_NAMES
from features.subscriptions.repository import (
    clear_state,
    create_subscription,
    delete_subscription,
    get_state,
    list_subscriptions,
    save_state,
)
from shared.dates import moscow_today


async def show_subscriptions(env, chat_id: int, user_id: int, prefix: str = ""):
    rows = await list_subscriptions(env.DB, user_id)
    if not rows:
        text = (prefix + "\n\n" if prefix else "") + "Активных подписок пока нет."
        await send_message(env, chat_id, text, main_menu())
        return
    lines = [
        f"{row['origin_name']} → {row['destination_name']} · "
        f"{date.fromisoformat(row['travel_date']):%d.%m.%Y}"
        for row in rows
    ]
    await send_message(
        env,
        chat_id,
        (prefix + "\n\n" if prefix else "")
        + "Твои подписки:\n"
        + "\n".join(lines)
        + "\n\nВыбери подписку для удаления:",
        subscription_keyboard(rows),
    )


async def handle_message(env, message: dict):
    chat = message.get("chat") or {}
    if chat.get("type") != "private":
        return
    user_id = message["from"]["id"]
    chat_id = chat["id"]
    text = (message.get("text") or "").strip()

    if text.startswith("/start"):
        await clear_state(env.DB, user_id)
        await send_message(
            env,
            chat_id,
            "Привет! Я помогу следить за билетами на рейсы авиакомпании «Ямал».\n"
            "Выбери действие:",
            main_menu(),
        )
        return
    if text.startswith("/cancel"):
        await clear_state(env.DB, user_id)
        await send_message(env, chat_id, "Создание подписки отменено.", main_menu())
        return

    state = await get_state(env.DB, user_id)
    if state and state["step"] in ("origin", "destination"):
        normalized = " ".join(text.casefold().split())
        city = next(
            (
                (code, name)
                for code, name in CITIES
                if normalized in (name.casefold(), code.casefold())
            ),
            None,
        )
        if city is None:
            step_name = "вылета" if state["step"] == "origin" else "прилёта"
            await send_message(
                env,
                chat_id,
                f"Не нашёл такой город. Введи название из списка или выбери город {step_name} кнопкой ниже:",
                city_keyboard(
                    "sub:origin" if state["step"] == "origin" else "sub:destination",
                    CITIES,
                ),
            )
            return

        code, name = city
        if state["step"] == "origin":
            state["data"].update({"origin_code": code, "origin_name": name})
            await save_state(env.DB, user_id, "destination", state["data"])
            await send_message(
                env,
                chat_id,
                f"Вылет из: {name}\nВыбери или введи город прилёта:",
                city_keyboard("sub:destination", CITIES),
            )
            return

        if code == state["data"].get("origin_code"):
            await send_message(
                env,
                chat_id,
                "Город прилёта должен отличаться от города вылета. Выбери другой город:",
                city_keyboard("sub:destination", CITIES),
            )
            return
        state["data"].update({"destination_code": code, "destination_name": name})
        await save_state(env.DB, user_id, "travel_date", state["data"])
        await send_message(
            env,
            chat_id,
            f"Маршрут: {state['data']['origin_name']} → {name}\n"
            "Введи дату вылета в формате ГГГГ-ММ-ДД, например 2026-12-03.\n"
            "Отмена: /cancel",
        )
        return

    if state and state["step"] == "travel_date":
        try:
            travel_date = date.fromisoformat(text)
        except ValueError:
            await send_message(env, chat_id, "Не распознал дату. Пример: 2026-12-03.")
            return
        if travel_date < moscow_today():
            await send_message(env, chat_id, "Дата уже прошла. Введи сегодняшнюю или будущую дату.")
            return
        state["data"]["travel_date"] = travel_date.isoformat()
        await save_state(env.DB, user_id, "travel_date", state["data"])
        await send_message(env, chat_id, "Что отслеживать?", tracking_keyboard())


async def handle_callback(env, callback: dict):
    callback_id = callback["id"]
    user_id = callback["from"]["id"]
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    if chat.get("type") != "private":
        await answer_callback(env, callback_id)
        return
    chat_id = chat["id"]
    message_id = message["message_id"]
    data = callback.get("data", "")
    state = await get_state(env.DB, user_id)

    if data == "sub:new":
        await save_state(env.DB, user_id, "origin", {})
        await edit_message(
            env, chat_id, message_id, "Выбери город вылета:", city_keyboard("sub:origin", CITIES)
        )
    elif data == "sub:menu":
        await clear_state(env.DB, user_id)
        await edit_message(env, chat_id, message_id, "Выбери действие:", main_menu())
    elif data == "sub:cancel":
        await clear_state(env.DB, user_id)
        await edit_message(env, chat_id, message_id, "Создание подписки отменено.", main_menu())
    elif data.startswith("sub:origin:"):
        code = data.rsplit(":", 1)[1]
        if not state or state["step"] != "origin" or code not in CITY_NAMES:
            await answer_callback(env, callback_id, "Начни создание подписки заново.", True)
            return
        state["data"].update({"origin_code": code, "origin_name": CITY_NAMES[code]})
        await save_state(env.DB, user_id, "destination", state["data"])
        await edit_message(
            env,
            chat_id,
            message_id,
            f"Вылет из: {CITY_NAMES[code]}\nВыбери город прилёта:",
            city_keyboard("sub:destination", CITIES),
        )
    elif data.startswith("sub:destination:"):
        code = data.rsplit(":", 1)[1]
        if not state or state["step"] != "destination" or code not in CITY_NAMES:
            await answer_callback(env, callback_id, "Начни создание подписки заново.", True)
            return
        if code == state["data"].get("origin_code"):
            await answer_callback(env, callback_id, "Город прилёта должен отличаться от вылета.", True)
            return
        state["data"].update({"destination_code": code, "destination_name": CITY_NAMES[code]})
        await save_state(env.DB, user_id, "travel_date", state["data"])
        await edit_message(
            env,
            chat_id,
            message_id,
            f"Маршрут: {state['data']['origin_name']} → {CITY_NAMES[code]}\n"
            "Введи дату вылета в формате ГГГГ-ММ-ДД, например 2026-12-03.\n"
            "Отмена: /cancel",
            {"inline_keyboard": [[{"text": "Отмена", "callback_data": "sub:cancel"}]]},
        )
    elif data.startswith("sub:mode:"):
        mode = data.rsplit(":", 1)[1]
        if mode not in ("both", "availability", "price"):
            await answer_callback(env, callback_id, "Неизвестный режим отслеживания.", True)
            return
        if not state or state["step"] != "travel_date" or not state["data"].get("travel_date"):
            await answer_callback(env, callback_id, "Начни создание подписки заново через меню.", True)
            return
        route = state["data"]
        await create_subscription(env.DB, user_id, route, mode)
        await clear_state(env.DB, user_id)
        await edit_message(
            env,
            chat_id,
            message_id,
            f"Подписка сохранена: {route['origin_name']} → {route['destination_name']}\n"
            f"Дата: {date.fromisoformat(route['travel_date']):%d.%m.%Y}\n\n"
            "Буду проверять билеты примерно каждые 30 минут и сообщать об изменении "
            "наличия или цены.",
            main_menu(),
        )
    elif data == "sub:list":
        rows = await list_subscriptions(env.DB, user_id)
        if not rows:
            await edit_message(env, chat_id, message_id, "Активных подписок пока нет.", main_menu())
        else:
            lines = [
                f"{row['origin_name']} → {row['destination_name']} · "
                f"{date.fromisoformat(row['travel_date']):%d.%m.%Y}"
                for row in rows
            ]
            await edit_message(
                env,
                chat_id,
                message_id,
                "Твои подписки:\n" + "\n".join(lines) + "\n\nВыбери подписку для удаления:",
                subscription_keyboard(rows),
            )
    elif data.startswith("sub:delete:"):
        try:
            subscription_id = int(data.rsplit(":", 1)[1])
        except ValueError:
            await answer_callback(env, callback_id, "Подписка не найдена.", True)
            return
        deleted = await delete_subscription(env.DB, user_id, subscription_id)
        await show_subscriptions(
            env,
            chat_id,
            user_id,
            "Подписка удалена." if deleted else "Подписка не найдена.",
        )
    else:
        await answer_callback(env, callback_id, "Неизвестное действие.", True)
        return

    await answer_callback(env, callback_id)


async def handle_update(env, update: dict):
    if update.get("message"):
        await handle_message(env, update["message"])
    elif update.get("callback_query"):
        await handle_callback(env, update["callback_query"])
