"""TWSE's OpenAPI (openapi.twse.com.tw) as a source: the latest trading day's table of every listed
stock, on the library's keyless client of that host alone (a client sends to its own host alone).

Only the OpenAPI is asked. Its data is open government data under Taiwan's Open Government Data
License 1.0 (attribution). The website's report pages (www.twse.com.tw, such as /exchangeReport/STOCK_DAY,
a stock's month of days) are never downloaded: TWSE's terms of use (section 6) forbid downloading the
site's data with a program unless TWSE agreed to the method (decision D21, 2026-12-03). The history
therefore builds a day at a time: each run's table gives every listed stock's bar of that day."""
from __future__ import annotations

import math
import re
from datetime import date, datetime, time, timedelta, timezone
from typing import Callable, Iterator
from zoneinfo import ZoneInfo

from liminal_libs.errors import NotEntitled, SourceError
from liminal_libs.models import Exchange, Instrument, Stock, country, listing_ticker, suffix_mic
from liminal_libs.sources.archive import ET, Archive, bounds, ms
from liminal_libs.sources.dataset import num
from liminal_libs.sources.http import PublicClient

from .apis import OPENAPI_NAME
from .facts import NOTES

OPENAPI = "https://openapi.twse.com.tw"
MARKET_TABLE = "/v1/exchangeReport/STOCK_DAY_ALL"  # the OpenAPI's latest day of every listed stock (apis.OPENAPI)
MIC = "XTAI"
TAIPEI = ZoneInfo("Asia/Taipei")
FINAL_AFTER = time(15, 0)  # a day's bars are final once TWSE has published its close (13:30 Taipei; by 15:00)
# the table is of the latest trading day: a window ending longer ago than this before the last final day
# cannot hold it (Taiwan's longest closure, the Lunar New Year, is under two weeks), so it is not asked
RECENT = timedelta(days=31)
XTAI = Exchange("twse", 1, "Taiwan Stock Exchange", country("TW"), mic=MIC, acronym="TWSE", type="exchange")


def twse_code(ticker: str) -> str:
    """TWSE's code of a stored listing (2330 for 2330.TW; a bare code as it is)."""
    t = ticker.strip().upper()
    base, dot, tail = t.rpartition(".")
    return base if base and dot and suffix_mic(tail) == MIC else t


def roc_date(text: str) -> date | None:
    """A date in the ROC calendar (1151102 or 115/11/02: year 115 is 2026) as a date, or None."""
    digits = re.sub(r"\D", "", str(text or ""))
    if len(digits) < 7:
        return None
    try:
        return date(int(digits[:-4]) + 1911, int(digits[-4:-2]), int(digits[-2:]))
    except ValueError:
        return None


def _finite(value) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        return num(value)
    except OverflowError:
        return None


def number(text) -> float | None:
    """A finite number TWSE writes, with or without commas (41,165,068; 2310.00); "--" (no trade),
    non-finite values and nothing are None."""
    if isinstance(text, str):
        text = text.replace(",", "").strip()
    return _finite(text)


def listing_type(code: str) -> str:
    """CS for a four-digit code (a company's shares), ETF for the 00 series (ETNs among them), OTHER
    for the rest (warrants, depositary receipts, preferred shares)."""
    if code.startswith("00"):
        return "ETF"
    return "CS" if re.fullmatch(r"\d{4}", code) else "OTHER"


def day_bar(d: date, o, h, l, c, shares, value, trades) -> dict | None:
    """A day's bar stamped at midnight US/Eastern of its Taipei date (the library's rule for a
    listing abroad), its volume in shares, its vwap the day's value over its shares; a day without
    a trade (prices "--" or none) or with non-finite prices is none."""
    o, h, l, c = _finite(o), _finite(h), _finite(l), _finite(c)
    if None in (o, h, l, c):
        return None
    v = _finite(shares) or 0.0
    val = _finite(value)
    vw = val / v if val and v else None
    if vw is not None and not math.isfinite(vw):
        vw = None
    n = _finite(trades)
    return {"t": ms(datetime(d.year, d.month, d.day, tzinfo=ET)), "o": o, "h": h, "l": l, "c": c, "v": v,
            "vw": vw, "n": int(n) if n is not None else None}


def market_bar(row) -> dict | None:
    """A STOCK_DAY_ALL row as its day's bar (Date in the ROC calendar, OpeningPrice, HighestPrice,
    LowestPrice, ClosingPrice, TradeVolume in shares, TradeValue, Transaction); none for a row without
    a date or a trade."""
    if not isinstance(row, dict):
        return None
    d = roc_date(row.get("Date"))
    if d is None:
        return None
    cell = lambda name: number(row.get(name))  # noqa: E731
    return day_bar(d, cell("OpeningPrice"), cell("HighestPrice"), cell("LowestPrice"), cell("ClosingPrice"),
                   cell("TradeVolume"), cell("TradeValue"), cell("Transaction"))


