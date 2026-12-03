"""What the plugin attaches to (plugin API 2.2, liminal_libs.sources.apis): TWSE's OpenAPI, for the day's table of every
listed stock. Every address below was read on TWSE's own pages on 2026-11-11 (the OpenAPI's Swagger specification, its
143 calls in seven groups); nothing is asked to show it.

The website's report pages (www.twse.com.tw: /exchangeReport/STOCK_DAY and the /rwd/... JSON behind them) are not
attached to: TWSE's terms of use (section 6) forbid downloading the site's data with a program unless TWSE agreed to the
method, so the plugin asks the OpenAPI alone, whose data is open government data (decision D21, 2026-12-03; 0.3.0 and
before declared the site and downloaded a stock's months from it). Only its terms pages are linked here."""
from __future__ import annotations

from liminal_libs.sources.apis import Api, Area, Call, Link

VERIFIED = "2026-11-11"
OPENAPI_NAME = "TWSE OpenAPI"
SWAGGER = "https://openapi.twse.com.tw/"
TERMS = "https://www.twse.com.tw/en/terms/use.html"
TERMS_ZH = "https://www.twse.com.tw/zh/terms/use.html"
LICENSE = "https://data.gov.tw/license"
ESHOP = "https://eshop.twse.com.tw/en/"  # TWSE's market data for sale: history before the plugin's first day

# the OpenAPI's seven groups (its Swagger tags), as the specification names them
TRADING = "Securities trading (證券交易)"
INDICES = "Indices (指數)"
GOVERNANCE = "Corporate governance (公司治理)"
STATEMENTS = "Financial statements (財務報表)"
WARRANTS = "Warrants (權證)"
BROKERS = "Brokers (券商資料)"
OTHERS = "Others (其他)"

OPENAPI = Api(
    name=OPENAPI_NAME,
    maker="Taiwan Stock Exchange (TWSE)",
    about=("TWSE's open data API: the exchange's daily and monthly reports as JSON, each one table of every listed "
           "security, company or broker for the latest day or month (trading, indices, warrants, companies' governance "
           "and financial statements). No key: its data is open government data, free to reuse with attribution."),
    kind="rest",
    base="https://openapi.twse.com.tw",
    version="1.0 (its Swagger 2.0 specification: 143 calls in seven groups, under /v1)",
    auth="none",
    limits=("none published; asked once a run here (STOCK_DAY_ALL), within the plugin's window of 10 requests a "
            "minute. Its data is under Taiwan's Open Government Data License 1.0 (attribution: Taiwan Stock Exchange; "
            "compatible with CC BY 4.0). It is the only TWSE interface the plugin asks: TWSE's terms of use (section 6) "
            "forbid downloading the website's data with a program unless TWSE agreed to the method, so the site's "
            "reports are never downloaded, and the history builds a day at a time from this table"),
    costs="",
    links=(
        Link("OpenAPI reference (Swagger UI)", SWAGGER, "reference"),
        Link("Swagger specification (swagger.json)", "https://openapi.twse.com.tw/v1/swagger.json", "spec"),
        Link("Open Government Data License 1.0", LICENSE, "terms"),
        Link("TWSE terms of use", TERMS, "terms"),
        Link("使用條款 (the terms in Chinese, the binding text)", TERMS_ZH, "terms"),
        Link("Data E-Shop (TWSE's market data for sale, the history before the plugin's first day)", ESHOP, "pricing"),
    ),
    areas=(
        Area(TRADING, "the trading of every listed stock: the latest day's bars of all, the daily closing prices and "
                      "monthly averages, monthly and yearly trading, P/E and yields, the market's daily statistics, "
                      "margin, day trading, odd lots, block trades, trading halts, the holiday schedule (36 calls)",
             covered="STOCK_DAY_ALL: the latest day's table of every listed stock, read once a run: each stock's bar of "
                     "that day (the history, built a day at a time), the directory (the listings and their names) and a "
                     "stock's record"),
        Area(INDICES, "TAIEX's history and its total return index, Taiwan 50, the Formosa index, the cross-market "
                      "daily trading (5 calls)"),
        Area(GOVERNANCE, "listed and public companies' basic data, material news, large shareholders, insiders' "
                         "holdings and transfers, dividends, shareholder meetings, ESG disclosures, new and delisted "
                         "listings (56 calls)"),
        Area(STATEMENTS, "listed and public companies' balance sheets and income statements by industry, monthly "
                         "revenue, EPS by industry (30 calls)"),
        Area(WARRANTS, "warrants' yearly issuance, their traders and their daily trading (3 calls)"),
        Area(BROKERS, "securities firms and their branches, staff, monthly accounts, regular-savings plans (9 calls)"),
        Area(OTHERS, "funds' basic data, TWSE's news and events, government bonds' interest (4 calls)"),
    ),
    calls=(
        Call("GET /v1/exchangeReport/STOCK_DAY_ALL", "the latest trading day's bars of every listed stock (Code, Name, "
             "TradeVolume, TradeValue, prices, Change, Transaction; ROC dates)", TRADING,
             used="each stock's bar of that day (the history, a day a run), the directory of listings and their names, "
                  "a stock's record (once a run)"),
        Call("GET /v1/exchangeReport/STOCK_DAY_AVG_ALL", "every stock's closing price of the day and its monthly "
             "average", TRADING),
        Call("GET /v1/exchangeReport/FMSRFK_ALL", "every stock's monthly trading", TRADING),
        Call("GET /v1/exchangeReport/FMNPTK_ALL", "every stock's yearly trading", TRADING),
        Call("GET /v1/exchangeReport/BWIBBU_ALL", "every stock's P/E ratio, dividend yield and P/B ratio", TRADING),
        Call("GET /v1/exchangeReport/MI_INDEX", "the market's daily closing statistics", TRADING),
        Call("GET /v1/exchangeReport/TWT48U_ALL", "the coming ex-rights and ex-dividend dates", TRADING),
        Call("GET /v1/exchangeReport/TWTAWU", "securities whose trading is halted", TRADING),
        Call("GET /v1/holidaySchedule/holidaySchedule", "the market's open and closed days", TRADING),
        Call("GET /v1/indicesReport/MI_5MINS_HIST", "TAIEX's daily history", INDICES),
        Call("GET /v1/indicesReport/MFI94U", "TAIEX's total return index", INDICES),
        Call("GET /v1/opendata/t187ap03_L", "listed companies' basic data", GOVERNANCE),
        Call("GET /v1/opendata/t187ap04_L", "listed companies' material news of the day", GOVERNANCE),
        Call("GET /v1/opendata/t187ap45_L", "listed companies' dividend distributions", GOVERNANCE),
        Call("GET /v1/company/newlisting", "the latest listed companies", GOVERNANCE),
        Call("GET /v1/company/suspendListingCsvAndHtml", "companies whose listing ended", GOVERNANCE),
        Call("GET /v1/opendata/t187ap05_L", "listed companies' monthly revenue", STATEMENTS),
        Call("GET /v1/opendata/t187ap06_L_ci", "listed companies' income statements (general industry)", STATEMENTS),
        Call("GET /v1/opendata/t187ap07_L_ci", "listed companies' balance sheets (general industry)", STATEMENTS),
        Call("GET /v1/opendata/t187ap42_L", "listed warrants' daily trading", WARRANTS),
        Call("GET /v1/brokerService/brokerList", "securities firms' head offices", BROKERS),
        Call("GET /v1/news/newsList", "TWSE's news", OTHERS),
    ),
    verified=VERIFIED,
)

APIS = (OPENAPI,)
