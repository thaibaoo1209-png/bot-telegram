"""Bộ giới hạn tần suất (rate limit) nhẹ trong bộ nhớ để tránh spam lệnh."""

from collections import defaultdict, deque
from dataclasses import dataclass
import time
from typing import Callable


@dataclass(frozen=True)
class RateLimitResult:
    """Kết quả kiểm tra rate limit cho một request."""

    allowed: bool
    retry_after: float = 0.0
    should_notify: bool = False


class RateLimiter:
    """Giới hạn số lệnh mỗi user theo sliding window và cooldown theo từng lệnh nặng."""

    def __init__(
        self,
        max_calls: int = 8,
        window_seconds: float = 10.0,
        command_cooldowns: dict[str, float] | None = None,
        notify_cooldown: float = 6.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self.command_cooldowns = {
            cmd.lower(): float(cd)
            for cmd, cd in (command_cooldowns or {}).items()
        }
        self.notify_cooldown = notify_cooldown
        self._clock = clock

        self._user_calls: dict[int, deque[float]] = defaultdict(deque)
        self._last_command_call: dict[tuple[int, str], float] = {}
        self._last_notified: dict[int, float] = {}

    def check(self, user_id: int, command: str | None = None) -> RateLimitResult:
        """Kiểm tra xem user có được phép thực hiện lệnh ngay lúc này không."""
        now = self._clock()
        history = self._user_calls[user_id]

        # Xóa các mốc thời gian đã rơi ra ngoài sliding window
        cutoff = now - self.window_seconds
        while history and history[0] <= cutoff:
            history.popleft()

        # 1. Kiểm tra giới hạn tổng số lệnh trong window
        if len(history) >= self.max_calls:
            retry_after = max(0.5, self.window_seconds - (now - history[0]))
            return RateLimitResult(
                allowed=False,
                retry_after=retry_after,
                should_notify=self._consume_notify_slot(user_id, now),
            )

        # 2. Kiểm tra cooldown riêng cho lệnh nặng (ví dụ /summary)
        cmd_key = command.lower() if command else ""
        if cmd_key in self.command_cooldowns:
            cooldown = self.command_cooldowns[cmd_key]
            last_time = self._last_command_call.get((user_id, cmd_key))
            if last_time is not None and (now - last_time) < cooldown:
                retry_after = max(0.5, cooldown - (now - last_time))
                return RateLimitResult(
                    allowed=False,
                    retry_after=retry_after,
                    should_notify=self._consume_notify_slot(user_id, now),
                )
            self._last_command_call[(user_id, cmd_key)] = now

        history.append(now)
        return RateLimitResult(allowed=True)

    def _consume_notify_slot(self, user_id: int, now: float) -> bool:
        """Chỉ trả về True tối đa một lần mỗi notify_cooldown để bot không spam cảnh báo."""
        last_sent = self._last_notified.get(user_id)
        if last_sent is not None and (now - last_sent) < self.notify_cooldown:
            return False
        self._last_notified[user_id] = now
        return True
