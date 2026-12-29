"""Handler cho 2 mini-game xúc xắc có hoạt ảnh: /taixiu (/tx) và /chanle (/cl)."""

import asyncio
import html
import logging

from telegram import Message, Update
from telegram.constants import ParseMode
from telegram.error import BadRequest, RetryAfter
from telegram.ext import ContextTypes

from bot.games import (
    build_rolling_frame,
    evaluate_chanle,
    evaluate_taixiu,
    format_dice_faces,
    is_triple,
    parse_chanle_bet,
    parse_taixiu_bet,
    roll_dice,
)
from bot.utils import extract_command_arg

logger = logging.getLogger(__name__)

# Cấu hình hoạt ảnh mượt (~1.8 giây tổng cộng, tránh spam editMessageText)
ANIMATION_STEPS = 3
ANIMATION_DELAY_SECONDS = 0.45
FINAL_REVEAL_DELAY_SECONDS = 0.45

ROLLING_CAPTIONS = (
    "Đang lắc xúc xắc...",
    "Xúc xắc đang xoay tròn...",
    "Sắp dừng rồi nè...",
    "Chuẩn bị mở bát!",
)


def _format_bet_banner(bet: str | None) -> str:
    if not bet:
        return ""
    return f"\n🎯 Bạn chọn: <b>{html.escape(bet)}</b>"


def _format_bet_outcome(bet: str | None, outcome: str) -> str:
    """Tạo dòng kết quả thắng/thua vui vẻ nếu user có đặt cược."""
    if not bet:
        return "\n<i>(Chế độ xem — thêm tài/xỉu hoặc chẵn/lẻ để đoán thử nhé!)</i>"
    if outcome == "Bão":
        return f"\n💥 Ra <b>Bão</b>! Không tính Tài hay Xỉu — ván này hòa nha! 😅"
    if bet == outcome:
        return f"\n🎉 <b>CHUẨN XÁC!</b> Bạn chọn <b>{html.escape(bet)}</b> — thắng giòn giã rồi! 🥳"
    return f"\n😅 Tiếc quá! Bạn chọn <b>{html.escape(bet)}</b> nhưng về <b>{html.escape(outcome)}</b> — làm lại ván sau nha!"


async def animate_dice_roll(
    reply_target: Message,
    dice_count: int,
    title: str,
    bet: str | None = None,
) -> Message:
    """Gửi tin nhắn và tạo hoạt ảnh lăn xúc xắc trong ~1.8 giây bằng cách edit nhiều lần."""
    bet_banner = _format_bet_banner(bet)
    previous_frame = build_rolling_frame(dice_count)
    initial_text = (
        f"<b>{html.escape(title)}</b>{bet_banner}\n"
        "━━━━━━━━━━━━━━━\n"
        f"{previous_frame}\n"
        f"<i>{ROLLING_CAPTIONS[0]}</i>"
    )
    sent_message = await reply_target.reply_text(initial_text, parse_mode=ParseMode.HTML)

    for step in range(1, ANIMATION_STEPS + 1):
        await asyncio.sleep(ANIMATION_DELAY_SECONDS)
        frame = build_rolling_frame(dice_count, previous=previous_frame)
        previous_frame = frame
        caption = ROLLING_CAPTIONS[min(step, len(ROLLING_CAPTIONS) - 1)]
        frame_text = (
            f"<b>{html.escape(title)}</b>{bet_banner}\n"
            "━━━━━━━━━━━━━━━\n"
            f"{frame}\n"
            f"<i>{caption}</i>"
        )
        try:
            await sent_message.edit_text(frame_text, parse_mode=ParseMode.HTML)
        except RetryAfter as exc:
            await asyncio.sleep(min(float(exc.retry_after), 2.0))
        except BadRequest as exc:
            logger.debug("Bỏ qua frame animation: %s", exc)

    await asyncio.sleep(FINAL_REVEAL_DELAY_SECONDS)
    return sent_message


async def taixiu_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Mini-game Tài Xỉu 3 viên xúc xắc: /taixiu (/tx) [tài|xỉu]."""
    message = update.effective_message
    if message is None:
        return

    raw_arg = extract_command_arg(message.text)
    try:
        bet = parse_taixiu_bet(raw_arg)
    except ValueError as exc:
        await message.reply_text(
            f"⚠️ {html.escape(str(exc))}\n"
            "Ví dụ: <code>/tx tài</code>, <code>/tx xỉu</code> hoặc <code>/tx</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    anim_message = await animate_dice_roll(
        reply_target=message,
        dice_count=3,
        title="🎲 Mini-game Tài Xỉu",
        bet=bet,
    )

    dice = roll_dice(3)
    total, outcome = evaluate_taixiu(dice)
    dice_numbers = " - ".join(str(value) for value in dice)
    dice_faces = format_dice_faces(dice)
    triple_note = " 💥 <i>(Tam hoa!)</i>" if is_triple(dice) else ""
    outcome_line = _format_bet_outcome(bet, outcome)

    result_text = (
        "<b>🎲 Mini-game Tài Xỉu</b>\n"
        "━━━━━━━━━━━━━━━\n"
        f"{dice_faces}\n\n"
        f"🎲 Kết quả: <b>{dice_numbers}</b> | Tổng: <b>{total}</b> → <b>{outcome}</b>{triple_note}"
        f"{outcome_line}"
    )
    await anim_message.edit_text(result_text, parse_mode=ParseMode.HTML)


async def chanle_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Mini-game Chẵn Lẻ 1 viên xúc xắc: /chanle (/cl) [chẵn|lẻ]."""
    message = update.effective_message
    if message is None:
        return

    raw_arg = extract_command_arg(message.text)
    try:
        bet = parse_chanle_bet(raw_arg)
    except ValueError as exc:
        await message.reply_text(
            f"⚠️ {html.escape(str(exc))}\n"
            "Ví dụ: <code>/cl chẵn</code>, <code>/cl lẻ</code> hoặc <code>/cl</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    anim_message = await animate_dice_roll(
        reply_target=message,
        dice_count=1,
        title="🎲 Mini-game Chẵn Lẻ",
        bet=bet,
    )

    die = roll_dice(1)[0]
    outcome = evaluate_chanle(die)
    die_face = format_dice_faces([die])
    outcome_line = _format_bet_outcome(bet, outcome)

    result_text = (
        "<b>🎲 Mini-game Chẵn Lẻ</b>\n"
        "━━━━━━━━━━━━━━━\n"
        f"{die_face}\n\n"
        f"🎲 Kết quả: <b>{die}</b> → <b>{outcome}</b>"
        f"{outcome_line}"
    )
    await anim_message.edit_text(result_text, parse_mode=ParseMode.HTML)
