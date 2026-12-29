"""Đọc và kiểm tra cấu hình từ biến môi trường / file .env."""

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv

# Thư mục gốc của project (chứa main.py và .env)
BASE_DIR = Path(__file__).resolve().parent.parent

# Giá trị mặc định trong file .env mẫu
PLACEHOLDER_TOKEN = "your_bot_token_here"


class ConfigError(ValueError):
    """Lỗi khi cấu hình bot bị thiếu hoặc không hợp lệ."""


@dataclass(frozen=True)
class Settings:
    """Chứa toàn bộ cấu hình cần thiết để chạy bot."""

    bot_token: str
    db_path: Path
    log_path: Path
    health_check_port: int | None = None


def load_settings() -> Settings:
    """Nạp biến môi trường từ file .env và trả về đối tượng Settings."""
    load_dotenv(BASE_DIR / ".env")

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if not bot_token or bot_token == PLACEHOLDER_TOKEN or ":" not in bot_token:
        raise ConfigError(
            "Chưa cấu hình BOT_TOKEN hợp lệ.\n"
            "Hãy mở file .env và dán token thật từ @BotFather (dạng 1234567890:ABCdef...)."
        )

    raw_db_path = os.getenv("DB_PATH", "data/bot.db").strip() or "data/bot.db"
    db_path = Path(raw_db_path)
    if not db_path.is_absolute():
        db_path = BASE_DIR / db_path

    raw_log_path = os.getenv("LOG_PATH", "logs/bot.log").strip() or "logs/bot.log"
    log_path = Path(raw_log_path)
    if not log_path.is_absolute():
        log_path = BASE_DIR / log_path

    raw_port = os.getenv("PORT", "").strip()
    health_check_port: int | None = None
    if raw_port:
        try:
            health_check_port = int(raw_port)
        except ValueError as exc:
            raise ConfigError(f"Biến môi trường PORT không hợp lệ: '{raw_port}'.") from exc
        if not (1 <= health_check_port <= 65535):
            raise ConfigError("Biến môi trường PORT phải nằm trong khoảng 1..65535.")

    return Settings(
        bot_token=bot_token,
        db_path=db_path,
        log_path=log_path,
        health_check_port=health_check_port,
    )
