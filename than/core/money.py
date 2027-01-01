"""Understands a typed expense such as `coffee 35k`. No Qt or files here."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

MAX_AMOUNT = 1e12
MAX_NOTE = 80
UNITS = {"": 1, "k": 1e3, "n": 1e3, "ng": 1e3, "nghin": 1e3, "ngan": 1e3, "tr": 1e6, "trieu": 1e6, "m": 1e6}
# 35k, 1.2tr, 1tr2 (1.2 million), 45.000, 12,50
_AMOUNT = re.compile(r"(?<![\w.,])(\d[\d.,]*)(trieu|nghin|ngan|tr|ng|k|n|m)?(\d)?(?![\w])")
_TAG = re.compile(r"#(\w+)")
OTHER = "other"
_WORDS = {
    "food": """cafe coffee tea tra lunch dinner breakfast food snack pizza burger noodle noodles rice beer
        grocery groceries market an com pho bun banh nuoc sua bia nhau cho sieu quan""",
    "transport": "taxi bus train fuel gas petrol parking ticket grab be xang xe ve gui",
    "bills": "rent electricity water internet phone bill wifi dien mang nha thue",
    "shopping": "clothes shoes book amazon shopee lazada tiki ao giay sach mua",
    "fun": "movie game steam netflix spotify concert karaoke phim choi",
    "health": "doctor medicine pharmacy gym dentist thuoc kham",
}
CATEGORIES = {category: frozenset(words.split()) for category, words in _WORDS.items()}


@dataclass(frozen=True, slots=True)
class Expense:
    note: str
    amount: float
    category: str = OTHER


def plain(text: str) -> str:
    """Lower case without accents, so `phở` and `pho` are the same."""
    text = text.lower().replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


def parse_expense(text: str) -> Expense | None:
    """The note, amount and category, or None without a usable amount. The last number is the amount."""
    text = unicodedata.normalize("NFC", text).strip()
    tag = _TAG.search(text)
    body = _TAG.sub(" ", text)
    folded = plain(body)
    if len(folded) != len(body):  # a letter that changes length: search the folded text only
        body = folded
    found = list(_AMOUNT.finditer(folded))
    if not found:
        return None
    last = found[-1]
    amount = _value(*last.groups())
    if amount is None or not 0 < amount <= MAX_AMOUNT:
        return None
    note = " ".join((body[: last.start()] + " " + body[last.end() :]).split())[:MAX_NOTE]
    return Expense(note or "Something", amount, tag.group(1).lower() if tag else guess_category(note))


def _value(digits: str, unit: str | None, after: str | None) -> float | None:
    digits = digits.rstrip(".,")
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", digits) and not unit:
        digits = re.sub(r"[.,]", "", digits)  # 45.000 and 1,200,000
    try:
        value = float(digits.replace(",", "."))
    except ValueError:
        return None
    if after:
        if UNITS[unit or ""] != 1e6:
            return None
        value += int(after) / 10  # 1tr2
    return round(value * UNITS[unit or ""], 2)


def guess_category(note: str) -> str:
    for word in re.findall(r"\w+", plain(note)):
        for category, words in CATEGORIES.items():
            if word in words:
                return category
    return OTHER


def show_amount(amount: float) -> str:
    """35,000 or 4.50. Than doesn't know the currency."""
    return f"{amount:,.0f}" if amount == int(amount) else f"{amount:,.2f}"
