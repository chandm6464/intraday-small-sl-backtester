import pandas as pd
import numpy as np
from config import Config

def _time_str(ts):
    return pd.Timestamp(ts).strftime("%H:%M")

def prepare_candles(candles: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    df = candles.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values(["symbol", "timestamp"]).reset_index(drop=True)
    df["date"] = df["timestamp"].dt.date
    df["time"] = df["timestamp"].dt.strftime("%H:%M")
    prev_close = df.groupby("symbol")["close"].shift(1)
    tr = pd.concat([
        df["high"] - df["low"],
        (df["high"] - prev_close).abs(),
        (df["low"] - prev_close).abs()
    ], axis=1).max(axis=1)
    df["atr"] = tr.groupby(df["symbol"]).transform(
        lambda s: s.rolling(cfg.atr_period, min_periods=cfg.atr_period).mean()
    )
    df["ema10"] = df.groupby("symbol")["close"].transform(
        lambda s: s.ewm(span=cfg.ema_period, adjust=False).mean()
    )
    # rolling traded value by session, then rolling mean across 20 sessions
    daily = (df.assign(traded_value=df["close"] * df["volume"])
               .groupby(["symbol", "date"], as_index=False)["traded_value"].sum())
    daily["avg_traded_value_20d"] = daily.groupby("symbol")["traded_value"].transform(
        lambda s: s.shift(1).rolling(20, min_periods=20).mean()
    )
    df = df.merge(daily[["symbol", "date", "avg_traded_value_20d"]],
                  on=["symbol", "date"], how="left")
    return df

def build_daily_candidates(breadth, sector, universe, date):
    d = pd.Timestamp(date).date()
    b = breadth[pd.to_datetime(breadth["date"]).dt.date == d]
    if b.empty:
        return set(), None
    row = b.iloc[0]
    if int(row["declines"]) <= int(row["advances"]):
        return set(), None
    s = sector[pd.to_datetime(sector["date"]).dt.date == d].copy()
    if s.empty:
        return set(), None
    s = s.sort_values("change_pct", ascending=True)
    weakest = s.iloc[0]["sector"]
    u = universe[pd.to_datetime(universe["date"]).dt.date == d].copy()
    u["is_fno"] = u["is_fno"].astype(str).str.lower().isin(["true","1","yes"])
    u["is_nifty50"] = u["is_nifty50"].astype(str).str.lower().isin(["true","1","yes"])
    selected = set(u[(u["sector"] == weakest) & u["is_fno"] & u["is_nifty50"]]["symbol"])
    return selected, weakest

def find_signals(day: pd.DataFrame, selected_symbols: set, cfg: Config):
    signals = []
    for symbol, g in day[day["symbol"].isin(selected_symbols)].groupby("symbol"):
        g = g.sort_values("timestamp").reset_index(drop=True)
        # Ignore first 3 completed 5-minute candles; setup begins after 09:30.
        for i in range(3, len(g)-1):
            bar = g.iloc[i]
            t = bar["time"]
            if t < cfg.entry_start or t > cfg.entry_cutoff:
                continue
            if bar["close"] <= bar["open"]:
                continue
            prev = g.iloc[max(0, i-cfg.volume_lookback):i]
            if len(prev) < cfg.volume_lookback or not (bar["volume"] < prev["volume"].min()):
                continue
            # Signal candle's low is the trigger. Entry is next bar open if it gaps below,
            # otherwise trigger price when the next bar trades through it.
            nextbar = g.iloc[i+1]
            trigger = float(bar["low"]) - cfg.tick_size
            if float(nextbar["open"]) <= trigger:
                entry = float(nextbar["open"])
            elif float(nextbar["low"]) <= trigger:
                entry = trigger
            else:
                continue
            signals.append({
                "symbol": symbol, "signal_time": bar["timestamp"],
                "entry_time": nextbar["timestamp"], "entry": entry,
                "sl": float(bar["high"]), "signal_low": float(bar["low"]),
                "signal_high": float(bar["high"]), "signal_volume": int(bar["volume"]),
                "atr": float(bar["atr"]) if pd.notna(bar["atr"]) else np.nan,
                "ema10_at_entry": float(nextbar["ema10"])
            })
            break  # one trade per stock per day
    return signals

def estimate_costs(entry, exit_price, qty, cfg: Config):
    turnover = (entry + exit_price) * qty
    brokerage = min(cfg.brokerage_per_order, entry*qty*0.0003) + min(cfg.brokerage_per_order, exit_price*qty*0.0003)
    stt = exit_price * qty * cfg.stt_sell_rate
    exch = turnover * cfg.exchange_txn_rate
    gst = (brokerage + exch) * cfg.gst_rate
    sebi = turnover * cfg.sebi_rate
    stamp = entry * qty * cfg.stamp_buy_rate
    return brokerage + stt + exch + gst + sebi + stamp

def simulate_trade(signal, day, cfg: Config, exit_mode: str, available_capital: float):
    g = day[(day["symbol"] == signal["symbol"]) &
            (day["timestamp"] >= signal["entry_time"])].sort_values("timestamp")
    if g.empty:
        return None
    entry = float(signal["entry"])
    sl = float(signal["sl"])
    risk_per_share = sl - entry
    if risk_per_share <= 0:
        return None
    risk_budget = cfg.starting_capital * cfg.risk_per_trade_pct
    qty_by_risk = int(risk_budget // risk_per_share)
    qty_by_capital = int((available_capital * cfg.max_gross_exposure_pct) // entry)
    qty = max(0, min(qty_by_risk, qty_by_capital))
    if qty <= 0:
        return None

    entry = entry * (1 - cfg.slippage_bps/10000)
    exit_price, exit_time, reason = None, None, None
    target = entry - 2 * risk_per_share

    for _, bar in g.iterrows():
        # Conservative sequencing: if both SL and target are touched in one bar, assume SL first.
        if float(bar["high"]) >= sl:
            exit_price, exit_time, reason = sl, bar["timestamp"], "SL"
            break
        if exit_mode == "RR_1_2" and float(bar["low"]) <= target:
            exit_price, exit_time, reason = target, bar["timestamp"], "Target 1:2"
            break
        if exit_mode == "EMA10" and float(bar["close"]) > float(bar["ema10"]):
            exit_price, exit_time, reason = float(bar["close"]), bar["timestamp"], "EMA10 close"
            break
        if _time_str(bar["timestamp"]) >= cfg.force_exit:
            exit_price, exit_time, reason = float(bar["close"]), bar["timestamp"], "3:15 PM"
            break
    if exit_price is None:
        last = g.iloc[-1]
        exit_price, exit_time, reason = float(last["close"]), last["timestamp"], "End of data"

    exit_price = exit_price * (1 + cfg.slippage_bps/10000)
    gross = (entry - exit_price) * qty
    costs = estimate_costs(entry, exit_price, qty, cfg)
    return {
        **signal, "exit_mode": exit_mode, "exit_time": exit_time,
        "exit": exit_price, "quantity": qty, "gross_pnl": gross,
        "costs": costs, "net_pnl": gross-costs, "exit_reason": reason,
        "risk_rupees": risk_per_share*qty, "target": target
    }

def run_backtest(candles, breadth, sector, universe, cfg: Config):
    df = prepare_candles(candles, cfg)
    all_trades = []
    dates = sorted(df["date"].unique())
    for date in dates:
        day = df[df["date"] == date]
        symbols, weakest = build_daily_candidates(breadth, sector, universe, date)
        if not symbols:
            continue
        # Enforce liquidity threshold using prior 20 sessions.
        liquid = set(day[(day["symbol"].isin(symbols)) &
                         (day["avg_traded_value_20d"] >= cfg.min_avg_traded_value)]["symbol"])
        signals = find_signals(day, liquid, cfg)
        # All qualifying stocks, but capital is finite: rank by traded value and allocate
        # remaining capital sequentially. Same-day capital is not recycled before exits.
        signals = sorted(signals, key=lambda x: x["symbol"])
        for mode in ["HOLD_1515", "EMA10", "RR_1_2"]:
            remaining = cfg.starting_capital
            opened = 0
            for sig in signals:
                if opened >= cfg.max_positions or remaining <= 0:
                    break
                trade = simulate_trade(sig, day, cfg, mode, remaining)
                if trade:
                    remaining -= trade["entry"] * trade["quantity"]
                    opened += 1
                    all_trades.append({**trade, "date": str(date), "weakest_sector": weakest})
    return pd.DataFrame(all_trades)
