/* ============================================================
   TUSK TERMINAL — tabs/overview.js
   Tab 1: Overview — yfinance KPIs + Gemini analysis + grounding
   ============================================================ */

'use strict';

const OverviewTab = (() => {

  let _ticker = '';

  // ---- Render citations section ----
  function renderGrounding(grounding) {
    if (!grounding || !grounding.sources || !grounding.sources.length) return '';
    return `
      <details class="grounding-section" style="margin-top:var(--space-3)">
        <summary style="font-size:var(--text-xs);color:var(--color-primary);cursor:pointer">
          Sources (${grounding.sources.length})
        </summary>
        <div style="padding:var(--space-2) 0;font-size:var(--text-xs)">
          ${grounding.sources.map(s => `
            <div style="padding:2px 0"><a href="${s.uri}" target="_blank" rel="noopener" style="color:var(--color-text-muted)">${s.title || s.uri}</a></div>
          `).join('')}
        </div>
      </details>`;
  }

  // ---- Render ----
  async function render(ticker) {
    _ticker = ticker;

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

      <!-- Business Description + AI Analysis -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Business <span class="section-title-accent">Overview</span></div>
          <span class="section-meta" id="overview-ai-badge"></span>
        </div>
        <div id="biz-analysis-section">${Utils.skeletonText(5)}</div>
      </div>

      <!-- Candlestick Chart -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">1-Year <span class="section-title-accent">Price History</span></div>
        </div>
        <div id="candlestick-container" style="min-height:380px">
          <div class="skeleton skeleton-chart"></div>
        </div>
      </div>

      <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-5)">
        <!-- Analyst Targets -->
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

      <!-- Recent Developments (from Gemini grounding) -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Recent <span class="section-title-accent">Developments</span></div>
          <span class="section-meta">AI-grounded via Google Search</span>
        </div>
        <div id="developments-section">${Utils.skeletonRows(4)}</div>
      </div>

      <!-- Rating Changes Feed -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Analyst <span class="section-title-accent">Rating Changes</span></div>
          <div class="section-meta">Last 90 days</div>
        </div>
        <div class="rating-feed" id="ratings-feed">${Utils.skeletonRows(4)}</div>
      </div>

      <!-- EPS Surprises -->
      <div class="section-card" style="margin-bottom:var(--space-8)">
        <div class="section-card-header">
          <div class="section-title">EPS <span class="section-title-accent">Surprises</span></div>
          <span class="section-meta">Last 8 quarters</span>
        </div>
        <div id="earnings-chart-wrap"><div class="skeleton" style="height:200px;border-radius:var(--radius-md)"></div></div>
      </div>
    `;

    // Load main data + chart in parallel
    const dataPromise = API.fetchOverview(ticker);
    const chartPromise = API.fetchChart(ticker, '1y');

    try {
      const [dataResult, chartResult] = await Promise.allSettled([dataPromise, chartPromise]);

      const progress = (n, total) => {
        const bar   = document.getElementById('load-bar-fill');
        const label = document.getElementById('load-progress-label');
        if (bar)   bar.style.width = (n / total * 100) + '%';
        if (label) label.textContent = `Loading Overview… (${n}/${total})`;
        if (n >= total) {
          const wrap = document.getElementById('load-progress-wrap');
          if (wrap) setTimeout(() => wrap.remove(), 800);
        }
      };

      let loaded = 0;
      const total = 7;

      // --- Render quantitative data ---
      if (dataResult.status === 'fulfilled') {
        const resp = dataResult.value;
        const q = resp.quantitative || {};
        const analysis = resp.analysis || {};
        const grounding = resp.grounding || {};

        // Update header bar with overview data
        if (typeof App !== 'undefined' && App.updateHeaderFromOverview) {
          App.updateHeaderFromOverview(q);
        }

        // KPI Cards
        const kpiEl = document.getElementById('kpi-grid');
        if (kpiEl) {
          const kpis = [
            { label: 'Price', value: q.price ? `$${q.price}` : '—', delta: q.priceChange != null ? `<span class="kpi-delta ${q.priceChange > 0 ? 'positive' : q.priceChange < 0 ? 'negative' : 'neutral'}">${q.priceChange > 0 ? '▲' : '▼'} ${Math.abs(q.priceChange).toFixed(1)}%</span>` : '' },
            { label: 'Market Cap', value: q.mktCap || '—' },
            { label: 'P/E TTM', value: q.pe ? q.pe.toFixed(1) + 'x' : '—' },
            { label: 'Forward P/E', value: q.fwdPe ? q.fwdPe.toFixed(1) + 'x' : '—' },
            { label: 'Rev. Growth', value: q.revGrowth != null ? q.revGrowth.toFixed(1) + '%' : '—', cls: q.revGrowth > 0 ? 'positive' : q.revGrowth < 0 ? 'negative' : '' },
            { label: 'EV/EBITDA', value: q.evEbitda ? q.evEbitda.toFixed(1) + 'x' : '—' },
            { label: 'FCF Yield', value: q.fcfYield != null ? q.fcfYield.toFixed(1) + '%' : '—' },
            { label: 'Beta', value: q.beta != null ? q.beta.toFixed(2) : '—' },
          ];
          kpiEl.innerHTML = kpis.map(k => `
            <div class="kpi-card">
              <div class="kpi-label">${k.label}</div>
              <div class="kpi-value num ${k.cls || ''}">${k.value}</div>
              ${k.delta || ''}
            </div>`).join('');
        }
        progress(++loaded, total);

        // 52-Week Range
        const rangeEl = document.getElementById('range-bar-section');
        if (rangeEl && q.wk52Low && q.wk52High && q.price) {
          const pct = q.wk52High > q.wk52Low ? ((q.price - q.wk52Low) / (q.wk52High - q.wk52Low)) * 100 : 50;
          rangeEl.innerHTML = `
            <div class="range-bar-wrap">
              <div class="range-bar-track">
                <div class="range-bar-fill" style="width:${pct}%"></div>
                <div class="range-bar-tusk" style="left:${pct}%" data-tooltip="$${q.price.toFixed(2)}"></div>
              </div>
              <div class="range-bar-labels">
                <span class="num">52W Low: $${q.wk52Low.toFixed(2)}</span>
                <span class="num positive" style="font-size:var(--text-xs);font-weight:700">Current: $${q.price.toFixed(2)}</span>
                <span class="num">52W High: $${q.wk52High.toFixed(2)}</span>
              </div>
            </div>`;
        }

        // Earnings Countdown
        const countEl = document.getElementById('countdown-section');
        if (countEl) {
          if (q.nextEarnings) {
            const days = Utils.daysUntil(q.nextEarnings);
            countEl.innerHTML = `
              <div class="countdown-display">
                <div class="countdown-days num">${days}</div>
                <div class="countdown-detail">
                  <div class="countdown-label">Days until next earnings</div>
                  <div class="countdown-date num">${Utils.formatDate(q.nextEarnings)}</div>
                </div>
              </div>`;
          } else {
            countEl.innerHTML = '<div class="faint" style="font-size:var(--text-xs)">No upcoming earnings date available</div>';
          }
        }
        progress(++loaded, total);

        // Business Analysis (AI)
        const bizEl = document.getElementById('biz-analysis-section');
        if (bizEl) {
          const badgeEl = document.getElementById('overview-ai-badge');
          if (badgeEl) badgeEl.innerHTML = '<span class="ai-badge">AI-grounded</span>';

          const desc = q.summary || '';
          const preview = desc.split(/[.!?]+/).slice(0, 3).join('. ') + (desc ? '.' : '');

          bizEl.innerHTML = `
            ${preview ? `<p class="biz-desc">${preview}</p>` : ''}
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-3);margin-top:var(--space-3)">
              <div>
                <div class="kpi-label">Sector / Industry</div>
                <div style="font-size:var(--text-xs);color:var(--color-text-muted)">${analysis.sector || q.sector || '—'} / ${analysis.sub_industry || q.industry || '—'}</div>
              </div>
              <div>
                <div class="kpi-label">Business Model</div>
                <div style="font-size:var(--text-xs);color:var(--color-text-muted)">${analysis.business_model || '—'}</div>
              </div>
              <div>
                <div class="kpi-label">Products</div>
                <div style="font-size:var(--text-xs);color:var(--color-text-muted)">${(analysis.products || []).join(', ') || '—'}</div>
              </div>
              <div>
                <div class="kpi-label">Segments</div>
                <div style="font-size:var(--text-xs);color:var(--color-text-muted)">${(analysis.segments || []).join(', ') || '—'}</div>
              </div>
              <div>
                <div class="kpi-label">Customer Segments</div>
                <div style="font-size:var(--text-xs);color:var(--color-text-muted)">${(analysis.customer_segments || []).join(', ') || '—'}</div>
              </div>
              <div>
                <div class="kpi-label">Key Metrics</div>
                <div style="font-size:var(--text-xs);color:var(--color-text-muted)">${(analysis.key_metrics || []).join(', ') || '—'}</div>
              </div>
            </div>
            <div style="margin-top:var(--space-3)">
              <div class="kpi-label">Competitive Position</div>
              <p style="font-size:var(--text-xs);color:var(--color-text-muted);line-height:1.6">${analysis.competitive_position || '—'}</p>
            </div>
            <div style="margin-top:var(--space-2)">
              <div class="kpi-label">Analyst Consensus</div>
              <p style="font-size:var(--text-xs);color:var(--color-text-muted);line-height:1.6">${analysis.analyst_consensus || '—'}</p>
            </div>
            ${renderGrounding(grounding)}`;
        }
        progress(++loaded, total);

        // Analyst Price Targets
        const gaugeEl = document.getElementById('gauge-section');
        if (gaugeEl && q.price) {
          const low = q.targetLow || 0;
          const median = q.targetMean || 0;
          const high = q.targetHigh || 0;
          const upside = median && q.price ? (((median - q.price) / q.price) * 100).toFixed(1) : null;
          const recCount = Object.values(q.recommendations || {}).reduce((a, b) => a + b, 0);

          gaugeEl.innerHTML = `
            <div class="gauge-wrap">
              <div id="gauge-svg-wrap"></div>
              <div class="gauge-labels">
                <span class="num faint">Low $${low.toFixed(2)}</span>
                <div class="gauge-center-label">
                  <div class="gauge-price-target num">$${median.toFixed(2)}</div>
                  <div class="gauge-analyst-count">${recCount > 0 ? recCount + ' analysts' : 'Consensus target'}</div>
                  ${upside ? `<div style="font-size:var(--text-xs);margin-top:4px" class="${parseFloat(upside) >= 0 ? 'positive' : 'negative'}">${parseFloat(upside) >= 0 ? '▲' : '▼'} ${Math.abs(upside)}% vs current</div>` : ''}
                </div>
                <span class="num faint">High $${high.toFixed(2)}</span>
              </div>
            </div>`;
          if (typeof Charts !== 'undefined' && Charts.renderGauge) {
            Charts.renderGauge('gauge-svg-wrap', low, median, high, q.price);
          }
        }
        progress(++loaded, total);

        // Short Interest
        const shortEl = document.getElementById('short-interest-section');
        if (shortEl) {
          shortEl.innerHTML = `
            <div class="short-cards">
              <div class="short-card">
                <div class="kpi-label">Short % of Float</div>
                <div class="kpi-value num">${q.shortPct != null ? q.shortPct.toFixed(1) + '%' : '—'}</div>
              </div>
              <div class="short-card">
                <div class="kpi-label">Days to Cover</div>
                <div class="kpi-value num">${q.shortRatio != null ? q.shortRatio.toFixed(1) + 'd' : '—'}</div>
              </div>
            </div>`;
        }

        // Recent Developments (from Gemini grounding)
        const devEl = document.getElementById('developments-section');
        if (devEl) {
          const devs = analysis.recent_developments || [];
          if (devs.length) {
            devEl.innerHTML = devs.map(d => `
              <div class="news-item">
                <div class="news-headline">${d}</div>
              </div>`).join('') + renderGrounding(grounding);
          } else {
            devEl.innerHTML = '<div class="faint" style="font-size:var(--text-xs);padding:1rem">No recent developments found</div>';
          }
        }
        progress(++loaded, total);

        // Rating Changes
        const ratingsEl = document.getElementById('ratings-feed');
        if (ratingsEl) {
          const changes = q.ratingChanges || [];
          if (changes.length) {
            ratingsEl.innerHTML = changes.map(d => `
              <div class="rating-item">
                <span class="rating-date num">${Utils.formatDateShort(d.date)}</span>
                <span class="rating-firm">${d.firm || '—'}</span>
                ${Utils.ratingBadge(d.action || d.to)}
                <span class="rating-target num">${d.to || '—'}</span>
              </div>`).join('');
          } else {
            ratingsEl.innerHTML = '<div class="faint" style="padding:1rem;font-size:var(--text-xs)">No rating changes in the last 90 days</div>';
          }
        }

        // EPS Surprises
        const epsEl = document.getElementById('earnings-chart-wrap');
        if (epsEl) {
          const eps = q.epsSurprises || [];
          if (eps.length && typeof Charts !== 'undefined' && Charts.renderEarningsSurprise) {
            // Map API format {period,actual,estimate,surprise} → chart format
            const epsMapped = eps.map(e => ({
              date: e.period,
              fiscalDateEnding: e.period,
              estimatedEarning: e.estimate,
              estimatedEPS: e.estimate,
              actualEarningResult: e.actual,
              actualEPS: e.actual,
            }));
            epsEl.innerHTML = `<div style="position:relative;height:200px"><canvas id="earnings-canvas"></canvas></div>`;
            Charts.renderEarningsSurprise('earnings-canvas', epsMapped);
          } else {
            epsEl.innerHTML = '<div class="faint" style="padding:1rem;font-size:var(--text-xs)">No earnings data available</div>';
          }
        }
        progress(++loaded, total);
      } else {
        // Data failed
        const kpiEl = document.getElementById('kpi-grid');
        if (kpiEl) kpiEl.innerHTML = Utils.errorHTML('Failed to load overview data', () => render(ticker));
      }

      // --- Render chart ---
      const chartEl = document.getElementById('candlestick-container');
      if (chartResult.status === 'fulfilled' && chartEl) {
        const chartData = chartResult.value;
        if (chartData.candles && chartData.candles.length) {
          chartEl.innerHTML = '';
          chartEl.style.minHeight = '380px';
          await new Promise(r => setTimeout(r, 50));
          if (typeof Charts !== 'undefined' && Charts.renderCandlestick) {
            // Transform API candle format {x,o,h,l,c,v} → {date,open,high,low,close,volume}
            const mapped = chartData.candles.map(c => ({
              date: c.x, Date: c.x,
              open: c.o, Open: c.o,
              high: c.h, High: c.h,
              low: c.l,  Low: c.l,
              close: c.c, Close: c.c,
              volume: c.v, Volume: c.v
            }));
            Charts.renderCandlestick('candlestick-container', mapped, []);
          }
        } else {
          chartEl.innerHTML = '<div class="faint" style="padding:2rem;text-align:center;font-size:var(--text-xs)">No price history data</div>';
        }
        const bar = document.getElementById('load-bar-fill');
        if (bar) bar.style.width = '100%';
        const wrap = document.getElementById('load-progress-wrap');
        if (wrap) setTimeout(() => wrap.remove(), 800);
      } else if (chartEl) {
        chartEl.innerHTML = Utils.errorHTML('Failed to load chart', () => render(ticker));
      }

    } catch (err) {
      const kpiEl = document.getElementById('kpi-grid');
      if (kpiEl) kpiEl.innerHTML = Utils.errorHTML('Failed to load overview: ' + err.message, () => render(ticker));
    }
  }

  return { render };
})();
