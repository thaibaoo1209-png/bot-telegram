"""Handler cho các lệnh chung: /start, /help, lệnh lạ và xử lý lỗi toàn cục."""

import html
import logging

from telegram import BotCommand, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

logger = logging.getLogger(__name__)

# Danh sách lệnh đăng ký menu autocomplete trong Telegram
BOT_COMMANDS = [
    BotCommand("start", "Chào mừng và hướng dẫn nhanh"),
    BotCommand("help", "Liệt kê tất cả lệnh"),
    BotCommand("todo", "Thêm việc cần làm (có thể kèm hạn)"),
    BotCommand("todos", "Xem danh sách todo và hạn"),
    BotCommand("done", "Đánh dấu hoàn thành todo theo số"),
    BotCommand("clear_todos", "Xóa toàn bộ danh sách todo"),
    BotCommand("note", "Lưu một ghi chú mới"),
    BotCommand("notes", "Xem danh sách ghi chú"),
    BotCommand("clear_notes", "Xóa toàn bộ ghi chú"),
    BotCommand("remind", "Hẹn giờ nhắc nhở sau X phút"),
    BotCommand("decide", "Chọn ngẫu nhiên từ các lựa chọn"),
    BotCommand("summary", "Tóm tắt nội dung trang web"),
    BotCommand("convert", "Chuyển đổi tiền tệ, độ dài, khối lượng"),
    BotCommand("quote", "Lấy một câu quote truyền cảm hứng"),
    BotCommand("taixiu", "Mini-game Tài Xỉu 3 viên xúc xắc"),
    BotCommand("tx", "Chơi nhanh Tài Xỉu (/tx [tài|xỉu])"),
    BotCommand("chanle", "Mini-game Chẵn Lẻ 1 viên xúc xắc"),
    BotCommand("cl", "Chơi nhanh Chẵn Lẻ (/cl [chẵn|lẻ])"),
]

HELP_TEXT = (
    "<b>📚 Bảng điều khiển lệnh</b>\n"
    "━━━━━━━━━━━━━━━\n\n"
    "<b>✅ Quản lý Todo</b>\n"
    "• <code>/todo &lt;nội dung&gt;</code> — Thêm việc cần làm\n"
    "• <code>/todo &lt;nội dung&gt; | &lt;YYYY-MM-DD&gt;</code> — Thêm kèm deadline\n"
    "• <code>/todos</code> — Xem danh sách &amp; cảnh báo quá hạn\n"
    "• <code>/done &lt;số&gt;</code> — Đánh dấu hoàn thành\n"
    "• <code>/clear_todos</code> — Xóa toàn bộ todo của bạn\n\n"
    "<b>📝 Ghi chú cá nhân</b>\n"
    "• <code>/note &lt;nội dung&gt;</code> — Lưu ghi chú mới\n"
    "• <code>/notes</code> — Xem tất cả ghi chú\n"
    "• <code>/clear_notes</code> — Xóa toàn bộ ghi chú\n\n"
    "<b>⚡ Tiện ích nhanh</b>\n"
    "• <code>/remind &lt;phút&gt; &lt;nội dung&gt;</code> — Bot nhắc lại sau X phút\n"
    "• <code>/summary &lt;url&gt;</code> — Tóm tắt nội dung trang web\n"
    "• <code>/convert &lt;số&gt; &lt;từ&gt; &lt;đến&gt;</code> — Đổi tiền tệ, độ dài, khối lượng\n"
    "• <code>/decide &lt;A&gt; | &lt;B&gt; | ...</code> — Chọn ngẫu nhiên giúp bạn\n"
    "• <code>/quote</code> — Nhận một câu quote truyền cảm hứng\n\n"
    "<b>🎲 Mini-game xúc xắc</b>\n"
    "• <code>/taixiu</code> hoặc <code>/tx [tài|xỉu]</code> — Đổ 3 viên (Tài 11–17, Xỉu 4–10)\n"
    "• <code>/chanle</code> hoặc <code>/cl [chẵn|lẻ]</code> — Đổ 1 viên (Chẵn hoặc Lẻ)\n\n"
    "<b>💡 Hệ thống</b>\n"
    "• <code>/start</code> — Hiện lời chào &amp; hướng dẫn nhanh\n"
    "• <code>/help</code> — Hiện danh sách lệnh này\n\n"
    "<i>Dữ liệu todo &amp; note được lưu riêng cho từng tài khoản 🔐</i>"
)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Chào người dùng và hướng dẫn cách bắt đầu."""
    message = update.effective_message
    user = update.effective_user
    if message is None:
        return

    name = html.escape(user.first_name) if user and user.first_name else "bạn"
    welcome_text = (
        f"👋 Chào mừng <b>{name}</b> quay lại!\n"
        "━━━━━━━━━━━━━━━\n\n"
        "Mình là trợ lý cá nhân giúp bạn sắp xếp mỗi ngày gọn gàng hơn:\n"
        "✅ Quản lý <b>todo</b> riêng tư kèm deadline &amp; cảnh báo quá hạn\n"
        "📝 Lưu <b>ghi chú</b> nhanh mọi lúc, mọi nơi\n"
        "⏰ Hẹn giờ <b>nhắc nhở</b> đúng lúc bạn cần\n"
        "📰 <b>Tóm tắt</b> nhanh bài viết từ URL miễn phí\n"
        "🔄 <b>Chuyển đổi</b> tiền tệ, độ dài &amp; khối lượng\n"
        "🎲 <b>Chọn ngẫu nhiên</b> &amp; gửi <b>quote</b> truyền cảm hứng\n\n"
        "🚀 <b>Thử ngay nhé:</b>\n"
        "• <code>/todo Học bài | 2026-12-30</code>\n"
        "• <code>/remind 15 Uống một cốc nước</code>\n"
        "• <code>/convert 100 usd vnd</code>\n"
        "• <code>/tx tài</code> hoặc <code>/cl chẵn</code>\n"
        "• <code>/quote</code>\n\n"
        "Gõ /help để xem đầy đủ tất cả lệnh nha! ✨"
    )
    await message.reply_text(welcome_text, parse_mode=ParseMode.HTML)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Hiển thị danh sách đầy đủ các lệnh."""
    message = update.effective_message
    if message is None:
        return

    await message.reply_text(HELP_TEXT, parse_mode=ParseMode.HTML)


async def unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Phản hồi thân thiện khi người dùng nhập lệnh không tồn tại."""
    message = update.effective_message
    if message is None:
        return

    await message.reply_text(
        "🤔 Mình chưa quen lệnh này lắm.\n"
        "Bạn gõ /help để xem danh sách lệnh mình hỗ trợ nhé!",
    )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Ghi log exception và báo lỗi nhẹ nhàng cho người dùng."""
    logger.exception("Có lỗi xảy ra khi xử lý update: %s", update, exc_info=context.error)

    if isinstance(update, Update) and update.effective_message is not None:
        try:
            await update.effective_message.reply_text(
                "🙏 Ôi, có chút trục trặc khi xử lý yêu cầu của bạn.\n"
                "Bạn vui lòng thử lại sau giây lát nhé!"
            )
        except Exception:
            logger.warning("Không thể gửi thông báo lỗi tới người dùng.")
