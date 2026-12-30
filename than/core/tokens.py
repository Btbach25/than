"""How many tokens AI coding tools used. Plain numbers, no Qt or files here."""

from __future__ import annotations

from dataclasses import dataclass

from than.core.claude import UsageWindow


@dataclass(frozen=True, slots=True)
class Tokens:
    fresh: int = 0  # input that wasn't cached
    cached: int = 0  # input written to or read from the cache
    output: int = 0

    @property
    def total(self) -> int:
        return self.fresh + self.cached + self.output

    def __add__(self, other: Tokens) -> Tokens:
        return Tokens(self.fresh + other.fresh, self.cached + other.cached, self.output + other.output)


@dataclass(frozen=True, slots=True)
class ToolTokens:
    session: Tokens = Tokens()  # the running 5-hour window, estimated from when replies came in
    today: Tokens = Tokens()
    week: Tokens = Tokens()  # today and the 6 days before


@dataclass(frozen=True, slots=True)
class TokenReport:
    """None for a tool means it isn't on this computer."""

    claude: ToolTokens | None = None
    codex: ToolTokens | None = None
    codex_week: UsageWindow | None = None
    codex_five_hour: UsageWindow | None = None
    complete: bool = True  # False while old logs are still being read


def short_count(count: int) -> str:
    """950, 12.3K, 4.6M, 1.2B"""
    for size, unit in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if count >= size * 0.99995:
            return f"{count / size:.1f}{unit}"
    return str(count)
