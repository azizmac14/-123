import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from bot.config import load_settings
from bot.database import Database
from bot.handlers import get_routers
from bot.network import SystemProxyAiohttpSession
from bot.services.business import BusinessService


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    settings = load_settings()
    database = Database(settings.database_path)
    await database.initialize()

    service = BusinessService(database)
    dispatcher = Dispatcher()
    for router in get_routers(service):
        dispatcher.include_router(router)

    bot = Bot(
        token=settings.bot_token,
        session=SystemProxyAiohttpSession(proxy_url=settings.bot_proxy),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()


def run() -> None:
    asyncio.run(main())
