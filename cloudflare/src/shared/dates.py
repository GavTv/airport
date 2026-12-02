from datetime import date, datetime, timedelta, timezone


def moscow_today() -> date:
    return (datetime.now(timezone.utc) + timedelta(hours=3)).date()
