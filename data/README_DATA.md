# Input data format

Put the following CSV files in this folder. All timestamps must be in IST and use
`YYYY-MM-DD HH:MM:SS`.

## 1) candles.csv (required)
One row per 5-minute candle, per symbol:
`timestamp,symbol,open,high,low,close,volume`

Use adjusted/unadjusted prices consistently. Volume must be exchange traded quantity.
Include all Nifty 50 names you want tested, plus enough prior bars to calculate ATR,
EMA and 20-day average traded value. The project does not download data automatically.

## 2) breadth.csv (required for market filter)
One row per trading date:
`date,advances,declines`

Advances/declines should be the NSE market breadth snapshot at 09:25, not end-of-day
breadth. If only end-of-day data is supplied, the test does not reproduce the strategy.

## 3) sector.csv (required for sector filter)
One row per date and sector:
`date,sector,change_pct`

Use the sector percentage change available at 09:25. Sector names must match
`universe.csv`.

## 4) universe.csv (required)
`date,symbol,sector,is_fno,is_nifty50`

Use historical membership and F&O eligibility as of each date to reduce survivorship
bias. `date` is the trading date. Boolean values: true/false.

## 5) optional daily_liquidity.csv
`date,symbol,avg_traded_value_20d`
If absent, the app calculates a rolling 20-session average of close*volume from the
intraday candles. The first 20 sessions will not qualify.

## Data sources
You selected “No API account”, so this version uses local CSV files. Obtain licensed
historical intraday data from your broker/data vendor or exchange-authorized provider.
Do not assume free public sources provide complete, reliable 5-minute F&O history.
