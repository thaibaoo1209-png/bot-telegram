"""HTTP health check server siêu nhẹ (thuần stdlib) cho Railway / Render."""

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import threading

logger = logging.getLogger(__name__)

HEALTH_PATHS = frozenset({"/", "/health", "/healthz"})


class _HealthHandler(BaseHTTPRequestHandler):
    """Phản hồi 200 OK JSON cho các đường dẫn health check."""

    def do_GET(self) -> None:  # noqa: N802
        self._handle_request(send_body=True)

    def do_HEAD(self) -> None:  # noqa: N802
        self._handle_request(send_body=False)

    def _handle_request(self, send_body: bool) -> None:
        path = self.path.split("?", 1)[0]
        if path in HEALTH_PATHS:
            payload = json.dumps(
                {"status": "ok", "service": "telegram-helper-bot"}
            ).encode("utf-8")
            status = HTTPStatus.OK
        else:
            payload = json.dumps({"status": "not_found"}).encode("utf-8")
            status = HTTPStatus.NOT_FOUND

        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if send_body:
            self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:
        """Tắt log mặc định mỗi lần nền tảng ping health check để giữ log gọn."""
        return


def start_health_server(
    port: int,
    host: str = "0.0.0.0",
) -> ThreadingHTTPServer:
    """Khởi chạy health check server trên daemon thread và trả về instance server."""
    server = ThreadingHTTPServer((host, port), _HealthHandler)
    thread = threading.Thread(
        target=server.serve_forever,
        name="health-check-server",
        daemon=True,
    )
    thread.start()
    logger.info("Health check server đang lắng nghe tại http://%s:%d/health", host, port)
    return server


def stop_health_server(server: ThreadingHTTPServer | None) -> None:
    """Dừng và giải phóng cổng health check server an toàn."""
    if server is None:
        return
    try:
        server.shutdown()
        server.server_close()
        logger.info("Đã dừng health check server.")
    except Exception:
        logger.warning("Không thể đóng health check server gọn gàng.", exc_info=True)
