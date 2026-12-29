"""Middleware ghi log lệnh quan trọng và giới hạn tần suất (rate limit) tránh spam."""

import logging
import math

from telegram import Update
from telegram.ext import ApplicationHandlerStop, ContextTypes

from bot.rate_limit import RateLimiter

logger = logging.getLogger("bot.audit")

# Các lệnh không log nội dung nhạy cảm (hoặc cắt ngắn để gọn file log)
MAX_LOG_ARG_LENGTH = 120


def _parse_command_name(text: str | None) -> tuple[str | None, str]:
    """Tách tên lệnh (bỏ @botname) và phần đối số rút gọn từ tin nhắn."""
    if not text or not text.startswith("/"):
        return (None, "")
    parts = text.split(maxsplit=1)
    cmd_token = parts[0][1:].split("@", 1)[0].lower()
    arg = parts[1].replace("\n", " ").strip() if len(parts) > 1 else ""
    if len(arg) > MAX_LOG_ARG_LENGTH:
        arg = arg[:MAX_LOG_ARG_LENGTH] + "..."
    return (cmd_token, arg)


async def command_guard_middleware(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Chạy trước mọi CommandHandler để ghi log lệnh và chặn spam nhẹ."""
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return

    command, arg_preview = _parse_command_name(message.text)
    if not command:
        return

    rate_limiter: RateLimiter | None = context.application.bot_data.get("rate_limiter")
    if rate_limiter is not None:
        result = rate_limiter.check(user.id, command=command)
        if not result.allowed:
            wait_seconds = max(1, math.ceil(result.retry_after))
            logger.warning(
                "RATE_LIMIT | user=%s (@%s) | cmd=/%s | retry_after=%ss",
                user.id,
                user.username or "-",
                command,
                wait_seconds,
            )
            if result.should_notify:
                await message.reply_text(
                    f"⏳ Bạn thao tác hơi nhanh rồi! Vui lòng đợi khoảng {wait_seconds} giây rồi thử lại nhé."
                )
            raise ApplicationHandlerStop

    chat_id = update.effective_chat.id if update.effective_chat else "-"
    logger.info(
        "COMMAND | user=%s (@%s) | chat=%s | cmd=/%s | args=%r",
        user.id,
        user.username or "-",
        chat_id,
        command,
        arg_preview,
    )