class TwseSource(Archive):
    """Every listed stock's daily bars from the OpenAPI's table of the latest trading day
    (STOCK_DAY_ALL, one request a run for every stock): each stock's bar of that day, the listings,
    their names and a stock's record. The history builds a day at a time as the runs come; nothing
    older is asked of anyone. Live: the day's bars come once TWSE has published its close
    (FINAL_AFTER, Taipei); a day under way is never served."""

    name = "twse"
    assets = ("stock",)
    archival = False

    def __init__(self, client: PublicClient, now: Callable[[], datetime] | None = None):
        super().__init__(client)
        self.now = now or (lambda: datetime.now(timezone.utc))
        self._market: list[dict] | None = None

    @property
    def openapi(self) -> PublicClient:
        """The OpenAPI's client: the source's one client (`client`)."""
        return self.client

    def resolutions(self, asset: str) -> tuple[str, ...]:
        return ("day",) if asset == "stock" else ()

    def native_frames(self, asset: str) -> tuple:
        return ()

    def covers(self, ticker: str) -> bool:
        t = ticker.strip().upper()
        return twse_code(t) != t or t.isalnum()

    def final_through(self) -> date:
        """The last Taipei date whose bars are final: today once its close is published, else the
        day before (a weekend's days have no bars either way)."""
        now = self.now().astimezone(TAIPEI)
        return now.date() if now.time() >= FINAL_AFTER else now.date() - timedelta(days=1)

    def bar_pages(self, ticker, start, end, timespan, multiplier=1, descending=False, asset="stock",
                  limit: int | None = None) -> Iterator[list[dict]]:
        """The stock's bar of the table's day when that day is in the window and final: one page, from
        the table read once a run. A window that cannot hold the latest trading day asks nothing."""
        if timespan != "day":
            raise NotEntitled(0, "TWSE publishes daily bars here")
        code = twse_code(ticker)
        if not code.isalnum():
            raise NotEntitled(0, f"{ticker} is not a Taiwan Stock Exchange code")
        final = self.final_through()
        first = start.date() if isinstance(start, datetime) else start
        last = min(end.date() if isinstance(end, datetime) else end, final)
        if first > last or last < final - RECENT:
            return
        a, b = bounds(start, end, ET)
        b = min(b, ms(datetime.combine(last + timedelta(days=1), time(0), ET)))  # nothing of a day under way
        bars = [bar for r in self._market_rows() if str(r.get("Code")) == code
                and (bar := market_bar(r)) is not None and a <= bar["t"] < b]
        bars.sort(key=lambda x: -x["t"] if descending else x["t"])
        yield bars[:limit] if limit else bars

    def _market_rows(self) -> list[dict]:
        """The latest trading day's table of every listed stock (STOCK_DAY_ALL), once a run; the day it
        was of kept for the plugin's page (api_facts: what the OpenAPI said, nothing asked again)."""
        if self._market is None:
            rows = self.client.get(MARKET_TABLE)
            if not isinstance(rows, list):
                raise SourceError(0, "unexpected TWSE answer for STOCK_DAY_ALL (not a list)")
            self._market = [r for r in rows if isinstance(r, dict) and r.get("Code")]
            days = [d for d in (roc_date(r.get("Date")) for r in self._market) if d is not None]
            NOTES.keep(OPENAPI_NAME, {"STOCK_DAY_ALL's day": f"{max(days).isoformat() if days else 'none given'} "
                                                             f"({len(self._market):,} listings)"})
        return self._market

    def listings(self, exchange: str) -> list[dict]:
        if exchange.upper() != MIC:
            raise NotImplementedError("TWSE lists the Taiwan Stock Exchange alone")
        return [{"ticker": listing_ticker(str(r["Code"]), MIC), "name": r.get("Name"), "exchange": MIC,
                 "type": listing_type(str(r["Code"])), "figi": None, "kind": "stock"} for r in self._market_rows()]

    def exchanges(self) -> list[Exchange]:
        return [XTAI]

    def instrument(self, ticker: str, resolve_exchange: bool = True) -> Instrument:
        """A stock's record from the day's table: its name and exchange (no listing date: TWSE's
        open data has none; a code not in the table is inactive by the table alone, which the
        library does not read as a delisting)."""
        code = twse_code(ticker)
        row = next((r for r in self._market_rows() if str(r.get("Code")) == code), None)
        if row is None:
            return Stock(ticker=listing_ticker(code, MIC), primary_exchange=XTAI, currency="TWD", active=False,
                         details={"source": "TWSE STOCK_DAY_ALL", "listed": False})
        return Stock(ticker=listing_ticker(code, MIC), name=row.get("Name"), primary_exchange=XTAI, currency="TWD",
                     details={**row, "source": "TWSE STOCK_DAY_ALL"})
