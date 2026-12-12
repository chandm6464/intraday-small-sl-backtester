import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path
from config import Config
from strategy import run_backtest

st.set_page_config(page_title="Small SL Intraday Backtester", layout="wide")
st.title("Small SL Intraday Strategy Backtester")
st.caption("SHORT-only | Nifty 50 F&O | 5-minute candles | Starting capital ₹1,00,000")

data_dir = Path("data")
required = ["candles.csv", "breadth.csv", "sector.csv", "universe.csv"]
missing = [f for f in required if not (data_dir/f).exists()]
st.info("This is a research tool, not a trading recommendation. No real market data is bundled.")
with st.sidebar:
    st.header("Backtest assumptions")
    capital = st.number_input("Starting capital (₹)", min_value=10000, value=100000, step=10000)
    risk = st.slider("Risk per trade (%)", 0.25, 2.0, 1.0, 0.25)
    max_positions = st.number_input("Maximum concurrent positions", 1, 50, 20)
    min_value = st.number_input("Minimum 20-day average traded value (₹)", value=20000000, step=1000000)
    slippage = st.slider("Slippage (basis points, each side)", 0, 30, 5)
    run = st.button("Run backtest", type="primary", disabled=bool(missing))

if missing:
    st.warning("Add these files to data/: " + ", ".join(missing) + ". See data/README_DATA.md.")
else:
    st.write("Required files found. Upload/replace them in the project's data folder before running.")
    if run:
        cfg = Config(starting_capital=float(capital), risk_per_trade_pct=float(risk)/100,
                     max_positions=int(max_positions), min_avg_traded_value=float(min_value),
                     slippage_bps=float(slippage))
        with st.spinner("Running historical simulation..."):
            trades = run_backtest(pd.read_csv(data_dir/"candles.csv"),
                                  pd.read_csv(data_dir/"breadth.csv"),
                                  pd.read_csv(data_dir/"sector.csv"),
                                  pd.read_csv(data_dir/"universe.csv"), cfg)
        if trades.empty:
            st.error("No trades generated. Check input coverage, timestamps, breadth, sector mapping and liquidity history.")
        else:
            st.session_state["trades"] = trades
    if "trades" in st.session_state:
        trades = st.session_state["trades"]
        mode = st.selectbox("Exit strategy", ["HOLD_1515", "EMA10", "RR_1_2"])
        t = trades[trades.exit_mode == mode].copy().sort_values("exit_time")
        wins = t[t.net_pnl > 0].net_pnl.sum()
        losses = abs(t[t.net_pnl < 0].net_pnl.sum())
        c1,c2,c3,c4 = st.columns(4)
        c1.metric("Trades", len(t))
        c2.metric("Win rate", f"{(t.net_pnl.gt(0).mean()*100):.1f}%")
        c3.metric("Net P&L", f"₹{t.net_pnl.sum():,.0f}")
        c4.metric("Profit factor", f"{wins/losses:.2f}" if losses else "∞")
        t["equity"] = capital + t.net_pnl.cumsum()
        st.plotly_chart(px.line(t, x="exit_time", y="equity", title="Equity curve"), use_container_width=True)
        st.plotly_chart(px.bar(t.groupby("weakest_sector", as_index=False).net_pnl.sum(),
                               x="weakest_sector", y="net_pnl", title="Net P&L by weakest sector"),
                        use_container_width=True)
        st.dataframe(t, use_container_width=True)
        st.download_button("Download trade ledger CSV", t.to_csv(index=False), "trade_ledger.csv", "text/csv")
