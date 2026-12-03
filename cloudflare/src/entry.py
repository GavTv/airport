import logging
from urllib.parse import urlparse

from bot.handlers import handle_update
from features.monitoring.service import run_monitor
from workers import Response, WorkerEntrypoint


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        path = urlparse(str(request.url)).path.rstrip("/")
        if request.method == "GET" and path in ("", "/health"):
            return Response.json({"status": "ok"})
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

    async def scheduled(self, controller, env, ctx):
        logger.info("Starting ticket monitor for cron %s", controller.cron)
        await run_monitor(self.env)
        logger.info("Ticket monitor finished for cron %s", controller.cron)
