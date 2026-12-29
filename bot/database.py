"""Lớp quản lý cơ sở dữ liệu SQLite cho todo và note theo từng user."""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Iterator


@dataclass(frozen=True)
class TodoItem:
    """Biểu diễn một mục todo của user."""

    id: int
    number: int  # Số thứ tự hiển thị riêng cho từng user (bắt đầu từ 1)
    user_id: int
    content: str
    is_done: bool
    created_at: str
    completed_at: str | None
    due_date: str | None = None


@dataclass(frozen=True)
class NoteItem:
    """Biểu diễn một ghi chú của user."""

    id: int
    number: int  # Số thứ tự hiển thị riêng cho từng user (bắt đầu từ 1)
    user_id: int
    content: str
    created_at: str


def _utc_now_iso() -> str:
    """Trả về thời gian hiện tại (UTC) dạng chuỗi ISO-8601 ngắn gọn."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class Database:
    """Wrapper gọn nhẹ thao tác với SQLite, đảm bảo tách biệt dữ liệu theo user_id."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Mở kết nối SQLite an toàn: tự commit khi thành công và rollback khi lỗi."""
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        """Tạo thư mục lưu DB (nếu chưa có) và khởi tạo các bảng cần thiết."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS todos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    is_done INTEGER NOT NULL DEFAULT 0,
                    due_date TEXT,
                    created_at TEXT NOT NULL,
                    completed_at TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_todos_user_id
                    ON todos (user_id, id);

                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_notes_user_id
                    ON notes (user_id, id);
                """
            )

            # Tự động nâng cấp bảng cũ nếu chưa có cột due_date
            todo_columns = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(todos)").fetchall()
            }
            if "due_date" not in todo_columns:
                conn.execute("ALTER TABLE todos ADD COLUMN due_date TEXT")

    def add_todo(self, user_id: int, content: str, due_date: str | None = None) -> int:
        """Thêm todo mới (có thể kèm hạn due_date dạng YYYY-MM-DD) và trả về số thứ tự."""
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO todos (user_id, content, is_done, due_date, created_at) VALUES (?, ?, 0, ?, ?)",
                (user_id, content, due_date, now),
            )
            row = conn.execute(
                "SELECT COUNT(*) AS total FROM todos WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return int(row["total"])

    def list_todos(self, user_id: int) -> list[TodoItem]:
        """Lấy toàn bộ todo của user, đánh số từ 1 theo thứ tự tạo."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, user_id, content, is_done, due_date, created_at, completed_at
                FROM todos
                WHERE user_id = ?
                ORDER BY id ASC
                """,
                (user_id,),
            ).fetchall()

        return [
            TodoItem(
                id=row["id"],
                number=idx,
                user_id=row["user_id"],
                content=row["content"],
                is_done=bool(row["is_done"]),
                due_date=row["due_date"],
                created_at=row["created_at"],
                completed_at=row["completed_at"],
            )
            for idx, row in enumerate(rows, start=1)
        ]

    def mark_todo_done(self, user_id: int, number: int) -> tuple[str, TodoItem | None]:
        """Đánh dấu hoàn thành todo theo số thứ tự của user.

        Trả về tuple (status, todo):
        - ("not_found", None): không tồn tại todo với số thứ tự đó
        - ("already_done", todo): todo đã hoàn thành trước đó
        - ("updated", todo): đánh dấu hoàn thành thành công
        """
        if number < 1:
            return ("not_found", None)

        todos = self.list_todos(user_id)
        if number > len(todos):
            return ("not_found", None)

        target = todos[number - 1]
        if target.is_done:
            return ("already_done", target)

        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE todos
                SET is_done = 1, completed_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (now, target.id, user_id),
            )

        updated = TodoItem(
            id=target.id,
            number=target.number,
            user_id=target.user_id,
            content=target.content,
            is_done=True,
            due_date=target.due_date,
            created_at=target.created_at,
            completed_at=now,
        )
        return ("updated", updated)

    def clear_todos(self, user_id: int) -> int:
        """Xóa toàn bộ todo của user và trả về số lượng đã xóa."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM todos WHERE user_id = ?", (user_id,))
            return int(cursor.rowcount)

    def add_note(self, user_id: int, content: str) -> int:
        """Lưu note mới cho user và trả về số thứ tự hiển thị của note đó."""
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO notes (user_id, content, created_at) VALUES (?, ?, ?)",
                (user_id, content, now),
            )
            row = conn.execute(
                "SELECT COUNT(*) AS total FROM notes WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return int(row["total"])

    def list_notes(self, user_id: int) -> list[NoteItem]:
        """Lấy toàn bộ note của user, đánh số từ 1 theo thứ tự tạo."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, user_id, content, created_at
                FROM notes
                WHERE user_id = ?
                ORDER BY id ASC
                """,
                (user_id,),
            ).fetchall()

        return [
            NoteItem(
                id=row["id"],
                number=idx,
                user_id=row["user_id"],
                content=row["content"],
                created_at=row["created_at"],
            )
            for idx, row in enumerate(rows, start=1)
        ]

    def clear_notes(self, user_id: int) -> int:
        """Xóa toàn bộ note của user và trả về số lượng đã xóa."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM notes WHERE user_id = ?", (user_id,))
            return int(cursor.rowcount)
