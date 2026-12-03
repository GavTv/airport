import hmac
import logging
from datetime import date
from urllib.parse import urlparse

from bot.handlers import handle_update
from features.monitoring.service import apply_monitor_snapshots, list_monitor_searches
from workers import Response, WorkerEntrypoint


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        path = urlparse(str(request.url)).path.rstrip("/")
        if request.method == "GET" and path in ("", "/health"):
            return Response.json({"status": "ok"})
        if path in ("/monitor/searches", "/monitor/snapshots"):
            expected = getattr(self.env, "MONITOR_SHARED_SECRET", "")
            received = request.headers.get("Authorization", "")
            if not expected or not hmac.compare_digest(
                received, f"Bearer {expected}"
            ):
                return Response("Unauthorized", status=401)
            if request.method == "GET" and path == "/monitor/searches":
                return Response.json({"searches": await list_monitor_searches(self.env)})
            if request.method == "POST" and path == "/monitor/snapshots":
                try:
                    payload = await request.json()
                    snapshots = _validated_snapshots(payload)
                    processed = await apply_monitor_snapshots(self.env, snapshots)
                except ValueError:
                    return Response("Invalid monitor payload", status=400)
                except Exception:
                    logger.exception("Failed to apply external monitor snapshots")
                    return Response("Monitor update failed", status=500)
                return Response.json({"processed": processed})
            return Response("Method not allowed", status=405)
        if request.method != "POST" or path != "/telegram":
            return Response("Not found", status=404)

        expected = getattr(self.env, "TELEGRAM_WEBHOOK_SECRET", "")
        received = request.headers.get("X-Telegram-Bot-Api-Secret-Token")
        if not expected or received != expected:
            return Response("Unauthorized", status=401)
        try:
            update = await request.json()
            await handle_update(self.env, update)
        except Exception:
            logger.exception("Failed to handle Telegram update")
            return Response("Update handling failed", status=500)
        return Response("ok")


def _validated_snapshots(payload) -> list[dict]:
    snapshots = payload.get("snapshots") if isinstance(payload, dict) else None
    if not isinstance(snapshots, list) or len(snapshots) > 100:
        raise ValueError("Invalid snapshot list")
    validated = []
    for item in snapshots:
        if not isinstance(item, dict):
            raise ValueError("Invalid snapshot")
        origin = item.get("origin_code")
        destination = item.get("destination_code")
        travel_date = item.get("travel_date")
        available = item.get("available")
        price = item.get("min_price_rub")
        seats = item.get("seats_left")
        if (
            not isinstance(origin, str)
            or not isinstance(destination, str)
            or len(origin) != 3
            or len(destination) != 3
            or not isinstance(travel_date, str)
            or type(available) is not bool
        ):
            raise ValueError("Invalid snapshot fields")
        try:
            date.fromisoformat(travel_date)
        except ValueError as exc:
            raise ValueError("Invalid travel date") from exc
        if price is not None and (type(price) is not int or price < 0):
            raise ValueError("Invalid fare")
        if seats is not None and (type(seats) is not int or seats < 0):
            raise ValueError("Invalid seat count")
        validated.append({
            "origin_code": origin,
            "destination_code": destination,
            "travel_date": travel_date,
            "available": available,
            "min_price_rub": price,
            "seats_left": seats,
        })
    return validated
