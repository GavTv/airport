def value(obj, key: str):
    try:
        return obj[key]
    except (KeyError, TypeError, AttributeError):
        return getattr(obj, key)


async def db_rows(db, sql: str, *params) -> list[dict]:
    statement = db.prepare(sql)
    if params:
        statement = statement.bind(*params)
    results = value(await statement.all(), "results")
    columns = (
        "id", "telegram_user_id", "origin_code", "origin_name",
        "destination_code", "destination_name", "travel_date",
        "track_availability", "track_price", "last_price_rub",
        "last_available", "step", "data_json",
    )
    rows = []
    for row in results:
        item = {}
        for column in columns:
            try:
                item[column] = value(row, column)
            except (KeyError, TypeError, AttributeError):
                pass
        rows.append(item)
    return rows


async def d1_run(db, sql: str, *params):
    statement = db.prepare(sql)
    if params:
        statement = statement.bind(*params)
    return await statement.run()
