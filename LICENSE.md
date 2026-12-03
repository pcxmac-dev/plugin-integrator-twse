# Licence requirements: plugin-integrator-twse

What this repository's licence allows, what the parts that are not ours ask, and what the data it fetches allows.

## This repository's code

The code in this repository is released under the BSD Zero Clause License (**0BSD**); the full text is in
[LICENSE](LICENSE). You may use, copy, modify and distribute it for any purpose, with or without fee, with no
conditions at all: no notice to keep, no credit to give. It comes with no warranty.

The copyright holder (the Liminal authors, pcxmac-dev) may release future versions under a stricter licence. Every
version already released stays 0BSD for good. Outside contributions are accepted only under 0BSD terms that keep that
freedom: a contribution is licensed under 0BSD, and may be released later under a stricter licence with the rest.

## Third-party parts in this repository

None. The tests hold a few rows written in the provider's formats (codes, names, dates, prices) to feed a fake session; no file of the provider's is copied in.

## Dependencies (installed, not included)

Declared in `pyproject.toml`: only `liminal-libs`, and `pytest` for the tests.

- `liminal-libs` (>= 1.49.0): Liminal's own library, 0BSD under the same decision (D21); its own LICENSE.md lists what it brings in (pandas, numpy, requests and others).
- `pytest` (>= 8, MIT): the `dev` extra, for the tests only.
- The CI workflow (`.github/workflows/ci.yml`) uses GitHub's `actions/checkout@v4` and `actions/setup-python@v5`: build-time only, never shipped; their licence is UNKNOWN (to check).

The packages above are notice-only (MIT, BSD, Apache-2.0): whoever redistributes them keeps their licence and copyright notices. Nothing here ships any of them; pip installs them.

## Software and services it drives

The plugin starts and links no program: it only sends HTTPS requests, through `liminal-libs`' clients. The services below are run by their providers. Liminal ships nothing of theirs and passes on no right in their data: the user runs the requests and is bound by TWSE's terms.

- The TWSE OpenAPI, `https://openapi.twse.com.tw`, no key: [Open Government Data License 1.0](https://data.gov.tw/license).
- TWSE's website reports, `https://www.twse.com.tw` (`/exchangeReport/STOCK_DAY`), no key: [terms of use](https://www.twse.com.tw/en/terms/use.html) ([Chinese, the binding text](https://www.twse.com.tw/zh/terms/use.html)).

## Data terms

What the provider allows, as this repository states it; points marked "to confirm" come from general knowledge of the provider and are to be checked against its current terms and the user's own plan or agreement. These terms bind whoever fetches and uses the data, not this code: the code is 0BSD.

### TWSE OpenAPI: `/v1/exchangeReport/STOCK_DAY_ALL` (listings, names, the latest day)

Terms: Taiwan's [Open Government Data License, version 1.0](https://data.gov.tw/license), compatible with CC BY 4.0.

Stated in this repository: open government data, free to reuse with attribution (README.md, `apis.py`).

- **Personal use:** yes.
- **Commercial use:** yes.
- **Redistribution:** yes.
- **Attribution:** required: wherever the data is shown or passed on, credit TWSE as the source, in the licence's wording.

For Liminal: free to use, with TWSE credited.

### TWSE website reports: `/exchangeReport/STOCK_DAY` (a stock's days, history from 2010)

Terms: TWSE's [terms of use](https://www.twse.com.tw/en/terms/use.html), section 6 ([Chinese, the binding text](https://www.twse.com.tw/zh/terms/use.html)).

Stated in this repository: TWSE's terms of use (section 6) forbid downloading the site's data with automated tools unless TWSE agreed to the method; its open data is the OpenAPI's (README.md, `apis.py`).

- **Personal use:** not by a program: the site's reports are for reading in a browser.
- **Commercial use:** no.
- **Redistribution:** no; TWSE sells its non-open data through its [Data E-Shop](https://eshop.twse.com.tw/en/), and passing it on needs TWSE's licence (to confirm).
- **Attribution:** not applicable.

For Liminal: this download breaks section 6 of TWSE's terms of use: the plugin asks the website's report with a program, and TWSE has not agreed to that method. It is being removed, in favour of the OpenAPI's open data only. Until then, nothing fetched this way is to be shared.

Liminal's master licence summary: https://github.com/pcxmac-dev/liminal/blob/main/LICENSES.md
