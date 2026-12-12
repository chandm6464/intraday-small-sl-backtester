import argparse
import pandas as pd
from config import Config
from strategy import run_backtest

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data")
    p.add_argument("--start", default=None)
    p.add_argument("--end", default=None)
    args = p.parse_args()
    path = args.data
    candles = pd.read_csv(f"{path}/candles.csv")
    breadth = pd.read_csv(f"{path}/breadth.csv")
    sector = pd.read_csv(f"{path}/sector.csv")
    universe = pd.read_csv(f"{path}/universe.csv")
    if args.start:
        candles = candles[pd.to_datetime(candles.timestamp) >= args.start]
    if args.end:
        candles = candles[pd.to_datetime(candles.timestamp) <= args.end]
    cfg = Config()
    trades = run_backtest(candles, breadth, sector, universe, cfg)
    trades.to_csv("outputs/trades.csv", index=False)
    print(f"Trades written: {len(trades)}")
    if not trades.empty:
        print(trades.groupby("exit_mode").agg(
            trades=("net_pnl","count"),
            net_pnl=("net_pnl","sum"),
            win_rate=("net_pnl", lambda x: (x>0).mean()*100),
            profit_factor=("net_pnl", lambda x: x[x>0].sum()/abs(x[x<0].sum()) if (x<0).any() else float("inf"))
        ).to_string())

if __name__ == "__main__":
    main()
