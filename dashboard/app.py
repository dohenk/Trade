"""FastAPI dashboard backend with WebSocket live updates."""
import asyncio
import json
import os
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from bot.bot import TradingBot

app = FastAPI(title="Trade Dashboard")

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

bot = TradingBot()

# ── WebSocket connection manager ─────────────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.active.remove(ws)

    async def broadcast(self, data: dict) -> None:
        dead = []
        for ws in self.active:
            try:
                await ws.send_json(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.active.remove(ws)


manager = ConnectionManager()


async def broadcast_loop() -> None:
    """Push live updates to all connected dashboards every second."""
    while True:
        if manager.active:
            snapshot = bot.get_snapshot()
            prices = bot.get_price_history(100)
            await manager.broadcast({"type": "snapshot", "data": snapshot, "prices": prices})
        await asyncio.sleep(1)


@app.on_event("startup")
async def startup() -> None:
    asyncio.create_task(broadcast_loop())


# ── HTTP endpoints ───────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index():
    return (STATIC_DIR / "index.html").read_text()


@app.post("/bot/start")
async def start_bot():
    bot.start()
    return {"status": "started"}


@app.post("/bot/stop")
async def stop_bot():
    bot.stop()
    return {"status": "stopped"}


@app.post("/bot/reset")
async def reset_bot():
    bot.reset()
    return {"status": "reset"}


@app.get("/bot/snapshot")
async def snapshot():
    return bot.get_snapshot()


@app.get("/bot/trades")
async def trades(limit: int = 50):
    return bot.get_trades(limit)


@app.get("/bot/prices")
async def prices(n: int = 100):
    return bot.get_price_history(n)


# ── WebSocket endpoint ───────────────────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await manager.connect(ws)
    try:
        # Send initial state immediately
        await ws.send_json({
            "type": "snapshot",
            "data": bot.get_snapshot(),
            "prices": bot.get_price_history(100),
        })
        await ws.send_json({"type": "trades", "data": bot.get_trades(50)})
        while True:
            msg = await ws.receive_text()
            data = json.loads(msg)
            if data.get("action") == "get_trades":
                await ws.send_json({"type": "trades", "data": bot.get_trades(50)})
    except WebSocketDisconnect:
        manager.disconnect(ws)
