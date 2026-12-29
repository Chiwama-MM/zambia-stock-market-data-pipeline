# Zambia stock market data pipeline

Python extract-and-transform jobs that turn the Lusaka Securities Exchange's daily price table and the Bank of Zambia's USD exchange rates into warehouse-ready tables, built towards a star-schema data warehouse.

![Python](https://img.shields.io/badge/Python-3.13-2a78d6?style=flat-square&labelColor=3d444d) ![Licence](https://img.shields.io/badge/Licence-MIT-2a78d6?style=flat-square&labelColor=3d444d)

![Star schema for the Zambia stock market warehouse: fact_daily_stock_prices joined to dim_stock, dim_date and dim_exchange_rate](docs/images/zambia_stock_market_dwh.png)

## Why

The Lusaka Securities Exchange (LuSE) is Zambia's main stock exchange, but it publishes no API or data feed. Daily prices appear as an HTML table on its website, so building a price history means collecting it day by day. The same applies to the Bank of Zambia's published kwacha-dollar rates, which are needed to express market values in USD.

## What I built

The pipeline pulls from three sources and shapes each into a table in the warehouse design above.

1. **LuSE daily prices.** `requests` and BeautifulSoup read the market data page, take the trading date from the page header and parse the equities table: security, ISIN, closing price, price change, trades, volume and value traded. The transform strips thousands separators, coerces blanks to zero and casts each column to a numeric type, producing `fact_daily_stock_prices`.
2. **Bank of Zambia USD rates.** The rates table on the BoZ home page is filled in by JavaScript, so a plain HTTP request returns the table with empty buying and selling cells. I switched to headless Chrome through Selenium, which waits for the page to render and then reads the date and each fixing time's buying and selling rate. These become `dim_exchange_rate`.
3. **Shares outstanding.** Market capitalisation needs the number of shares in issue, which LuSE does not publish in its price table. Yahoo Finance returned no figure for the LuSE ticker I tested, so I extract it from a stockbroker's daily closing summary PDF with `pdfplumber`. The transform maps 23 securities to their ISIN codes and full company names and generates a `stock_id`, producing `dim_stock`.

The exploration notebook shows how each source was worked out, including the failed plain-HTTP attempt on the BoZ page and the Yahoo Finance check.

## How it works

```mermaid
flowchart LR
    A[LuSE market data page] -->|requests + BeautifulSoup| D[pandas transforms]
    B[Bank of Zambia rates] -->|headless Selenium| D
    C[Broker closing summary PDF] -->|pdfplumber| D
    D --> E[fact and dim tables]
    E -.->|planned| F[(S3)]
    F -.->|planned| G[(PostgreSQL)]
    G -.->|planned| H[Looker Studio]
```

Solid arrows are implemented; dotted arrows are the next stages.

### Warehouse design

| Table | Grain | Key columns |
|---|---|---|
| `fact_daily_stock_prices` | One row per security per trading day | `date_id`, `stock_id`, `exchange_rate_id`, closing price, price change, trades, volume, value, market cap in ZMW and USD |
| `dim_stock` | One row per listed security | `stock_id`, ticker, ISIN code, company name |
| `dim_exchange_rate` | One rate per currency per day | `exchange_rate_id`, `date_id`, currency, rate |
| `dim_date` | One row per calendar day | `date_id`, year, quarter, month, day, day of week |

## Status

| Stage | State |
|---|---|
| Extract LuSE prices, BoZ rates, shares outstanding | Working (`luse-stock-data-etl.py`) |
| Transform to fact and dimension DataFrames | Working, prints results |
| Load to S3 and PostgreSQL | Not built yet |
| Scheduling with Airflow | Not built yet |
| Looker Studio dashboard | Not built yet |

## Run it

Python 3.13 and Google Chrome are required (`webdriver-manager` downloads a matching ChromeDriver on first run).

```bash
git clone https://github.com/Chiwama-MM/zambia-stock-market-data-pipeline.git
cd zambia-stock-market-data-pipeline
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Download a recent broker closing summary PDF yourself and point the script at it
mkdir -p data
export SHARES_PDF_PATH=data/closing_summary.pdf

python luse-stock-data-etl.py
```

The script prints the BoZ rates, `fact_daily_stock_prices` and `dim_stock` to the console. `.env.example` lists the one setting it reads.

## Repository layout

```
luse-stock-data-etl.py                       Extract and transform for all three sources
notebooks/luse-web-scraper-exploration.ipynb  Source exploration, including the equity summary and corporate bond tables
docs/images/zambia_stock_market_dwh.png       Star-schema design (dbdiagram.io)
```

## Limitations and next steps

- The scrapers depend on page structure: the LuSE table is picked by position and the BoZ date by an absolute XPath, so a site redesign breaks them.
- Shares outstanding come from a manually downloaded PDF, with header rows dropped by fixed index. `stock_id` is generated from row order, so it is not yet stable between runs.
- The code and the warehouse design have not converged: the rates DataFrame keeps buying and selling per fixing time rather than one rate per day, and market capitalisation is not computed yet.
- Next: refactor the script into extract, transform and load functions, load to S3 and PostgreSQL, schedule it daily with Airflow, and build the Looker Studio dashboard.

This is a data engineering project, not a source of investment data. Use the exchange's official publications for any financial decision.

## Data & credits

- Daily equity prices: [Lusaka Securities Exchange market data](https://www.luse.co.zm/market-data/)
- USD/ZMW exchange rates: [Bank of Zambia](https://www.boz.zm/)
- Shares in issue: a stockbroker's daily closing summary, read locally and not redistributed here
- Schema diagram drawn with [dbdiagram.io](https://dbdiagram.io/)

## Licence

MIT. See `LICENSE`.
