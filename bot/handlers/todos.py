"""Handler cho các lệnh quản lý todo: /todo, /todos, /done, /clear_todos."""

import html
import logging

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from bot.parsers import get_deadline_status, parse_todo_input
from bot.utils import extract_command_arg, get_database, reply_html_chunks

logger = logging.getLogger(__name__)


async def todo_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Thêm một todo mới (có thể kèm deadline YYYY-MM-DD) cho user hiện tại."""
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return

    raw_arg = extract_command_arg(message.text)
    if not raw_arg:
        await message.reply_text(
            "💡 Bạn muốn thêm việc gì nào?\n\n"
            "• Không deadline: <code>/todo Mua sữa tươi</code>\n"
            "• Có deadline: <code>/todo Học bài | 2026-12-30</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    try:
        content, due_date = parse_todo_input(raw_arg)
    except ValueError as exc:
        await message.reply_text(
            f"⚠️ {html.escape(str(exc))}",
            parse_mode=ParseMode.HTML,
        )
        return

    db = get_database(context)
    number = db.add_todo(user.id, content, due_date=due_date)
    logger.info("User %s added todo #%s (due=%s)", user.id, number, due_date)

    reply = f"✅ Đã thêm todo <b>#{number}</b>!\n📌 {html.escape(content)}"
    if due_date:
        deadline_status = get_deadline_status(due_date, is_done=False)
        if deadline_status == "overdue":
            reply += f"\n🚨 Hạn: <b>{due_date}</b> <i>(Đã quá hạn — làm sớm nhé!)</i>"
        elif deadline_status == "today":
            reply += f"\n📅 Hạn: <b>{due_date}</b> <i>(Hôm nay)</i>"
        else:
            reply += f"\n📅 Hạn: <code>{due_date}</code>"

    await message.reply_text(reply, parse_mode=ParseMode.HTML)


async def todos_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Hiển thị danh sách todo riêng của user, kèm deadline và cảnh báo quá hạn."""
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return

    db = get_database(context)
    todos = db.list_todos(user.id)

    if not todos:
        await message.reply_text(
            "📭 Danh sách todo của bạn đang trống.\n"
            "Thêm việc mới bằng: <code>/todo Học bài | 2026-12-30</code> ✨",
            parse_mode=ParseMode.HTML,
        )
        return

    done_count = 0
    overdue_count = 0
    lines: list[str] = []

    for item in todos:
        escaped_content = html.escape(item.content)
        deadline_status = get_deadline_status(item.due_date, item.is_done)

        if item.is_done:
            done_count += 1
            line = f"<b>{item.number}.</b> ✅ <s>{escaped_content}</s>"
            if item.due_date:
                line += f"\n     <i>📅 Hạn: {item.due_date}</i>"
        elif deadline_status == "overdue":
            overdue_count += 1
            line = (
                f"<b>{item.number}.</b> 🚨 {escaped_content}\n"
                f"     ⏰ Hạn: <b>{item.due_date}</b> <i>(Quá hạn!)</i>"
            )
        elif deadline_status == "today":
            line = (
                f"<b>{item.number}.</b> ⏳ {escaped_content}\n"
                f"     📅 Hạn: <b>{item.due_date}</b> <i>(Hôm nay)</i>"
            )
        else:
            line = f"<b>{item.number}.</b> ⬜ {escaped_content}"
            if item.due_date:
                line += f"\n     📅 Hạn: <code>{item.due_date}</code>"

        lines.append(line)

    pending_count = len(todos) - done_count
    header = "<b>📋 Danh sách Todo của bạn</b>\n━━━━━━━━━━━━━━━"

    stats = f"📊 Tổng: <b>{len(todos)}</b> · Chưa xong: <b>{pending_count}</b> · Xong: <b>{done_count}</b>"
    if overdue_count > 0:
        stats += f"\n🚨 Có <b>{overdue_count}</b> việc đã quá hạn — ưu tiên xử lý nha!"

    footer = (
        f"{stats}\n"
        "💡 Gõ <code>/done &lt;số&gt;</code> để hoàn thành · <code>/clear_todos</code> để xóa hết."
    )
    await reply_html_chunks(message, lines, header=header, footer=footer)


async def done_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Đánh dấu một todo đã hoàn thành dựa trên số thứ tự trong /todos."""
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return

    raw_number = extract_command_arg(message.text)
    if not raw_number:
        await message.reply_text(
            "💡 Bạn muốn đánh dấu xong việc số mấy?\nVí dụ: <code>/done 1</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    try:
        number = int(raw_number)
    except ValueError:
        await message.reply_text(
            "⚠️ Số thứ tự chưa đúng. Hãy nhập số nguyên dương, ví dụ: <code>/done 1</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    if number < 1:
        await message.reply_text("⚠️ Số thứ tự phải lớn hơn hoặc bằng 1 nhé.")
        return

    db = get_database(context)
    status, todo = db.mark_todo_done(user.id, number)

    if status == "not_found" or todo is None:
        await message.reply_text(
            f"🔍 Mình không tìm thấy todo số <b>#{number}</b>.\n"
            "Gõ /todos để kiểm tra lại danh sách nhé!",
            parse_mode=ParseMode.HTML,
        )
        return

    if status == "already_done":
        await message.reply_text(
            f"😄 Việc <b>#{todo.number}</b> bạn làm xong từ trước rồi nè:\n"
            f"<s>{html.escape(todo.content)}</s>",
            parse_mode=ParseMode.HTML,
        )
        return

    logger.info("User %s marked todo #%s done", user.id, todo.number)
    await message.reply_text(
        f"🎉 Tuyệt vời! Đã hoàn thành todo <b>#{todo.number}</b>:\n"
        f"✅ <s>{html.escape(todo.content)}</s>",
        parse_mode=ParseMode.HTML,
    )


async def clear_todos_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Xóa toàn bộ danh sách todo của user hiện tại."""
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return

    db = get_database(context)
    deleted_count = db.clear_todos(user.id)

    if deleted_count == 0:
        await message.reply_text(
            "📭 Bạn chưa có todo nào để xóa đâu.\n"
            "Thoải mái nghỉ ngơi hoặc thêm việc mới với <code>/todo &lt;nội dung&gt;</code> nhé!",
            parse_mode=ParseMode.HTML,
        )
        return

    logger.info("User %s cleared %d todos", user.id, deleted_count)
    await message.reply_text(
        f"🧹 Xong xuôi! Mình đã xóa sạch <b>{deleted_count}</b> todo của bạn.\n"
        "Bắt đầu lại thật nhẹ nhàng nhé! ✨",
        parse_mode=ParseMode.HTML,
    )
