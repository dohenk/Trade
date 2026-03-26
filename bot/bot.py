"""Paper trading bot engine."""
import asyncio
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from bot.simulator import PriceSimulator
from bot.strategy import SMAStrategy, Signal


class BotStatus(Enum):
    STOPPED = "STOPPED"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"


@dataclass
class Trade:
    id: int
    side: str          # "BUY" or "SELL"
    price: float
    amount: float      # BTC
    usdt_value: float
    timestamp: float
    pnl: Optional[float] = None  # realized P&L (on SELL)


@dataclass
class BotState:
    status: BotStatus = BotStatus.STOPPED
    balance_usdt: float = 10_000.0
    balance_btc: float = 0.0
    trades: list[Trade] = field(default_factory=list)
    total_pnl: float = 0.0
    current_price: float = 0.0
    fast_ma: float = 0.0
    slow_ma: float = 0.0
    last_signal: str = "HOLD"
    tick_count: int = 0
    win_trades: int = 0
    loss_trades: int = 0

    @property
    def equity(self) -> float:
        return self.balance_usdt + self.balance_btc * self.current_price

    @property
    def win_rate(self) -> float:
        total = self.win_trades + self.loss_trades
        return (self.win_trades / total * 100) if total > 0 else 0.0


class TradingBot:
    TRADE_AMOUNT_USDT = 1_000.0  # per trade
    TICK_INTERVAL = 1.5          # seconds

    def __init__(self):
        self.simulator = PriceSimulator()
        self.strategy = SMAStrategy(fast=10, slow=30)
        self.state = BotState()
        self._task: Optional[asyncio.Task] = None
        self._trade_counter = 0
        self._entry_price: Optional[float] = None

    # ── Public control methods ───────────────────────────────────────────────

    def start(self) -> None:
        if self.state.status == BotStatus.RUNNING:
            return
        self.state.status = BotStatus.RUNNING
        loop = asyncio.get_event_loop()
        self._task = loop.create_task(self._run_loop())

    def stop(self) -> None:
        self.state.status = BotStatus.STOPPED
        if self._task:
            self._task.cancel()
            self._task = None

    def reset(self) -> None:
        self.stop()
        self.simulator = PriceSimulator()
        self.strategy = SMAStrategy(fast=10, slow=30)
        self.state = BotState()
        self._trade_counter = 0
        self._entry_price = None

    # ── Internal loop ────────────────────────────────────────────────────────

    async def _run_loop(self) -> None:
        while self.state.status == BotStatus.RUNNING:
            bar = self.simulator.tick()
            self.state.current_price = bar.price
            self.state.tick_count += 1

            prices = self.simulator.get_prices(50)
            result = self.strategy.evaluate(prices)
            self.state.fast_ma = result.fast_ma
            self.state.slow_ma = result.slow_ma
            self.state.last_signal = result.signal.value

            if result.signal == Signal.BUY:
                self._execute_buy(bar.price)
            elif result.signal == Signal.SELL:
                self._execute_sell(bar.price)

            await asyncio.sleep(self.TICK_INTERVAL)

    def _execute_buy(self, price: float) -> None:
        if self.state.balance_usdt < self.TRADE_AMOUNT_USDT:
            return
        amount = round(self.TRADE_AMOUNT_USDT / price, 6)
        self.state.balance_usdt -= self.TRADE_AMOUNT_USDT
        self.state.balance_btc += amount
        self._entry_price = price
        self._trade_counter += 1
        self.state.trades.append(Trade(
            id=self._trade_counter,
            side="BUY",
            price=price,
            amount=amount,
            usdt_value=self.TRADE_AMOUNT_USDT,
            timestamp=time.time(),
        ))

    def _execute_sell(self, price: float) -> None:
        if self.state.balance_btc <= 0:
            return
        amount = self.state.balance_btc
        usdt_value = round(amount * price, 2)
        pnl = round(usdt_value - (amount * self._entry_price), 2) if self._entry_price else 0.0
        self.state.balance_usdt += usdt_value
        self.state.balance_btc = 0.0
        self.state.total_pnl += pnl
        if pnl >= 0:
            self.state.win_trades += 1
        else:
            self.state.loss_trades += 1
        self._trade_counter += 1
        self.state.trades.append(Trade(
            id=self._trade_counter,
            side="SELL",
            price=price,
            amount=amount,
            usdt_value=usdt_value,
            timestamp=time.time(),
            pnl=pnl,
        ))
        self._entry_price = None

    # ── Data access ──────────────────────────────────────────────────────────

    def get_snapshot(self) -> dict:
        s = self.state
        return {
            "status": s.status.value,
            "current_price": s.current_price,
            "balance_usdt": round(s.balance_usdt, 2),
            "balance_btc": round(s.balance_btc, 6),
            "equity": round(s.equity, 2),
            "total_pnl": round(s.total_pnl, 2),
            "win_rate": round(s.win_rate, 1),
            "fast_ma": round(s.fast_ma, 2),
            "slow_ma": round(s.slow_ma, 2),
            "last_signal": s.last_signal,
            "tick_count": s.tick_count,
            "trade_count": len(s.trades),
        }

    def get_trades(self, limit: int = 50) -> list[dict]:
        trades = list(reversed(self.state.trades))[:limit]
        return [
            {
                "id": t.id,
                "side": t.side,
                "price": t.price,
                "amount": t.amount,
                "usdt_value": t.usdt_value,
                "pnl": t.pnl,
                "timestamp": t.timestamp,
            }
            for t in trades
        ]

    def get_price_history(self, n: int = 100) -> list[dict]:
        bars = list(self.simulator.history)[-n:]
        return [{"timestamp": b.timestamp, "price": b.price} for b in bars]
