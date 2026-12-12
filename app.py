import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path
from config import Config
from strategy import run_backtest

st.set_page_config(page_title="Small SL Intraday Backtester", layout="wide")
st.title("Small SL Intraday Strategy Backtester")
st.caption("SHORT-only | Nifty 50 F&O | 5-minute candles | Starting capital ₹1,00,000")

st.info(
    "Research tool only. No market data is bundled. Upload your own historical CSV files. "
    "Uploaded files are processed in this app session and are not committed to GitHub."
)

st.sidebar.header("Backtest assumptions")
capital = st.sidebar.number_input("Starting capital (₹)", min_value=10000, value=100000, step=10000)
risk = st.sidebar.slider("Risk per trade (%)", 0.25, 2.0, 1.0, 0.25)
max_positions = st.sidebar.number_input("Maximum concurrent positions", 1, 50, 20)
min_value = st.sidebar.number_input(
    "Minimum 20-day average traded value (₹)", min_value=0, value=20000000, step=1000000
)
slippage = st.sidebar.slider("Slippage (basis points, each side)", 0, 30, 5)

st.header("1. Upload historical data")
st.caption("Upload CSV files using the exact column names shown below. Template files can be downloaded here.")

templates = {
    "candles_template.csv": "timestamp,symbol,open,high,low,close,volume\n",
    "breadth_template.csv": "date,advances,declines\n",
    "sector_template.csv": "date,sector,change_pct\n",
    "universe_template.csv": "date,symbol,sector,is_fno,is_nifty50\n",
}
cols = st.columns(4)
for col, (name, content) in zip(cols, templates.items()):
    col.download_button(
        f"Download {name}",
        data=content,
        file_name=name,
        mime="text/csv",
        use_container_width=True
    )

c1, c2 = st.columns(2)
with c1:
    candles_file = st.file_uploader("candles.csv (required)", type=["csv"], key="candles")
    breadth_file = st.file_uploader("breadth.csv (required)", type=["csv"], key="breadth")
with c2:
    sector_file = st.file_uploader("sector.csv (required)", type=["csv"], key="sector")
    universe_file = st.file_uploader("universe.csv (required)", type=["csv"], key="universe")

required_files = {
    "candles.csv": candles_file,
    "breadth.csv": breadth_file,
    "sector.csv": sector_file,
    "universe.csv": universe_file,
}
missing = [name for name, file in required_files.items() if file is None]

expected_columns = {
    "candles.csv": {"timestamp", "symbol", "open", "high", "low", "close", "volume"},
    "breadth.csv": {"date", "advances", "declines"},
    "sector.csv": {"date", "sector", "change_pct"},
    "universe.csv": {"date", "symbol", "sector", "is_fno", "is_nifty50"},
}

def read_and_validate(file, label):
    df = pd.read_csv(file)
    absent = expected_columns[label] - set(df.columns)
    if absent:
        raise ValueError(f"{label} is missing columns: {', '.join(sorted(absent))}")
    return df

if missing:
    st.warning("Upload all four files to enable backtesting: " + ", ".join(missing))
else:
    try:
        candles = read_and_validate(candles_file, "candles.csv")
        breadth = read_and_validate(breadth_file, "breadth.csv")
        sector = read_and_validate(sector_file, "sector.csv")
        universe = read_and_validate(universe_file, "universe.csv")
        st.success(
            f"Files validated · {len(candles):,} candles · "
            f"{len(breadth):,} breadth rows · {len(sector):,} sector rows · "
            f"{len(universe):,} universe rows"
        )
        with st.expander("Preview uploaded data"):
            st.write("Candles")
            st.dataframe(candles.head(10), use_container_width=True)
            st.write("Breadth")
            st.dataframe(breadth.head(10), use_container_width=True)
            st.write("Sector")
            st.dataframe(sector.head(10), use_container_width=True)
            st.write("Universe")
            st.dataframe(universe.head(10), use_container_width=True)

        if st.button("Run backtest", type="primary", use_container_width=True):
            cfg = Config(
                starting_capital=float(capital),
                risk_per_trade_pct=float(risk) / 100,
                max_positions=int(max_positions),
                min_avg_traded_value=float(min_value),
                slippage_bps=float(slippage),
            )
            with st.spinner("Running historical simulation..."):
                trades = run_backtest(candles, breadth, sector, universe, cfg)
            st.session_state["trades"] = trades
            st.session_state["capital_used"] = float(capital)
    except Exception as exc:
        st.error(f"Could not read the uploaded CSV files: {exc}")

if "trades" in st.session_state:
    trades = st.session_state["trades"]
    if trades.empty:
        st.error(
            "No trades were generated. Check date coverage, 09:25 breadth/sector snapshots, "
            "historical F&O universe mapping, liquidity history and candle timestamps."
        )
    else:
        st.header("2. Backtest results")
        mode = st.selectbox("Exit strategy", ["HOLD_1515", "EMA10", "RR_1_2"])
        t = trades[trades.exit_mode == mode].copy().sort_values("exit_time")
        wins = t.loc[t.net_pnl > 0, "net_pnl"].sum()
        losses = abs(t.loc[t.net_pnl < 0, "net_pnl"].sum())
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Trades", f"{len(t):,}")
        c2.metric("Win rate", f"{t.net_pnl.gt(0).mean()*100:.1f}%")
        c3.metric("Net P&L", f"₹{t.net_pnl.sum():,.0f}")
        c4.metric("Profit factor", f"{wins/losses:.2f}" if losses else "∞")
        t["equity"] = st.session_state.get("capital_used", 100000) + t.net_pnl.cumsum()
        st.plotly_chart(px.line(t, x="exit_time", y="equity", title="Trade-order equity curve"),
                        use_container_width=True)
        sector_pnl = t.groupby("weakest_sector", as_index=False).net_pnl.sum()
        st.plotly_chart(px.bar(sector_pnl, x="weakest_sector", y="net_pnl",
                               title="Net P&L by weakest sector"), use_container_width=True)
        st.dataframe(t, use_container_width=True)
        st.download_button(
            "Download trade ledger CSV",
            data=t.to_csv(index=False),
            file_name=f"trade_ledger_{mode}.csv",
            mime="text/csv"
        )

st.divider()
st.caption(
    "Data note: use point-in-time Nifty 50 membership and F&O eligibility, and genuine 09:25 "
    "market-breadth/sector snapshots. End-of-day values are not valid substitutes for this strategy. "
    "This tool does not fetch market data automatically."
)
