"""Unit test đơn giản cho database và các hàm parse (không cần token hay mạng)."""

import asyncio
from datetime import date
import json
from pathlib import Path
import socket
import sqlite3
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from bot.converter import (
    ConversionError,
    CurrencyRateCache,
    convert_unit,
    format_value,
    parse_convert_input,
)
from bot.database import Database
from bot.games import (
    DICE_FACES,
    build_rolling_frame,
    evaluate_chanle,
    evaluate_taixiu,
    format_dice_faces,
    is_triple,
    parse_chanle_bet,
    parse_taixiu_bet,
    roll_dice,
)
from bot.health import start_health_server, stop_health_server
from bot.parsers import (
    format_minutes,
    get_deadline_status,
    parse_remind_input,
    parse_todo_input,
)
from bot.quotes import QUOTES, get_random_quote
from bot.rate_limit import RateLimiter
from bot.summarizer import (
    SummaryError,
    extract_page_content,
    summarize_text,
    validate_public_url,
)

try:
    import bs4  # noqa: F401

    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False


class ParserTests(unittest.TestCase):
    """Kiểm thử parse todo/deadline và remind."""

    def test_parse_todo_without_deadline(self) -> None:
        self.assertEqual(parse_todo_input("Học Python"), ("Học Python", None))

    def test_parse_todo_with_deadline(self) -> None:
        self.assertEqual(
            parse_todo_input("học bài | 2026-12-30"),
            ("học bài", "2026-12-30"),
        )

    def test_parse_todo_keeps_earlier_pipe(self) -> None:
        self.assertEqual(
            parse_todo_input("A | B | 2026-12-30"),
            ("A | B", "2026-12-30"),
        )

    def test_parse_todo_invalid_cases(self) -> None:
        for bad_input in ("", "   ", "| 2026-12-30", "học bài |", "học bài | 30-12-2026", "học bài | 2026-02-30"):
            with self.subTest(bad_input=bad_input):
                with self.assertRaises(ValueError):
                    parse_todo_input(bad_input)

    def test_deadline_status(self) -> None:
        today = date(2026, 12, 29)
        self.assertEqual(get_deadline_status(None, False, today), "none")
        self.assertEqual(get_deadline_status("2026-12-28", True, today), "done")
        self.assertEqual(get_deadline_status("2026-12-28", False, today), "overdue")
        self.assertEqual(get_deadline_status("2026-12-29", False, today), "today")
        self.assertEqual(get_deadline_status("2026-12-30", False, today), "upcoming")

    def test_parse_remind_valid(self) -> None:
        self.assertEqual(parse_remind_input("15 Uống nước"), (15.0, "Uống nước"))
        self.assertEqual(parse_remind_input("0,5 Đứng dậy\nvươn vai"), (0.5, "Đứng dậy\nvươn vai"))

    def test_parse_remind_invalid(self) -> None:
        for bad_input in ("", "15", "0 Uống nước", "-5 Test", "abc Test", "99999 Quá lâu", "nan Test"):
            with self.subTest(bad_input=bad_input):
                with self.assertRaises(ValueError):
                    parse_remind_input(bad_input)

    def test_format_minutes(self) -> None:
        self.assertEqual(format_minutes(15.0), "15 phút")
        self.assertEqual(format_minutes(0.5), "30 giây")
        self.assertEqual(format_minutes(2.5), "2.5 phút")


