"""Các hàm parse và kiểm tra dữ liệu đầu vào (thuần stdlib, dễ unit test)."""

from datetime import date, datetime
import math

# Giới hạn nhắc nhở tối đa 7 ngày (10080 phút)
MAX_REMIND_MINUTES = 7 * 24 * 60


def parse_todo_input(raw_text: str) -> tuple[str, str | None]:
    """Tách nội dung todo và deadline tùy chọn theo cú pháp: <nội dung> | YYYY-MM-DD.

    Raises:
        ValueError: Khi nội dung rỗng hoặc deadline không đúng định dạng YYYY-MM-DD.
    """
    cleaned = raw_text.strip()
    if not cleaned:
        raise ValueError("Vui lòng nhập nội dung todo.")

    if "|" not in cleaned:
        return (cleaned, None)

    content_part, due_part = cleaned.rsplit("|", 1)
    content = content_part.strip()
    raw_due = due_part.strip()

    if not content:
        raise ValueError(
            "Bạn chưa nhập nội dung todo trước dấu '|'.\n"
            "Ví dụ: /todo Học bài | 2026-12-30"
        )

    if not raw_due:
        raise ValueError(
            "Bạn chưa nhập ngày hạn sau dấu '|'.\n"
            "Định dạng đúng: YYYY-MM-DD (ví dụ: 2026-12-30)."
        )

    try:
        parsed_date = datetime.strptime(raw_due, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(
            f"Ngày hạn '{raw_due}' không hợp lệ.\n"
            "Hãy nhập theo định dạng YYYY-MM-DD, ví dụ: /todo Học bài | 2026-12-30"
        ) from exc

    return (content, parsed_date.isoformat())


def get_deadline_status(
    due_date_str: str | None,
    is_done: bool,
    today: date | None = None,
) -> str:
    """Xác định trạng thái deadline của một todo.

    Trả về một trong các giá trị: 'none', 'done', 'overdue', 'today', 'upcoming'.
    """
    if not due_date_str:
        return "none"
    if is_done:
        return "done"

    reference = today if today is not None else date.today()
    due = date.fromisoformat(due_date_str)
    if due < reference:
        return "overdue"
    if due == reference:
        return "today"
    return "upcoming"


def parse_remind_input(raw_text: str) -> tuple[float, str]:
    """Tách số phút và nội dung nhắc nhở theo cú pháp: <phút> <nội dung>.

    Raises:
        ValueError: Khi thiếu tham số, số phút không hợp lệ hoặc vượt giới hạn.
    """
    parts = raw_text.strip().split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        raise ValueError(
            "Cú pháp chưa đúng.\n"
            "Ví dụ: /remind 15 Uống nước và nghỉ mắt"
        )

    raw_minutes = parts[0].replace(",", ".")
    content = parts[1].strip()

    try:
        minutes = float(raw_minutes)
    except ValueError as exc:
        raise ValueError(
            "Số phút không hợp lệ. Vui lòng nhập một số dương, ví dụ: /remind 10 Kiểm tra email"
        ) from exc

    if not math.isfinite(minutes) or minutes <= 0:
        raise ValueError("Số phút phải lớn hơn 0. Ví dụ: /remind 5 Nghỉ giải lao")

    if minutes > MAX_REMIND_MINUTES:
        raise ValueError(
            f"Thời gian nhắc nhở tối đa là {MAX_REMIND_MINUTES} phút (7 ngày)."
        )

    return (minutes, content)


def format_minutes(minutes: float) -> str:
    """Hiển thị số phút ngắn gọn, thân thiện tiếng Việt."""
    if float(minutes).is_integer():
        return f"{int(minutes)} phút"
    if minutes < 1:
        seconds = max(1, round(minutes * 60))
        return f"{seconds} giây"
    return f"{minutes:g} phút"
