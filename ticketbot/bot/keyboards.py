from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from ticketbot.features.subscriptions.cities import CITIES


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Новая подписка", callback_data="sub:new")],
            [InlineKeyboardButton(text="📋 Мои подписки", callback_data="sub:list")],
        ]
    )


def city_keyboard(prefix: str) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=city.name, callback_data=f"{prefix}:{city.code}")]
        for city in CITIES
    ]
    rows.append([InlineKeyboardButton(text="Отмена", callback_data="sub:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def tracking_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Билеты и цена", callback_data="sub:mode:both")],
            [InlineKeyboardButton(text="Только наличие", callback_data="sub:mode:availability")],
            [InlineKeyboardButton(text="Только цена", callback_data="sub:mode:price")],
            [InlineKeyboardButton(text="Отмена", callback_data="sub:cancel")],
        ]
    )


def subscription_list_keyboard(subscriptions: list[dict]) -> InlineKeyboardMarkup:
    rows = []
    for subscription in subscriptions:
        rows.append(
            [InlineKeyboardButton(
                text=(f"Удалить: {subscription['origin_name']} → "
                      f"{subscription['destination_name']} {subscription['travel_date']}"),
                callback_data=f"sub:delete:{subscription['id']}",
            )]
        )
    rows.append([InlineKeyboardButton(text="В меню", callback_data="sub:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
