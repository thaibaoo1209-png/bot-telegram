"""Handler cho các lệnh tiện ích: /decide, /remind."""

import html
import logging
import random

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from bot.parsers import format_minutes, parse_remind_input
from bot.converter import (
    ConversionError,
    SUPPORTED_CURRENCIES,
    convert_unit,
    format_value,
    parse_convert_input,
)
from bot.quotes import get_random_quote
from bot.summarizer import SummaryError, fetch_and_summarize
from bot.utils import extract_command_arg

logger = logging.getLogger(__name__)


async def decide_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Chọn ngẫu nhiên một phương án trong danh sách ngăn cách bởi dấu |."""
    message = update.effective_message
    if message is None:
        return

    raw_args = extract_command_arg(message.text)
    choices = [item.strip() for item in raw_args.split("|") if item.strip()]

    if len(choices) < 2:
        await message.reply_text(
            "🤔 Cho mình ít nhất <b>2 lựa chọn</b> (ngăn cách bằng dấu <code>|</code>) nhé!\n"
            "Ví dụ: <code>/decide Phở | Bún chả | Cơm tấm</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    picked = random.choice(choices)
    options_preview = " · ".join(html.escape(choice) for choice in choices)

    await message.reply_text(
        f"🎲 Mình đã quay ngẫu nhiên từ:\n<i>{options_preview}</i>\n\n"
        f"👉 Chốt kèo: <b>{html.escape(picked)}</b> ✨",
        parse_mode=ParseMode.HTML,
    )


async def _send_reminder(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Callback được JobQueue gọi khi tới giờ nhắc nhở."""
    job = context.job
    if job is None or job.chat_id is None:
        return

    data = job.data if isinstance(job.data, dict) else {}
    content = data.get("content", "")
    user_name = data.get("user_name", "bạn")

    text = (
        f"⏰ <b>Ting ting! Nhắc nhở cho {html.escape(user_name)}</b>\n"
        "━━━━━━━━━━━━━━━\n"
        f"🔔 {html.escape(content)}"
    )
    await context.bot.send_message(
        chat_id=job.chat_id,
        text=text,
        parse_mode=ParseMode.HTML,
    )


