"""Điểm khởi chạy chính của Telegram bot."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys

from telegram import Update

from bot.app import create_application
from bot.config import ConfigError, load_settings
from bot.health import start_health_server, stop_health_server


def configure_logging(log_path: Path | None = None) -> None:
    """Cấu hình ghi log ra console và file xoay vòng (logs/bot.log)."""
    log_format = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    formatter = logging.Formatter(log_format)

    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=2 * 1024 * 1024,  # 2 MB mỗi file
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        handlers.append(file_handler)

    for handler in handlers:
        handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    for old_handler in list(root_logger.handlers):
        root_logger.removeHandler(old_handler)
        if not isinstance(old_handler, logging.StreamHandler):
            old_handler.close()
    for handler in handlers:
        root_logger.addHandler(handler)

    # Tránh ghi URL request (có thể chứa BOT_TOKEN) ra log INFO
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def main() -> None:
    """Nạp cấu hình, khởi tạo bot và chạy chế độ polling."""
    configure_logging()
    logger = logging.getLogger(__name__)

    try:
        settings = load_settings()
    except ConfigError as exc:
        logger.error("%s", exc)
        sys.exit(1)

    # Bật ghi log ra file sau khi đọc đường dẫn từ cấu hình
    configure_logging(settings.log_path)
    logger.info("Đang ghi log vào file: %s", settings.log_path)

    health_server = None
    try:
        if settings.health_check_port is not None:
            health_server = start_health_server(settings.health_check_port)

        application = create_application(settings)
        logger.info("Bot đang khởi động... Nhấn Ctrl+C để dừng.")
        application.run_polling(allowed_updates=Update.ALL_TYPES)
    except KeyboardInterrupt:
        logger.info("Đã nhận Ctrl+C, bot đã dừng.")
    except Exception:
        logger.exception("Bot dừng do lỗi không mong muốn.")
        sys.exit(1)
    finally:
        stop_health_server(health_server)


if __name__ == "__main__":
    main()
