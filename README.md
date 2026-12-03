# plugin-integrator-twse

The Taiwan Stock Exchange for [Liminal](https://github.com/pcxmac-dev/liminal-charts): every listed
stock's daily bars from TWSE's OpenAPI, its open government data, no key. A live feed: each trading
day's bars come once TWSE has published its close (by 15:00 Taipei), and the history builds a day at a
time from the first run on.

A Liminal provider plugin released on its own. The app finds it through the entry point group
`liminal.providers` and lists it on the Plugins view and in `liminal-charts plugins`
as `package: plugin-integrator-twse`, with this package's version.

## What it serves

- Every stock listed on the Taiwan Stock Exchange (XTAI), under the library's name for a listing
  abroad: `2330.TW` (`TWSE:2330` and `2330::XTAI` mean the same). Daily bars only, from the OpenAPI's
  `STOCK_DAY_ALL` table (the latest trading day of every listed stock, one request a run for all of
  them): each stock's bar of that day, its volume in shares and its vwap the day's value over its
  shares; the directory's listings and names, and a stock's record, from the same table.
- History: a day a run, from the day the plugin first runs. Nothing older is fetched: the OpenAPI
  carries the latest day alone, and the website's history (`/exchangeReport/STOCK_DAY`, which 0.3.0
  and before downloaded from 2010) is not downloaded, because TWSE's terms of use (section 6) forbid
  downloading the site's data with a program unless TWSE agreed to the method. TWSE sells older
  history through its [Data E-Shop](https://eshop.twse.com.tw/en/).
- A day no run reads is lost for good: `STOCK_DAY_ALL` holds the latest trading day alone, so a day
  that no run reads before TWSE publishes the next (the PC off, the integrator down, a run late) is
  not in the table any more, and no open source fills it.
- A listing's days are the exchange's own calendar days (every weekday, until the library carries
  Taiwan's holidays); day bars are stamped at midnight New York of the Taipei date like every stock's.
- Not yet: TPEx, the over-the-counter board (`.TWO`), a follow-up once its OpenAPI's endpoints are
  verified.

## Its API

It attaches to one of TWSE's interfaces, public and keyless; its page in every app shows it (`PLUGIN.apis`), with every
part of it, the call it makes among the rest, and what its client learned (`PLUGIN.api_facts()`):

- **The TWSE OpenAPI** ([reference](https://openapi.twse.com.tw/),
  [specification](https://openapi.twse.com.tw/v1/swagger.json)): the latest trading day's table of every listed stock
  (`/v1/exchangeReport/STOCK_DAY_ALL`), once a run, for each stock's bar of that day, the listings, their names and a
  stock's record.

It never asks TWSE's website (`www.twse.com.tw`): TWSE's [terms of use](https://www.twse.com.tw/en/terms/use.html)
(section 6) forbid downloading the site's data with automated tools unless TWSE agreed to the method.

## Data terms

The bars, listings and names come from TWSE's OpenAPI, open government data under Taiwan's
[Open Government Data License 1.0](https://data.gov.tw/license) (compatible with CC BY 4.0): free to use and
redistribute with attribution. Credit: "Source: Taiwan Stock Exchange (TWSE) OpenAPI, Open Government Data License
1.0". This covers the data only; the plugin's own code is under its repository's license.

## Install

Into the app's environment, from the app's folder:

```powershell
.venv\Scripts\python.exe -m pip install "plugin-integrator-twse @ git+https://github.com/pcxmac-dev/plugin-integrator-twse@v0.3.1"
```

or with the app's plugins (`pip install -e ".[plugins]"` in liminal-charts). The app loads it on its next
start. No key or setting is needed; it asks once a run (the table serves every stock), within 10 requests a minute,
600 a run and 2,000 a day (TWSE publishes no limits).

## Compatibility

It is written for plugin API 2.2 (`PLUGIN.api`: the class contract, `TwsePlugin` a `FeedPlugin` of
liminal-libs 1.49.0 or later; the exchanges a feed carries, `exchanges`, and what it attaches to, `apis`, among what it
declares). An app offering 2.2 or a later 2.x loads it; an app of another major, or one older than 2.2, leaves it out
and says why on the Plugins view.

## Develop

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install "liminal-libs @ git+https://github.com/pcxmac-dev/liminal-libs@main"
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m pytest -q
```

Tests send no requests (a fake session answers) and never read your keys. The one exception is opt-in:
with `LIMINAL_VENDOR_PAGES=1`, `tests/test_apis.py` asks each page the card names whether it still answers (a GET,
the body never read), the OpenAPI's, the licence's and the Data E-Shop's, but never the website's two terms pages.
`tests/test_no_website.py` fails if any request, or any client the build makes, is of TWSE's website.
