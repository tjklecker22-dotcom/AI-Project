/* ============================================================
   TUSK TERMINAL — tabs/management.js
   Tab 3: Management — improved exec search, skip if no data
   ============================================================ */

'use strict';

const ManagementTab = (() => {

  let _ticker  = '';
  let _profile = null;

  // ---- Executive Officers — multi-source ----
  async function loadExecs(ticker) {
    const el = document.getElementById('execs-section');
    if (!el) return;
    el.innerHTML = `<div class="skeleton" style="height:180px;border-radius:var(--radius-lg)"></div>`;

    try {
      const [execData, profileData, quoteData] = await Promise.allSettled([
        API.getKeyExecutives(ticker),
        API.getProfile(ticker),
        API.getQuote(ticker)
      ]);

      let execs         = execData.value   || [];
      const profile     = profileData.value || {};
      const quote       = quoteData.value   || {};
      const currentPrice = quote.price || profile.price || 0;

      _profile = profile;

      // If FMP returned no execs, attempt to enrich from SEC EDGAR company facts
      if (!execs.length) {
        try {
          const cik = await API.getCIKFromProfile(ticker);
          if (cik) {
            const subs = await API.getEdgarSubmissions(cik);
            // EDGAR submissions contains officer list under some filings
            // Try to pull officer names from the company entity info
            const entityInfo = subs?.name;
            // We can't easily parse officers from submissions JSON alone,
            // so we skip rather than fabricate
          }
        } catch {}
      }

      // If truly no execs, hide the section entirely rather than show empty
      if (!execs.length) {
        el.innerHTML = `
          <div style="padding:var(--space-4);font-size:var(--text-xs);color:var(--color-text-faint)">
            Executive officer data not available from current data sources for ${ticker}.
            <br><br>
            <a href="https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&company=${encodeURIComponent(ticker)}&type=DEF+14A&dateb=&owner=include&count=10" target="_blank" rel="noopener"
               style="color:var(--color-primary)">
              View proxy filing on SEC EDGAR ↗
            </a>
          </div>`;
        return;
      }

      // Enrich: for each exec with a titleSince / startDate, compute stock appreciation
      const enrichedRows = await Promise.all(execs.slice(0, 12).map(async exec => {
        let appreciationBadge = '<span class="apprec-badge neutral">—</span>';
        // Use titleSince or yearBorn-derived heuristic — only if we have real data
        const rawSince = exec.titleSince || exec.sinceyear || null;
        const year = rawSince ? new Date(rawSince).getFullYear() : null;

        if (year && currentPrice && year >= 1990 && year <= new Date().getFullYear()) {
          try {
            const from = `${year}-01-01`;
            const to   = `${year}-06-30`;
            const hist = await API.getPriceHistory(ticker, from, to);
            const startPrice = hist?.[0]?.close || hist?.[0]?.adjClose;
            if (startPrice) {
              const pct = Utils.calcAppreciation(startPrice, currentPrice);
              appreciationBadge = Utils.appreciationBadge(pct);
            }
          } catch {}
        }

        return `
          <tr>
            <td class="text-col">${exec.name || '—'}</td>
            <td class="text-col">${exec.title || exec.titleSince || '—'}</td>
            <td class="num">${exec.pay != null ? Utils.fmtCurrency(exec.pay) : '—'}</td>
            <td class="num">${exec.age || '—'}</td>
            <td class="num">${year || '—'}</td>
            <td>${appreciationBadge}</td>
          </tr>`;
      }));

      el.innerHTML = `
        <div class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Title</th>
                <th>Total Comp.</th>
                <th>Age</th>
                <th>Since</th>
                <th>Stock Return</th>
              </tr>
            </thead>
            <tbody>${enrichedRows.join('')}</tbody>
          </table>
        </div>`;

    } catch (err) {
      el.innerHTML = Utils.errorHTML('Failed to load executive data', () => loadExecs(ticker));
    }
  }

  // ---- Board of Directors (DEF 14A link + LLM extraction if key present) ----
  async function loadBoardOfDirectors(ticker) {
    const el = document.getElementById('board-section');
    if (!el) return;
    el.innerHTML = `<div class="skeleton" style="height:60px;border-radius:var(--radius-md)"></div>`;

    try {
      const cik = await API.getCIKFromProfile(ticker);
      if (!cik) throw new Error('CIK not available');

      const def14a = await API.getLatestDEF14A(cik);

      if (def14a) {
        let boardHTML = '';

        // If LLM key available, offer to extract board from proxy
        if (API.hasLLM()) {
          boardHTML = `
            <div style="font-size:var(--text-xs);color:var(--color-text-faint);padding:0 var(--space-3) var(--space-3)">
              LLM key detected — board member extraction from DEF 14A proxy is available via the AI summary above.
            </div>`;
        }

        el.innerHTML = `
          <div style="display:flex;align-items:center;gap:var(--space-4);padding:var(--space-3)">
            <div>
              <div class="kpi-label">Latest DEF 14A Proxy Filing</div>
              <div style="font-size:var(--text-xs);color:var(--color-text-muted);margin-top:var(--space-1)">Filed: ${Utils.formatDate(def14a.date)}</div>
            </div>
            <a href="${def14a.url}" target="_blank" rel="noopener"
               style="margin-left:auto;display:flex;align-items:center;gap:var(--space-1);padding:var(--space-2) var(--space-4);border:1px solid var(--color-border);border-radius:var(--radius-md);font-size:var(--text-xs);color:var(--color-primary);text-decoration:none;transition:all var(--transition)">
              View Filing ↗
            </a>
          </div>
          ${boardHTML}`;
      } else {
        el.innerHTML = `<div class="faint" style="font-size:var(--text-xs);padding:var(--space-3)">DEF 14A proxy filing not found in SEC EDGAR submissions.</div>`;
      }

    } catch {
      el.innerHTML = `
        <div style="font-size:var(--text-xs);color:var(--color-text-faint);padding:var(--space-3)">
          Board proxy filing unavailable for this ticker.
          <a href="https://efts.sec.gov/LATEST/search-index?q=${encodeURIComponent(ticker)}&forms=DEF+14A"
             target="_blank" rel="noopener" style="color:var(--color-primary)">Search on EDGAR ↗</a>
        </div>`;
    }
  }

  // ---- Insider Transaction Feed ----
  async function loadInsiderTransactions(ticker) {
    const el = document.getElementById('insider-section');
    if (!el) return;
    el.innerHTML = Utils.skeletonRows(5);

    try {
      const data = await API.getInsiderTrading(ticker, 50);

      if (!data.length) {
        el.innerHTML = '<div class="faint" style="font-size:var(--text-xs)">No recent insider transactions available.</div>';
        return;
      }

      const cutoff = Date.now() - 30 * 24 * 60 * 60 * 1000;
      const recent = data.filter(d => new Date(d.transactionDate || d.date) >= cutoff);
      const buys   = recent.filter(d =>
        (d.transactionType || d.acquistionOrDisposition || '').toLowerCase().includes('purchase') ||
        (d.transactionType || '').toLowerCase().includes('buy') ||
        (d.acquistionOrDisposition || '').toUpperCase() === 'A');
      const sells  = recent.filter(d =>
        (d.transactionType || d.acquistionOrDisposition || '').toLowerCase().includes('sale') ||
        (d.transactionType || '').toLowerCase().includes('sell') ||
        (d.acquistionOrDisposition || '').toUpperCase() === 'D');

      let alertHTML = '';
      if (buys.length >= 3)  alertHTML = `<div class="insider-alert buy-cluster">🔔 Insider Cluster: ${buys.length} insiders bought in the last 30 days</div>`;
      else if (sells.length >= 3) alertHTML = `<div class="insider-alert sell-cluster">🔔 Insider Cluster: ${sells.length} insiders sold in the last 30 days</div>`;

      const rowsHTML = data.slice(0, 30).map(d => {
        const isBuy = (d.acquistionOrDisposition || '').toUpperCase() === 'A'
          || (d.transactionType || '').toLowerCase().includes('purchase')
          || (d.transactionType || '').toLowerCase().includes('buy');
        return `
          <tr>
            <td class="num">${Utils.formatDateShort(d.transactionDate || d.date)}</td>
            <td class="text-col">${d.reportingName || d.insiderName || '—'}</td>
            <td class="text-col">${d.typeOfOwner || d.title || '—'}</td>
            <td><span class="${isBuy ? 'positive' : 'negative'}" style="font-weight:700;font-size:var(--text-xs)">${isBuy ? '▲ Buy' : '▼ Sell'}</span></td>
            <td class="num">${d.securitiesTransacted != null ? Utils.fmtInt(d.securitiesTransacted) : '—'}</td>
            <td class="num">${d.securitiesTransacted && d.price ? Utils.fmtCurrency(d.securitiesTransacted * d.price) : '—'}</td>
            <td class="num">${d.securitiesOwned != null ? Utils.fmtInt(d.securitiesOwned) : '—'}</td>
          </tr>`;
      }).join('');

      el.innerHTML = `
        ${alertHTML}
        <div class="data-table-wrap" style="max-height:400px;overflow-y:auto">
          <table class="data-table">
            <thead>
              <tr>
                <th>Date</th><th>Insider</th><th>Title</th>
                <th>Type</th><th>Shares</th><th>Value</th><th>Remaining</th>
              </tr>
            </thead>
            <tbody>${rowsHTML}</tbody>
          </table>
        </div>`;

    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load insider transactions', () => loadInsiderTransactions(ticker));
    }
  }

  // ---- Institutional Holders ----
  async function loadInstitutionalHolders(ticker) {
    const el = document.getElementById('institutions-section');
    if (!el) return;
    el.innerHTML = Utils.skeletonRows(5);

    try {
      const data = await API.getInstitutionalHolders(ticker);
      if (!data.length) {
        el.innerHTML = '<div class="faint" style="font-size:var(--text-xs)">Institutional holder data not available.</div>';
        return;
      }

      el.innerHTML = `
        <div class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr><th>#</th><th>Holder</th><th>Shares</th><th>% Ownership</th><th>Change</th><th>Value</th></tr>
            </thead>
            <tbody>
              ${data.slice(0, 20).map((h, i) => {
                const change = h.change || h.changeInShares || 0;
                const chgDir = change > 0 ? 'up' : change < 0 ? 'down' : 'flat';
                return `
                  <tr>
                    <td class="num faint">${i + 1}</td>
                    <td class="text-col">${h.holder || h.institutionName || '—'}</td>
                    <td class="num">${Utils.fmtBigNum(h.shares || h.position || 0)}</td>
                    <td class="num">${h.sharesPercent != null ? Utils.fmtPct(h.sharesPercent * 100) : h.ownership ? Utils.fmtPct(parseFloat(h.ownership)) : '—'}</td>
                    <td><span class="holder-change ${chgDir}">${change > 0 ? '▲' : change < 0 ? '▼' : '●'} ${Utils.fmtBigNum(Math.abs(change))}</span></td>
                    <td class="num">${h.value ? Utils.fmtCurrency(h.value) : '—'}</td>
                  </tr>`;
              }).join('')}
            </tbody>
          </table>
        </div>`;

    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load institutional holders');
    }
  }

  // ---- Mutual Fund Holders ----
  async function loadMutualFundHolders(ticker) {
    const el = document.getElementById('funds-section');
    if (!el) return;
    el.innerHTML = Utils.skeletonRows(5);

    try {
      const data = await API.getMutualFundHolders(ticker);
      if (!data.length) {
        el.innerHTML = '<div class="faint" style="font-size:var(--text-xs)">Mutual fund holder data not available.</div>';
        return;
      }

      el.innerHTML = `
        <div class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr><th>#</th><th>Fund Name</th><th>Shares</th><th>% Ownership</th><th>Change</th></tr>
            </thead>
            <tbody>
              ${data.slice(0, 20).map((h, i) => {
                const change = h.change || h.changeInShares || 0;
                const chgDir = change > 0 ? 'up' : change < 0 ? 'down' : 'flat';
                return `
                  <tr>
                    <td class="num faint">${i + 1}</td>
                    <td class="text-col">${h.holder || h.fundName || '—'}</td>
                    <td class="num">${Utils.fmtBigNum(h.shares || 0)}</td>
                    <td class="num">${h.sharesPercent != null ? Utils.fmtPct(h.sharesPercent * 100) : '—'}</td>
                    <td><span class="holder-change ${chgDir}">${change > 0 ? '▲' : change < 0 ? '▼' : '●'} ${Utils.fmtBigNum(Math.abs(change))}</span></td>
                  </tr>`;
              }).join('')}
            </tbody>
          </table>
        </div>`;

    } catch {
      el.innerHTML = Utils.errorHTML('Failed to load mutual fund holders');
    }
  }

  // ---- Render ----
  function render(ticker) {
    _ticker = ticker;

    const panel = document.getElementById('tab-management');
    if (!panel) return;

    panel.innerHTML = `
      <!-- Executive Officers -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Executive <span class="section-title-accent">Officers</span></div>
          <span class="section-meta">FMP · Total comp & stock performance since joining</span>
        </div>
        <div id="execs-section"><div class="skeleton" style="height:180px;border-radius:var(--radius-lg)"></div></div>
      </div>

      <!-- Board of Directors -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Board of <span class="section-title-accent">Directors</span></div>
          <span class="section-meta">SEC EDGAR DEF 14A</span>
        </div>
        <div id="board-section"><div class="skeleton" style="height:60px;border-radius:var(--radius-md)"></div></div>
      </div>

      <!-- Insider Transactions -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Insider <span class="section-title-accent">Transactions</span></div>
          <span class="section-meta">Form 4 filings · Cluster alert on 3+ in 30 days</span>
        </div>
        <div id="insider-section">${Utils.skeletonRows(5)}</div>
      </div>

      <!-- Institutional Holders -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Institutional <span class="section-title-accent">Holders</span></div>
          <span class="section-meta">Top 20</span>
        </div>
        <div id="institutions-section">${Utils.skeletonRows(5)}</div>
      </div>

      <!-- Mutual Fund Holders -->
      <div class="section-card" style="margin-bottom:var(--space-8)">
        <div class="section-card-header">
          <div class="section-title">Mutual Fund <span class="section-title-accent">Holders</span></div>
          <span class="section-meta">Top 20</span>
        </div>
        <div id="funds-section">${Utils.skeletonRows(5)}</div>
      </div>
    `;

    loadExecs(ticker);
    setTimeout(() => loadBoardOfDirectors(ticker), 300);
    setTimeout(() => loadInsiderTransactions(ticker), 500);
    setTimeout(() => loadInstitutionalHolders(ticker), 700);
    setTimeout(() => loadMutualFundHolders(ticker), 900);
  }

  return { render };
})();
