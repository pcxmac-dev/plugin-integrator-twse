"""The Taiwan Stock Exchange (twse.com.tw) for Liminal: every listed stock's daily bars from TWSE's
OpenAPI, its open data, no key. A live feed: each trading day's bars come once TWSE has published its
close, and the history builds a day at a time from there.

One public endpoint, checked 2026-11-02: the OpenAPI's STOCK_DAY_ALL
(https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL), the latest trading day's bars of every
listed stock in one answer (1,389 rows of Date in the ROC calendar, 1151102, Code, Name, TradeVolume,
TradeValue, OpeningPrice, HighestPrice, LowestPrice, ClosingPrice, Change, Transaction), read once a
run: each stock's bar of that day, the listings and their names, a stock's record. Its data is open
government data under Taiwan's Open Government Data License 1.0 (attribution: TWSE).

The website's report pages (www.twse.com.tw: /exchangeReport/STOCK_DAY, a stock's month of days, which
0.3.0 and before downloaded for the history from 2010) are never asked: TWSE's terms of use (section 6)
forbid downloading the site's data with a program unless TWSE agreed to the method (decision D21,
2026-12-03: Liminal keeps to its sources' terms). Older history is TWSE's to sell (its Data E-Shop).

A listing is stored as 2330.TW (the library's notation for a listing abroad; `TWSE:2330` and
`2330::XTAI` mean the same) and asked for by its code. Its days are the exchange's own calendar days
(every weekday, until the library carries Taiwan's holidays), each day bar stamped at midnight New
York of the Taipei date like every stock's, its volume in shares, its vwap the day's value over its
shares. TPEx, the over-the-counter board (ROCO, .TWO), is a follow-up: its OpenAPI's endpoints were
not verified.

A Liminal plugin released on its own, a class on plugin API 2.2 (liminal_libs.sources.registry:
FeedPlugin; liminal-libs 1.3.0: what it declares class attributes, what it does methods), registered
under the entry point group `liminal.providers`. It relies on the contract's `exchanges` (the Taiwan
Stock Exchange's listings, XTAI, and no US listing) and `delays` (each day's bars once the day is
over) and nothing of the app outside it; its version is this distribution's (pyproject.toml).

Plugin API 2.2 (liminal-libs 1.49.0; the user, 2026-11-11: "each plugin should reflect the the API its attached to, and
present links that provide documentation"): `apis`, what it talks to (apis.py: TWSE's OpenAPI, with TWSE's pages,
every part of it and the call it makes among the rest), and `api_facts()`, what its client learned while it ran
(facts.py), asking nothing.
"""
from __future__ import annotations

from liminal_libs.config import Tier
from liminal_libs.freshness import Delay
from liminal_libs.sources.registry import FeedPlugin, public_client
from .apis import APIS, OPENAPI_NAME
from .client import OPENAPI, TwseSource
from .facts import NOTES

# its plan and caps: a public API with no published limits; asked slowly. Its table is the latest trading day
# alone, so nothing is collected further back than a few weeks (HISTORY_DAYS): the history builds a day a run
HISTORY_DAYS = 31
TIER = Tier("twse", requests_per_minute=10, history_years=None, history_days=HISTORY_DAYS)
PER_RUN, PER_DAY = 600, 2000


class TwsePlugin(FeedPlugin):
    """The feed's plugin: what it declares as attributes, what it does as methods (its one host's
    build, its market, the window its limiter keeps); the contract's defaults for the rest."""

    api = "2.2"  # the contract it is written for (2.2: what it attaches to, `apis`); its version: the distribution's
    name = "twse"
    title = "Taiwan Stock Exchange"
    about = "every listed stock's daily bars from TWSE's OpenAPI, the history built a day at a time (no key)"
    order = 110
    assets = frozenset({"stock"})
    exchanges = frozenset({"XTAI"})  # its own listings alone, stored as 2330.TW
    tier = TIER
    per_run = PER_RUN
    per_day = PER_DAY
    limits = "none published (kept at 10 requests a minute; one request a run serves every stock)"
    kind = "exchange"
    provides = {"stock": ("day",)}
    per_request = {"day": 1}  # a stock's one day a request (the one request serves every stock's day)
    bulk_resolution = "day"
    # when its data is published (the library's freshness row for its plan): each day's bars once the
    # day is over, TWSE's close published
    delays = {"twse": {"stock": Delay("eod")}}
    # what it attaches to (plugin API 2.2): TWSE's OpenAPI, with TWSE's pages (apis.py); never the website's reports
    apis = APIS

    def build(self, settings, request_budget):
        """The OpenAPI's host on the library's keyless client (a client keeps its key, here none, to its own
        host), counted under the feed's name: one window, one daily cap for the machine. The client is noted
        under its API (held weakly: api_facts reads what it learned). No client of the website is made."""
        openapi = public_client(self.name, OPENAPI, settings, request_budget)
        NOTES.note(OPENAPI_NAME, openapi)
        return TwseSource(openapi)

    def api_facts(self):
        """What its client learned of TWSE's OpenAPI while it ran (the requests made, the last answer's clock,
        the day STOCK_DAY_ALL was of), from what this process already holds: nothing is asked (facts.py)."""
        return NOTES.facts(a.name for a in self.apis)

    def markets(self, settings):
        return {"stock": self.name}

    def rate(self, settings):
        return (10, 60.0)


PLUGIN = TwsePlugin()
