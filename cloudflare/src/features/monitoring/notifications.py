from datetime import date


def notification_text(row: dict, snapshot: dict) -> str | None:
    route = f"{row['origin_name']} → {row['destination_name']}"
    travel_date = date.fromisoformat(row["travel_date"]).strftime("%d.%m.%Y")
    previous_price = row["last_price_rub"]
    previous_available = row["last_available"]
    details = []
    if previous_available is None:
        details.append("Начал отслеживать этот рейс.")
        if row["track_availability"]:
            availability = "места есть" if snapshot["available"] else "места не найдены"
            if snapshot["seats_left"]:
                availability += (
                    f" (в самом дешёвом тарифе найденного варианта: "
                    f"{snapshot['seats_left']} мест)"
                )
            details.append(f"Сейчас: {availability}.")
        if row["track_price"]:
            price = snapshot["min_price_rub"]
            details.append(
                "Цена пока не отображается: предложений нет."
                if price is None else f"Цена от {price:,} ₽.".replace(",", " ")
            )
    else:
        if row["track_availability"] and previous_available != int(snapshot["available"]):
            if snapshot["available"]:
                seats = (
                    f" В самом дешёвом тарифе найденного варианта: "
                    f"{snapshot['seats_left']} мест."
                    if snapshot["seats_left"] else ""
                )
                details.append(f"Появились билеты.{seats}")
            else:
                details.append("Билеты больше не отображаются в поиске.")
        price = snapshot["min_price_rub"]
        if row["track_price"] and previous_price != price:
            if price is None and previous_price is not None:
                details.append("Предложения с ценой больше не отображаются.")
            elif price is not None and previous_price is None:
                details.append(f"Появилась цена от {price:,} ₽.".replace(",", " "))
            elif price is not None:
                details.append(
                    f"Цена изменилась: {previous_price:,} ₽ → {price:,} ₽.".replace(",", " ")
                )
    if not details:
        return None
    return f"✈️ {route}\nДата: {travel_date}\n\n" + "\n".join(details)
