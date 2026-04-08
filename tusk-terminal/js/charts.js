/* ============================================================
   TUSK TERMINAL — charts.js
   Chart rendering utilities using Chart.js + ApexCharts
   ============================================================ */

'use strict';

const Charts = (() => {

  // ---- Color palette (matches CSS vars) ----
  const C = {
    primary:    '#c8793d',
    secondary:  '#8a8e6a',
    positive:   '#5fa854',
    negative:   '#d95c5c',
    warning:    '#d4a03a',
    info:       '#5a8fc7',
    text:       '#d4d2ce',
    textMuted:  '#7a7870',
    border:     '#2e2c28',
    surface:    '#1a1916',
    surface2:   '#201f1c',
    up:         '#5fa854',
    down:       '#d95c5c',
    grid:       'rgba(46,44,40,0.8)'
  };

  const chartDefaults = {
    backgroundColor: C.surface2,
    textColor: C.textMuted,
    gridColor: C.grid
  };

  // ---- Shared Chart.js defaults ----
  function applyDefaults() {
    if (typeof Chart === 'undefined') return;
    Chart.defaults.color = C.textMuted;
    Chart.defaults.borderColor = C.border;
    Chart.defaults.backgroundColor = 'transparent';
    Chart.defaults.font.family = "'JetBrains Mono', 'Fira Code', monospace";
    Chart.defaults.font.size = 11;
  }

  // ---- Header Sparkline ----
  function renderSparkline(canvasId, prices) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !prices?.length) return;
    const ctx = canvas.getContext('2d');
    const isPositive = prices[prices.length - 1] >= prices[0];
    const color = isPositive ? C.positive : C.negative;

    if (canvas._chart) canvas._chart.destroy();

    canvas._chart = new Chart(ctx, {
      type: 'line',
      data: {
        labels: prices.map(() => ''),
        datasets: [{
          data: prices,
          borderColor: color,
          borderWidth: 1.5,
          pointRadius: 0,
          tension: 0.4,
          fill: true,
          backgroundColor: ctx.createLinearGradient(0, 0, 0, canvas.height) 
            ? (() => {
                const grad = ctx.createLinearGradient(0, 0, 0, canvas.height);
                grad.addColorStop(0, color + '33');
                grad.addColorStop(1, color + '00');
                return grad;
              })()
            : color + '11'
        }]
      },
      options: {
        responsive: false,
        animation: false,
        plugins: { legend: { display: false }, tooltip: { enabled: false } },
        scales: {
          x: { display: false },
          y: { display: false }
        }
      }
    });
  }

  // ---- Candlestick Chart (OHLCV with earnings markers) ----
  function renderCandlestick(containerId, ohlcvData, earningsData = []) {
    const el = document.getElementById(containerId);
    if (!el) return;

    // Format data
    const candleData = ohlcvData.map(d => ({
      x: new Date(d.date || d.Date).getTime(),
      o: d.open  || d.Open,
      h: d.high  || d.High,
      l: d.low   || d.Low,
      c: d.close || d.Close || d.adjClose
    }));

    const volumeData = ohlcvData.map(d => ({
      x: new Date(d.date || d.Date).getTime(),
      y: d.volume || d.Volume || 0
    }));

    // Earnings annotations
    const annotations = {};
    earningsData.forEach((e, i) => {
      const ts = new Date(e.date || e.fiscalDateEnding).getTime();
      const surprise = e.actualEarningResult != null && e.estimatedEarning != null
        ? ((e.actualEarningResult - e.estimatedEarning) / Math.abs(e.estimatedEarning || 1) * 100).toFixed(1)
        : null;
      annotations[`earnings${i}`] = {
        type: 'line',
        xMin: ts, xMax: ts,
        borderColor: C.warning,
        borderWidth: 1,
        borderDash: [4, 3],
        label: {
          display: true,
          content: `E${surprise ? ' ' + (surprise > 0 ? '+' : '') + surprise + '%' : ''}`,
          position: 'start',
          backgroundColor: C.surface2,
          color: C.warning,
          font: { size: 9, family: "'JetBrains Mono', monospace" },
          padding: 2
        }
      };
    });

    // Use ApexCharts for candlestick (better native support)
    if (typeof ApexCharts !== 'undefined') {
      if (el._apex) el._apex.destroy();

      const options = {
        series: [
          { name: 'Price', type: 'candlestick', data: candleData.map(d => ({ x: d.x, y: [d.o, d.h, d.l, d.c] })) },
          { name: 'Volume', type: 'bar', data: volumeData }
        ],
        chart: {
          height: 380,
          type: 'candlestick',
          background: 'transparent',
          toolbar: { show: false },
          zoom: { enabled: true },
          animations: { enabled: false },
          foreColor: C.textMuted
        },
        plotOptions: {
          candlestick: {
            colors: { upward: C.positive, downward: C.negative },
            wick: { useFillColor: true }
          },
          bar: { columnWidth: '80%' }
        },
        theme: { mode: 'dark', palette: 'palette1' },
        grid: { borderColor: C.border, strokeDashArray: 3, yaxis: { lines: { show: true } } },
        xaxis: {
          type: 'datetime',
          labels: { style: { colors: C.textMuted, fontSize: '10px', fontFamily: "'JetBrains Mono'" } },
          axisBorder: { color: C.border },
          axisTicks: { color: C.border }
        },
        yaxis: [
          {
            tooltip: { enabled: true },
            labels: {
              formatter: v => '$' + v.toFixed(0),
              style: { colors: C.textMuted, fontSize: '10px', fontFamily: "'JetBrains Mono'" }
            }
          },
          {
            opposite: true,
            labels: {
              formatter: v => v > 1e9 ? (v / 1e9).toFixed(0) + 'B' : v > 1e6 ? (v / 1e6).toFixed(0) + 'M' : v,
              style: { colors: C.textMuted, fontSize: '10px', fontFamily: "'JetBrains Mono'" }
            }
          }
        ],
        tooltip: {
          theme: 'dark',
          custom({ seriesIndex, dataPointIndex, w }) {
            if (seriesIndex === 0) {
              const d = w.globals.seriesCandleO;
              return ''; // Let ApexCharts handle candlestick tooltip natively
            }
          }
        },
        annotations: {
          xaxis: earningsData.map(e => ({
            x: new Date(e.date || e.fiscalDateEnding).getTime(),
            borderColor: C.warning,
            strokeDashArray: 4,
            borderWidth: 1,
            label: {
              style: { background: C.surface2, color: C.warning, fontSize: '9px', fontFamily: "'JetBrains Mono'" },
              text: 'E'
            }
          }))
        },
        colors: [C.primary, C.secondary]
      };

      el._apex = new ApexCharts(el, options);
      el._apex.render();
    }
  }

  // ---- Earnings Surprise Bar Chart ----
  function renderEarningsSurprise(canvasId, data) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !data?.length) return;
    const ctx = canvas.getContext('2d');

    const recent = data.slice(0, 8).reverse();
    const labels = recent.map(d => {
      const date = d.date || d.fiscalDateEnding;
      return date ? new Date(date).toLocaleDateString('en-US', { month: 'short', year: '2-digit' }) : '?';
    });

    const estimated = recent.map(d => d.estimatedEarning ?? d.estimatedEPS ?? null);
    const actual    = recent.map(d => d.actualEarningResult ?? d.actualEPS ?? null);

    if (canvas._chart) canvas._chart.destroy();

    canvas._chart = new Chart(ctx, {
      type: 'bar',
      data: {
        labels,
        datasets: [
          {
            label: 'Estimated EPS',
            data: estimated,
            backgroundColor: C.textMuted + '55',
            borderColor: C.textMuted,
            borderWidth: 1,
            borderRadius: 2
          },
          {
            label: 'Actual EPS',
            data: actual,
            backgroundColor: actual.map((a, i) =>
              a != null && estimated[i] != null
                ? a >= estimated[i] ? C.positive + 'cc' : C.negative + 'cc'
                : C.primary + 'cc'
            ),
            borderColor: actual.map((a, i) =>
              a != null && estimated[i] != null
                ? a >= estimated[i] ? C.positive : C.negative
                : C.primary
            ),
            borderWidth: 1,
            borderRadius: 2
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: ctx => `${ctx.dataset.label}: $${ctx.parsed.y?.toFixed(2) ?? 'N/A'}`
            }
          }
        },
        scales: {
          x: { grid: { color: C.grid }, ticks: { color: C.textMuted } },
          y: {
            grid: { color: C.grid },
            ticks: { color: C.textMuted, callback: v => '$' + v.toFixed(2) }
          }
        }
      }
    });
  }

  // ---- Analyst Price Target Gauge ----
  function renderGauge(svgId, low, median, high, current) {
    const svg = document.getElementById(svgId);
    if (!svg) return;

    const W = 280, H = 160;
    const cx = W / 2, cy = H - 20;
    const r = 110, strokeW = 14;

    // Map value to angle: low=180°, high=0°
    const toAngle = val => {
      if (!low || !high || high === low) return 90;
      const pct = Math.max(0, Math.min(1, (val - low) / (high - low)));
      return 180 - pct * 180; // 180=low end, 0=high end in SVG degrees
    };

    const polarToXY = (angleDeg, radius) => {
      const rad = (angleDeg * Math.PI) / 180;
      return { x: cx - radius * Math.cos(rad), y: cy - radius * Math.sin(rad) };
    };

    const arcPath = (startDeg, endDeg, color, strokeWidth = strokeW) => {
      const s = polarToXY(startDeg, r);
      const e = polarToXY(endDeg, r);
      const large = Math.abs(endDeg - startDeg) > 180 ? 1 : 0;
      // Reverse direction
      return `<path d="M ${s.x} ${s.y} A ${r} ${r} 0 ${large} 0 ${e.x} ${e.y}"
        fill="none" stroke="${color}" stroke-width="${strokeWidth}"
        stroke-linecap="round"/>`;
    };

    // Needle
    const needleAngle = toAngle(current ?? median);
    const needleTip = polarToXY(needleAngle, r - 20);
    const needleBase1 = polarToXY(needleAngle + 90, 8);
    const needleBase2 = polarToXY(needleAngle - 90, 8);

    svg.innerHTML = `
      <svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg">
        <!-- Track -->
        ${arcPath(180, 0, C.border, strokeW + 2)}
        <!-- Low zone (red) -->
        ${arcPath(180, 120, C.negative + 'aa', strokeW)}
        <!-- Mid zone (amber) -->
        ${arcPath(120, 60, C.warning + 'aa', strokeW)}
        <!-- High zone (green) -->
        ${arcPath(60, 0, C.positive + 'aa', strokeW)}
        <!-- Median marker -->
        ${(() => { const p = polarToXY(toAngle(median), r); return `<circle cx="${p.x}" cy="${p.y}" r="5" fill="${C.primary}"/>`; })()}
        <!-- Current price needle -->
        <polygon points="${needleTip.x},${needleTip.y} ${needleBase1.x},${needleBase1.y} ${needleBase2.x},${needleBase2.y}"
          fill="${C.text}" opacity="0.9"/>
        <circle cx="${cx}" cy="${cy}" r="6" fill="${C.surface2}" stroke="${C.border}" stroke-width="1.5"/>
        <!-- Labels -->
        <text x="20" y="${H}" font-size="10" fill="${C.textMuted}" font-family="'JetBrains Mono'" text-anchor="middle">$${(low||0).toFixed(0)}</text>
        <text x="${cx}" y="${H}" font-size="10" fill="${C.primary}" font-family="'JetBrains Mono'" text-anchor="middle">$${(median||0).toFixed(0)}</text>
        <text x="${W - 20}" y="${H}" font-size="10" fill="${C.textMuted}" font-family="'JetBrains Mono'" text-anchor="middle">$${(high||0).toFixed(0)}</text>
        <text x="${cx}" y="${cy - 25}" font-size="9" fill="${C.textMuted}" font-family="'JetBrains Mono'" text-anchor="middle">▼ Current: $${(current||0).toFixed(2)}</text>
      </svg>`;
  }

  // ---- Relative Performance Chart ----
  function renderRelativePerformance(canvasId, seriesMap, subjectTicker) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const ctx = canvas.getContext('2d');

    const colors = [C.primary, C.info, C.secondary, C.warning, C.positive, '#a86fdf', '#4ecdc4'];
    let colorIdx = 0;

    const datasets = Object.entries(seriesMap).map(([ticker, prices]) => {
      const base = prices[0] || 1;
      const normalized = prices.map(p => ((p - base) / base) * 100);
      const isSubject = ticker === subjectTicker;
      const color = isSubject ? C.primary : colors[colorIdx++ % colors.length];
      return {
        label: ticker,
        data: normalized,
        borderColor: color,
        borderWidth: isSubject ? 2.5 : 1.2,
        pointRadius: 0,
        tension: 0.2,
        fill: false,
        backgroundColor: color,
        order: isSubject ? 0 : 1
      };
    });

    if (!datasets.length) return;
    const labels = Array(Math.max(...datasets.map(d => d.data.length))).fill(0).map((_, i) => i);

    if (canvas._chart) canvas._chart.destroy();

    canvas._chart = new Chart(ctx, {
      type: 'line',
      data: { labels, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: {
            display: true,
            position: 'top',
            labels: { color: C.textMuted, boxWidth: 12, padding: 12, font: { size: 10 } }
          },
          tooltip: {
            callbacks: {
              label: ctx => `${ctx.dataset.label}: ${ctx.parsed.y?.toFixed(1)}%`
            }
          }
        },
        scales: {
          x: { display: false },
          y: {
            grid: { color: C.grid },
            ticks: { color: C.textMuted, callback: v => v.toFixed(0) + '%' }
          }
        }
      }
    });
  }

  // ---- Porter's Radar Chart ----
  function renderPorterRadar(canvasId, scores) {
    // scores: { newEntrants, supplierPower, buyerPower, substitutes, rivalry }
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const ctx = canvas.getContext('2d');

    const labels = ['New Entrants', 'Supplier Power', 'Buyer Power', 'Substitutes', 'Rivalry'];
    const data = [
      scores.newEntrants   || 2,
      scores.supplierPower || 2,
      scores.buyerPower    || 2,
      scores.substitutes   || 2,
      scores.rivalry       || 2
    ];

    if (canvas._chart) canvas._chart.destroy();

    canvas._chart = new Chart(ctx, {
      type: 'radar',
      data: {
        labels,
        datasets: [{
          label: 'Threat Level',
          data,
          backgroundColor: C.primary + '33',
          borderColor: C.primary,
          borderWidth: 2,
          pointBackgroundColor: C.primary,
          pointBorderColor: C.primary,
          pointRadius: 4
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: true,
        plugins: { legend: { display: false } },
        scales: {
          r: {
            min: 0,
            max: 3,
            ticks: {
              stepSize: 1,
              display: false
            },
            pointLabels: {
              color: C.textMuted,
              font: { size: 10, family: "'Inter', sans-serif" }
            },
            grid: { color: C.grid },
            angleLines: { color: C.border }
          }
        }
      }
    });
  }

  // ---- Bubble / Scatter Chart (Peers) ----
  function renderPeerBubble(canvasId, peers) {
    // peers: [{ ticker, revenueGrowth, evEbitda, marketCap, isSubject }]
    const canvas = document.getElementById(canvasId);
    if (!canvas || !peers?.length) return;
    const ctx = canvas.getContext('2d');

    const maxMC = Math.max(...peers.map(p => p.marketCap || 0));

    const datasets = peers.map(p => ({
      label: p.ticker,
      data: [{
        x: (p.revenueGrowth || 0) * 100,
        y: p.evEbitda || 0,
        r: Math.max(5, Math.sqrt((p.marketCap || 1) / maxMC) * 30)
      }],
      backgroundColor: p.isSubject
        ? C.primary + 'cc'
        : C.textMuted + '44',
      borderColor: p.isSubject ? C.primary : C.textMuted + '88',
      borderWidth: p.isSubject ? 2.5 : 1
    }));

    if (canvas._chart) canvas._chart.destroy();

    canvas._chart = new Chart(ctx, {
      type: 'bubble',
      data: { datasets },
      plugins: [{
        // Ticker labels on bubbles
        afterDatasetsDraw(chart) {
          const ctx2 = chart.ctx;
          chart.data.datasets.forEach((ds, i) => {
            const meta = chart.getDatasetMeta(i);
            meta.data.forEach(point => {
              ctx2.fillStyle = C.text;
              ctx2.font = "bold 9px 'JetBrains Mono'";
              ctx2.textAlign = 'center';
              ctx2.textBaseline = 'middle';
              ctx2.fillText(ds.label, point.x, point.y);
            });
          });
        }
      }],
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: ctx => {
                const d = ctx.raw;
                return `${ctx.dataset.label} | Rev Growth: ${d.x?.toFixed(1)}% | EV/EBITDA: ${d.y?.toFixed(1)}x`;
              }
            }
          }
        },
        scales: {
          x: {
            title: { display: true, text: 'Revenue Growth (%)', color: C.textMuted, font: { size: 10 } },
            grid: { color: C.grid },
            ticks: { color: C.textMuted, callback: v => v + '%' }
          },
          y: {
            title: { display: true, text: 'EV/EBITDA', color: C.textMuted, font: { size: 10 } },
            grid: { color: C.grid },
            ticks: { color: C.textMuted, callback: v => v + 'x' }
          }
        }
      }
    });
  }

  // ---- FRED Line Chart ----
  function renderFredChart(canvasId, observations, label, unit) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !observations?.length) return;
    const ctx = canvas.getContext('2d');

    const labels = observations.map(o => {
      const d = new Date(o.date);
      return d.toLocaleDateString('en-US', { month: 'short', year: '2-digit' });
    });
    const values = observations.map(o => o.value);

    if (canvas._chart) canvas._chart.destroy();

    // Gradient fill
    const grad = ctx.createLinearGradient(0, 0, 0, 150);
    grad.addColorStop(0, C.primary + '44');
    grad.addColorStop(1, C.primary + '00');

    canvas._chart = new Chart(ctx, {
      type: 'line',
      data: {
        labels,
        datasets: [{
          label,
          data: values,
          borderColor: C.primary,
          borderWidth: 1.8,
          backgroundColor: grad,
          pointRadius: 0,
          tension: 0.3,
          fill: true
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: { label: ctx => `${ctx.parsed.y?.toFixed(2)} ${unit || ''}` } }
        },
        scales: {
          x: { grid: { color: C.grid }, ticks: { color: C.textMuted, maxTicksLimit: 8 } },
          y: {
            grid: { color: C.grid },
            ticks: { color: C.textMuted }
          }
        }
      }
    });
  }

  return {
    applyDefaults, renderSparkline, renderCandlestick,
    renderEarningsSurprise, renderGauge, renderRelativePerformance,
    renderPorterRadar, renderPeerBubble, renderFredChart
  };
})();
