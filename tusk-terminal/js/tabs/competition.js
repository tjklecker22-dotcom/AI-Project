/* ============================================================
   TUSK TERMINAL — tabs/competition.js
   Tab 2: Competition — fixed peer discovery + revenue segments
   ============================================================ */

'use strict';

const CompetitionTab = (() => {

  let _ticker  = '';
  let _peers   = [];
  let _peerData = {};

  // ---- Peer Tags (editable) ----
  function renderPeerTags() {
    const wrap = document.getElementById('peer-tags');
    if (!wrap) return;
    wrap.innerHTML = [_ticker, ..._peers].map((t, i) => `
      <span class="peer-tag ${i === 0 ? 'subject' : ''}">
        ${t}
        ${i > 0 ? `<button onclick="CompetitionTab.removePeer('${t}')" title="Remove">×</button>` : ''}
      </span>`).join('');
  }

  function removePeer(ticker) {
    _peers = _peers.filter(p => p !== ticker);
    renderPeerTags();
    loadPeerTable();
    loadRelativePerformance();
    loadBubbleChart();
    loadHHI();
  }

  function addPeer(ticker) {
    const t = ticker.trim().toUpperCase();
    if (!t || _peers.includes(t) || t === _ticker) return;
    _peers.push(t);
    renderPeerTags();
    loadPeerTable();
    loadRelativePerformance();
    loadBubbleChart();
    loadHHI();
  }

  // ---- HHI ----
  async function loadHHI() {
    const el = document.getElementById('hhi-badge-wrap');
    if (!el) return;
    try {
      const allTickers = [_ticker, ..._peers];
      const profiles   = await Promise.allSettled(allTickers.map(t => _peerData[t]?.profile || API.getProfile(t)));
      const mktCaps    = profiles.map(p => p.value?.mktCap || p.value?.marketCap || 0).filter(v => v > 0);
      const hhi        = Utils.calcHHI(mktCaps);
      el.innerHTML     = Utils.hhiBadgeHTML(hhi);
    } catch {
      el.innerHTML = '<span class="faint">HHI unavailable</span>';
    }
  }

  // ---- Revenue Segments — multi-source with full XBRL parsing ----
  async function loadRevenueSegments(ticker) {
    const el = document.getElementById('segment-section');
    if (!el) return;
    el.innerHTML = `<div class="skeleton" style="height:150px;border-radius:var(--radius-md)"></div>`;

    try {
      let segments = [];

      // Source 1: SEC EDGAR XBRL (most authoritative — parses all segment dims from 10-K)
      const cik = await API.getCIKFromProfile(ticker);
      if (cik) {
        try {
          segments = await API.getRevenueSegmentsFromXBRL(cik);
        } catch {}
      }

      // Source 2: FMP v4 product segmentation
      if (!segments.length) {
        try {
          const seg = await API.getRevenueSegmentation(ticker);
          const product = seg.product;

          if (Array.isArray(product) && product.length > 0) {
            // FMP v4 returns array of objects like { "2023-12-31": { "Segment A": 1234, ... } }
            // or array of { date, segmentName: value } objects
            const latest = product[0];

            if (typeof latest === 'object') {
              // Check if it's a date-keyed object
              const dateKey = Object.keys(latest).find(k => k.match(/^\d{4}/));
              if (dateKey) {
                const segData = latest[dateKey];
                segments = Object.entries(segData)
                  .filter(([k, v]) => k !== 'date' && typeof v === 'number' && v > 0)
                  .map(([label, value]) => ({ label, value }));
              } else {
                segments = Object.entries(latest)
                  .filter(([k, v]) => k !== 'date' && typeof v === 'number' && v > 0)
                  .map(([label, value]) => ({ label, value }));
              }
            }
          }

          // Also try geographic if product yielded nothing
          if (!segments.length && seg.geo?.length) {
            const latest = seg.geo[0];
            const dateKey = Object.keys(latest).find(k => k.match(/^\d{4}/));
            const src = dateKey ? latest[dateKey] : latest;
            segments = Object.entries(src)
              .filter(([k, v]) => k !== 'date' && typeof v === 'number' && v > 0)
              .map(([label, value]) => ({ label, value }));
          }
        } catch {}
      }

      // Source 3: FMP stable segmentation
      if (!segments.length) {
        try {
          const seg = await API.getRevenueSegmentation(ticker);
          const product = seg.product;
          if (product && product.length > 0 && typeof product[0] === 'object') {
            const latest = product[0];
            segments = Object.entries(latest)
              .filter(([k, v]) => k !== 'date' && typeof v === 'number' && v > 0)
              .map(([label, value]) => ({ label, value }));
          }
        } catch {}
      }

      if (!segments.length) {
        el.innerHTML = '<div class="faint" style="font-size:var(--text-xs);padding:var(--space-3)">Revenue segment data not available. This company may report as a single segment, or the data is not in XBRL format.</div>';
        return;
      }

      const total  = segments.reduce((s, seg) => s + seg.value, 0);
      const sorted = [...segments].sort((a, b) => b.value - a.value);

      // Clean up label names
      const cleanLabel = l => l
        .replace(/Member$/, '')
        .replace(/Segment$/, '')
        .replace(/_/g, ' ')
        .replace(/([A-Z])/g, ' $1')
        .trim();

      el.innerHTML = `
        <div class="segment-bar-group">
          ${sorted.map((seg, i) => `
            <div class="segment-bar-item">
              <span class="segment-bar-label" title="${seg.label}">${cleanLabel(seg.label)}</span>
              <div class="segment-bar-track">
                <div class="segment-bar-fill" style="width:${(seg.value / total * 100).toFixed(1)}%;background:${Utils.segmentColor(i)}"></div>
              </div>
              <span class="segment-bar-value num">${Utils.fmtPct(seg.value / total * 100)}</span>
              <span class="segment-bar-abs num faint" style="font-size:9px;margin-left:var(--space-1)">(${Utils.fmtCurrency(seg.value)})</span>
            </div>`).join('')}
        </div>
        <div style="font-size:10px;color:var(--color-text-faint);margin-top:var(--space-3)">
          Total: ${Utils.fmtCurrency(total)} · ${segments.length} segment${segments.length !== 1 ? 's' : ''}
        </div>`;

    } catch {
      el.innerHTML = Utils.errorHTML('Revenue segment data unavailable');
    }
  }

  // ---- Peer Comparison Table ----
  async function loadPeerTable() {
    const el = document.getElementById('peer-table-wrap');
    if (!el) return;
    el.innerHTML = `<div class="skeleton" style="height:200px;border-radius:var(--radius-lg)"></div>`;

    try {
      const allTickers = [_ticker, ..._peers.slice(0, 8)];

      const results = await Promise.allSettled(allTickers.map(async t => {
        const [profile, metrics, ratios] = await Promise.allSettled([
          _peerData[t]?.profile || API.getProfile(t),
          API.getKeyMetrics(t),
          API.getFinancialRatios(t)
        ]);
        return {
          ticker:  t,
          profile: profile.value || {},
          metrics: (metrics.value || [])[0] || {},
          ratios:  (ratios.value  || [])[0] || {}
        };
      }));

      const rows = results.map(r => r.value || { ticker: '', profile: {}, metrics: {}, ratios: {} })
                          .filter(r => r.ticker);

      const cols = [
        { key: 'ticker',      label: 'Ticker',       fmt: r => `<strong>${r.ticker}</strong>` },
        { key: 'name',        label: 'Name',          fmt: r => `<span class="text-col">${r.profile.companyName || '—'}</span>` },
        { key: 'mktCap',     label: 'Market Cap',    fmt: r => `<span class="num">${Utils.fmtCurrency(r.profile.mktCap || r.profile.marketCap)}</span>` },
        { key: 'pe',         label: 'P/E',           fmt: r => `<span class="num">${Utils.fmtMultiple(r.ratios.priceEarningsRatio || r.profile.pe)}</span>` },
        { key: 'evEbitda',   label: 'EV/EBITDA',     fmt: r => `<span class="num">${Utils.fmtMultiple(r.metrics.enterpriseValueOverEBITDA)}</span>` },
        { key: 'revGrowth',  label: 'Rev. Growth',   fmt: r => {
          const v = r.metrics.revenueGrowth ?? null;
          if (v == null) return '<span class="num faint">—</span>';
          return `<span class="num ${v > 0 ? 'positive' : v < 0 ? 'negative' : ''}">${Utils.fmtPct(v * 100)}</span>`;
        }},
        { key: 'grossMargin', label: 'Gross Margin',  fmt: r => `<span class="num">${Utils.fmtPct((r.ratios.grossProfitMargin || 0) * 100)}</span>` },
        { key: 'fcfYield',   label: 'FCF Yield',     fmt: r => `<span class="num">${r.metrics.freeCashFlowYield != null ? Utils.fmtPct(r.metrics.freeCashFlowYield * 100) : '—'}</span>` },
        { key: 'beta',       label: 'Beta',          fmt: r => `<span class="num">${r.profile.beta != null ? r.profile.beta.toFixed(2) : '—'}</span>` }
      ];

      el.innerHTML = `
        <div class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr>${cols.map(c => `<th>${c.label}</th>`).join('')}</tr>
            </thead>
            <tbody>
              ${rows.map(r => `
                <tr class="${r.ticker === _ticker ? 'subject-row' : ''}">
                  ${cols.map(c => `<td>${c.fmt(r)}</td>`).join('')}
                </tr>`).join('')}
            </tbody>
          </table>
        </div>`;

    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load peer comparison', loadPeerTable);
    }
  }

  // ---- Relative Performance ----
  async function loadRelativePerformance(period = '1Y') {
    const el = document.getElementById('rel-perf-chart');
    if (!el) return;
    el.innerHTML = `<div class="skeleton skeleton-chart"></div>`;

    try {
      const allTickers = [_ticker, ..._peers.slice(0, 5)];
      const today      = new Date();
      const periodDays = { '1M': 30, '3M': 90, '6M': 180, '1Y': 365, '3Y': 1095 };
      const days       = periodDays[period] || 365;
      const from       = new Date(today - days * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);

      const results = await Promise.allSettled(allTickers.map(t => API.getPriceHistory(t, from, null)));

      const seriesMap = {};
      allTickers.forEach((t, i) => {
        const data = results[i].value || [];
        if (data.length) seriesMap[t] = data.map(d => d.close || d.adjClose || d.Close || 0);
      });

      el.innerHTML = `<div style="position:relative;height:300px"><canvas id="rel-perf-canvas"></canvas></div>`;
      Charts.renderRelativePerformance('rel-perf-canvas', seriesMap, _ticker);

    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load performance chart');
    }
  }

  // ---- Bubble Chart ----
  async function loadBubbleChart() {
    const el = document.getElementById('bubble-chart-wrap');
    if (!el) return;

    try {
      const allTickers = [_ticker, ..._peers.slice(0, 8)];
      const results    = await Promise.allSettled(allTickers.map(async t => {
        const [profile, metrics] = await Promise.allSettled([API.getProfile(t), API.getKeyMetrics(t)]);
        return {
          ticker: t,
          isSubject: t === _ticker,
          marketCap:     profile.value?.mktCap || profile.value?.marketCap || 0,
          evEbitda:      metrics.value?.[0]?.enterpriseValueOverEBITDA || 0,
          revenueGrowth: metrics.value?.[0]?.revenueGrowth || 0
        };
      }));

      const peers = results.map(r => r.value).filter(Boolean);
      el.innerHTML = `<div style="position:relative;height:320px"><canvas id="bubble-canvas"></canvas></div>`;
      Charts.renderPeerBubble('bubble-canvas', peers);

    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load bubble chart');
    }
  }

  // ---- Render ----
  async function render(ticker) {
    _ticker   = ticker;
    _peers    = [];
    _peerData = {};

    const panel = document.getElementById('tab-competition');
    if (!panel) return;

    panel.innerHTML = `
      <!-- Peer Editor Bar -->
      <div class="peer-edit-bar">
        <div class="peer-tags" id="peer-tags"><span class="faint" style="font-size:var(--text-xs)">Loading peers…</span></div>
        <input class="input-field" id="peer-add-input" placeholder="Add ticker…" style="width:120px" maxlength="8" />
        <button class="btn-primary" onclick="CompetitionTab.addPeer(document.getElementById('peer-add-input').value); document.getElementById('peer-add-input').value='';" style="padding:var(--space-2) var(--space-3);font-size:var(--text-xs)">+ Add</button>
      </div>

      <!-- HHI Badge -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Industry <span class="section-title-accent">Concentration</span></div>
        </div>
        <div id="hhi-badge-wrap"><div class="skeleton" style="height:28px;width:300px;border-radius:var(--radius-full)"></div></div>
      </div>

      <!-- Peer Comparison Table -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Peer <span class="section-title-accent">Comparison</span></div>
          <span class="section-meta">Click column headers to sort</span>
        </div>
        <div id="peer-table-wrap"><div class="skeleton" style="height:200px;border-radius:var(--radius-lg)"></div></div>
      </div>

      <!-- Relative Performance -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Relative <span class="section-title-accent">Performance</span></div>
          <div class="timeframe-toggles">
            ${['1M','3M','6M','1Y','3Y'].map(p =>
              `<button class="tf-btn ${p === '1Y' ? 'active' : ''}" onclick="document.querySelectorAll('.tf-btn').forEach(b=>b.classList.remove('active'));this.classList.add('active');CompetitionTab.loadRelativePerformance('${p}')">${p}</button>`
            ).join('')}
          </div>
        </div>
        <div id="rel-perf-chart"><div class="skeleton skeleton-chart"></div></div>
      </div>

      <!-- Peer Bubble Chart -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Peer <span class="section-title-accent">Positioning</span></div>
          <span class="section-meta">Revenue Growth vs EV/EBITDA — bubble size = market cap</span>
        </div>
        <div id="bubble-chart-wrap"><div class="skeleton skeleton-chart"></div></div>
      </div>

      <!-- Revenue Segments -->
      <div class="section-card" style="margin-bottom:var(--space-8)">
        <div class="section-card-header">
          <div class="section-title">Revenue <span class="section-title-accent">Segments</span></div>
          <span class="section-meta">XBRL 10-K · FMP</span>
        </div>
        <div id="segment-section"><div class="skeleton" style="height:150px;border-radius:var(--radius-md)"></div></div>
      </div>
    `;

    const addInput = document.getElementById('peer-add-input');
    if (addInput) {
      addInput.addEventListener('keydown', e => {
        if (e.key === 'Enter') { addPeer(addInput.value); addInput.value = ''; }
      });
    }

    // Load peers via multi-source search
    const peersEl = document.getElementById('peer-tags');
    try {
      _peers = await API.getStockPeers(ticker);
      _peers = (_peers || []).filter(p => p !== ticker).slice(0, 6);
    } catch { _peers = []; }

    if (!_peers.length) {
      // Show a message if no peers found
      if (peersEl) {
        peersEl.innerHTML = `<span class="peer-tag subject">${ticker}</span><span class="faint" style="font-size:var(--text-xs);margin-left:var(--space-2)">No peers auto-detected — add manually above</span>`;
      }
    } else {
      renderPeerTags();
    }

    loadHHI();
    setTimeout(() => loadPeerTable(), 200);
    setTimeout(() => loadRelativePerformance('1Y'), 400);
    setTimeout(() => loadBubbleChart(), 600);
    setTimeout(() => loadRevenueSegments(ticker), 800);
  }

  return { render, addPeer, removePeer, loadRelativePerformance };
})();
