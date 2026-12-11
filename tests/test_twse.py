"""The TWSE plugin: the OpenAPI's whole-market table read for each stock's bar of the day, the
listings and a stock's record (fakes shaped like the answers seen 2026-11-02), the ticker and date
forms, the day under way left out, and the app loading it from this package with its own version and
facts. No request is ever sent."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from importlib.metadata import version
import math

import pytest

from liminal_libs import composite, freshness
from liminal_libs.collector import history_floor
from liminal_libs.config import load_settings
from liminal_libs.errors import NotEntitled, SourceError
from liminal_libs.freshness import Delay
from liminal_libs.sources import is_archive, markets, provider, rate_window, registry, supports
from liminal_libs.sources.archive import ET, ms
from liminal_libs.sources.http import PublicClient
from liminal_libs.symbols import resolve

import plugin_integrator_twse as twse
from plugin_integrator_twse import HISTORY_DAYS, PER_DAY, PER_RUN, TIER
from plugin_integrator_twse.client import (OPENAPI, TAIPEI, TwseSource, day_bar, listing_type, market_bar, number,
                                        roc_date, twse_code)

from .conftest import FakeResponse, FakeSession

MARKET = [{"Date": "1151102", "Code": "2330", "Name": "台積電", "TradeVolume": "41165068", "TradeValue": "95950896264",
           "OpeningPrice": "2310.00", "HighestPrice": "2345.00", "LowestPrice": "2310.00", "ClosingPrice": "2330.00",
           "Change": "-40.0000", "Transaction": "298087"},
          {"Date": "1151102", "Code": "0050", "Name": "元大台灣50", "TradeVolume": "9000000", "TradeValue": "900000000",
           "OpeningPrice": "100.00", "HighestPrice": "101.00", "LowestPrice": "99.50", "ClosingPrice": "100.50",
           "Change": "0.5000", "Transaction": "12000"},
          {"Date": "1151102", "Code": "00400A", "Name": "主動統一台灣高息", "TradeVolume": "40358170", "TradeValue": "552309165",
           "OpeningPrice": "13.60", "HighestPrice": "13.88", "LowestPrice": "13.53", "ClosingPrice": "13.79",
           "Change": "-0.0100", "Transaction": "10836"}]


def _source(openapi=(), now=None):
    session = FakeSession(list(openapi))
    return TwseSource(PublicClient(OPENAPI, session=session, sleep=lambda s: None), now=now), session


def _at(d: date, hour: int, minute: int = 0):
    return lambda: datetime(d.year, d.month, d.day, hour, minute, tzinfo=TAIPEI)


def test_a_stocks_day_comes_from_the_days_table_once_a_run_for_every_stock():
    src, openapi = _source([FakeResponse(200, MARKET)], now=_at(date(2026, 11, 3), 10))
    (page,) = src.bar_pages("2330.TW", date(2026, 10, 1), date(2026, 11, 30), "day")
    assert openapi.calls == [("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL", None,
                              openapi.calls[0][2])]
    (bar,) = page
    assert bar["t"] == ms(datetime(2026, 11, 2, tzinfo=ET))  # the table's day, Taipei's date at midnight New York
    assert (bar["o"], bar["h"], bar["l"], bar["c"], bar["v"], bar["n"]) == (2310.0, 2345.0, 2310.0, 2330.0, 41165068.0, 298087)
    assert round(bar["vw"], 2) == 2330.88  # the day's value over its shares
    # every other stock's day comes from the same table: no second request
    (etf,) = src.bar_pages("0050.TW", date(2026, 11, 1), date(2026, 11, 30), "day")
    assert [b["c"] for b in etf] == [100.5] and src.requests_made == 1
    assert list(src.bar_pages("9999.TW", date(2026, 11, 1), date(2026, 11, 30), "day")) == [[]]  # not in the table
    newest = list(src.bar_pages("2330.TW", date(2026, 10, 1), date(2026, 11, 30), "day", descending=True, limit=1))
    assert [[b["c"] for b in p] for p in newest] == [[2330.0]]
    # a window without the table's day: an empty page, nothing asked again
    assert list(src.bar_pages("2330.TW", date(2026, 10, 1), date(2026, 10, 31), "day")) == [[]]
    assert len(openapi.calls) == 1


def test_no_older_history_is_asked_of_anyone_and_no_day_under_way_is_served():
    src, openapi = _source([FakeResponse(200, MARKET)], now=_at(date(2026, 11, 2), 10))
    # 10:00 Taipei on November 2: the day is under way, so the table's November 2 row is not served
    assert list(src.bar_pages("2330.TW", date(2026, 11, 2), date(2026, 11, 30), "day")) == []
    (page,) = src.bar_pages("2330.TW", date(2026, 11, 1), date(2026, 11, 30), "day")
    assert page == []  # the table was read, but its day is not final yet
    src.now = _at(date(2026, 11, 2), 15, 30)  # once its close is published, the same table serves it
    (page,) = src.bar_pages("2330.TW", date(2026, 11, 1), date(2026, 11, 30), "day")
    assert [b["c"] for b in page] == [2330.0] and len(openapi.calls) == 1
    quiet, none_asked = _source([], now=_at(date(2026, 11, 3), 16))
    # a backfill to 2010, a year past and a month to come: no window can hold the latest day, nothing is asked
    assert list(quiet.bar_pages("2330.TW", date(2010, 1, 4), date(2025, 12, 31), "day")) == []
    assert list(quiet.bar_pages("2330.TW", date(2009, 1, 1), date(2009, 12, 31), "day")) == []
    assert list(quiet.bar_pages("2330.TW", date(2026, 12, 1), date(2026, 12, 31), "day", descending=True)) == []
    assert none_asked.calls == [] and quiet.requests_made == 0
    with pytest.raises(NotEntitled):
        next(src.bar_pages("2330.TW", date(2026, 11, 1), date(2026, 11, 30), "minute"))
    with pytest.raises(NotEntitled):
        next(src.bar_pages("BRK.B", date(2026, 11, 1), date(2026, 11, 30), "day"))


def test_a_tables_row_is_read_by_its_names_and_a_day_without_a_trade_is_none():
    assert market_bar(MARKET[0])["c"] == 2330.0 and market_bar("<html>") is None
    assert market_bar({**MARKET[0], "OpeningPrice": "", "HighestPrice": "", "LowestPrice": "", "ClosingPrice": ""}) is None
    assert market_bar({**MARKET[0], "Date": "bad date"}) is None
    assert market_bar({**MARKET[0], "TradeVolume": "41,165,068"})["v"] == 41165068.0
    src, _ = _source([FakeResponse(200, {"stat": "not a list"})], now=_at(date(2026, 11, 3), 16))
    with pytest.raises(SourceError):
        next(src.bar_pages("2330.TW", date(2026, 11, 1), date(2026, 11, 30), "day"))
    assert roc_date("1151102") == date(2026, 11, 2) == roc_date("115/11/02") and roc_date("115") is None
    assert roc_date("115/13/02") is None
    assert number("2,310.00") == 2310.0 and number("--") is None and number("") is None and number(None) is None
    assert twse_code("2330.TW") == "2330" == twse_code("2330") == twse_code(" 2330.tw ") and twse_code("BRK.B") == "BRK.B"
    assert listing_type("2330") == "CS" and listing_type("0050") == "ETF" and listing_type("00400A") == "ETF"
    assert listing_type("030001") == "OTHER"


def test_non_finite_market_numbers_are_rejected_without_corrupting_bars():
    for bad in ("NaN", "nan", "inf", "-inf", "Infinity", "-Infinity", "1e500",
                float("nan"), float("inf"), float("-inf"), True, False):
        assert number(bad) is None
    assert number("1,234.50") == 1234.5 and number("0") == 0.0 and number(0) == 0.0

    day = date(2026, 11, 2)
    assert day_bar(day, float("nan"), 12.0, 10.0, 11.0, 100.0, 1100.0, 5) is None
    assert day_bar(day, 11.0, float("inf"), 10.0, 11.0, 100.0, 1100.0, 5) is None
    assert day_bar(day, 11.0, 12.0, float("-inf"), 11.0, 100.0, 1100.0, 5) is None
    assert day_bar(day, 11.0, 12.0, 10.0, float("inf"), 100.0, 1100.0, 5) is None
    with_inf_trades = day_bar(day, 11.0, 12.0, 10.0, 11.5, 100.0, 1150.0, float("inf"))
    assert with_inf_trades is not None and with_inf_trades["n"] is None and math.isfinite(with_inf_trades["vw"])
    with_nan_trades = day_bar(day, 11.0, 12.0, 10.0, 11.5, float("inf"), float("nan"), float("nan"))
    assert with_nan_trades is not None and (with_nan_trades["v"], with_nan_trades["vw"], with_nan_trades["n"]) == (0.0, None, None)
    overflow_vw = day_bar(day, 11.0, 12.0, 10.0, 11.5, 1e-308, 1e308, 3)
    assert overflow_vw is not None and overflow_vw["vw"] is None and overflow_vw["n"] == 3

    base = {"Date": "1151102", "Code": "9001", "Name": "Synthetic Corp", "TradeVolume": "10,000",
            "TradeValue": "1,020,000", "OpeningPrice": "100.00", "HighestPrice": "105.00",
            "LowestPrice": "99.00", "ClosingPrice": "102.00", "Change": "2.0000", "Transaction": "50"}
    rows = [
        base,
        {**base, "OpeningPrice": "NaN"},
        {**base, "HighestPrice": "inf"},
        {**base, "LowestPrice": "-inf"},
        {**base, "ClosingPrice": float("inf")},
        {**base, "Code": "9002", "Name": "Synthetic Two", "Transaction": "inf"},
        {**base, "Code": "9003", "Name": "Synthetic Three", "TradeVolume": "inf",
         "TradeValue": "-Infinity", "Transaction": "NaN"},
    ]
    for malformed in rows[1:5]:
        assert market_bar(malformed) is None

    src, _ = _source([FakeResponse(200, rows)], now=_at(date(2026, 11, 3), 10))
    (page_good,) = src.bar_pages("9001.TW", date(2026, 11, 1), date(2026, 11, 30), "day")
    assert len(page_good) == 1
    assert (page_good[0]["o"], page_good[0]["h"], page_good[0]["l"], page_good[0]["c"],
            page_good[0]["v"], page_good[0]["vw"], page_good[0]["n"]) == (100.0, 105.0, 99.0, 102.0, 10000.0, 102.0, 50)
    (page_inf_trades,) = src.bar_pages("9002.TW", date(2026, 11, 1), date(2026, 11, 30), "day")
    assert len(page_inf_trades) == 1 and page_inf_trades[0]["n"] is None
    (page_bad_vol,) = src.bar_pages("9003.TW", date(2026, 11, 1), date(2026, 11, 30), "day")
    assert len(page_bad_vol) == 1 and (page_bad_vol[0]["v"], page_bad_vol[0]["vw"], page_bad_vol[0]["n"]) == (0.0, None, None)

    for bar in page_good + page_inf_trades + page_bad_vol:
        for field in ("t", "o", "h", "l", "c", "v", "vw", "n"):
            if bar[field] is not None:
                assert math.isfinite(bar[field])


def test_the_listings_names_and_a_stocks_record_come_from_the_days_table_once():
    src, openapi = _source(openapi=[FakeResponse(200, MARKET)])
    rows = src.listings("XTAI")
    assert [r["ticker"] for r in rows] == ["2330.TW", "0050.TW", "00400A.TW"]
    assert rows[0] == {"ticker": "2330.TW", "name": "台積電", "exchange": "XTAI", "type": "CS", "figi": None, "kind": "stock"}
    assert [r["type"] for r in rows] == ["CS", "ETF", "ETF"]
    inst = src.instrument("2330.TW")
    assert inst.ticker == "2330.TW" and inst.name == "台積電" and inst.primary_exchange.mic == "XTAI" and inst.currency == "TWD"
    assert inst.active and inst.list_date is None and inst.details["Code"] == "2330"
    gone = src.instrument("9999.TW")
    assert gone.ticker == "9999.TW" and not gone.active and gone.list_date is None and gone.figi is None
    assert openapi.calls == [("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL", None, {})] or len(openapi.calls) == 1
    assert src.requests_made == 1
    assert [(e.mic, e.name, e.country.code) for e in src.exchanges()] == [("XTAI", "Taiwan Stock Exchange", "TW")]
    with pytest.raises(NotImplementedError):
        src.listings("XNAS")
    assert src.covers("2330.TW") and src.covers("2330") and not src.covers("BRK.B")


def test_the_app_loads_it_from_this_package_with_its_own_version():
    registry.reload()
    p = provider("twse")
    assert p is not None, dict(registry.errors())
    assert p.origin in {"package: plugin-integrator-twse (plugin_integrator_twse)", "plugins/plugin-integrator-twse (plugin_integrator_twse)"}
    assert p.version == version("plugin-integrator-twse") and twse.PLUGIN.version == "" and p.api == "2.2"
    assert registry.api_refusal(p.api) is None
    assert not [why for where, why in registry.errors() if "twse" in where or "twse" in why]
    row = {r["name"]: r for r in registry.menu()}["twse"]
    assert (row["version"], row["api"]) == (version("plugin-integrator-twse"), "2.2")


def test_it_carries_the_taiwan_stock_exchange_alone_on_its_own_days_and_limits():
    registry.reload()
    s = load_settings(env={}, env_file=None)
    view = s.for_source("twse")
    assert (view.tier, view.max_requests_per_run, view.max_requests_per_day) == (TIER, PER_RUN, PER_DAY)
    assert rate_window("twse", s) == (10, 60.0) and not is_archive("twse") and markets("twse", s) == {"stock": "twse"}
    assert supports("twse", resolve("2330.TW")) and supports("twse", resolve("TWSE:2330")) and supports("twse", resolve("2330::XTAI"))
    assert not supports("twse", resolve("AAPL")) and not supports("twse", resolve("7203.T")) and not supports("twse", resolve("EURUSD"))
    assert provider("twse").exchanges == {"XTAI"} and composite.feed_kind("twse", "stock") == "exchange"
    assert freshness.plan_delay(TIER, "stock").kind == "eod"  # its own rule (TwsePlugin.delays; the library's too): each day once it is over
    # its table is the latest day alone: nothing is collected further back than a few weeks
    assert history_floor(TIER, date(2026, 11, 2)) == date(2026, 11, 2) - timedelta(days=HISTORY_DAYS)
    assert TIER.history_start is None and twse.PLUGIN.per_request == {"day": 1}
    src = twse.PLUGIN.build(s, 5)
    assert src.name == "twse" and src.client is src.openapi and src.requests_made == 0
    assert src.client.base_url.rstrip("/") == OPENAPI
    assert src.final_through() <= datetime.now(timezone.utc).astimezone(TAIPEI).date()


def test_it_is_a_class_on_the_contract_and_the_app_loads_it_as_one():
    assert isinstance(twse.PLUGIN, twse.TwsePlugin) and twse.PLUGIN.api == "2.2" and not twse.PLUGIN.is_record
    assert twse.PLUGIN.gives("build") and twse.PLUGIN.gives("markets") and twse.PLUGIN.gives("rate")
    assert not twse.PLUGIN.has_scan and not twse.PLUGIN.has_settings and not twse.PLUGIN.gives("view")
    assert twse.PLUGIN.delays == {"twse": {"stock": Delay("eod")}} and twse.PLUGIN.hours == {}
    p = registry.reload()["twse"]
    assert type(p) is twse.TwsePlugin and (p.version, p.api) == (version("plugin-integrator-twse"), "2.2")
    assert not [why for where, why in registry.errors() if "twse" in where or "twse" in why]
    moved = twse.PLUGIN.with_(order=1)  # a changed copy (the registry's version and origin come this way)
    assert type(moved) is twse.TwsePlugin and moved.order == 1 and twse.PLUGIN.order == 110
    assert moved.markets(None) == {"stock": "twse"} and moved.rate(None) == (10, 60.0)