async def remind_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Hẹn giờ bot nhắc lại sau X phút."""
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if message is None or chat is None or user is None:
        return

    if context.job_queue is None:
        await message.reply_text(
            "⚠️ Tính năng nhắc nhở cần gói <code>job-queue</code>.\n"
            "Hãy chạy: <code>pip install \"python-telegram-bot[job-queue]\"</code> rồi khởi động lại bot nhé!",
            parse_mode=ParseMode.HTML,
        )
        return

    raw_arg = extract_command_arg(message.text)
    if not raw_arg:
        await message.reply_text(
            "⏰ Bạn muốn mình nhắc điều gì và sau bao lâu?\n"
            "Ví dụ: <code>/remind 15 Uống nước và nghỉ mắt</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    try:
        minutes, content = parse_remind_input(raw_arg)
    except ValueError as exc:
        await message.reply_text(
            f"⚠️ {html.escape(str(exc))}",
            parse_mode=ParseMode.HTML,
        )
        return

    user_name = user.first_name or "bạn"
    seconds = minutes * 60
    context.job_queue.run_once(
        _send_reminder,
        when=seconds,
        chat_id=chat.id,
        user_id=user.id,
        data={"content": content, "user_name": user_name},
    )

    duration_label = format_minutes(minutes)
    logger.info("User %s scheduled reminder in %s", user.id, duration_label)

    await message.reply_text(
        f"⏱️ Đã hẹn giờ! Mình sẽ nhắc bạn sau <b>{duration_label}</b>:\n"
        f"🔔 {html.escape(content)}\n\n"
        "<i>(Lưu ý: lịch nhắc lưu tạm trong bộ nhớ, sẽ reset nếu bot khởi động lại.)</i>",
        parse_mode=ParseMode.HTML,
    )


async def summary_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Tải và tóm tắt nội dung chính của một trang web."""
    message = update.effective_message
    if message is None:
        return

    raw_url = extract_command_arg(message.text)
    if not raw_url:
        await message.reply_text(
            "📰 Bạn hãy gửi kèm đường dẫn trang web muốn tóm tắt.\n"
            "Ví dụ: <code>/summary https://vi.wikipedia.org/wiki/Python</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    status_message = await message.reply_text("⏳ Đang đọc và tóm tắt trang web, chờ mình chút nhé...")

    try:
        summary = await fetch_and_summarize(raw_url)
    except SummaryError as exc:
        await status_message.edit_text(
            f"⚠️ {html.escape(str(exc))}",
        )
        return
    except Exception as exc:
        logger.warning("Lỗi khi tóm tắt URL '%s': %s", raw_url, exc)
        error_hint = "Trang web phản hồi quá chậm (timeout)." if "timeout" in type(exc).__name__.lower() else (
            "Không thể kết nối hoặc đọc nội dung từ đường dẫn này."
        )
        await status_message.edit_text(f"⚠️ {error_hint} Bạn thử kiểm tra lại URL hoặc thử lại sau nhé!")
        return

    safe_title = summary.title if len(summary.title) <= 200 else summary.title[:197].rstrip() + "..."
    safe_url = summary.url if len(summary.url) <= 400 else summary.url[:397].rstrip() + "..."
    bullets_html = "\n\n".join(f"• {html.escape(point)}" for point in summary.bullets)
    text = (
        f"📰 <b>{html.escape(safe_title)}</b>\n"
        "━━━━━━━━━━━━━━━\n"
        f"{bullets_html}\n\n"
        f"🔗 Nguồn: {html.escape(safe_url)}"
    )

    await status_message.edit_text(text, parse_mode=ParseMode.HTML)


async def convert_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Chuyển đổi tiền tệ phổ biến, độ dài và khối lượng."""
    message = update.effective_message
    if message is None:
        return

    raw_arg = extract_command_arg(message.text)
    if not raw_arg:
        currencies = ", ".join(sorted(SUPPORTED_CURRENCIES))
        await message.reply_text(
            "🔄 <b>Cách dùng lệnh chuyển đổi</b>\n"
            "<code>/convert &lt;số&gt; &lt;đơn vị từ&gt; &lt;đơn vị đến&gt;</code>\n\n"
            "📌 <b>Ví dụ:</b>\n"
            "• <code>/convert 100 usd vnd</code>\n"
            "• <code>/convert 5 km m</code>\n"
            "• <code>/convert 2.5 kg lb</code>\n\n"
            "📏 <b>Độ dài:</b> mm, cm, m, km, in, ft, yd, mi\n"
            "⚖️ <b>Khối lượng:</b> mg, g, kg, t, oz, lb\n"
            f"💱 <b>Tiền tệ:</b> {currencies}",
            parse_mode=ParseMode.HTML,
        )
        return

    try:
        amount, from_unit, to_unit = parse_convert_input(raw_arg)
        conv = await convert_unit(amount, from_unit, to_unit)
    except ConversionError as exc:
        await message.reply_text(f"⚠️ {html.escape(str(exc))}")
        return

    from_str = format_value(conv.amount, conv.from_unit, conv.category)
    to_str = format_value(conv.result, conv.to_unit, conv.category)
    icon = {"currency": "💱", "length": "📏", "weight": "⚖️"}.get(conv.category, "🔄")

    reply = (
        f"{icon} <b>Kết quả chuyển đổi</b>\n"
        "━━━━━━━━━━━━━━━\n"
        f"<code>{from_str} {conv.from_unit}</code>  =  <b>{to_str} {conv.to_unit}</b>"
    )
    if conv.category == "currency":
        if conv.is_fallback:
            reply += "\n\n<i>⚠️ Tạm thời không gọi được API tỷ giá; kết quả dùng tỷ giá tham khảo ước tính.</i>"
        elif conv.rate_updated_at:
            reply += f"\n\n<i>🕒 Cập nhật tỷ giá: {html.escape(conv.rate_updated_at)}</i>"

    await message.reply_text(reply, parse_mode=ParseMode.HTML)


async def quote_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Gửi một câu nói truyền cảm hứng ngẫu nhiên."""
    message = update.effective_message
    if message is None:
        return

    quote_text, author = get_random_quote()
    await message.reply_text(
        f"💬 <i>“{html.escape(quote_text)}”</i>\n"
        f"— <b>{html.escape(author)}</b> ✨",
        parse_mode=ParseMode.HTML,
    )
