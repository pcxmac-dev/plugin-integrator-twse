"""The plugin never asks TWSE's website (www.twse.com.tw) for anything: TWSE's terms of use (section 6)
forbid downloading the site's data with a program unless TWSE agreed to the method, so it asks the
OpenAPI alone, whose data is open government data (decision D21, 2026-12-03). Its build is run with a
stand-in client maker and every request recorded (no request leaves the machine, no ledger is touched);
the test fails if any request, or any client made, is of the website."""
from __future__ import annotations

import ast
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

import pytest

from liminal_libs.config import load_settings
from liminal_libs.sources.http import PublicClient

import plugin_integrator_twse as twse
from plugin_integrator_twse.client import OPENAPI, TAIPEI

from .conftest import FakeResponse
from .test_twse import MARKET

SITE_HOST = "www.twse.com.tw"
SRC = Path(twse.__file__).resolve().parent


class Recorder:
    """A session that records every request and answers the OpenAPI's STOCK_DAY_ALL with the fake table; any
    other address is recorded and answered 404 (the test below names it)."""

    def __init__(self, seen: list):
        self.seen = seen

    def get(self, url, params=None, headers=None, timeout=None, **kw):
        self.seen.append((url, params))
        if url == OPENAPI + "/v1/exchangeReport/STOCK_DAY_ALL":
            return FakeResponse(200, MARKET)
        return FakeResponse(404, {"stat": "not here"})


@pytest.fixture
def built(monkeypatch):
    """The plugin's own build, its client maker a stand-in: the bases it made clients of, and every request."""
    bases, seen = [], []

    def public_client(name, base_url, settings, request_budget):
        bases.append(base_url)
        return PublicClient(base_url, session=Recorder(seen), sleep=lambda s: None, request_budget=request_budget)

    monkeypatch.setattr(twse, "public_client", public_client)
    src = twse.PLUGIN.build(load_settings(env={}, env_file=None), 600)
    src.now = lambda: datetime(2026, 11, 3, 16, tzinfo=TAIPEI)
    return src, bases, seen


def test_no_request_and_no_client_is_of_the_website(built):
    src, bases, seen = built
    # everything the app asks of it: a backfill to 2010 month by month, newest first, the recent days, the
    # listings, records, the codes before its history
    for year in range(2010, 2027):
        for month in range(1, 13):
            first = date(year, month, 1)
            last = date(year + (month == 12), month % 12 + 1, 1)
            for page in src.bar_pages("2330.TW", first, last, "day", descending=True):
                assert isinstance(page, list)
    list(src.bar_pages("2330.TW", date(2009, 1, 1), date(2026, 12, 31), "day"))
    list(src.bar_pages("0050.TW", date(2026, 10, 1), date(2026, 11, 30), "day", limit=1))
    src.listings("XTAI")
    src.instrument("2330.TW")
    src.instrument("9999.TW")
    assert bases and all(urlparse(b).netloc != SITE_HOST for b in bases), bases
    assert [b.rstrip("/") for b in bases] == [OPENAPI]
    asked = [url for url, _ in seen]
    assert not [u for u in asked if urlparse(u).netloc == SITE_HOST], asked
    assert asked == [OPENAPI + "/v1/exchangeReport/STOCK_DAY_ALL"]  # once a run, for every stock and every window


def _literals(path: Path) -> list[str]:
    """The string literals of a module's code, its docstrings left out (those may name the site to say why)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docs.add(id(first.value))
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


@pytest.mark.parametrize("module", ["__init__.py", "client.py"])
def test_the_code_names_no_website_address(module):
    """The code that asks (the build and the source) holds no address or report path of the website."""
    found = [s for s in _literals(SRC / module)
             if SITE_HOST in s or "/exchangeReport/STOCK_DAY" == s or s.startswith("/rwd/")]
    assert found == []
