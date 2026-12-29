"""Handler cho các lệnh ghi chú cá nhân: /note, /notes, /clear_notes."""

import html
import logging

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from bot.utils import extract_command_arg, get_database, reply_html_chunks

logger = logging.getLogger(__name__)


async def note_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Lưu một ghi chú mới cho user hiện tại."""
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return

    content = extract_command_arg(message.text)
    if not content:
        await message.reply_text(
            "💡 Bạn muốn ghi chú điều gì?\n"
            "Ví dụ: <code>/note Hẹn họp nhóm lúc 9h sáng mai</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    db = get_database(context)
    number = db.add_note(user.id, content)
    logger.info("User %s added note #%s", user.id, number)

    await message.reply_text(
        f"📝 Đã lưu ghi chú <b>#{number}</b> cho bạn!\n"
        f"💬 {html.escape(content)}",
        parse_mode=ParseMode.HTML,
    )


async def notes_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Hiển thị toàn bộ ghi chú riêng của user hiện tại."""
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return

    db = get_database(context)
    notes = db.list_notes(user.id)

    if not notes:
        await message.reply_text(
            "📭 Bạn chưa có ghi chú nào.\n"
            "Lưu nhanh điều cần nhớ bằng: <code>/note &lt;nội dung&gt;</code> ✨",
            parse_mode=ParseMode.HTML,
        )
        return

    lines = [
        f"<b>{note.number}.</b> 📌 {html.escape(note.content)}\n     <i>🕒 {note.created_at} UTC</i>"
        for note in notes
    ]
    header = "<b>🗒 Sổ tay ghi chú của bạn</b>\n━━━━━━━━━━━━━━━"
    footer = (
        f"📊 Tổng: <b>{len(notes)}</b> ghi chú.\n"
        "💡 Gõ <code>/clear_notes</code> nếu muốn dọn sạch sổ tay."
    )
    await reply_html_chunks(message, lines, header=header, footer=footer)


async def clear_notes_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Xóa toàn bộ ghi chú của user hiện tại."""
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return

    db = get_database(context)
    deleted_count = db.clear_notes(user.id)

    if deleted_count == 0:
        await message.reply_text(
            "📭 Sổ tay ghi chú của bạn vốn đang trống rồi nè!",
        )
        return

    logger.info("User %s cleared %d notes", user.id, deleted_count)
    await message.reply_text(
        f"🧹 Đã dọn sạch <b>{deleted_count}</b> ghi chú của bạn.\n"
        "Sẵn sàng cho những ý tưởng mới! ✨",
        parse_mode=ParseMode.HTML,
    )
