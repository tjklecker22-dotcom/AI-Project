/* ============================================================
   TUSK TERMINAL — tabs/competition.js
   Tab 2: Competition — Gemini-identified peers + yfinance data
   ============================================================ */

'use strict';

const CompetitionTab = (() => {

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

    const panel = document.getElementById('tab-competition');
    if (!panel) return;

    panel.innerHTML = `
      <!-- Market Structure -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Market <span class="section-title-accent">Structure</span></div>
          <span class="section-meta" id="comp-ai-badge"></span>
        </div>
        <div id="market-structure-section"><div class="skeleton" style="height:80px;border-radius:var(--radius-md)"></div></div>
      </div>

      <!-- Peer Comparison Table -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Peer <span class="section-title-accent">Comparison</span></div>
          <span class="section-meta">AI-identified competitors with yfinance data</span>
        </div>
        <div id="peer-table-wrap"><div class="skeleton" style="height:200px;border-radius:var(--radius-lg)"></div></div>
      </div>

      <!-- Competitive Dynamics -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Competitive <span class="section-title-accent">Dynamics</span></div>
        </div>
        <div id="dynamics-section">${Utils.skeletonText(3)}</div>
      </div>

      <!-- Relative Performance -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Relative <span class="section-title-accent">Performance</span></div>
          <span class="section-meta">1-year indexed to 0%</span>
        </div>
        <div id="rel-perf-chart"><div class="skeleton skeleton-chart"></div></div>
      </div>

      <!-- Peer Bubble Chart -->
      <div class="section-card" style="margin-bottom:var(--space-8)">
        <div class="section-card-header">
          <div class="section-title">Peer <span class="section-title-accent">Positioning</span></div>
          <span class="section-meta">Revenue Growth vs EV/EBITDA — bubble size = market cap</span>
        </div>
        <div id="bubble-chart-wrap"><div class="skeleton skeleton-chart"></div></div>
      </div>
    `;

    try {
      const resp = await API.fetchCompetition(ticker);
      const q = resp.quantitative || {};
      const analysis = resp.analysis || {};
      const grounding = resp.grounding || {};

      const badgeEl = document.getElementById('comp-ai-badge');
      if (badgeEl) badgeEl.innerHTML = '<span class="ai-badge">AI-grounded</span>';

      // Market Structure
      const msEl = document.getElementById('market-structure-section');
      if (msEl) {
        msEl.innerHTML = `
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-3)">
            <div>
              <div class="kpi-label">Market Structure</div>
              <div style="font-size:var(--text-sm);font-weight:600;color:var(--color-text);text-transform:capitalize">${analysis.market_structure || '—'}</div>
            </div>
            <div>
              <div class="kpi-label">Comparison Metrics</div>
              <div style="font-size:var(--text-xs);color:var(--color-text-muted)">${(analysis.comparison_metrics || []).join(', ') || '—'}</div>
            </div>
          </div>
          ${analysis.market_share_data ? `
            <div style="margin-top:var(--space-3)">
              <div class="kpi-label">Market Share Data</div>
              <p style="font-size:var(--text-xs);color:var(--color-text-muted);line-height:1.6">${analysis.market_share_data}</p>
            </div>` : ''}
          ${renderGrounding(grounding)}`;
      }

      // Peer Table
      const tableEl = document.getElementById('peer-table-wrap');
      if (tableEl) {
        const main = q.main || {};
        const peers = q.peers || [];
        const allRows = [main, ...peers].filter(r => r.ticker);

        if (allRows.length) {
          const cols = [
            { label: 'Ticker',      fmt: r => `<strong>${r.ticker}</strong>` },
            { label: 'Name',        fmt: r => `<span class="text-col">${r.name || '—'}</span>` },
            { label: 'Why Peer',    fmt: r => `<span class="text-col" style="font-size:10px;max-width:200px;display:inline-block">${r.overlap_reason || (r.ticker === ticker ? 'Subject' : '—')}</span>` },
            { label: 'Market Cap',  fmt: r => `<span class="num">${r.mktCap || '—'}</span>` },
            { label: 'P/E',         fmt: r => `<span class="num">${r.pe ? r.pe.toFixed(1) + 'x' : '—'}</span>` },
            { label: 'Fwd P/E',     fmt: r => `<span class="num">${r.fwdPe ? r.fwdPe.toFixed(1) + 'x' : '—'}</span>` },
            { label: 'EV/EBITDA',   fmt: r => `<span class="num">${r.evEbitda ? r.evEbitda.toFixed(1) + 'x' : '—'}</span>` },
            { label: 'Rev Growth',  fmt: r => {
              if (r.revGrowth == null) return '<span class="num faint">—</span>';
              return `<span class="num ${r.revGrowth > 0 ? 'positive' : r.revGrowth < 0 ? 'negative' : ''}">${r.revGrowth.toFixed(1)}%</span>`;
            }},
            { label: 'Gross Margin', fmt: r => `<span class="num">${r.grossMargin != null ? r.grossMargin.toFixed(1) + '%' : '—'}</span>` },
            { label: 'Beta',         fmt: r => `<span class="num">${r.beta != null ? r.beta.toFixed(2) : '—'}</span>` },
          ];

          tableEl.innerHTML = `
            <div class="data-table-wrap">
              <table class="data-table">
                <thead>
                  <tr>${cols.map(c => `<th>${c.label}</th>`).join('')}</tr>
                </thead>
                <tbody>
                  ${allRows.map(r => `
                    <tr class="${r.ticker === ticker ? 'subject-row' : ''}">
                      ${cols.map(c => `<td>${c.fmt(r)}</td>`).join('')}
                    </tr>`).join('')}
                </tbody>
              </table>
            </div>`;
        } else {
          tableEl.innerHTML = '<div class="faint" style="padding:1rem;font-size:var(--text-xs)">No peer data available</div>';
        }
      }

      // Competitive Dynamics
      const dynEl = document.getElementById('dynamics-section');
      if (dynEl) {
        dynEl.innerHTML = `
          <p style="font-size:var(--text-xs);color:var(--color-text-muted);line-height:1.6">${analysis.competitive_dynamics || 'No competitive dynamics analysis available.'}</p>`;
      }

      // Relative Performance Chart
      const relEl = document.getElementById('rel-perf-chart');
      if (relEl) {
        const relPerf = q.relPerf || [];
        if (relPerf.length && typeof Charts !== 'undefined' && Charts.renderRelativePerformance) {
          // Build seriesMap from relPerf data
          const seriesMap = {};
          relPerf.forEach(rp => {
            seriesMap[rp.ticker] = rp.data.map(d => d[1]); // just the % values for the chart
          });
          relEl.innerHTML = `<div style="position:relative;height:300px"><canvas id="rel-perf-canvas"></canvas></div>`;
          // Pass raw close data — Charts.renderRelativePerformance expects close prices
          const closeSeries = {};
          relPerf.forEach(rp => {
            closeSeries[rp.ticker] = rp.data.map(d => 100 + d[1]); // convert % back to indexed price
          });
          Charts.renderRelativePerformance('rel-perf-canvas', closeSeries, ticker);
        } else {
          relEl.innerHTML = '<div class="faint" style="padding:2rem;text-align:center;font-size:var(--text-xs)">No relative performance data</div>';
        }
      }

      // Bubble Chart
      const bubbleEl = document.getElementById('bubble-chart-wrap');
      if (bubbleEl) {
        const main = q.main || {};
        const peers = q.peers || [];
        const bubbleData = [main, ...peers]
          .filter(r => r.ticker && r.evEbitda != null)
          .map(r => ({
            ticker: r.ticker,
            isSubject: r.ticker === ticker,
            marketCap: parseFloat(String(r.mktCap || '0').replace(/[$TBMKk,]/g, '')) * (String(r.mktCap).includes('T') ? 1e12 : String(r.mktCap).includes('B') ? 1e9 : String(r.mktCap).includes('M') ? 1e6 : 1),
            evEbitda: r.evEbitda || 0,
            revenueGrowth: (r.revGrowth || 0) / 100,
          }));

        if (bubbleData.length && typeof Charts !== 'undefined' && Charts.renderPeerBubble) {
          bubbleEl.innerHTML = `<div style="position:relative;height:320px"><canvas id="bubble-canvas"></canvas></div>`;
          Charts.renderPeerBubble('bubble-canvas', bubbleData);
        } else {
          bubbleEl.innerHTML = '<div class="faint" style="padding:2rem;text-align:center;font-size:var(--text-xs)">Insufficient data for bubble chart</div>';
        }
      }

    } catch (err) {
      panel.innerHTML = Utils.errorHTML('Failed to load competition data: ' + err.message, () => render(ticker));
    }
  }

  return { render };
})();
