"""Tóm tắt nội dung trang web miễn phí (không cần API key) với BeautifulSoup + trích xuất câu."""

from collections import Counter
from dataclasses import dataclass
import ipaddress
import re
import socket
from typing import Callable
from urllib.parse import urljoin, urlparse

MAX_RESPONSE_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_REDIRECTS = 3
REQUEST_TIMEOUT_SECONDS = 15.0
USER_AGENT = (
    "Mozilla/5.0 (compatible; TelegramHelperBot/1.0; +https://core.telegram.org/bots)"
)

# Danh sách từ dừng cơ bản (tiếng Việt + tiếng Anh) để chấm điểm câu quan trọng hơn
STOP_WORDS: frozenset[str] = frozenset(
    {
        # English
        "the", "and", "for", "that", "this", "with", "from", "your", "have", "are",
        "was", "were", "will", "would", "could", "should", "been", "being", "into",
        "about", "more", "some", "than", "then", "them", "they", "their", "there",
        "what", "when", "where", "which", "while", "who", "also", "just", "like",
        "not", "but", "can", "all", "any", "has", "had", "our", "out", "you", "its",
        # Vietnamese (đơn giản, không dấu/có dấu phổ biến)
        "và", "của", "các", "những", "trong", "được", "cho", "với", "một", "là",
        "có", "không", "này", "đã", "đang", "sẽ", "để", "từ", "khi", "về", "như",
        "nhiều", "người", "cũng", "vào", "lại", "theo", "trên", "nếu", "thì", "vì",
        "hay", "hoặc", "nhưng", "tại", "bởi", "ra", "đi", "đến", "làm", "nên", "mà",
    }
)


class SummaryError(ValueError):
    """Lỗi khi kiểm tra URL, tải trang hoặc tóm tắt nội dung."""


@dataclass(frozen=True)
class PageSummary:
    """Kết quả tóm tắt một trang web."""

    url: str
    title: str
    bullets: list[str]


ResolverFn = Callable[..., list[tuple]]


