"""Chuyển đổi đơn vị: tiền tệ phổ biến (có cache & fallback), độ dài và khối lượng."""

from dataclasses import dataclass
import logging
import math
import time
from typing import Awaitable, Callable

logger = logging.getLogger(__name__)

# Hệ số quy đổi về mét (m)
LENGTH_TO_METERS: dict[str, float] = {
    "mm": 0.001,
    "cm": 0.01,
    "m": 1.0,
    "km": 1000.0,
    "in": 0.0254,
    "ft": 0.3048,
    "yd": 0.9144,
    "mi": 1609.344,
}

# Hệ số quy đổi về kilôgam (kg)
WEIGHT_TO_KG: dict[str, float] = {
    "mg": 0.000001,
    "g": 0.001,
    "kg": 1.0,
    "t": 1000.0,
    "oz": 0.028349523125,
    "lb": 0.45359237,
}

# Alias thường dùng cho độ dài & khối lượng
UNIT_ALIASES: dict[str, str] = {
    "millimeter": "mm",
    "millimeters": "mm",
    "centimeter": "cm",
    "centimeters": "cm",
    "meter": "m",
    "meters": "m",
    "kilometer": "km",
    "kilometers": "km",
    "inch": "in",
    "inches": "in",
    "foot": "ft",
    "feet": "ft",
    "yard": "yd",
    "yards": "yd",
    "mile": "mi",
    "miles": "mi",
    "milligram": "mg",
    "milligrams": "mg",
    "gram": "g",
    "grams": "g",
    "kilogram": "kg",
    "kilograms": "kg",
    "ton": "t",
    "tons": "t",
    "tonne": "t",
    "tonnes": "t",
    "ounce": "oz",
    "ounces": "oz",
    "lbs": "lb",
    "pound": "lb",
    "pounds": "lb",
}

# Tỷ giá tham khảo dự phòng (quy đổi từ 1 USD) khi API miễn phí gặp sự cố
FALLBACK_RATES_USD: dict[str, float] = {
    "USD": 1.0,
    "VND": 25400.0,
    "EUR": 0.92,
    "GBP": 0.79,
    "JPY": 154.0,
    "KRW": 1390.0,
    "CNY": 7.25,
    "SGD": 1.34,
    "THB": 34.5,
    "AUD": 1.53,
    "CAD": 1.40,
    "CHF": 0.88,
    "HKD": 7.78,
    "TWD": 32.5,
    "MYR": 4.45,
}

SUPPORTED_CURRENCIES: frozenset[str] = frozenset(FALLBACK_RATES_USD.keys())
ZERO_DECIMAL_CURRENCIES: frozenset[str] = frozenset({"VND", "JPY", "KRW"})

CURRENCY_API_URL = "https://open.er-api.com/v6/latest/{base}"
DEFAULT_CACHE_TTL = 3600.0  # 1 giờ


class ConversionError(ValueError):
    """Lỗi khi tham số hoặc đơn vị chuyển đổi không hợp lệ."""


@dataclass(frozen=True)
class ConversionResult:
    """Kết quả chuyển đổi đơn vị."""

    amount: float
    from_unit: str
    result: float
    to_unit: str
    category: str  # "length" | "weight" | "currency"
    is_fallback: bool = False
    rate_updated_at: str | None = None


CurrencyRatesResult = tuple[dict[str, float], str | None]
CurrencyFetcher = Callable[[str], Awaitable[CurrencyRatesResult]]


