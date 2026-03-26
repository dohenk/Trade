"""Trading strategies."""
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Signal(Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


@dataclass
class StrategyResult:
    signal: Signal
    reason: str
    fast_ma: float
    slow_ma: float


class SMAStrategy:
    """Simple Moving Average crossover strategy.

    Generates BUY when fast MA crosses above slow MA,
    SELL when fast MA crosses below slow MA.
    """

    def __init__(self, fast: int = 10, slow: int = 30):
        self.fast = fast
        self.slow = slow
        self._prev_signal: Optional[Signal] = None

    def evaluate(self, prices: list[float]) -> StrategyResult:
        if len(prices) < self.slow:
            return StrategyResult(Signal.HOLD, "Not enough data", 0.0, 0.0)

        fast_ma = sum(prices[-self.fast:]) / self.fast
        slow_ma = sum(prices[-self.slow:]) / self.slow

        if fast_ma > slow_ma * 1.001:
            signal = Signal.BUY
            reason = f"Fast MA ({fast_ma:.2f}) > Slow MA ({slow_ma:.2f})"
        elif fast_ma < slow_ma * 0.999:
            signal = Signal.SELL
            reason = f"Fast MA ({fast_ma:.2f}) < Slow MA ({slow_ma:.2f})"
        else:
            signal = Signal.HOLD
            reason = f"MAs converging ({fast_ma:.2f} ≈ {slow_ma:.2f})"

        # Only emit actionable signals on crossover (state change)
        if signal == self._prev_signal:
            result_signal = Signal.HOLD
        else:
            result_signal = signal
            self._prev_signal = signal

        return StrategyResult(result_signal, reason, fast_ma, slow_ma)
