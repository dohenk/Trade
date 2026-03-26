"""Price simulator using geometric Brownian motion."""
import math
import random
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Deque


@dataclass
class PriceBar:
    timestamp: float
    price: float
    volume: float


class PriceSimulator:
    """Simulates BTC/USDT price using geometric Brownian motion."""

    SYMBOL = "BTC/USDT"
    INITIAL_PRICE = 65_000.0
    MU = 0.0001       # drift per tick
    SIGMA = 0.0015    # volatility per tick
    TICK_INTERVAL = 1.0  # seconds between ticks

    def __init__(self, history_size: int = 200):
        self.price = self.INITIAL_PRICE
        self.history: Deque[PriceBar] = deque(maxlen=history_size)
        self._seed_history()

    def _seed_history(self) -> None:
        """Pre-fill history with simulated past prices."""
        now = time.time()
        price = self.INITIAL_PRICE * 0.95
        for i in range(200):
            price = self._next_price(price)
            ts = now - (200 - i) * self.TICK_INTERVAL
            self.history.append(PriceBar(ts, round(price, 2), self._random_volume()))

    def _next_price(self, current: float) -> float:
        z = random.gauss(0, 1)
        return current * math.exp((self.MU - 0.5 * self.SIGMA ** 2) + self.SIGMA * z)

    def _random_volume(self) -> float:
        return round(random.uniform(0.1, 5.0), 4)

    def tick(self) -> PriceBar:
        """Advance one tick and return new price bar."""
        self.price = round(self._next_price(self.price), 2)
        bar = PriceBar(time.time(), self.price, self._random_volume())
        self.history.append(bar)
        return bar

    def current_price(self) -> float:
        return self.price

    def get_prices(self, n: int = 50) -> list[float]:
        bars = list(self.history)[-n:]
        return [b.price for b in bars]
