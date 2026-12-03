"""What the plugin attaches to (plugin API 2.2): TWSE's OpenAPI alone, as TWSE's pages describe it (never the website's
reports, whose terms forbid a program's downloads), the calls it says it makes being the ones its source really sends, what its clients learned said without a request, and (LIMINAL_VENDOR_PAGES=1
only) every page it names still answering. Nothing else is sent; no ledger or key is touched."""
from __future__ import annotations

import gc
import os
from datetime import date, datetime

import pytest

from liminal_libs.config import load_settings
from liminal_libs.sources.apis import dead_links, problems, urls
from liminal_libs.sources.http import PublicClient

import plugin_integrator_twse as twse
from plugin_integrator_twse.apis import OPENAPI, OPENAPI_NAME
from plugin_integrator_twse.client import OPENAPI as OPENAPI_HOST, TAIPEI, TwseSource
from plugin_integrator_twse.facts import NOTES

from .conftest import FakeResponse, FakeSession
from .test_twse import MARKET


@pytest.fixture(autouse=True)
def fresh_notes():
    NOTES.clear()
    yield
    NOTES.clear()


def _source(openapi: list) -> tuple[TwseSource, FakeSession]:
    session = FakeSession(openapi)
    src = TwseSource(PublicClient(OPENAPI_HOST, session=session, sleep=lambda s: None),
                     now=lambda: datetime(2026, 11, 3, 16, tzinfo=TAIPEI))
    return src, session


def test_it_declares_the_openapi_alone_soundly_with_every_part_and_what_it_does_with_it():
    apis = twse.PLUGIN.apis
    assert apis == (OPENAPI,) and problems(apis) == [] and [a.name for a in apis] == [OPENAPI_NAME]
    assert OPENAPI.docs == "https://openapi.twse.com.tw/" and OPENAPI.link("spec").endswith("/v1/swagger.json")
    assert len(OPENAPI.areas) == 7 and [a.name for a in OPENAPI.covered] == ["Securities trading (證券交易)"]
    assert {c.area for c in OPENAPI.calls} <= {a.name for a in OPENAPI.areas}
    assert not any(c.writes or c.costs for c in OPENAPI.calls) and OPENAPI.costs == "" and OPENAPI.verified == "2026-11-11"
    assert "Open Government Data License" in OPENAPI.limits and "section 6" in OPENAPI.limits
    assert all(u.startswith("https://") for u in urls(apis)) and twse.PLUGIN.interface()["apis"] == [OPENAPI_NAME]
    # the website is linked for its terms alone: no call of it is declared, none is made
    assert all(c.name.startswith("GET /v1/") for c in OPENAPI.calls)  # the OpenAPI's paths alone (no /rwd/, no site report)
    assert {link.url for link in OPENAPI.links if "www.twse.com.tw" in link.url} == {
        "https://www.twse.com.tw/en/terms/use.html", "https://www.twse.com.tw/zh/terms/use.html"}


def test_the_calls_it_says_it_makes_are_the_ones_its_source_sends():
    src, openapi = _source([FakeResponse(200, MARKET)])
    list(src.bar_pages("2330.TW", date(2026, 11, 1), date(2026, 11, 30), "day"))
    src.listings("XTAI")
    src.instrument("2330.TW")
    assert {"GET " + url.removeprefix(OPENAPI.base) for url, _, _ in openapi.calls} == {c.name for c in OPENAPI.used}
    assert [c.name for c in OPENAPI.used] == ["GET /v1/exchangeReport/STOCK_DAY_ALL"] and len(openapi.calls) == 1
    assert OPENAPI.base == OPENAPI_HOST  # the card's address is the client's


def test_api_facts_say_what_its_client_learned_and_ask_nothing():
    assert twse.PLUGIN.api_facts() == {}  # nothing built here yet: nothing known, nothing asked
    built = twse.PLUGIN.build(load_settings(env={}, env_file=None), 5)  # its build notes its client (no request)
    live = twse.PLUGIN.api_facts()
    assert set(live) == {OPENAPI_NAME} and live[OPENAPI_NAME]["Requests"] == "0 so far (of 5 allowed)"
    assert live[OPENAPI_NAME]["Run began"].endswith("(under way)") and built.requests_made == 0
    del built
    gc.collect()  # the run over: its client goes, its last words stay
    assert twse.PLUGIN.api_facts()[OPENAPI_NAME]["Run began"].endswith("(ended)")
    # a run's client as TWSE answers it (a fake, no ledger): the requests, the server's clock, the table's day
    src, _ = _source([FakeResponse(200, MARKET, {"Date": "Tue, 03 Nov 2026 08:00:00 GMT"})])
    NOTES.note(OPENAPI_NAME, src.client)
    src.listings("XTAI")
    said = twse.PLUGIN.api_facts()[OPENAPI_NAME]
    assert said["Requests"] == "1 so far" and said["Last answer (server's clock)"] == "Tue, 03 Nov 2026 08:00:00 GMT"
    assert said["STOCK_DAY_ALL's day"] == "2026-11-02 (3 listings)"
    del src
    gc.collect()
    after = twse.PLUGIN.api_facts()
    assert after[OPENAPI_NAME]["Requests"] == "1" and after[OPENAPI_NAME]["STOCK_DAY_ALL's day"].startswith("2026-11-02")


@pytest.mark.skipif(os.environ.get("LIMINAL_VENDOR_PAGES") != "1", reason="asks TWSE's pages: set LIMINAL_VENDOR_PAGES=1")
def test_every_page_it_names_answers():
    assert dead_links(twse.PLUGIN.apis) == []
