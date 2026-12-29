"""Các hàm tiện ích dùng chung cho handlers."""

from telegram import Message
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from bot.database import Database

# Giới hạn độ dài tin nhắn của Telegram là 4096 ký tự; chừa biên an toàn cho tag HTML
TELEGRAM_MAX_MESSAGE_LENGTH = 4000


def get_database(context: ContextTypes.DEFAULT_TYPE) -> Database:
    """Lấy instance Database đã gắn vào application.bot_data."""
    return context.application.bot_data["db"]


def extract_command_arg(text: str | None) -> str:
    """Tách phần nội dung sau lệnh, giữ nguyên xuống dòng nếu người dùng nhập nhiều dòng."""
    if not text:
        return ""
    parts = text.split(maxsplit=1)
    return parts[1].strip() if len(parts) > 1 else ""


async def reply_html_chunks(
    message: Message,
    lines: list[str],
    header: str = "",
    footer: str = "",
) -> None:
    """Gửi danh sách dòng dạng HTML, tự tách nhiều tin nhắn nếu vượt giới hạn Telegram."""
    chunks: list[str] = []
    current_lines: list[str] = [header] if header else []

    for line in lines:
        candidate = "\n".join(current_lines + [line])
        if len(candidate) > TELEGRAM_MAX_MESSAGE_LENGTH and current_lines:
            chunks.append("\n".join(current_lines))
            current_lines = [line]
        else:
            current_lines.append(line)

    if current_lines:
        chunks.append("\n".join(current_lines))

    if footer:
        last_with_footer = f"{chunks[-1]}\n\n{footer}" if chunks else footer
        if chunks and len(last_with_footer) <= TELEGRAM_MAX_MESSAGE_LENGTH:
            chunks[-1] = last_with_footer
        else:
            chunks.append(footer)

    for chunk in chunks:
        await message.reply_text(chunk, parse_mode=ParseMode.HTML)
