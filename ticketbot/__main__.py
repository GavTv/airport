import asyncio
import logging

from aiogram import Bot, Dispatcher

from ticketbot.bot.handlers import router
from ticketbot.config import load_config
from ticketbot.features.monitoring.service import run_monitor
from ticketbot.providers.grok import GrokClient
from ticketbot.storage.database import init_database


async def main() -> None:
    config = load_config()
    await init_database(config.database_path)

    bot = Bot(token=config.telegram_bot_token)
    dispatcher = Dispatcher()
    dispatcher["grok_client"] = (
        GrokClient(
            api_key=config.grok_api_key,
            base_url=config.grok_base_url,
            model=config.grok_model,
        )
        if config.grok_api_key
        else None
    )
    dispatcher.include_router(router)
    monitor_task = asyncio.create_task(
        run_monitor(bot, config.database_path, config.monitor_interval_minutes)
    )
    try:
        await dispatcher.start_polling(bot)
    finally:
        monitor_task.cancel()
        await bot.session.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