class DatabaseTests(unittest.TestCase):
    """Kiểm thử CRUD SQLite, tách dữ liệu theo user và migration cột due_date."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "data" / "test.db"
        self.db = Database(self.db_path)
        self.db.init_db()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_todo_deadline_and_done_preserve_due_date(self) -> None:
        self.assertEqual(self.db.add_todo(1, "Học bài", due_date="2026-12-30"), 1)
        self.assertEqual(self.db.add_todo(1, "Mua sữa"), 2)

        todos = self.db.list_todos(1)
        self.assertEqual(todos[0].due_date, "2026-12-30")
        self.assertIsNone(todos[1].due_date)

        status, updated = self.db.mark_todo_done(1, 1)
        self.assertEqual(status, "updated")
        assert updated is not None
        self.assertTrue(updated.is_done)
        self.assertEqual(updated.due_date, "2026-12-30")

    def test_clear_todos_isolated_per_user(self) -> None:
        self.db.add_todo(1, "Việc A")
        self.db.add_todo(1, "Việc B")
        self.db.add_todo(2, "Việc C")

        self.assertEqual(self.db.clear_todos(1), 2)
        self.assertEqual(self.db.list_todos(1), [])
        self.assertEqual([t.content for t in self.db.list_todos(2)], ["Việc C"])
        self.assertEqual(self.db.clear_todos(1), 0)

    def test_clear_notes_isolated_per_user(self) -> None:
        self.db.add_note(1, "Ghi chú 1")
        self.db.add_note(2, "Ghi chú 2")

        self.assertEqual(self.db.clear_notes(1), 1)
        self.assertEqual(self.db.list_notes(1), [])
        self.assertEqual([n.content for n in self.db.list_notes(2)], ["Ghi chú 2"])
        self.assertEqual(self.db.clear_notes(1), 0)

    def test_init_db_migrates_legacy_todos_table(self) -> None:
        legacy_path = Path(self.temp_dir.name) / "legacy.db"
        conn = sqlite3.connect(legacy_path)
        conn.execute(
            """
            CREATE TABLE todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                content TEXT NOT NULL,
                is_done INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                completed_at TEXT
            )
            """
        )
        conn.execute(
            "INSERT INTO todos (user_id, content, is_done, created_at) VALUES (7, 'Todo cũ', 0, '2026-01-01 00:00:00')"
        )
        conn.commit()
        conn.close()

        migrated_db = Database(legacy_path)
        migrated_db.init_db()
        todos = migrated_db.list_todos(7)
        self.assertEqual(len(todos), 1)
        self.assertEqual(todos[0].content, "Todo cũ")
        self.assertIsNone(todos[0].due_date)


class RateLimiterTests(unittest.TestCase):
    """Kiểm thử sliding-window rate limit, cooldown riêng và notify-once."""

    def test_sliding_window_and_notify_cooldown(self) -> None:
        now = 100.0
        limiter = RateLimiter(
            max_calls=2,
            window_seconds=10.0,
            notify_cooldown=5.0,
            clock=lambda: now,
        )

        self.assertTrue(limiter.check(1, "todo").allowed)
        self.assertTrue(limiter.check(1, "todo").allowed)

        # Vượt giới hạn -> chặn và báo 1 lần
        blocked_1 = limiter.check(1, "todo")
        self.assertFalse(blocked_1.allowed)
        self.assertTrue(blocked_1.should_notify)

        # Spam liên tiếp trong notify_cooldown -> không spam cảnh báo lại
        now += 1.0
        blocked_2 = limiter.check(1, "todo")
        self.assertFalse(blocked_2.allowed)
        self.assertFalse(blocked_2.should_notify)

        # User khác không bị ảnh hưởng
        self.assertTrue(limiter.check(2, "todo").allowed)

        # Hết window -> cho phép lại
        now += 10.0
        self.assertTrue(limiter.check(1, "todo").allowed)

    def test_command_specific_cooldown(self) -> None:
        now = 50.0
        limiter = RateLimiter(
            max_calls=10,
            window_seconds=10.0,
            command_cooldowns={"summary": 5.0},
            clock=lambda: now,
        )

        self.assertTrue(limiter.check(1, "summary").allowed)
        self.assertFalse(limiter.check(1, "summary").allowed)
        self.assertTrue(limiter.check(1, "quote").allowed)

        now += 5.1
        self.assertTrue(limiter.check(1, "summary").allowed)


class QuoteTests(unittest.TestCase):
    """Kiểm thử danh sách quote."""

    def test_quotes_collection_valid(self) -> None:
        self.assertGreaterEqual(len(QUOTES), 20)
        for text, author in QUOTES:
            self.assertTrue(text.strip())
            self.assertTrue(author.strip())

        picked_text, picked_author = get_random_quote()
        self.assertIn((picked_text, picked_author), QUOTES)


class ConverterTests(unittest.TestCase):
    """Kiểm thử chuyển đổi độ dài, khối lượng và tiền tệ (API cache + fallback)."""

    def test_parse_convert_input(self) -> None:
        self.assertEqual(parse_convert_input("100 usd vnd"), (100.0, "USD", "VND"))
        self.assertEqual(parse_convert_input("10,5 kilometers meters"), (10.5, "km", "m"))
        self.assertEqual(parse_convert_input("2.5 kg to lb"), (2.5, "kg", "lb"))

        for bad in ("", "100 usd", "-5 km m", "abc km m"):
            with self.subTest(bad=bad):
                with self.assertRaises(ConversionError):
                    parse_convert_input(bad)

    def test_length_and_weight_conversions(self) -> None:
        km_to_m = asyncio.run(convert_unit(2.5, "km", "m"))
        self.assertAlmostEqual(km_to_m.result, 2500.0)
        self.assertEqual(format_value(km_to_m.result, "m", "length"), "2,500")

        kg_to_lb = asyncio.run(convert_unit(1, "kg", "lb"))
        self.assertAlmostEqual(kg_to_lb.result, 2.20462262, places=5)

    def test_incompatible_and_unknown_units(self) -> None:
        with self.assertRaises(ConversionError):
            asyncio.run(convert_unit(10, "kg", "km"))
        with self.assertRaises(ConversionError):
            asyncio.run(convert_unit(10, "xyz", "usd"))

    def test_currency_uses_cache_then_falls_back_on_error(self) -> None:
        calls = 0

        async def fake_fetcher(base: str):
            nonlocal calls
            calls += 1
            return ({"USD": 1.0, "VND": 25000.0}, "Mon, 29 Dec 2026 00:00:00 +0000")

        cache = CurrencyRateCache(ttl_seconds=60.0)
        res1 = asyncio.run(convert_unit(2, "USD", "VND", currency_fetcher=fake_fetcher, rate_cache=cache))
        res2 = asyncio.run(convert_unit(3, "USD", "VND", currency_fetcher=fake_fetcher, rate_cache=cache))
        self.assertEqual(calls, 1)
        self.assertFalse(res1.is_fallback)
        self.assertEqual(res1.result, 50000.0)
        self.assertEqual(res2.result, 75000.0)
        self.assertEqual(format_value(res1.result, "VND", "currency"), "50,000")

        async def failing_fetcher(base: str):
            raise RuntimeError("API down")

        fallback_res = asyncio.run(
            convert_unit(
                10,
                "EUR",
                "USD",
                currency_fetcher=failing_fetcher,
                rate_cache=CurrencyRateCache(),
            )
        )
        self.assertTrue(fallback_res.is_fallback)
        self.assertGreater(fallback_res.result, 0)


class SummarizerTests(unittest.TestCase):
    """Kiểm thử chặn URL nội bộ và tóm tắt văn bản."""

    def test_validate_public_url_blocks_private_targets(self) -> None:
        for bad_url in (
            "",
            "ftp://example.com/file",
            "http://localhost/admin",
            "http://127.0.0.1:8000",
            "http://192.168.1.10/secret",
        ):
            with self.subTest(bad_url=bad_url):
                with self.assertRaises(SummaryError):
                    validate_public_url(bad_url)

        def fake_public_resolver(host, port, type=0):
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

        self.assertEqual(
            validate_public_url("example.com/article", resolver=fake_public_resolver),
            "https://example.com/article",
        )

    def test_summarize_text_returns_key_sentences(self) -> None:
        sample = (
            "Python là ngôn ngữ lập trình bậc cao phổ biến và dễ học cho người mới bắt đầu. "
            "Cộng đồng Python phát triển mạnh mẽ với hàng trăm nghìn thư viện mã nguồn mở miễn phí. "
            "Trong lĩnh vực trí tuệ nhân tạo và khoa học dữ liệu, Python luôn là lựa chọn hàng đầu. "
            "Ngoài ra bạn có thể dùng Python để xây dựng web backend, tự động hóa công việc và viết bot Telegram. "
            "Hôm nay thời tiết ngoài trời khá mát mẻ."
        )
        bullets = summarize_text(sample, max_sentences=3)
        self.assertEqual(len(bullets), 3)
        self.assertTrue(any("Python" in s for s in bullets))

    @unittest.skipUnless(HAS_BS4, "beautifulsoup4 chưa được cài trong môi trường này")
    def test_extract_page_content_with_bs4(self) -> None:
        html_doc = (
            "<html><head><title>Bài viết mẫu</title></head>"
            "<body><nav>Menu điều hướng</nav><script>alert(1)</script>"
            "<article><p>Đây là đoạn nội dung chính rất dài và hữu ích về cách viết Telegram bot bằng Python hiệu quả.</p>"
            "<p>Sử dụng SQLite giúp lưu trữ dữ liệu nhẹ nhàng, độc lập cho từng người dùng mà không cần cài server database riêng.</p></article>"
            "<footer>Bản quyền 2026</footer></body></html>"
        )
        title, body = extract_page_content(html_doc)
        self.assertEqual(title, "Bài viết mẫu")
        self.assertIn("Telegram bot", body)
        self.assertNotIn("Menu điều hướng", body)
        self.assertNotIn("alert(1)", body)


class HealthServerTests(unittest.TestCase):
    """Kiểm thử HTTP health check endpoint cho Railway / Render."""

    def test_health_endpoints(self) -> None:
        server = start_health_server(port=0, host="127.0.0.1")
        try:
            port = server.server_address[1]
            for path in ("/", "/health", "/healthz"):
                with self.subTest(path=path):
                    with urlopen(f"http://127.0.0.1:{port}{path}", timeout=3) as resp:
                        self.assertEqual(resp.status, 200)
                        data = json.loads(resp.read().decode("utf-8"))
                        self.assertEqual(data.get("status"), "ok")

            head_req = Request(f"http://127.0.0.1:{port}/health", method="HEAD")
            with urlopen(head_req, timeout=3) as resp:
                self.assertEqual(resp.status, 200)

            with self.assertRaises(HTTPError) as ctx:
                urlopen(f"http://127.0.0.1:{port}/unknown", timeout=3)
            self.assertEqual(ctx.exception.code, 404)
            ctx.exception.close()
        finally:
            stop_health_server(server)


class GameTests(unittest.TestCase):
    """Kiểm thử logic Tài Xỉu, Chẵn Lẻ và parse cược."""

    def test_roll_dice_range_and_count(self) -> None:
        dice = roll_dice(3)
        self.assertEqual(len(dice), 3)
        self.assertTrue(all(1 <= d <= 6 for d in dice))

        with self.assertRaises(ValueError):
            roll_dice(0)

    def test_evaluate_taixiu(self) -> None:
        self.assertEqual(evaluate_taixiu([4, 5, 6]), (15, "Tài"))
        self.assertEqual(evaluate_taixiu([1, 2, 3]), (6, "Xỉu"))
        self.assertEqual(evaluate_taixiu([2, 3, 5]), (10, "Xỉu"))
        self.assertEqual(evaluate_taixiu([2, 3, 6]), (11, "Tài"))
        self.assertEqual(evaluate_taixiu([1, 1, 1]), (3, "Bão"))
        self.assertEqual(evaluate_taixiu([6, 6, 6]), (18, "Bão"))
        self.assertTrue(is_triple([4, 4, 4]))
        self.assertFalse(is_triple([4, 4, 5]))

    def test_evaluate_chanle(self) -> None:
        for even in (2, 4, 6):
            self.assertEqual(evaluate_chanle(even), "Chẵn")
        for odd in (1, 3, 5):
            self.assertEqual(evaluate_chanle(odd), "Lẻ")
        with self.assertRaises(ValueError):
            evaluate_chanle(7)

    def test_parse_bets(self) -> None:
        self.assertIsNone(parse_taixiu_bet(""))
        self.assertEqual(parse_taixiu_bet("tài"), "Tài")
        self.assertEqual(parse_taixiu_bet("TAI"), "Tài")
        self.assertEqual(parse_taixiu_bet("xỉu"), "Xỉu")
        self.assertEqual(parse_taixiu_bet("xiu"), "Xỉu")
        with self.assertRaises(ValueError):
            parse_taixiu_bet("abc")

        self.assertIsNone(parse_chanle_bet(""))
        self.assertEqual(parse_chanle_bet("chẵn"), "Chẵn")
        self.assertEqual(parse_chanle_bet("chan"), "Chẵn")
        self.assertEqual(parse_chanle_bet("lẻ"), "Lẻ")
        self.assertEqual(parse_chanle_bet("le"), "Lẻ")
        with self.assertRaises(ValueError):
            parse_chanle_bet("sai")

    def test_dice_faces_and_rolling_frame(self) -> None:
        self.assertEqual(format_dice_faces([4, 5, 6]), f"{DICE_FACES[4]}  {DICE_FACES[5]}  {DICE_FACES[6]}")
        frame_1 = build_rolling_frame(3)
        frame_2 = build_rolling_frame(3, previous=frame_1)
        self.assertNotEqual(frame_1, frame_2)


if __name__ == "__main__":
    unittest.main()
