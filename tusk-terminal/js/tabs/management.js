/* ============================================================
   TUSK TERMINAL — tabs/management.js
   Tab 3: Management — yfinance holders/insiders + Gemini analysis
   ============================================================ */

'use strict';

const ManagementTab = (() => {

  let _ticker = '';

  function renderGrounding(grounding) {
    if (!grounding || !grounding.sources || !grounding.sources.length) return '';
    return `
      <details class="grounding-section" style="margin-top:var(--space-3)">
        <summary style="font-size:var(--text-xs);color:var(--color-primary);cursor:pointer">
          Grounding Sources (${grounding.sources.length})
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

    const panel = document.getElementById('tab-management');
    if (!panel) return;

    panel.innerHTML = `
      <!-- AI Management Assessment -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Management <span class="section-title-accent">Assessment</span></div>
          <span id="mgmt-ai-badge" class="section-meta"></span>
        </div>
        <div id="mgmt-assessment-section"><div class="skeleton" style="height:200px;border-radius:var(--radius-lg)"></div></div>
      </div>

      <!-- Executive Officers -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Executive <span class="section-title-accent">Officers</span></div>
          <span class="section-meta">Yahoo Finance</span>
        </div>
        <div id="execs-section"><div class="skeleton" style="height:180px;border-radius:var(--radius-lg)"></div></div>
      </div>

      <!-- Insider Transactions -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Insider <span class="section-title-accent">Transactions</span></div>
          <span class="section-meta">Recent filings</span>
        </div>
        <div id="insider-section">${Utils.skeletonRows(5)}</div>
      </div>

      <!-- Institutional Holders -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Institutional <span class="section-title-accent">Holders</span></div>
          <span class="section-meta">Top holders</span>
        </div>
        <div id="institutions-section">${Utils.skeletonRows(5)}</div>
      </div>

      <!-- Mutual Fund Holders -->
      <div class="section-card" style="margin-bottom:var(--space-8)">
        <div class="section-card-header">
          <div class="section-title">Mutual Fund <span class="section-title-accent">Holders</span></div>
          <span class="section-meta">Top holders</span>
        </div>
        <div id="funds-section">${Utils.skeletonRows(5)}</div>
      </div>
    `;

    try {
      const resp = await API.fetchManagement(ticker);
      const q = resp.quantitative || {};
      const analysis = resp.analysis || {};
      const grounding = resp.grounding || {};

      const badgeEl = document.getElementById('mgmt-ai-badge');
      if (badgeEl) badgeEl.innerHTML = '<span class="ai-badge">AI-grounded</span>';

      // AI Management Assessment
      const assessEl = document.getElementById('mgmt-assessment-section');
      if (assessEl) {
        assessEl.innerHTML = `
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-4)">
            <div>
              <div class="kpi-label">Management Quality</div>
              <p style="font-size:var(--text-xs);color:var(--color-text-muted);line-height:1.6">${analysis.mgmt_quality || '—'}</p>
            </div>
            <div>
              <div class="kpi-label">Capital Allocation</div>
              <p style="font-size:var(--text-xs);color:var(--color-text-muted);line-height:1.6">${analysis.capital_allocation || '—'}</p>
            </div>
          </div>
          <div style="margin-top:var(--space-3)">
            <div class="kpi-label">Insider Signal</div>
            <p style="font-size:var(--text-xs);color:var(--color-text-muted);line-height:1.6">${analysis.insider_signal || '—'}</p>
          </div>
          ${(analysis.governance_flags || []).length ? `
            <div style="margin-top:var(--space-3)">
              <div class="kpi-label">Governance Flags</div>
              <ul style="font-size:var(--text-xs);color:var(--color-text-muted);padding-left:var(--space-4);line-height:1.8">
                ${analysis.governance_flags.map(f => `<li>${f}</li>`).join('')}
              </ul>
            </div>` : ''}
          ${(analysis.key_exec_changes || []).length ? `
            <div style="margin-top:var(--space-3)">
              <div class="kpi-label">Recent Executive Changes</div>
              <ul style="font-size:var(--text-xs);color:var(--color-text-muted);padding-left:var(--space-4);line-height:1.8">
                ${analysis.key_exec_changes.map(c => `<li>${c}</li>`).join('')}
              </ul>
            </div>` : ''}
          ${renderGrounding(grounding)}`;
      }

      // Executive Officers
      const execsEl = document.getElementById('execs-section');
      if (execsEl) {
        const officers = q.officers || [];
        if (officers.length) {
          execsEl.innerHTML = `
            <div class="data-table-wrap">
              <table class="data-table">
                <thead>
                  <tr><th>Name</th><th>Title</th><th>Total Comp.</th><th>Age</th></tr>
                </thead>
                <tbody>
                  ${officers.map(o => `
                    <tr>
                      <td class="text-col">${o.name || '—'}</td>
                      <td class="text-col">${o.title || '—'}</td>
                      <td class="num">${o.pay || '—'}</td>
                      <td class="num">${o.age || '—'}</td>
                    </tr>`).join('')}
                </tbody>
              </table>
            </div>`;
        } else {
          execsEl.innerHTML = `
            <div style="padding:var(--space-4);font-size:var(--text-xs);color:var(--color-text-faint)">
              Executive officer data not available for ${ticker}.
            </div>`;
        }
      }

      // Insider Transactions
      const insiderEl = document.getElementById('insider-section');
      if (insiderEl) {
        const insiders = q.insiders || [];
        if (insiders.length) {
          // Detect buy/sell clusters
          const buys = insiders.filter(d => (d.transaction || '').toLowerCase().includes('purchase') || (d.transaction || '').toLowerCase().includes('buy'));
          const sells = insiders.filter(d => (d.transaction || '').toLowerCase().includes('sale') || (d.transaction || '').toLowerCase().includes('sell'));
          let alertHTML = '';
          if (buys.length >= 3) alertHTML = `<div class="insider-alert buy-cluster" style="padding:var(--space-2);margin-bottom:var(--space-2);font-size:var(--text-xs);border-radius:var(--radius-md);background:var(--color-positive-bg)">Insider Cluster: ${buys.length} insiders bought recently</div>`;
          else if (sells.length >= 3) alertHTML = `<div class="insider-alert sell-cluster" style="padding:var(--space-2);margin-bottom:var(--space-2);font-size:var(--text-xs);border-radius:var(--radius-md);background:var(--color-negative-bg)">Insider Cluster: ${sells.length} insiders sold recently</div>`;

          insiderEl.innerHTML = `
            ${alertHTML}
            <div class="data-table-wrap" style="max-height:400px;overflow-y:auto">
              <table class="data-table">
                <thead>
                  <tr><th>Date</th><th>Insider</th><th>Relation</th><th>Type</th><th>Shares</th><th>Value</th></tr>
                </thead>
                <tbody>
                  ${insiders.map(d => {
                    const isBuy = (d.transaction || '').toLowerCase().includes('purchase') || (d.transaction || '').toLowerCase().includes('buy');
                    return `
                      <tr>
                        <td class="num">${Utils.formatDateShort(d.date)}</td>
                        <td class="text-col">${d.name || '—'}</td>
                        <td class="text-col">${d.relation || '—'}</td>
                        <td><span class="${isBuy ? 'positive' : 'negative'}" style="font-weight:700;font-size:var(--text-xs)">${isBuy ? '▲ Buy' : '▼ Sell'}</span></td>
                        <td class="num">${d.shares != null ? Math.abs(d.shares).toLocaleString() : '—'}</td>
                        <td class="num">${d.value || '—'}</td>
                      </tr>`;
                  }).join('')}
                </tbody>
              </table>
            </div>`;
        } else {
          insiderEl.innerHTML = '<div class="faint" style="font-size:var(--text-xs)">No recent insider transactions available.</div>';
        }
      }

      // Institutional Holders
      const instEl = document.getElementById('institutions-section');
      if (instEl) {
        const institutions = q.institutions || [];
        if (institutions.length) {
          instEl.innerHTML = `
            <div class="data-table-wrap">
              <table class="data-table">
                <thead>
                  <tr><th>#</th><th>Holder</th><th>Shares</th><th>% Held</th><th>Value</th></tr>
                </thead>
                <tbody>
                  ${institutions.map((h, i) => `
                    <tr>
                      <td class="num faint">${i + 1}</td>
                      <td class="text-col">${h.holder || '—'}</td>
                      <td class="num">${h.shares || '—'}</td>
                      <td class="num">${h.pctHeld != null ? h.pctHeld.toFixed(1) + '%' : '—'}</td>
                      <td class="num">${h.value || '—'}</td>
                    </tr>`).join('')}
                </tbody>
              </table>
            </div>`;
        } else {
          instEl.innerHTML = '<div class="faint" style="font-size:var(--text-xs)">Institutional holder data not available.</div>';
        }
      }

      // Mutual Fund Holders
      const fundsEl = document.getElementById('funds-section');
      if (fundsEl) {
        const funds = q.mutualFunds || [];
        if (funds.length) {
          fundsEl.innerHTML = `
            <div class="data-table-wrap">
              <table class="data-table">
                <thead>
                  <tr><th>#</th><th>Fund Name</th><th>Shares</th><th>% Held</th><th>Value</th></tr>
                </thead>
                <tbody>
                  ${funds.map((h, i) => `
                    <tr>
                      <td class="num faint">${i + 1}</td>
                      <td class="text-col">${h.holder || '—'}</td>
                      <td class="num">${h.shares || '—'}</td>
                      <td class="num">${h.pctHeld != null ? h.pctHeld.toFixed(1) + '%' : '—'}</td>
                      <td class="num">${h.value || '—'}</td>
                    </tr>`).join('')}
                </tbody>
              </table>
            </div>`;
        } else {
          fundsEl.innerHTML = '<div class="faint" style="font-size:var(--text-xs)">Mutual fund holder data not available.</div>';
        }
      }

    } catch (err) {
      panel.innerHTML = Utils.errorHTML('Failed to load management data: ' + err.message, () => render(ticker));
    }
  }

  return { render };
})();
