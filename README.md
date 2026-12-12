# Small SL Intraday Trending-in-Stocks Backtester

A research scaffold for the user's SHORT-only intraday strategy:
- Historical window: last 1 year (supply the dates/data)
- Universe: historical Nifty 50 constituents that were F&O eligible on each date
- Capital: ₹1,00,000
- Daily selection: all qualifying stocks, subject to finite capital and configured limits
- Signal: after first three 5-minute candles, green candle with volume lower than each of the prior five candles
- Entry: breakdown of signal candle low
- SL: signal candle high
- Exit variants: forced exit at/after 15:15, 5-minute EMA10 close exit, fixed 1:2 target

## Important limitations before interpreting results
1. This package does NOT include real historical market data and does NOT claim the strategy is profitable.
2. No API account was selected. The project ingests local CSVs. You must obtain complete, licensed 5-minute OHLCV, 09:25 breadth snapshots, sector snapshots, and point-in-time universe/F&O eligibility data.
3. The first three 5-minute candles are ignored; signal scan starts from the fourth candle. Exact NSE candle timestamp conventions should be checked against your vendor.
4. The market-breadth and sector filters require 09:25 snapshots. End-of-day breadth/sector data would introduce look-ahead bias and is not an acceptable substitute.
5. The initial implementation calculates 20-session liquidity from intraday traded value, ATR and EMA. Check data completeness and corporate-action adjustments.
6. The sizing model uses 1% of starting capital risk per trade and a 100% gross exposure cap. Multiple trades share finite capital. Review/adjust this before treating outputs as portfolio results.
7. Costs are simplified configurable estimates, not a full broker contract-note calculation. Taxes and charges can change.
8. For 5-minute bars, if SL and target are both touched in the same bar, the engine assumes the stop is hit first (conservative). Real tick data is preferable for ambiguous fills.
9. The three exit models are simulated separately. Their trades are not combined into one portfolio.
10. This is not financial advice. Do not trade live based only on this backtest.

## Setup
Python 3.10+ recommended.

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

Place CSVs as specified in `data/README_DATA.md`.

Run CLI:
```bash
python backtest.py --start 2025-12-12 --end 2026-12-11
```

Run dashboard:
```bash
streamlit run app.py
```

## First validation checklist
- Verify timezone is IST and bar timestamps align to vendor convention.
- Confirm 09:25 breadth and sector snapshots are genuinely available at 09:25.
- Use historical Nifty 50 constituents and F&O eligibility for each date.
- Ensure no duplicate candles and no missing bars.
- Confirm symbol mapping between all CSV files.
- Validate sample trades manually against chart/tick data.
- Compare results with and without costs.
- Reserve the final 20-30% of dates as out-of-sample data; do not tune parameters on the full year.


## Dashboard CSV upload
The Streamlit dashboard now has four CSV upload controls and downloadable CSV templates.
Uploaded data is read in the active Streamlit session; it is not written to GitHub or persisted
as a permanent server-side file. The four required files and exact column names are documented
in `data/README_DATA.md`.