class CurrencyRateCache:
    """Cache đơn giản tỷ giá trong bộ nhớ để hạn chế gọi API lặp lại."""

    def __init__(
        self,
        ttl_seconds: float = DEFAULT_CACHE_TTL,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.ttl_seconds = ttl_seconds
        self._clock = clock
        self._cache: dict[str, tuple[float, dict[str, float], str | None]] = {}

    def get(self, base: str) -> CurrencyRatesResult | None:
        entry = self._cache.get(base.upper())
        if entry is None:
            return None
        expires_at, rates, updated_at = entry
        if self._clock() >= expires_at:
            self._cache.pop(base.upper(), None)
            return None
        return (rates, updated_at)

    def set(self, base: str, rates: dict[str, float], updated_at: str | None) -> None:
        self._cache[base.upper()] = (self._clock() + self.ttl_seconds, rates, updated_at)


_default_rate_cache = CurrencyRateCache()


def normalize_unit(raw_unit: str) -> str:
    """Chuẩn hóa tên/ký hiệu đơn vị về dạng chuẩn."""
    lowered = raw_unit.strip().lower()
    if lowered in UNIT_ALIASES:
        return UNIT_ALIASES[lowered]
    if lowered in LENGTH_TO_METERS or lowered in WEIGHT_TO_KG:
        return lowered
    upper = raw_unit.strip().upper()
    if upper in SUPPORTED_CURRENCIES:
        return upper
    return raw_unit.strip()


def _detect_category(unit: str) -> str | None:
    if unit in LENGTH_TO_METERS:
        return "length"
    if unit in WEIGHT_TO_KG:
        return "weight"
    if unit in SUPPORTED_CURRENCIES:
        return "currency"
    return None


def parse_convert_input(raw_text: str) -> tuple[float, str, str]:
    """Tách đầu vào lệnh /convert <số> <đơn vị từ> <đơn vị đến>."""
    parts = raw_text.strip().split()
    if len(parts) == 4 and parts[2].lower() in {"to", "->", "sang"}:
        parts = [parts[0], parts[1], parts[3]]

    if len(parts) != 3:
        raise ConversionError(
            "Cú pháp chưa đúng.\n"
            "Ví dụ: /convert 100 usd vnd hoặc /convert 5 km m"
        )

    raw_amount = parts[0].replace(",", ".")
    try:
        amount = float(raw_amount)
    except ValueError as exc:
        raise ConversionError(
            f"Giá trị số '{parts[0]}' không hợp lệ. Ví dụ: /convert 10.5 kg lb"
        ) from exc

    if not math.isfinite(amount):
        raise ConversionError("Số cần chuyển đổi không hợp lệ.")
    if amount < 0:
        raise ConversionError("Vui lòng nhập số không âm (>= 0).")

    from_unit = normalize_unit(parts[1])
    to_unit = normalize_unit(parts[2])
    return (amount, from_unit, to_unit)


async def fetch_currency_rates(base: str) -> CurrencyRatesResult:
    """Gọi open.er-api.com (miễn phí, không cần API key) để lấy tỷ giá."""
    import httpx

    url = CURRENCY_API_URL.format(base=base.upper())
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(url)
        response.raise_for_status()
        payload = response.json()

    if payload.get("result") != "success" or not isinstance(payload.get("rates"), dict):
        raise ValueError("Phản hồi API tỷ giá không hợp lệ.")

    rates = {str(k).upper(): float(v) for k, v in payload["rates"].items()}
    updated_at = payload.get("time_last_update_utc")
    return (rates, str(updated_at) if updated_at else None)


async def convert_unit(
    amount: float,
    raw_from: str,
    raw_to: str,
    *,
    currency_fetcher: CurrencyFetcher | None = None,
    rate_cache: CurrencyRateCache | None = None,
) -> ConversionResult:
    """Thực hiện chuyển đổi độ dài, khối lượng hoặc tiền tệ."""
    from_unit = normalize_unit(raw_from)
    to_unit = normalize_unit(raw_to)

    from_cat = _detect_category(from_unit)
    to_cat = _detect_category(to_unit)

    if from_cat is None:
        raise ConversionError(f"Chưa hỗ trợ đơn vị '{raw_from}'.")
    if to_cat is None:
        raise ConversionError(f"Chưa hỗ trợ đơn vị '{raw_to}'.")
    if from_cat != to_cat:
        raise ConversionError(
            f"Không thể chuyển đổi giữa '{from_unit}' và '{to_unit}' vì khác loại đơn vị."
        )

    if from_unit == to_unit:
        return ConversionResult(
            amount=amount,
            from_unit=from_unit,
            result=amount,
            to_unit=to_unit,
            category=from_cat,
        )

    if from_cat == "length":
        meters = amount * LENGTH_TO_METERS[from_unit]
        converted = meters / LENGTH_TO_METERS[to_unit]
        return ConversionResult(
            amount=amount,
            from_unit=from_unit,
            result=converted,
            to_unit=to_unit,
            category="length",
        )

    if from_cat == "weight":
        kg = amount * WEIGHT_TO_KG[from_unit]
        converted = kg / WEIGHT_TO_KG[to_unit]
        return ConversionResult(
            amount=amount,
            from_unit=from_unit,
            result=converted,
            to_unit=to_unit,
            category="weight",
        )

    # Tiền tệ: ưu tiên cache -> API miễn phí -> tỷ giá tham khảo dự phòng
    cache = rate_cache if rate_cache is not None else _default_rate_cache
    cached = cache.get(from_unit)
    if cached is not None:
        rates, updated_at = cached
        if to_unit in rates:
            return ConversionResult(
                amount=amount,
                from_unit=from_unit,
                result=amount * rates[to_unit],
                to_unit=to_unit,
                category="currency",
                is_fallback=False,
                rate_updated_at=updated_at,
            )

    fetcher = currency_fetcher if currency_fetcher is not None else fetch_currency_rates
    try:
        rates, updated_at = await fetcher(from_unit)
        if to_unit not in rates:
            raise ValueError(f"API không trả về tỷ giá cho {to_unit}.")
        cache.set(from_unit, rates, updated_at)
        return ConversionResult(
            amount=amount,
            from_unit=from_unit,
            result=amount * rates[to_unit],
            to_unit=to_unit,
            category="currency",
            is_fallback=False,
            rate_updated_at=updated_at,
        )
    except Exception as exc:
        logger.warning(
            "Không thể lấy tỷ giá trực tuyến (%s -> %s): %s. Dùng tỷ giá tham khảo dự phòng.",
            from_unit,
            to_unit,
            exc,
        )
        usd_amount = amount / FALLBACK_RATES_USD[from_unit]
        converted = usd_amount * FALLBACK_RATES_USD[to_unit]
        return ConversionResult(
            amount=amount,
            from_unit=from_unit,
            result=converted,
            to_unit=to_unit,
            category="currency",
            is_fallback=True,
        )


def format_value(value: float, unit: str, category: str) -> str:
    """Định dạng số đẹp, dễ đọc cho từng loại đơn vị."""
    if category == "currency":
        if unit in ZERO_DECIMAL_CURRENCIES:
            return f"{value:,.0f}"
        if 0 < abs(value) < 0.01:
            return f"{value:,.6f}".rstrip("0").rstrip(".")
        return f"{value:,.2f}"

    if value == 0:
        return "0"
    if abs(value) >= 1000:
        return f"{value:,.2f}".rstrip("0").rstrip(".")
    if abs(value) >= 1:
        return f"{value:,.4f}".rstrip("0").rstrip(".")
    return f"{value:.6f}".rstrip("0").rstrip(".")
