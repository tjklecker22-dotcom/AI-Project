/* ============================================================
   TUSK TERMINAL — tabs/overview.js
   Tab 1: Overview — fixed data pulls, chart, short interest,
   analyst price targets (FMP v4 + price-target-summary)
   ============================================================ */

'use strict';

const OverviewTab = (() => {

  let _ticker = '';
  let _profile = null;
  let _loadedModules = 0;
  let _totalModules = 8;
  let _loadTimestamps = {};

  function updateProgress(loaded) {
    _loadedModules = loaded;
    const bar   = document.getElementById('load-bar-fill');
    const label = document.getElementById('load-progress-label');
    if (bar)   bar.style.width = (loaded / _totalModules * 100) + '%';
    if (label) label.textContent = `Loading Overview… (${loaded}/${_totalModules} modules ready)`;
    if (loaded >= _totalModules) {
      const wrap = document.getElementById('load-progress-wrap');
      if (wrap) setTimeout(() => wrap.remove(), 800);
    }
  }

  function markFresh(moduleKey) { _loadTimestamps[moduleKey] = Date.now(); }

  // ---- KPI Cards ----
  async function loadKPIs(ticker) {
    const el = document.getElementById('kpi-grid');
    if (!el) return;
    el.innerHTML = Array(8).fill(0).map(() =>
      `<div class="kpi-card"><div class="skeleton skeleton-kpi"></div></div>`
    ).join('');

    try {
      const [profile, metricsArr, ratiosArr, growthArr, incomeArr] = await Promise.allSettled([
        API.getProfile(ticker),
        API.getKeyMetrics(ticker),
        API.getFinancialRatios(ticker),
        API.getIncomeStatementGrowth(ticker),
        API.getIncomeStatement(ticker, 'annual', 2)
      ]);

      const p  = profile.value || {};
      const m0 = (metricsArr.value || [])[0] || {};
      const m1 = (metricsArr.value || [])[1] || {};
      const r0 = (ratiosArr.value  || [])[0] || {};
      const r1 = (ratiosArr.value  || [])[1] || {};
      const g0 = (growthArr.value  || [])[0] || {};
      const inc0 = (incomeArr.value || [])[0] || {};
      const inc1 = (incomeArr.value || [])[1] || {};

      _profile = p;

      // Forward P/E: derive from EPS estimate if not in profile
      const fwdPE = p.forwardPE
        || (p.price && m0.forwardPE)
        || null;

      // Rev growth YoY from income statement if growth endpoint empty
      let revGrowth = g0.revenueGrowth;
      if (revGrowth == null && inc0.revenue && inc1.revenue && inc1.revenue !== 0) {
        revGrowth = (inc0.revenue - inc1.revenue) / Math.abs(inc1.revenue);
      }

      const kpis = [
        {
          label: 'Price',
          value: Utils.fmtPrice(p.price),
          delta: Utils.deltaHTML(p.price, p.price ? p.price - (p.changes || 0) : null)
        },
        {
          label: 'Market Cap',
          value: Utils.fmtCurrency(p.mktCap || p.marketCap),
          delta: Utils.deltaHTML(p.mktCap || p.marketCap, m1.marketCap || null)
        },
        {
          label: 'P/E TTM',
          value: p.pe ? Utils.fmtMultiple(p.pe) : Utils.fmtMultiple(r0.priceEarningsRatio),
          delta: Utils.deltaHTML(r0.priceEarningsRatio, r1.priceEarningsRatio, undefined, true)
        },
        {
          label: 'Forward P/E',
          value: fwdPE ? Utils.fmtMultiple(fwdPE) : '—',
          delta: '<span class="kpi-delta neutral">● —</span>'
        },
        {
          label: 'Rev. Growth',
          value: revGrowth != null ? Utils.fmtPct(revGrowth * 100) : '—',
          delta: Utils.deltaHTML(
            revGrowth,
            (growthArr.value || [])[1]?.revenueGrowth
          )
        },
        {
          label: 'EV/EBITDA',
          value: Utils.fmtMultiple(m0.enterpriseValueOverEBITDA),
          delta: Utils.deltaHTML(m0.enterpriseValueOverEBITDA, m1.enterpriseValueOverEBITDA, undefined, true)
        },
        {
          label: 'FCF Yield',
          value: m0.freeCashFlowYield != null ? Utils.fmtPct(m0.freeCashFlowYield * 100) : '—',
          delta: Utils.deltaHTML(m0.freeCashFlowYield, m1.freeCashFlowYield)
        },
        {
          label: 'Beta',
          value: p.beta != null ? p.beta.toFixed(2) : '—',
          delta: '<span class="kpi-delta neutral">● —</span>'
        }
      ];

      el.innerHTML = kpis.map(k => `
        <div class="kpi-card">
          <div class="kpi-label">${k.label}</div>
          <div class="kpi-value num">${k.value}</div>
          ${k.delta}
        </div>`).join('');

      markFresh('kpis');
      updateProgress(++_loadedModules);

    } catch (err) {
      el.innerHTML = Utils.errorHTML('Failed to load KPIs', () => loadKPIs(ticker));
    }
  }

  // ---- 52-Week Range ----
  async function load52WeekRange(ticker) {
    const el = document.getElementById('range-bar-section');
    if (!el) return;
    try {
      const profile = _profile || await API.getProfile(ticker);
      const low52   = profile.fiftyTwoWeekLow  || profile['52WeekLow']  || profile.yearLow  || 0;
      const high52  = profile.fiftyTwoWeekHigh || profile['52WeekHigh'] || profile.yearHigh || 0;
      const current = profile.price || 0;
      const pct     = high52 > low52 ? ((current - low52) / (high52 - low52)) * 100 : 50;

      el.innerHTML = `
        <div class="range-bar-wrap">
          <div class="range-bar-track">
            <div class="range-bar-fill" style="width:${pct}%"></div>
            <div class="range-bar-tusk" style="left:${pct}%" data-tooltip="$${current.toFixed(2)}"></div>
          </div>
          <div class="range-bar-labels">
            <span class="num">52W Low: ${Utils.fmtPrice(low52)}</span>
            <span class="num positive" style="font-size:var(--text-xs);font-weight:700">Current: ${Utils.fmtPrice(current)}</span>
            <span class="num">52W High: ${Utils.fmtPrice(high52)}</span>
          </div>
        </div>`;
    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load 52-week range');
    }
  }

  // ---- Business Description ----
  async function loadBusinessDesc(ticker) {
    const el = document.getElementById('biz-desc-section');
    if (!el) return;
    try {
      const profile = _profile || await API.getProfile(ticker);
      const desc     = profile.description || profile.longBusinessSummary || 'No business description available.';
      const sentences = desc.match(/[^.!?]+[.!?]+/g) || [desc];
      const preview   = sentences.slice(0, 3).join(' ');
      const rest      = sentences.slice(3).join(' ');

      el.innerHTML = `
        <p class="biz-desc" id="biz-desc-text">${preview}${rest ? `<span id="biz-rest" class="hidden"> ${rest}</span>` : ''}
        ${rest ? `<button class="biz-desc-toggle" id="biz-toggle" onclick="
          const r = document.getElementById('biz-rest');
          const b = document.getElementById('biz-toggle');
          r.classList.toggle('hidden');
          b.textContent = r.classList.contains('hidden') ? 'Read more' : 'Read less';
        ">Read more</button>` : ''}
        </p>`;
    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load business description');
    }
  }

  // ---- Candlestick Chart — fixed ----
  async function loadCandlestick(ticker) {
    const el = document.getElementById('candlestick-container');
    if (!el) return;
    el.innerHTML = `<div class="skeleton skeleton-chart"></div>`;

    try {
      const today = new Date();
      const from  = new Date(today.getFullYear() - 1, today.getMonth(), today.getDate()).toISOString().slice(0, 10);
      const to    = today.toISOString().slice(0, 10);

      const [histResult, earningsResult] = await Promise.allSettled([
        API.getPriceHistory(ticker, from, to),
        API.getEarningsSurprises(ticker)
      ]);

      const ohlcv    = histResult.value   || [];
      const earnings = earningsResult.value || [];

      if (!ohlcv.length) {
        el.innerHTML = `<div class="faint" style="padding:2rem;text-align:center;font-size:var(--text-xs)">No price history data returned. Check FMP key plan level.</div>`;
        updateProgress(++_loadedModules);
        return;
      }

      // Clear and set height before rendering
      el.innerHTML = '';
      el.style.minHeight = '380px';
      // Small defer to let DOM settle before ApexCharts measures
      await new Promise(r => setTimeout(r, 50));
      Charts.renderCandlestick('candlestick-container', ohlcv, earnings.slice(0, 8));

      markFresh('chart');
      updateProgress(++_loadedModules);

    } catch (err) {
      el.innerHTML = Utils.errorHTML('Failed to load price chart', () => loadCandlestick(ticker));
    }
  }

  // ---- Analyst Price Target Gauge — fixed with v4 endpoint ----
  async function loadAnalystGauge(ticker) {
    const el = document.getElementById('gauge-section');
    if (!el) return;

    try {
      const [ptSummary, ptList, profileData, estData] = await Promise.allSettled([
        API.getAnalystPriceTargetSummary(ticker),
        API.getAnalystPriceTarget(ticker),
        API.getProfile(ticker),
        API.getAnalystEstimates(ticker)
      ]);

      const summary  = ptSummary.value  || null;
      const targets  = ptList.value     || [];
      const profile  = profileData.value || _profile || {};
      const estimates = estData.value   || [];

      // Build low/median/high from best available source
      let low    = summary?.priceTargetLow    || profile.targetLowPrice    || estimates[0]?.targetLow    || 0;
      let median = summary?.priceTargetMedian || summary?.priceTargetAverage
                || profile.targetMedianPrice  || profile.targetConsensus
                || estimates[0]?.targetConsensus || 0;
      let high   = summary?.priceTargetHigh   || profile.targetHighPrice   || estimates[0]?.targetHigh   || 0;

      // If still 0, derive from recent individual targets
      if (!median && targets.length) {
        const recent = targets.slice(0, 20).map(t => t.priceTarget || t.targetPrice || 0).filter(Boolean);
        if (recent.length) {
          const sorted = [...recent].sort((a, b) => a - b);
          low    = sorted[0];
          high   = sorted[sorted.length - 1];
          median = sorted[Math.floor(sorted.length / 2)];
        }
      }

      const current = profile.price || 0;
      const count   = summary?.numberOfAnalysts
                   || profile.numberOfAnalysts
                   || targets.length
                   || estimates.length
                   || 0;

      const upside = median && current ? (((median - current) / current) * 100).toFixed(1) : null;

      el.innerHTML = `
        <div class="gauge-wrap">
          <div id="gauge-svg-wrap"></div>
          <div class="gauge-labels">
            <span class="num faint">Low ${Utils.fmtPrice(low)}</span>
            <div class="gauge-center-label">
              <div class="gauge-price-target num">${Utils.fmtPrice(median)}</div>
              <div class="gauge-analyst-count">${count > 0 ? count + ' analysts' : 'Consensus target'}</div>
              ${upside ? `<div style="font-size:var(--text-xs);margin-top:4px" class="${parseFloat(upside) >= 0 ? 'positive' : 'negative'}">${parseFloat(upside) >= 0 ? '▲' : '▼'} ${Math.abs(upside)}% vs current</div>` : ''}
            </div>
            <span class="num faint">High ${Utils.fmtPrice(high)}</span>
          </div>
          ${targets.length ? `
          <div style="margin-top:var(--space-3);font-size:var(--text-xs);color:var(--color-text-faint)">
            Latest targets: ${targets.slice(0, 3).map(t =>
              `<span style="color:var(--color-text-muted)">${t.analystCompany || t.brokerageCompany || ''} ${Utils.fmtPrice(t.priceTarget || t.targetPrice || 0)}</span>`
            ).join(' · ')}
          </div>` : ''}
        </div>`;

      Charts.renderGauge('gauge-svg-wrap', low, median, high, current);

      markFresh('gauge');
      updateProgress(++_loadedModules);

    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load analyst targets');
    }
  }

  // ---- Rating Changes Feed ----
  async function loadRatingsFeed(ticker) {
    const el = document.getElementById('ratings-feed');
    if (!el) return;
    el.innerHTML = Utils.skeletonRows(4);

    try {
      const data   = await API.getUpgradesDowngrades(ticker, 20);
      const cutoff = Date.now() - 90 * 24 * 60 * 60 * 1000;
      const recent = data.filter(d => new Date(d.publishedDate || d.date || d.gradedDate) >= cutoff);

      if (!recent.length) {
        el.innerHTML = '<div class="faint" style="padding:1rem;font-size:var(--text-xs)">No rating changes in the last 90 days</div>';
        return;
      }

      el.innerHTML = recent.map(d => `
        <div class="rating-item">
          <span class="rating-date num">${Utils.formatDateShort(d.publishedDate || d.date || d.gradedDate)}</span>
          <span class="rating-firm">${d.gradingCompany || d.analyst || d.analystCompany || '—'}</span>
          ${Utils.ratingBadge(d.action || d.change || d.newGrade)}
          <span class="rating-target num">${d.priceTarget ? Utils.fmtPrice(d.priceTarget) : d.adjustedPTCurrent ? Utils.fmtPrice(d.adjustedPTCurrent) : '—'}</span>
        </div>`).join('');

      updateProgress(++_loadedModules);

    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load ratings', () => loadRatingsFeed(ticker));
    }
  }

  // ---- Earnings Surprise Chart ----
  async function loadEarningsSurprises(ticker) {
    const el = document.getElementById('earnings-chart-wrap');
    if (!el) return;
    el.innerHTML = `<div class="skeleton skeleton-chart" style="height:200px"></div>`;

    try {
      const data = await API.getEarningsSurprises(ticker);
      if (!data.length) {
        el.innerHTML = '<div class="faint" style="padding:1rem;font-size:var(--text-xs)">No earnings data available</div>';
        return;
      }
      el.innerHTML = `<div style="position:relative;height:200px"><canvas id="earnings-canvas"></canvas></div>`;
      Charts.renderEarningsSurprise('earnings-canvas', data);
      updateProgress(++_loadedModules);
    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load earnings data');
    }
  }

  // ---- Earnings Countdown ----
  async function loadEarningsCountdown(ticker) {
    const el = document.getElementById('countdown-section');
    if (!el) return;
    try {
      const data     = await API.getEarningCalendar(ticker);
      const upcoming = data.filter(d => new Date(d.date) > new Date()).sort((a, b) => new Date(a.date) - new Date(b.date));
      const next     = upcoming[0];

      if (next) {
        const days = Utils.daysUntil(next.date);
        const time = next.time === 'amc' ? 'After Market Close' : next.time === 'bmo' ? 'Before Market Open' : '';
        el.innerHTML = `
          <div class="countdown-display">
            <div class="countdown-days num">${days}</div>
            <div class="countdown-detail">
              <div class="countdown-label">Days until next earnings</div>
              <div class="countdown-date num">${Utils.formatDate(next.date)}${time ? ' · ' + time : ''}</div>
            </div>
          </div>`;
      } else {
        el.innerHTML = '<div class="faint" style="font-size:var(--text-xs)">No upcoming earnings date available</div>';
      }
    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load earnings calendar');
    }
  }

  // ---- Short Interest — fixed with dedicated FMP v4 endpoint ----
  async function loadShortInterest(ticker) {
    const el = document.getElementById('short-interest-section');
    if (!el) return;

    try {
      // Try dedicated short-float endpoint first
      const [shortData, profileData] = await Promise.allSettled([
        API.getShortFloat(ticker),
        API.getProfile(ticker)
      ]);

      const sf      = shortData.value  || null;
      const profile = profileData.value || _profile || {};

      const shortPct    = sf?.shortPercent   ?? profile.shortPercentOfFloat  ?? profile.shortPercent   ?? null;
      const shortRatio  = sf?.shortRatio      ?? profile.shortRatio           ?? null;
      const sharesShort = sf?.sharesShort     ?? profile.sharesShort          ?? null;
      const shortDate   = sf?.settleDate      ?? sf?.date                     ?? null;

      el.innerHTML = `
        <div class="short-cards">
          <div class="short-card">
            <div class="kpi-label">Short % of Float</div>
            <div class="kpi-value num">${shortPct != null ? Utils.fmtPct(shortPct > 1 ? shortPct : shortPct * 100) : '—'}</div>
          </div>
          <div class="short-card">
            <div class="kpi-label">Days to Cover</div>
            <div class="kpi-value num">${shortRatio != null ? shortRatio.toFixed(1) + 'd' : '—'}</div>
          </div>
          <div class="short-card">
            <div class="kpi-label">Shares Short</div>
            <div class="kpi-value num">${sharesShort != null ? Utils.fmtBigNum(sharesShort) : '—'}</div>
          </div>
        </div>
        ${shortDate ? `<div style="font-size:10px;color:var(--color-text-faint);margin-top:var(--space-2);padding:0 var(--space-1)">Settlement date: ${Utils.formatDate(shortDate)}</div>` : ''}`;

    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load short interest data');
    }
  }

  // ---- News Feed ----
  async function loadNewsFeed(ticker) {
    const el = document.getElementById('news-feed');
    if (!el) return;
    el.innerHTML = Utils.skeletonRows(3);

    try {
      const articles = await API.getStockNews(ticker, 10);

      if (!articles.length) {
        el.innerHTML = '<div class="faint" style="font-size:var(--text-xs);padding:1rem">No recent news available. Configure a News API key for enhanced coverage.</div>';
        return;
      }

      el.innerHTML = articles.map(a => `
        <div class="news-item">
          <div class="news-headline"><a href="${a.url || a.link || '#'}" target="_blank" rel="noopener">${a.title || a.headline}</a></div>
          ${a.text ? `<div class="news-snippet">${a.text.slice(0, 140)}…</div>` : ''}
          <div class="news-source">${a.site || a.source || '—'}</div>
          <div class="news-date num">${Utils.formatDate(a.publishedDate || a.datetime || a.date)}</div>
        </div>`).join('');

      updateProgress(++_loadedModules);

    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load news', () => loadNewsFeed(ticker));
    }
  }

  // ---- Render ----
  function render(ticker) {
    _ticker = ticker;
    _loadedModules = 0;
    _totalModules  = 8;
    _profile       = null;

    const panel = document.getElementById('tab-overview');
    if (!panel) return;

    panel.innerHTML = `
      <!-- Load Progress -->
      <div id="load-progress-wrap" class="load-progress">
        <div class="load-bar"><div class="load-bar-fill" id="load-bar-fill" style="width:0%"></div></div>
        <span id="load-progress-label" style="white-space:nowrap">Loading Overview…</span>
      </div>

      <!-- KPI Cards -->
      <div class="kpi-grid" id="kpi-grid">
        ${Array(8).fill(0).map(() => `<div class="kpi-card"><div class="skeleton" style="height:80px;border-radius:var(--radius-lg)"></div></div>`).join('')}
      </div>

      <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-5)">
        <!-- 52-Week Range -->
        <div class="section-card">
          <div class="section-card-header">
            <div class="section-title">52<span class="section-title-accent">-Week</span> Range</div>
          </div>
          <div id="range-bar-section"><div class="skeleton" style="height:60px;border-radius:var(--radius-md)"></div></div>
        </div>
        <!-- Earnings Countdown -->
        <div class="section-card">
          <div class="section-card-header">
            <div class="section-title">Next <span class="section-title-accent">Earnings</span></div>
          </div>
          <div id="countdown-section"><div class="skeleton" style="height:60px;border-radius:var(--radius-md)"></div></div>
        </div>
      </div>

      <!-- Business Description -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Business <span class="section-title-accent">Description</span></div>
        </div>
        <div id="biz-desc-section">${Utils.skeletonText(3)}</div>
      </div>

      <!-- Candlestick Chart -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">1-Year <span class="section-title-accent">Price History</span></div>
          <div class="section-meta" id="chart-freshness"></div>
        </div>
        <div id="candlestick-container" style="min-height:380px">
          <div class="skeleton skeleton-chart"></div>
        </div>
      </div>

      <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-5)">
        <!-- Analyst Gauge -->
        <div class="section-card">
          <div class="section-card-header">
            <div class="section-title">Analyst <span class="section-title-accent">Price Targets</span></div>
          </div>
          <div id="gauge-section"><div class="skeleton" style="height:180px;border-radius:var(--radius-md)"></div></div>
        </div>
        <!-- Short Interest -->
        <div class="section-card">
          <div class="section-card-header">
            <div class="section-title"><span class="section-title-accent">Short</span> Interest</div>
          </div>
          <div id="short-interest-section"><div class="skeleton" style="height:80px;border-radius:var(--radius-md)"></div></div>
        </div>
      </div>

      <!-- Earnings Surprise Chart -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">EPS <span class="section-title-accent">Surprises</span></div>
          <span class="section-meta">Last 8 quarters</span>
        </div>
        <div id="earnings-chart-wrap"><div class="skeleton" style="height:200px;border-radius:var(--radius-md)"></div></div>
      </div>

      <!-- Rating Changes Feed -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Analyst <span class="section-title-accent">Rating Changes</span></div>
          <div class="section-meta">Last 90 days</div>
        </div>
        <div class="rating-feed" id="ratings-feed">${Utils.skeletonRows(4)}</div>
      </div>

      <!-- News Feed -->
      <div class="section-card" style="margin-bottom:var(--space-8)">
        <div class="section-card-header">
          <div class="section-title">Recent <span class="section-title-accent">News</span></div>
        </div>
        <div class="news-feed" id="news-feed">${Utils.skeletonRows(3)}</div>
      </div>
    `;

    loadKPIs(ticker);
    setTimeout(() => { load52WeekRange(ticker); loadBusinessDesc(ticker); loadEarningsCountdown(ticker); loadShortInterest(ticker); }, 100);
    setTimeout(() => loadCandlestick(ticker), 300);
    setTimeout(() => loadAnalystGauge(ticker), 500);
    setTimeout(() => { loadRatingsFeed(ticker); loadEarningsSurprises(ticker); }, 700);
    setTimeout(() => loadNewsFeed(ticker), 900);
  }

  return { render };
})();
