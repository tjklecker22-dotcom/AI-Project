/* ============================================================
   TUSK TERMINAL — utils.js
   Formatters, calculators, helpers
   ============================================================ */

'use strict';

const Utils = (() => {

  // ---- Number formatters ----

  function fmtCurrency(val, decimals = 2) {
    if (val == null || isNaN(val)) return '—';
    if (Math.abs(val) >= 1e12) return '$' + (val / 1e12).toFixed(1) + 'T';
    if (Math.abs(val) >= 1e9)  return '$' + (val / 1e9).toFixed(1)  + 'B';
    if (Math.abs(val) >= 1e6)  return '$' + (val / 1e6).toFixed(1)  + 'M';
    if (Math.abs(val) >= 1e3)  return '$' + (val / 1e3).toFixed(1)  + 'K';
    return '$' + val.toFixed(decimals);
  }

  function fmtPrice(val) {
    if (val == null || isNaN(val)) return '—';
    return '$' + val.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function fmtPct(val, decimals = 1) {
    if (val == null || isNaN(val)) return '—';
    return val.toFixed(decimals) + '%';
  }

  function fmtMultiple(val, decimals = 1) {
    if (val == null || isNaN(val)) return '—';
    return val.toFixed(decimals) + 'x';
  }

  function fmtBigNum(val) {
    if (val == null || isNaN(val)) return '—';
    if (Math.abs(val) >= 1e12) return (val / 1e12).toFixed(1) + 'T';
    if (Math.abs(val) >= 1e9)  return (val / 1e9).toFixed(1)  + 'B';
    if (Math.abs(val) >= 1e6)  return (val / 1e6).toFixed(1)  + 'M';
    if (Math.abs(val) >= 1e3)  return (val / 1e3).toFixed(1)  + 'K';
    return val.toFixed(2);
  }

  function fmtInt(val) {
    if (val == null || isNaN(val)) return '—';
    return Math.round(val).toLocaleString('en-US');
  }

  // ---- Delta / YoY indicator ----

  function deltaHTML(current, prior, formatter = fmtPct, invertColor = false) {
    if (current == null || prior == null || prior === 0) return '<span class="kpi-delta neutral">● N/A</span>';
    const pct = ((current - prior) / Math.abs(prior)) * 100;
    const isPos = pct > 0.05;
    const isNeg = pct < -0.05;
    let cls = isPos ? (invertColor ? 'negative' : 'positive') : isNeg ? (invertColor ? 'positive' : 'negative') : 'neutral';
    let arrow = isPos ? '▲' : isNeg ? '▼' : '●';
    return `<span class="kpi-delta ${cls}">${arrow} ${Math.abs(pct).toFixed(1)}%</span>`;
  }

  function deltaSign(val) {
    if (val == null || isNaN(val)) return { cls: 'neutral', arrow: '●', str: 'N/A' };
    if (val > 0.05)  return { cls: 'positive', arrow: '▲', str: val.toFixed(1) + '%' };
    if (val < -0.05) return { cls: 'negative', arrow: '▼', str: Math.abs(val).toFixed(1) + '%' };
    return { cls: 'neutral', arrow: '●', str: '0.0%' };
  }

  // ---- Date helpers ----

  function formatDate(dateStr) {
    if (!dateStr) return '—';
    const d = new Date(dateStr);
    if (isNaN(d)) return dateStr;
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  }

  function formatDateShort(dateStr) {
    if (!dateStr) return '—';
    const d = new Date(dateStr);
    if (isNaN(d)) return dateStr;
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  }

  function daysUntil(dateStr) {
    if (!dateStr) return null;
    const target = new Date(dateStr);
    const now = new Date();
    const diff = Math.ceil((target - now) / (1000 * 60 * 60 * 24));
    return diff;
  }

  function timeSince(timestamp) {
    if (!timestamp) return '';
    const diff = Date.now() - timestamp;
    const mins = Math.floor(diff / 60000);
    if (mins < 1) return 'just now';
    if (mins < 60) return `${mins}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs}h ago`;
    return `${Math.floor(hrs / 24)}d ago`;
  }

  function isMarketHours() {
    const now = new Date();
    const etTime = new Date(now.toLocaleString('en-US', { timeZone: 'America/New_York' }));
    const day = etTime.getDay();
    const hours = etTime.getHours();
    const minutes = etTime.getMinutes();
    const totalMins = hours * 60 + minutes;
    // Mon-Fri, 9:30 AM - 4:00 PM ET
    return day >= 1 && day <= 5 && totalMins >= 570 && totalMins < 960;
  }

  // ---- Skeleton helpers ----

  function skeletonKPI() {
    return `<div class="skeleton skeleton-kpi"></div>`;
  }

  function skeletonChart() {
    return `<div class="skeleton skeleton-chart"></div>`;
  }

  function skeletonRows(n = 5) {
    return Array(n).fill(0).map(() => `<div class="skeleton skeleton-row"></div>`).join('');
  }

  function skeletonText(lines = 3) {
    return Array(lines).fill(0).map((_, i) =>
      `<div class="skeleton skeleton-text ${i === lines - 1 ? 'short' : 'med'}"></div>`
    ).join('');
  }

  // ---- Error state ----

  function errorHTML(msg, retryFn) {
    const id = 'retry-' + Math.random().toString(36).slice(2);
    setTimeout(() => {
      const btn = document.getElementById(id);
      if (btn && retryFn) btn.addEventListener('click', retryFn);
    }, 0);
    return `
      <div class="module-error">
        <span>⚠ ${msg}</span>
        ${retryFn ? `<button class="retry-btn" id="${id}">Retry</button>` : ''}
      </div>`;
  }

  // ---- Color helpers ----

  const SEGMENT_COLORS = [
    '#c8793d', '#8a8e6a', '#5a8fc7', '#5fa854',
    '#d4a03a', '#d95c5c', '#a86fdf', '#4ecdc4',
    '#ff8c42', '#96ceb4'
  ];

  function segmentColor(i) {
    return SEGMENT_COLORS[i % SEGMENT_COLORS.length];
  }

  // ---- Hash routing ----

  function getHashRoute() {
    const hash = window.location.hash.slice(1); // e.g. "/AAPL/overview"
    const parts = hash.split('/').filter(Boolean);
    return { ticker: parts[0] || null, tab: parts[1] || 'overview' };
  }

  function setHashRoute(ticker, tab) {
    window.location.hash = `/${ticker}/${tab}`;
  }

  // ---- Copy to clipboard ----

  async function copyToClipboard(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.top = '-9999px';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
      return true;
    }
  }

  // ---- Debounce ----
  function debounce(fn, ms) {
    let t;
    return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
  }

  // ---- HHI Calculator ----
  function calcHHI(marketCaps) {
    const total = marketCaps.reduce((a, b) => a + b, 0);
    if (!total) return 0;
    return marketCaps.reduce((sum, mc) => sum + Math.pow((mc / total) * 100, 2), 0);
  }

  function hhiBadgeHTML(hhi) {
    if (hhi < 1500) return `<span class="hhi-badge low">▪ Low Concentration (HHI: ${Math.round(hhi).toLocaleString()})</span>`;
    if (hhi < 2500) return `<span class="hhi-badge moderate">▪ Moderate Concentration (HHI: ${Math.round(hhi).toLocaleString()})</span>`;
    return `<span class="hhi-badge high">▪ High Concentration (HHI: ${Math.round(hhi).toLocaleString()})</span>`;
  }

  // ---- Rating badge ----
  function ratingBadge(action) {
    if (!action) return '<span class="rating-action-badge badge-reiterate">—</span>';
    const a = action.toLowerCase();
    if (a.includes('upgrade') || a.includes('raised'))
      return `<span class="rating-action-badge badge-upgrade">↑ ${action}</span>`;
    if (a.includes('downgrade') || a.includes('lowered'))
      return `<span class="rating-action-badge badge-downgrade">↓ ${action}</span>`;
    if (a.includes('initiat'))
      return `<span class="rating-action-badge badge-initiate">✦ ${action}</span>`;
    return `<span class="rating-action-badge badge-reiterate">${action}</span>`;
  }

  // ---- Porter force rating ----
  function forceRatingHTML(score) {
    // score: 1=low, 2=medium, 3=high
    if (score <= 1) return '<span class="force-rating low">Low</span>';
    if (score <= 2) return '<span class="force-rating medium">Medium</span>';
    return '<span class="force-rating high">High</span>';
  }

  // ---- Stock appreciation calc ----
  function calcAppreciation(startPrice, currentPrice) {
    if (!startPrice || !currentPrice || startPrice === 0) return null;
    return ((currentPrice - startPrice) / startPrice) * 100;
  }

  function appreciationBadge(pct) {
    if (pct == null) return '<span class="apprec-badge neutral">—</span>';
    const cls = pct >= 0 ? 'positive' : 'negative';
    const arrow = pct >= 0 ? '▲' : '▼';
    return `<span class="apprec-badge ${cls}">${arrow} ${Math.abs(pct).toFixed(1)}%</span>`;
  }

  // ---- KPI summary for clipboard ----
  function buildKPISummary(ticker, kpiData) {
    const lines = [
      `=== ${ticker} — Tusk Terminal KPI Summary ===`,
      `Generated: ${new Date().toLocaleString()}`,
      '',
      ...Object.entries(kpiData).map(([k, v]) => `${k}: ${v}`)
    ];
    return lines.join('\n');
  }

  return {
    fmtCurrency, fmtPrice, fmtPct, fmtMultiple, fmtBigNum, fmtInt,
    deltaHTML, deltaSign,
    formatDate, formatDateShort, daysUntil, timeSince, isMarketHours,
    skeletonKPI, skeletonChart, skeletonRows, skeletonText, errorHTML,
    segmentColor, getHashRoute, setHashRoute, copyToClipboard,
    debounce, calcHHI, hhiBadgeHTML, ratingBadge, forceRatingHTML,
    calcAppreciation, appreciationBadge, buildKPISummary
  };
})();
