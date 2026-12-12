from dataclasses import dataclass

@dataclass
class Config:
    starting_capital: float = 100_000
    risk_per_trade_pct: float = 0.01
    max_gross_exposure_pct: float = 1.00
    max_positions: int = 20
    entry_start: str = "09:30"
    entry_cutoff: str = "14:30"
    force_exit: str = "15:15"
    market_breadth_rule: str = "declines_gt_advances"
    min_price: float = 20.0
    min_avg_traded_value: float = 20_000_000  # ₹2 crore, 20-day average
    atr_period: int = 14
    volume_lookback: int = 5
    ema_period: int = 10
    tick_size: float = 0.05
    brokerage_per_order: float = 20.0
    slippage_bps: float = 5.0
    stt_sell_rate: float = 0.00025
    exchange_txn_rate: float = 0.0000297
    gst_rate: float = 0.18
    sebi_rate: float = 0.000001
    stamp_buy_rate: float = 0.00003
