"""Logic thuần cho 2 mini-game xúc xắc: Tài Xỉu và Chẵn Lẻ."""

import random

DICE_FACES: dict[int, str] = {
    1: "⚀",
    2: "⚁",
    3: "⚂",
    4: "⚃",
    5: "⚄",
    6: "⚅",
}

ROLLING_GLYPHS: tuple[str, ...] = ("🎲", "⚀", "⚁", "⚂", "⚃", "⚄", "⚅")

# Các cách nhập cược hợp lệ (không phân biệt hoa/thường, hỗ trợ cả có dấu & không dấu)
_TAI_ALIASES = frozenset({"tài", "tai"})
_XIU_ALIASES = frozenset({"xỉu", "xiu"})
_CHAN_ALIASES = frozenset({"chẵn", "chan"})
_LE_ALIASES = frozenset({"lẻ", "le"})


def roll_dice(count: int, rng: random.Random | None = None) -> list[int]:
    """Tung `count` viên xúc xắc 6 mặt (giá trị từ 1 đến 6)."""
    if count < 1:
        raise ValueError("Số lượng xúc xắc phải >= 1.")
    chooser = rng if rng is not None else random
    return [chooser.randint(1, 6) for _ in range(count)]


def format_dice_faces(dice: list[int]) -> str:
    """Chuyển danh sách số chấm thành chuỗi emoji xúc xắc tương ứng."""
    return "  ".join(DICE_FACES.get(value, "🎲") for value in dice)


def build_rolling_frame(dice_count: int, previous: str = "") -> str:
    """Sinh một khung hình xúc xắc đang lăn, đảm bảo khác khung hình trước đó."""
    for _ in range(5):
        frame = "  ".join(random.choice(ROLLING_GLYPHS) for _ in range(dice_count))
        if frame != previous:
            return frame
    return "  ".join("🎲" for _ in range(dice_count))


def evaluate_taixiu(dice: list[int]) -> tuple[int, str]:
    """Tính tổng và kết quả Tài Xỉu cho 3 viên xúc xắc.

    - Tổng 11–17 → "Tài"
    - Tổng 4–10  → "Xỉu"
    - Tổng 3 hoặc 18 (bộ ba 1-1-1 / 6-6-6) → "Bão"
    """
    if len(dice) != 3:
        raise ValueError("Tài Xỉu cần đúng 3 viên xúc xắc.")

    total = sum(dice)
    if total in (3, 18):
        return (total, "Bão")
    if 11 <= total <= 17:
        return (total, "Tài")
    return (total, "Xỉu")


def is_triple(dice: list[int]) -> bool:
    """Kiểm tra cả 3 viên xúc xắc có giống hệt nhau (tam hoa) hay không."""
    return len(dice) == 3 and dice[0] == dice[1] == dice[2]


def evaluate_chanle(die: int) -> str:
    """Trả về 'Chẵn' hoặc 'Lẻ' theo số chấm của 1 viên xúc xắc."""
    if not (1 <= die <= 6):
        raise ValueError("Số chấm xúc xắc phải nằm trong khoảng 1..6.")
    return "Chẵn" if die % 2 == 0 else "Lẻ"


def parse_taixiu_bet(raw_arg: str) -> str | None:
    """Parse lựa chọn cược của /taixiu hoặc /tx. Trả về None nếu user chỉ xem kết quả."""
    cleaned = raw_arg.strip().lower()
    if not cleaned:
        return None
    if cleaned in _TAI_ALIASES:
        return "Tài"
    if cleaned in _XIU_ALIASES:
        return "Xỉu"
    raise ValueError(
        "Lựa chọn chưa đúng. Hãy dùng /tx, /tx tài hoặc /tx xỉu nhé!"
    )


def parse_chanle_bet(raw_arg: str) -> str | None:
    """Parse lựa chọn cược của /chanle hoặc /cl. Trả về None nếu user chỉ xem kết quả."""
    cleaned = raw_arg.strip().lower()
    if not cleaned:
        return None
    if cleaned in _CHAN_ALIASES:
        return "Chẵn"
    if cleaned in _LE_ALIASES:
        return "Lẻ"
    raise ValueError(
        "Lựa chọn chưa đúng. Hãy dùng /cl, /cl chẵn hoặc /cl lẻ nhé!"
    )
