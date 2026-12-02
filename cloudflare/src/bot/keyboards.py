def button(text: str, data: str) -> dict:
    return {"text": text, "callback_data": data}


def main_menu() -> dict:
    return {"inline_keyboard": [
        [button("➕ Новая подписка", "sub:new")],
        [button("📋 Мои подписки", "sub:list")],
    ]}


def city_keyboard(prefix: str, cities: tuple[tuple[str, str], ...]) -> dict:
    rows = [[button(name, f"{prefix}:{code}")] for code, name in cities]
    rows.append([button("Отмена", "sub:cancel")])
    return {"inline_keyboard": rows}


def tracking_keyboard() -> dict:
    return {"inline_keyboard": [
        [button("Билеты и цена", "sub:mode:both")],
        [button("Только наличие", "sub:mode:availability")],
        [button("Только цена", "sub:mode:price")],
        [button("Отмена", "sub:cancel")],
    ]}


def subscription_keyboard(rows: list[dict]) -> dict:
    buttons = [[button(
        f"Удалить: {row['origin_name']} → {row['destination_name']} {row['travel_date']}",
        f"sub:delete:{row['id']}",
    )] for row in rows]
    buttons.append([button("В меню", "sub:menu")])
    return {"inline_keyboard": buttons}
