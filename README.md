# Telegram Helper Bot

Telegram bot cá nhân viết bằng Python (`python-telegram-bot[job-queue]` v22.x) + SQLite, hỗ trợ quản lý todo/deadline, ghi chú, nhắc nhở, tóm tắt trang web miễn phí, chuyển đổi đơn vị, quote ngẫu nhiên, rate limit chống spam, ghi log xoay vòng và health check sẵn sàng deploy lên **Railway** hoặc **Render**.

## Mục lục

- [Tính năng](#tính-năng)
- [Cấu trúc project](#cấu-trúc-project)
- [Chạy local từ đầu](#chạy-local-từ-đầu)
- [Biến môi trường](#biến-môi-trường)
- [Health check endpoint](#health-check-endpoint)
- [Deploy lên Railway](#deploy-lên-railway)
- [Deploy lên Render](#deploy-lên-render)
- [Lưu ý quan trọng & Xử lý lỗi thường gặp](#lưu-ý-quan-trọng--xử-lý-lỗi-thường-gặp)

---

## Tính năng

| Lệnh | Mô tả |
| --- | --- |
| `/start` | Lời chào và hướng dẫn nhanh |
| `/help` | Liệt kê toàn bộ các lệnh |
| `/todo <nội dung>` | Thêm việc cần làm mới |
| `/todo <nội dung> \| <YYYY-MM-DD>` | Thêm todo kèm deadline (ví dụ: `/todo học bài \| 2026-12-30`) |
| `/todos` | Xem danh sách todo, deadline và cảnh báo quá hạn |
| `/done <số>` | Đánh dấu hoàn thành todo theo số thứ tự trong `/todos` |
| `/clear_todos` | Xóa toàn bộ danh sách todo của bạn |
| `/note <nội dung>` | Lưu ghi chú mới |
| `/notes` | Xem tất cả ghi chú của bạn |
| `/clear_notes` | Xóa toàn bộ ghi chú của bạn |
| `/remind <phút> <nội dung>` | Bot hẹn giờ nhắc lại sau X phút (`JobQueue`) |
| `/summary <url>` | Tóm tắt nội dung chính của trang web (miễn phí, không cần API key) |
| `/convert <số> <từ> <đến>` | Đổi tiền tệ phổ biến, độ dài, khối lượng |
| `/quote` | Lấy một câu quote truyền cảm hứng ngẫu nhiên |
| `/taixiu`, `/tx [tài\|xỉu]` | Mini-game Tài Xỉu 3 viên xúc xắc có hoạt ảnh lăn |
| `/chanle`, `/cl [chẵn\|lẻ]` | Mini-game Chẵn Lẻ 1 viên xúc xắc có hoạt ảnh lăn |
| `/decide <A> \| <B> \| ...` | Chọn ngẫu nhiên một lựa chọn |

**Tính năng nền tảng:**
- Dữ liệu `todo` & `note` lưu bằng SQLite, phân tách hoàn toàn theo `user_id` (tự động migrate nếu bảng `todos` cũ thiếu cột `due_date`).
- Rate limit nhẹ trong bộ nhớ: tối đa **8 lệnh / 10 giây** mỗi user (riêng `/summary` cách nhau **5 giây**).
- Ghi log mọi lệnh quan trọng và cảnh báo ra console + file xoay vòng `logs/bot.log` (`2 MB × 3` file backup).
- Chuyển đổi tiền tệ dùng API miễn phí `open.er-api.com` (cache 1 giờ), tự chuyển sang tỷ giá tham khảo dự phòng khi API lỗi.
- `/summary` dùng `httpx` + `BeautifulSoup` với kiểm tra URL/IP chặn địa chỉ nội bộ (giảm rủi ro SSRF).
- Health check HTTP server siêu nhẹ (thuần stdlib) tự bật khi có biến môi trường `PORT`.

---

## Cấu trúc project

```text
telegram-bot/
├── bot/
│   ├── __init__.py
│   ├── app.py              # Khởi tạo Application, middleware, handlers & menu lệnh
│   ├── config.py           # Đọc & kiểm tra biến môi trường (.env / host)
│   ├── converter.py        # Chuyển đổi độ dài, khối lượng, tiền tệ (cache + fallback)
│   ├── database.py         # Lớp SQLite CRUD + migration tự động
│   ├── games.py            # Logic Tài Xỉu & Chẵn Lẻ (xúc xắc, parse cược)
│   ├── health.py           # HTTP health check server (/health, /healthz, /)
│   ├── parsers.py          # Parse/validate deadline & thời gian nhắc nhở
│   ├── quotes.py           # Danh sách 25 quote truyền cảm hứng
│   ├── rate_limit.py       # Sliding-window rate limiter chống spam
│   ├── summarizer.py       # Tóm tắt trang web miễn phí (SSRF check + trích xuất câu)
│   ├── utils.py            # Tiện ích tách đối số & chia tin nhắn dài
│   └── handlers/
│       ├── __init__.py
│       ├── games.py        # /taixiu (/tx), /chanle (/cl) + hoạt ảnh lăn xúc xắc
│       ├── general.py      # /start, /help, lệnh lạ & error handler
│       ├── middleware.py   # Log lệnh & chặn spam (group=-1)
│       ├── todos.py        # /todo, /todos, /done, /clear_todos
│       ├── notes.py        # /note, /notes, /clear_notes
│       └── utility.py      # /decide, /remind, /summary, /convert, /quote
├── tests/
│   └── test_bot.py         # Unit test (chạy bằng stdlib unittest)
├── .env.example            # File mẫu biến môi trường
├── .gitignore              # Bỏ qua .env, venv, __pycache__, SQLite, logs
├── .python-version         # Phiên bản Python gợi ý cho nền tảng cloud (3.12.8)
├── main.py                 # Entrypoint chạy bot + health check server
├── Procfile                # Cấu hình tiến trình cho Railway / Render / PaaS
├── railway.json            # Cấu hình deploy cho Railway
├── render.yaml             # Blueprint deploy nhanh cho Render
├── requirements.txt        # Thư viện Python phụ thuộc
└── README.md
```

---

## Chạy local từ đầu

### 1. Clone repository

```bash
git clone <URL_REPO_CUA_BAN>
cd telegram-bot
```

### 2. Tạo bot & lấy `BOT_TOKEN`

1. Mở Telegram, tìm **`@BotFather`**.
2. Gửi `/newbot`, đặt tên và username (kết thúc bằng `bot`).
3. Sao chép **HTTP API token** do BotFather cấp.

### 3. Tạo môi trường ảo & cài thư viện

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

> Yêu cầu Python **3.10+** (khuyến nghị **3.12**).

### 4. Tạo file `.env`

Nếu chưa có file `.env`, sao chép từ file mẫu:

**Windows (PowerShell):**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**

```bash
cp .env.example .env
```

Mở `.env` và điền token thật:

```env
BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrSTUvwxYZ
DB_PATH=data/bot.db
LOG_PATH=logs/bot.log
```

### 5. Chạy unit test

```bash
python -m unittest discover -s tests -v
```

### 6. Khởi chạy bot

```bash
python main.py
```

Khi thấy log `Bot đang khởi động...`, mở Telegram, tìm bot của bạn và gửi `/start`.

---

## Biến môi trường

| Biến | Bắt buộc | Mặc định | Mô tả |
| --- | :---: | --- | --- |
| `BOT_TOKEN` | Có | — | Token Telegram lấy từ `@BotFather` |
| `DB_PATH` | Không | `data/bot.db` | Đường dẫn file SQLite (ví dụ `/data/bot.db` khi gắn Volume/Disk) |
| `LOG_PATH` | Không | `logs/bot.log` | Đường dẫn file log xoay vòng |
| `PORT` | Không | *(trống)* | Cổng mở HTTP health check server. Khi để trống (local), server không mở cổng |

> Tuyệt đối không commit file `.env` hoặc dán `BOT_TOKEN` thật vào code/git.

---

## Health check endpoint

Khi biến `PORT` được thiết lập (Railway/Render Web Service tự truyền biến này), `main.py` tự khởi chạy một HTTP server nền trên `0.0.0.0:$PORT`:

- `GET /health`, `GET /healthz`, `GET /` → `200 OK`
  ```json
  {"status": "ok", "service": "telegram-helper-bot"}
  ```
- Hỗ trợ cả `HEAD` request (một số nền tảng dùng `HEAD` để ping).
- Đường dẫn khác → `404 Not Found`.

---

## Deploy lên Railway

Project đã có sẵn [`railway.json`](railway.json), [`Procfile`](Procfile) và [`.python-version`](.python-version).

1. **Đẩy code lên GitHub** (đảm bảo `.env` không bị push — kiểm tra bằng `git status`).
2. Đăng nhập [railway.com](https://railway.com) → **New Project** → **Deploy from GitHub repo** → chọn repo của bạn.
3. Railway tự đọc `railway.json` (build bằng Railpack, start bằng `python main.py`).
4. Vào tab **Variables** của service và thêm:
   - `BOT_TOKEN` = `<token từ @BotFather>`
   - `DB_PATH` = `/data/bot.db` *(nếu bạn gắn Volume ở bước 5)*
   - `LOG_PATH` = `logs/bot.log`
5. **(Khuyến nghị để không mất dữ liệu SQLite khi redeploy):**
   - Trong service, mở **Volumes** → **Add Volume** → Mount Path: `/data`.
   - Đảm bảo `DB_PATH=/data/bot.db`.
6. *(Tùy chọn)* Nếu muốn bật health check HTTP trên Railway: vào **Settings → Deploy → Healthcheck Path**, điền `/health` (Railway sẽ tự cấp `PORT`).
7. Vào **Deployments** xem log — khi thấy `Bot đang khởi động...`, bot đã online!

---

## Deploy lên Render

Project đã có sẵn Blueprint [`render.yaml`](render.yaml) (cấu hình sẵn **Web Service** gói `free` + `healthCheckPath: /health`).

### Cách 1: Deploy tự động bằng Blueprint (`render.yaml`)

1. Đẩy code lên GitHub (đảm bảo không có file `.env`).
2. Đăng nhập [dashboard.render.com](https://dashboard.render.com) → **New +** → **Blueprint**.
3. Kết nối repository của bạn. Render sẽ đọc `render.yaml` và hiển thị form tạo service `telegram-helper-bot`.
4. Nhập giá trị cho biến **`BOT_TOKEN`** (vì trong `render.yaml` đã đặt `sync: false` để không lưu secret trong Git).
5. Nhấn **Apply** và chờ build hoàn tất.
6. Kiểm tra log: khi thấy `Health check server đang lắng nghe...` và `Bot đang khởi động...`, service sẽ chuyển sang **Live**.

### Cách 2: Tạo Web Service thủ công

1. Trên Render Dashboard → **New +** → **Web Service** → chọn repo.
2. Cấu hình:
   - **Runtime**: `Python`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `python main.py`
   - **Health Check Path**: `/health`
3. Trong mục **Environment Variables**, thêm:
   - `BOT_TOKEN` = `<token từ @BotFather>`
   - `PYTHON_VERSION` = `3.12.8`
   - `DB_PATH` = `data/bot.db` *(hoặc `/var/data/bot.db` nếu gắn Persistent Disk trả phí)*
   - `LOG_PATH` = `logs/bot.log`
4. Nhấn **Create Web Service**.

> **Lưu ý về gói Render Free:**
> - Gói `free` có ổ đĩa tạm thời (ephemeral) — dữ liệu SQLite trong `data/bot.db` sẽ mất khi restart/redeploy. Muốn lưu lâu dài trên Render, hãy nâng lên gói hỗ trợ **Persistent Disk** (mount `/var/data`, đặt `DB_PATH=/var/data/bot.db`) hoặc chuyển DB sang Postgres/Supabase.
> - Web Service gói `free` sẽ tự ngủ sau ~15 phút không có HTTP traffic. Bạn có thể dùng dịch vụ uptime monitor (như UptimeRobot) ping `/health` định kỳ nếu muốn bot luôn thức.

---

## Lưu ý quan trọng & Xử lý lỗi thường gặp

- **Chỉ chạy 1 instance bot cùng lúc** cho mỗi `BOT_TOKEN`. Nếu vừa chạy `python main.py` ở máy local vừa deploy cloud, Telegram sẽ báo lỗi:
  `Conflict: terminated by other getUpdates request; make sure that only one bot instance is running`.
  Hãy tắt bot local trước khi bật bản cloud (hoặc tạo 1 bot test riêng qua `@BotFather`).
- **Lỗi `Chưa cấu hình BOT_TOKEN hợp lệ`**: Kiểm tra lại tên biến `BOT_TOKEN` trong `.env` (local) hoặc tab **Variables / Environment** trên Railway/Render.
- **Nhắc nhở `/remind` bị reset sau khi restart**: `JobQueue` lưu lịch nhắc tạm trong bộ nhớ RAM (không lưu vào SQLite).
- **`/summary` báo không đọc được trang**: Một số trang dựng hoàn toàn bằng JavaScript (SPA) hoặc chặn bot sẽ không có nội dung HTML tĩnh.
- **Kiểm tra log**: xem trực tiếp trên Railway/Render Deploy Logs hoặc mở file `logs/bot.log` khi chạy local.
