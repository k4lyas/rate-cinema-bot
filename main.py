import asyncio
import logging
import os
import sys

if os.name == "nt":
    import msvcrt
else:
    import fcntl

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramConflictError
from aiogram.types import BotCommand

from bot.config import BOT_TOKEN, LOCK_PATH, LOG_FILE
from bot.db import close_db, init_db
from bot.handlers import router, tmdb

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


def acquire_single_instance_lock():
    lock_file = open(LOCK_PATH, "a+")
    try:
        lock_file.seek(0)
        if os.name == "nt":
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (OSError, PermissionError):
        sys.stderr.write("Бот уже запущен. Выход.\n")
        sys.exit(1)
    return lock_file


async def start_health_server():
    port = os.getenv("PORT")
    if not port:
        return None

    from aiohttp import web

    async def handle(_request):
        return web.Response(text="OK")

    app = web.Application()
    app.router.add_get("/", handle)
    app.router.add_get("/health", handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(port))
    await site.start()
    logger.info(f"Health-check сервер запущен на порту {port}")
    return runner


async def main():
    await init_db()
    dp = Dispatcher()
    dp.include_router(router)

    health_runner = await start_health_server()
    try:
        while True:
            bot = Bot(token=BOT_TOKEN)
            try:
                await bot.delete_webhook(drop_pending_updates=False)
                await bot.set_my_commands(
                    [
                        BotCommand(command="start", description="Главное меню"),
                        BotCommand(command="trending", description="В тренде"),
                        BotCommand(command="ratings", description="Мои оценки"),
                        BotCommand(command="watchlist", description="Буду смотреть"),
                        BotCommand(command="random", description="Случайный фильм"),
                        BotCommand(command="stats", description="Моя статистика"),
                    ]
                )
                logger.info("Rate Cinema Bot успешно запущен!")
                await dp.start_polling(bot, polling_timeout=10)
            except TelegramConflictError:
                logger.error("Конфликт polling: другой экземпляр бота уже запущен!")
                await asyncio.sleep(5)
            except Exception as e:
                logger.warning(f"Ошибка связи с Telegram ({e}). Повтор через 5 секунд...")
            finally:
                try:
                    await bot.session.close()
                except Exception:
                    pass
            await asyncio.sleep(5)
    finally:
        await tmdb.close()
        await close_db()
        if health_runner is not None:
            await health_runner.cleanup()


if __name__ == "__main__":
    _lock_file = acquire_single_instance_lock()
    asyncio.run(main())