def validate_public_url(raw_url: str, resolver: ResolverFn = socket.getaddrinfo) -> str:
    """Kiểm tra URL hợp lệ và chặn địa chỉ nội bộ/riêng tư (giảm rủi ro SSRF)."""
    cleaned = raw_url.strip()
    if not cleaned:
        raise SummaryError("Vui lòng nhập đường dẫn URL cần tóm tắt.")

    if "://" not in cleaned:
        cleaned = f"https://{cleaned}"

    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"}:
        raise SummaryError("Chỉ hỗ trợ URL bắt đầu bằng http:// hoặc https://.")

    hostname = parsed.hostname
    if not hostname:
        raise SummaryError("URL không hợp lệ (thiếu tên miền).")

    lowered_host = hostname.lower()
    if lowered_host == "localhost" or lowered_host.endswith(".localhost"):
        raise SummaryError("Không hỗ trợ truy cập địa chỉ nội bộ (localhost).")

    # Nếu host là IP trực tiếp -> kiểm tra ngay
    try:
        ip_obj = ipaddress.ip_address(lowered_host)
    except ValueError:
        ip_obj = None

    if ip_obj is not None:
        if not ip_obj.is_global:
            raise SummaryError("Không hỗ trợ truy cập địa chỉ IP nội bộ hoặc riêng tư.")
        return cleaned

    # Phân giải DNS để đảm bảo không trỏ về mạng nội bộ
    try:
        addr_info = resolver(hostname, parsed.port or 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise SummaryError(f"Không tìm thấy tên miền '{hostname}'.") from exc

    if not addr_info:
        raise SummaryError(f"Không thể phân giải địa chỉ cho '{hostname}'.")

    for entry in addr_info:
        ip_str = entry[4][0]
        resolved_ip = ipaddress.ip_address(ip_str)
        if not resolved_ip.is_global:
            raise SummaryError("URL trỏ tới địa chỉ IP nội bộ nên đã bị chặn.")

    return cleaned


def extract_page_content(html_text: str) -> tuple[str, str]:
    """Trích xuất tiêu đề và văn bản chính từ HTML bằng BeautifulSoup."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html_text, "html.parser")

    # Lấy tiêu đề trước khi loại bỏ thẻ header/nav
    title = ""
    if soup.title and soup.title.string:
        title = _normalize_whitespace(soup.title.string)
    if not title:
        h1 = soup.find("h1")
        if h1:
            title = _normalize_whitespace(h1.get_text(" ", strip=True))

    for tag in soup(
        ["script", "style", "noscript", "nav", "footer", "aside", "svg", "form", "iframe", "button", "sup"]
    ):
        tag.decompose()

    # Loại bỏ các khối mục lục/tham khảo/hộp thông tin phổ biến (như trên Wikipedia)
    for noise in soup.select(".reflist, .references, .navbox, .sidebar, .infobox, .toc, .mw-editsection, [role='navigation']"):
        noise.decompose()

    container = soup.find("article") or soup.find("main")
    text = ""
    if container is not None:
        paragraphs = [
            _normalize_whitespace(p.get_text(" ", strip=True))
            for p in container.find_all("p")
        ]
        paragraphs = [p for p in paragraphs if len(p) >= 40]
        if paragraphs:
            text = "\n".join(paragraphs)
        else:
            fallback_blocks = [
                _normalize_whitespace(el.get_text(" ", strip=True))
                for el in container.find_all(["h2", "h3", "li"])
            ]
            fallback_blocks = [b for b in fallback_blocks if len(b) >= 30 and not b.startswith("↑")]
            text = "\n".join(fallback_blocks) if fallback_blocks else _normalize_whitespace(container.get_text(" ", strip=True))

    if len(text) < 150:
        paragraphs = [
            _normalize_whitespace(p.get_text(" ", strip=True))
            for p in soup.find_all("p")
        ]
        paragraphs = [p for p in paragraphs if len(p) >= 25]
        if paragraphs:
            text = "\n".join(paragraphs)
        elif soup.body is not None:
            text = _normalize_whitespace(soup.body.get_text(" ", strip=True))
        else:
            text = _normalize_whitespace(soup.get_text(" ", strip=True))

    return (title or "Trang web", text)


def summarize_text(
    text: str,
    max_sentences: int = 4,
    max_chars: int = 1400,
) -> list[str]:
    """Tóm tắt trích xuất (extractive) dựa trên tần suất từ khóa và vị trí câu."""
    sentences = _split_sentences(text)
    if not sentences:
        return []

    if len(sentences) <= max_sentences:
        return _clamp_sentences(sentences, max_chars)

    # Đếm tần suất từ nội dung toàn văn bản
    word_counts: Counter[str] = Counter()
    sentence_words: list[list[str]] = []
    for sentence in sentences:
        words = _tokenize(sentence)
        sentence_words.append(words)
        word_counts.update(words)

    if not word_counts:
        return _clamp_sentences(sentences[:max_sentences], max_chars)

    max_freq = max(word_counts.values())
    freq_weights = {word: count / max_freq for word, count in word_counts.items()}

    scored: list[tuple[float, int]] = []
    total = len(sentences)
    for idx, words in enumerate(sentence_words):
        if not words:
            continue
        base_score = sum(freq_weights[w] for w in words) / len(words)
        # Ưu tiên nhẹ các câu mở đầu bài viết
        position_bonus = 0.25 * (1.0 - idx / max(total, 1))
        # Giảm nhẹ điểm cho câu quá dài
        length_penalty = 0.85 if len(sentences[idx]) > 280 else 1.0
        scored.append(((base_score + position_bonus) * length_penalty, idx))

    scored.sort(key=lambda item: item[0], reverse=True)
    selected_indices = sorted(idx for _, idx in scored[:max_sentences])
    selected = [sentences[idx] for idx in selected_indices]
    return _clamp_sentences(selected, max_chars)


async def fetch_and_summarize(raw_url: str) -> PageSummary:
    """Tải trang web an toàn và trả về bản tóm tắt ngắn gọn."""
    import httpx

    current_url = validate_public_url(raw_url)
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "vi,en;q=0.8"}

    async with httpx.AsyncClient(
        timeout=REQUEST_TIMEOUT_SECONDS,
        follow_redirects=False,
        headers=headers,
    ) as client:
        for _ in range(MAX_REDIRECTS + 1):
            async with client.stream("GET", current_url) as response:
                if response.is_redirect and "location" in response.headers:
                    next_url = urljoin(current_url, response.headers["location"])
                    current_url = validate_public_url(next_url)
                    continue

                if response.status_code >= 400:
                    raise SummaryError(
                        f"Trang web trả về lỗi HTTP {response.status_code}. Không thể đọc nội dung."
                    )

                content_type = response.headers.get("content-type", "").lower()
                if content_type and "html" not in content_type and "text/plain" not in content_type:
                    raise SummaryError(
                        "Đường dẫn này không phải trang văn bản/HTML (có thể là ảnh, PDF hoặc file tải về)."
                    )

                chunks: list[bytes] = []
                total_bytes = 0
                async for chunk in response.aiter_bytes():
                    total_bytes += len(chunk)
                    if total_bytes > MAX_RESPONSE_BYTES:
                        break
                    chunks.append(chunk)

                encoding = response.encoding or "utf-8"
                html_text = b"".join(chunks).decode(encoding, errors="replace")
                break
        else:
            raise SummaryError("Trang web chuyển hướng quá nhiều lần.")

    title, body_text = extract_page_content(html_text)
    if len(body_text) < 80:
        raise SummaryError(
            "Không trích xuất được đủ nội dung chữ từ trang này (có thể trang tải bằng JavaScript hoặc chặn bot)."
        )

    bullets = summarize_text(body_text)
    if not bullets:
        raise SummaryError("Nội dung trang quá ngắn để tạo bản tóm tắt.")

    return PageSummary(url=current_url, title=title, bullets=bullets)


def _normalize_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _tokenize(text: str) -> list[str]:
    words = re.findall(r"[0-9A-Za-zÀ-ỹ]+", text.lower())
    return [w for w in words if len(w) >= 3 and w not in STOP_WORDS]


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?…])\s+|\n+", text)
    cleaned: list[str] = []
    seen: set[str] = set()
    for part in parts:
        sentence = _normalize_whitespace(part)
        if len(sentence) < 25 or sentence.startswith("↑"):
            continue
        if len(sentence.split()) < 5:
            continue
        key = sentence.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(sentence)
    return cleaned


def _clamp_sentences(sentences: list[str], max_chars: int) -> list[str]:
    result: list[str] = []
    used = 0
    for sentence in sentences:
        trimmed = sentence if len(sentence) <= 350 else sentence[:347].rstrip() + "..."
        if result and used + len(trimmed) > max_chars:
            break
        result.append(trimmed)
        used += len(trimmed)
    return result
