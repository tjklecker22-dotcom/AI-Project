/* ============================================================
   TUSK TERMINAL — tabs/macro.js
   Tab 5: Macro — FRED cyclical + live industry projections
   from GrandView Research, news sources, Google News RSS
   ============================================================ */

'use strict';

const MacroTab = (() => {

  let _ticker   = '';
  let _industry = '';
  let _sector   = '';

  // ---- Panel A: Cyclical Indicators (FRED) ----
  async function loadCyclical(series, industry, sector) {
    const el = document.getElementById('cyclical-panel');
    if (!el) return;

    if (!API.hasFred()) {
      el.innerHTML = `
        <div class="module-error" style="flex-direction:column;align-items:flex-start;gap:var(--space-2)">
          <span>FRED API key required for macro indicators.</span>
          <span style="font-size:var(--text-xs);color:var(--color-text-faint)">
            Register free at <a href="https://fred.stlouisfed.org/docs/api/api_key.html" target="_blank" rel="noopener" style="color:var(--color-primary)">fred.stlouisfed.org</a> and enter it in the sidebar.
          </span>
        </div>`;
      return;
    }

    const cyclical = series.filter(s => s.panel === 'cyclical');

    el.innerHTML = cyclical.map(s => `
      <div class="macro-indicator" id="macro-${s.id}">
        <div class="macro-indicator-header">
          <span class="macro-indicator-name">${s.label}</span>
          <span class="macro-indicator-value num" id="val-${s.id}">
            <span class="skeleton" style="height:20px;width:80px;display:inline-block;border-radius:var(--radius-sm)"></span>
          </span>
        </div>
        <div style="height:100px;position:relative;margin-bottom:var(--space-2)">
          <canvas id="chart-${s.id}"></canvas>
        </div>
        <div class="macro-indicator-summary" id="summary-${s.id}">
          <span class="skeleton" style="height:36px;display:block;border-radius:var(--radius-sm)"></span>
        </div>
      </div>`).join('');

    for (const s of cyclical) {
      try {
        const obs = await API.getFredSeries(s.id, 60);
        if (!obs.length) continue;

        const latest = obs[obs.length - 1];
        const prev   = obs[obs.length - 2];
        const chg    = prev ? ((latest.value - prev.value) / Math.abs(prev.value || 1) * 100) : null;

        const valEl = document.getElementById(`val-${s.id}`);
        if (valEl) {
          const chgHTML = chg != null
            ? `<span class="${Math.abs(chg) < 0.01 ? 'faint' : chg > 0 ? 'positive' : 'negative'}" style="font-size:var(--text-xs);margin-left:var(--space-2)">${chg > 0 ? '▲' : '▼'} ${Math.abs(chg).toFixed(1)}%</span>`
            : '';
          valEl.innerHTML = `${latest.value.toFixed(2)} ${s.unit}${chgHTML}`;
        }

        Charts.renderFredChart(`chart-${s.id}`, obs, s.label, s.unit);

        const summaryEl = document.getElementById(`summary-${s.id}`);
        if (summaryEl) summaryEl.innerHTML = buildMacroSummary(s, obs, industry, sector);

      } catch {
        const indEl = document.getElementById(`macro-${s.id}`);
        if (indEl) indEl.innerHTML = Utils.errorHTML(`Failed to load ${s.label}`);
      }
    }
  }

  function buildMacroSummary(series, obs, industry, sector) {
    if (!obs.length) return '<span class="faint">No data available</span>';
    const latest      = obs[obs.length - 1];
    const sixMoAgo    = obs[Math.max(0, obs.length - 6)];
    const trend       = latest.value > sixMoAgo.value ? 'rising' : latest.value < sixMoAgo.value ? 'declining' : 'flat';

    const contextMap = {
      'MHHNGSP':      `Natural gas prices are ${trend} at ${latest.value.toFixed(2)}/MMBtu. ${trend === 'rising' ? 'Rising feedstock costs represent headwinds for chemical producers with natural gas-intensive processes, potentially compressing margins unless offset by product price increases.' : 'Declining gas prices reduce feedstock costs, providing a tailwind for chemical manufacturers and supporting margin expansion.'}`,
      'IPMAN':        `Manufacturing output is ${trend}. ${trend === 'rising' ? 'Expanding industrial production supports demand for chemicals, materials, and industrial inputs across the supply chain.' : 'Softening manufacturing activity may signal weaker near-term demand for industrial chemicals and materials.'}`,
      'DGORDER':      `Durable goods orders are ${trend}, signaling ${trend === 'rising' ? 'strengthening end-market demand for industrial products and components' : 'potential moderation in capital goods investment, which may reduce demand for specialty materials and inputs'}.`,
      'HOUST':        `Housing starts are ${trend} at an annualized rate of ${(latest.value * 1000).toLocaleString()} units. ${trend === 'rising' ? 'Increasing construction activity drives demand for building materials, appliances, and related products.' : 'Weakness in new home construction typically reduces demand for homebuilding-related materials and products.'}`,
      'MORTGAGE30US': `The 30-year fixed mortgage rate stands at ${latest.value.toFixed(2)}%, ${trend === 'rising' ? 'pressuring homebuyer affordability and potentially slowing housing starts.' : 'with modest improvement supporting housing affordability and potential transaction volume recovery.'}`,
      'DCOILWTICO':   `WTI crude oil is ${trend} at $${latest.value.toFixed(2)}/bbl. ${trend === 'rising' ? 'Higher energy prices support upstream operator profitability but may squeeze downstream refining margins.' : 'Falling oil prices put pressure on E&P operator cash flows and capex budgets.'}`,
      'UMCSENT':      `Consumer sentiment is ${trend} at ${latest.value.toFixed(1)}. ${trend === 'rising' ? 'Improving confidence historically correlates with increased spending on discretionary goods and services.' : 'Declining sentiment may signal caution in consumer spending, with implications for retail and branded goods volumes.'}`,
      'DFF':          `The Federal Funds Rate is at ${latest.value.toFixed(2)}%. ${trend === 'rising' ? 'A tighter monetary environment raises borrowing costs, typically compressing valuation multiples and slowing debt-financed investment.' : 'A declining rate environment reduces the cost of capital, potentially supporting valuation multiples and credit availability.'}`,
      'CPIAUCSL':     `CPI inflation is running at ${latest.value.toFixed(1)} (index). The trend is ${trend}, which ${trend === 'rising' ? 'may support pricing power for companies with inelastic demand but could also erode consumer real purchasing power.' : 'suggests moderating inflation that may reduce companies\' ability to pass through price increases but supports consumer real income growth.'}`
    };

    return `<span style="font-size:var(--text-xs);color:var(--color-text-muted);line-height:1.6">
      ${contextMap[series.id] || `${series.label} is currently ${trend} at ${latest.value.toFixed(2)} ${series.unit}.`}
    </span>`;
  }

  // ---- Panel B: Secular Trends ----
  async function loadSecular(industry, sector) {
    const el = document.getElementById('secular-panel');
    if (!el) return;

    const trends = API.getSecularTrends(industry, sector);

    if (!trends.length) {
      el.innerHTML = '<div class="faint" style="font-size:var(--text-xs)">No secular trend data available for this sector.</div>';
      return;
    }

    el.innerHTML = trends.map(t => `
      <div class="secular-trend">
        <div class="secular-trend-title">◆ ${t.title}</div>
        <div class="secular-trend-body">${t.body}</div>
      </div>`).join('');
  }

  // ---- Panel C: Industry Projections (live scraping) ----
  async function loadIndustryProjections(industry, sector) {
    const el = document.getElementById('projections-panel');
    if (!el) return;

    el.innerHTML = Utils.skeletonRows(3);

    // Build a search term from industry/sector
    const industryTerm = industry || sector || 'specialty chemicals';

    try {
      const results = await API.getIndustryProjections(industryTerm);

      if (!results.length) {
        el.innerHTML = `
          <div class="faint" style="font-size:var(--text-xs)">
            No live market research found for "${industryTerm}".<br>
            Add a Google Custom Search key in the sidebar for enhanced research coverage.
          </div>`;
        return;
      }

      el.innerHTML = results.map(r => `
        <div class="news-item" style="border-bottom:1px solid var(--color-border-subtle);padding:var(--space-3) 0">
          <div class="news-headline">
            ${r.url ? `<a href="${r.url}" target="_blank" rel="noopener">${r.title}</a>` : r.title}
          </div>
          ${r.snippet ? `<div class="news-snippet">${r.snippet.slice(0, 200)}${r.snippet.length > 200 ? '…' : ''}</div>` : ''}
          <div style="display:flex;gap:var(--space-3);margin-top:var(--space-1)">
            <span class="news-source">${r.source || '—'}</span>
            ${r.date ? `<span class="news-date num">${Utils.formatDate(r.date)}</span>` : ''}
          </div>
        </div>`).join('');

    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load industry projections', () => loadIndustryProjections(industry, sector));
    }
  }

  // ---- LLM Macro Summary ----
  async function loadLLMSummary(ticker, profile) {
    const el = document.getElementById('macro-exec-summary-text');
    if (!el || !API.hasLLM()) return;

    el.innerHTML = '<span class="skeleton" style="height:48px;display:block;border-radius:var(--radius-sm)"></span>';

    try {
      const prompt = `Write a 2-3 sentence executive macro summary for ${profile?.companyName || ticker} (${ticker}).
Industry: ${profile?.industry || 'Unknown'}
Sector: ${profile?.sector || 'Unknown'}

Focus on the 1-2 most important macroeconomic factors specific to this company's industry, and the current macro environment's implications for this company's near-term outlook. Be specific and analytical, not generic.`;

      const text = await API.llmAnalyze(prompt, 'You are a senior equity analyst writing a concise macro briefing.');
      el.textContent = text;
    } catch {
      el.textContent = `Macro indicators below are mapped specifically to ${profile?.industry || ticker}'s industry drivers — tracking the most relevant input costs, demand signals, and economic cycle indicators for this business.`;
    }
  }

  // ---- Render ----
  async function render(ticker) {
    _ticker = ticker;

    const panel = document.getElementById('tab-macro');
    if (!panel) return;

    panel.innerHTML = `
      <!-- Exec Summary -->
      <div class="macro-exec-summary" id="macro-exec-summary-text">
        <span class="skeleton" style="height:48px;display:block;border-radius:var(--radius-sm)"></span>
      </div>

      <!-- Industry Tag -->
      <div style="margin-bottom:var(--space-5);display:flex;gap:var(--space-2);align-items:center">
        <span class="section-title">Macro <span class="section-title-accent">Dashboard</span></span>
        <span id="industry-tag" class="hhi-badge moderate" style="font-size:11px">Loading industry…</span>
      </div>

      <div class="macro-panels">

        <!-- Panel A: Cyclical -->
        <div>
          <div class="section-title" style="margin-bottom:var(--space-4)">
            Panel A — <span class="section-title-accent">Cyclical Factors</span>
          </div>
          <div id="cyclical-panel">
            ${Array(4).fill(0).map(() => `<div class="macro-indicator"><div class="skeleton" style="height:160px;border-radius:var(--radius-md)"></div></div>`).join('')}
          </div>
        </div>

        <!-- Panel B: Secular -->
        <div>
          <div class="section-title" style="margin-bottom:var(--space-4)">
            Panel B — <span class="section-title-accent">Secular Trends</span>
          </div>
          <div id="secular-panel">
            ${Array(3).fill(0).map(() => `<div class="secular-trend"><div class="skeleton" style="height:80px;border-radius:var(--radius-md)"></div></div>`).join('')}
          </div>
        </div>

      </div>

      <!-- Panel C: Industry Projections (live) -->
      <div class="section-card" style="margin-top:var(--space-6);margin-bottom:var(--space-8)">
        <div class="section-card-header">
          <div class="section-title">Industry <span class="section-title-accent">Projections</span></div>
          <span class="section-meta">Grand View Research · news · market reports</span>
        </div>
        <div id="projections-panel">${Utils.skeletonRows(3)}</div>
      </div>
    `;

    try {
      const profile = await API.getProfile(ticker);
      _industry = profile?.industry || '';
      _sector   = profile?.sector   || '';

      const tag = document.getElementById('industry-tag');
      if (tag) tag.textContent = `${_industry || _sector || 'Unknown Industry'}`;

      if (API.hasLLM()) {
        loadLLMSummary(ticker, profile);
      } else {
        const summEl = document.getElementById('macro-exec-summary-text');
        if (summEl) {
          summEl.textContent = `Macro indicators below are mapped specifically to ${_industry || ticker}'s industry drivers.${!API.hasFred() ? ' Configure a FRED API key to load live economic data.' : ''}`;
        }
      }

      const series = API.getMacroSeries(_industry, _sector);

      loadCyclical(series, _industry, _sector);
      loadSecular(_industry, _sector);
      setTimeout(() => loadIndustryProjections(_industry, _sector), 800);

    } catch {
      panel.innerHTML = Utils.errorHTML('Failed to load macro data', () => render(ticker));
    }
  }

  return { render };
})();
