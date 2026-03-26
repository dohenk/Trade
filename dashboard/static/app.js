'use strict';

// ── Chart setup ────────────────────────────────────────────────────────────
const ctx = document.getElementById('price-chart').getContext('2d');
const priceChart = new Chart(ctx, {
  type: 'line',
  data: {
    labels: [],
    datasets: [
      {
        label: 'BTC/USDT',
        data: [],
        borderColor: '#58a6ff',
        backgroundColor: 'rgba(88,166,255,0.08)',
        borderWidth: 2,
        pointRadius: 0,
        tension: 0.3,
        fill: true,
      },
      {
        label: 'Fast MA (10)',
        data: [],
        borderColor: '#3fb950',
        borderWidth: 1.5,
        pointRadius: 0,
        borderDash: [4, 4],
        tension: 0.3,
        fill: false,
      },
      {
        label: 'Slow MA (30)',
        data: [],
        borderColor: '#f85149',
        borderWidth: 1.5,
        pointRadius: 0,
        borderDash: [4, 4],
        tension: 0.3,
        fill: false,
      },
    ],
  },
  options: {
    responsive: true,
    interaction: { mode: 'index', intersect: false },
    animation: { duration: 200 },
    scales: {
      x: {
        ticks: { color: '#8b949e', maxTicksLimit: 8, maxRotation: 0 },
        grid: { color: '#21262d' },
      },
      y: {
        ticks: { color: '#8b949e', callback: v => '$' + v.toLocaleString() },
        grid: { color: '#21262d' },
      },
    },
    plugins: {
      legend: { labels: { color: '#8b949e', boxWidth: 14 } },
      tooltip: {
        callbacks: {
          label: ctx => ctx.dataset.label + ': $' + ctx.parsed.y.toLocaleString(undefined, { minimumFractionDigits: 2 }),
        },
      },
    },
  },
});

// ── WebSocket ───────────────────────────────────────────────────────────────
let ws;
let reconnectDelay = 1000;

function connect() {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  ws = new WebSocket(`${proto}://${location.host}/ws`);

  ws.onopen = () => {
    reconnectDelay = 1000;
    console.log('WS connected');
  };

  ws.onmessage = ({ data }) => {
    const msg = JSON.parse(data);
    if (msg.type === 'snapshot') handleSnapshot(msg.data, msg.prices);
    if (msg.type === 'trades')   handleTrades(msg.data);
  };

  ws.onclose = () => {
    console.warn(`WS closed — reconnecting in ${reconnectDelay}ms`);
    setTimeout(connect, reconnectDelay);
    reconnectDelay = Math.min(reconnectDelay * 2, 16000);
  };

  ws.onerror = err => console.error('WS error', err);
}

function requestTrades() {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ action: 'get_trades' }));
  }
}

// ── Snapshot handler ────────────────────────────────────────────────────────
function handleSnapshot(data, prices) {
  // Status badge
  const badge  = document.getElementById('status-badge');
  const isRunning = data.status === 'RUNNING';
  badge.textContent = data.status;
  badge.className   = 'badge ' + (isRunning ? 'badge-running' : 'badge-stopped');

  // Buttons
  document.getElementById('btn-start').disabled = isRunning;
  document.getElementById('btn-stop').disabled  = !isRunning;

  // KPI values
  setText('kpi-price',   fmt(data.current_price));
  setText('kpi-equity',  fmt(data.equity));
  setText('kpi-usdt',    fmt(data.balance_usdt));
  setText('kpi-btc',     data.balance_btc.toFixed(6) + ' BTC');
  setText('kpi-fast-ma', fmt(data.fast_ma));
  setText('kpi-slow-ma', fmt(data.slow_ma));

  const pnlEl = document.getElementById('kpi-pnl');
  pnlEl.textContent = (data.total_pnl >= 0 ? '+' : '') + fmt(data.total_pnl);
  pnlEl.className   = 'kpi-value ' + (data.total_pnl > 0 ? 'val-pos' : data.total_pnl < 0 ? 'val-neg' : 'val-neu');

  setText('kpi-winrate', data.win_rate.toFixed(1) + '%');
  setText('trade-count', data.trade_count + '건');

  // Signal banner
  const banner = document.getElementById('signal-banner');
  const sig    = data.last_signal.toLowerCase();
  banner.className = 'signal-banner ' + sig;
  document.getElementById('signal-text').textContent = '신호: ' + data.last_signal;
  document.getElementById('tick-count').textContent  = '틱: ' + data.tick_count.toLocaleString();

  // Chart
  if (prices && prices.length) {
    const labels = prices.map(p => new Date(p.timestamp * 1000).toLocaleTimeString('ko-KR', { hour12: false }));
    const priceSeries = prices.map(p => p.price);

    // Calculate MAs client-side for chart overlay
    const fastMA = calcMA(priceSeries, 10);
    const slowMA = calcMA(priceSeries, 30);

    priceChart.data.labels         = labels;
    priceChart.data.datasets[0].data = priceSeries;
    priceChart.data.datasets[1].data = fastMA;
    priceChart.data.datasets[2].data = slowMA;
    priceChart.update('none');
  }

  // Periodically pull trades
  if (data.trade_count > 0) requestTrades();
}

// ── Trades handler ──────────────────────────────────────────────────────────
function handleTrades(trades) {
  const tbody = document.getElementById('trade-tbody');
  tbody.innerHTML = '';
  trades.forEach(t => {
    const pnlText = t.pnl != null
      ? (t.pnl >= 0 ? '+' : '') + t.pnl.toFixed(2)
      : '—';
    const pnlClass = t.pnl == null ? 'pnl-na' : t.pnl >= 0 ? 'pnl-pos' : 'pnl-neg';
    const time = new Date(t.timestamp * 1000).toLocaleTimeString('ko-KR', { hour12: false });
    tbody.insertAdjacentHTML('beforeend', `
      <tr>
        <td>${t.id}</td>
        <td class="side-${t.side.toLowerCase()}">${t.side}</td>
        <td>${fmt(t.price)}</td>
        <td>${t.amount.toFixed(6)}</td>
        <td>${fmt(t.usdt_value)}</td>
        <td class="${pnlClass}">${pnlText}</td>
        <td>${time}</td>
      </tr>`);
  });
}

// ── Helpers ─────────────────────────────────────────────────────────────────
function fmt(n) {
  return '$' + Number(n).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function setText(id, val) {
  document.getElementById(id).textContent = val;
}

function calcMA(data, period) {
  return data.map((_, i) => {
    if (i < period - 1) return null;
    const slice = data.slice(i - period + 1, i + 1);
    return slice.reduce((a, b) => a + b, 0) / period;
  });
}

// ── Control buttons ─────────────────────────────────────────────────────────
async function apiPost(path) {
  await fetch(path, { method: 'POST' });
}

document.getElementById('btn-start').addEventListener('click', () => apiPost('/bot/start'));
document.getElementById('btn-stop').addEventListener('click',  () => apiPost('/bot/stop'));
document.getElementById('btn-reset').addEventListener('click', async () => {
  await apiPost('/bot/reset');
  document.getElementById('trade-tbody').innerHTML = '';
  setText('trade-count', '0건');
});

// ── Boot ─────────────────────────────────────────────────────────────────────
connect();
