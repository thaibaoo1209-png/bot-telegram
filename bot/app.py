"""Khởi tạo Application và đăng ký toàn bộ handlers của bot."""

import logging

from telegram.ext import Application, ApplicationBuilder, CommandHandler, MessageHandler, filters

from bot.config import Settings
from bot.database import Database
from bot.handlers.general import (
    BOT_COMMANDS,
    error_handler,
    help_command,
    start_command,
    unknown_command,
)
from bot.handlers.games import chanle_command, taixiu_command
from bot.handlers.middleware import command_guard_middleware
from bot.handlers.notes import clear_notes_command, note_command, notes_command
from bot.handlers.todos import (
    clear_todos_command,
    done_command,
    todo_command,
    todos_command,
)
from bot.handlers.utility import (
    convert_command,
    decide_command,
    quote_command,
    remind_command,
    summary_command,
)
from bot.rate_limit import RateLimiter

logger = logging.getLogger(__name__)


async def _post_init(application: Application) -> None:
    """Đồng bộ menu lệnh gợi ý với Telegram ngay sau khi bot khởi động."""
    try:
        await application.bot.set_my_commands(BOT_COMMANDS)
        logger.info("Đã đăng ký menu %d lệnh với Telegram.", len(BOT_COMMANDS))
    except Exception:
        logger.warning("Không thể đăng ký menu lệnh với Telegram.", exc_info=True)


def create_application(settings: Settings) -> Application:
    """Khởi tạo DB, tạo Application và gắn các handler."""
    db = Database(settings.db_path)
    db.init_db()
    logger.info("Đã khởi tạo SQLite database tại: %s", settings.db_path)

    application = (
        ApplicationBuilder()
        .token(settings.bot_token)
        .post_init(_post_init)
        .build()
    )

    # Chia sẻ instance Database & RateLimiter cho tất cả handler qua bot_data
    application.bot_data["db"] = db
    application.bot_data["rate_limiter"] = RateLimiter(
        max_calls=8,
        window_seconds=10.0,
        command_cooldowns={
            "summary": 5.0,
            "taixiu": 2.5,
            "tx": 2.5,
            "chanle": 2.5,
            "cl": 2.5,
        },
        notify_cooldown=6.0,
    )

    # Middleware chạy trước (group=-1): ghi log mọi lệnh & chống spam nhẹ
    application.add_handler(
        MessageHandler(filters.COMMAND, command_guard_middleware),
        group=-1,
    )

    # Đăng ký các lệnh cơ bản
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))

    # Todo
    application.add_handler(CommandHandler("todo", todo_command))
    application.add_handler(CommandHandler("todos", todos_command))
    application.add_handler(CommandHandler("done", done_command))
    application.add_handler(CommandHandler("clear_todos", clear_todos_command))

    # Note
    application.add_handler(CommandHandler("note", note_command))
    application.add_handler(CommandHandler("notes", notes_command))
    application.add_handler(CommandHandler("clear_notes", clear_notes_command))

    # Tiện ích
    application.add_handler(CommandHandler("decide", decide_command))
    application.add_handler(CommandHandler("remind", remind_command))
    application.add_handler(CommandHandler("summary", summary_command))
    application.add_handler(CommandHandler("convert", convert_command))
    application.add_handler(CommandHandler("quote", quote_command))

    # Mini-game xúc xắc
    application.add_handler(CommandHandler(["taixiu", "tx"], taixiu_command))
    application.add_handler(CommandHandler(["chanle", "cl"], chanle_command))

    # Xử lý lệnh không tồn tại (phải đặt sau các CommandHandler hợp lệ)
    application.add_handler(MessageHandler(filters.COMMAND, unknown_command))

    # Global error handler
    application.add_error_handler(error_handler)

    return application
