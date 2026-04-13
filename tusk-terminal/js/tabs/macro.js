/* ============================================================
   TUSK TERMINAL — tabs/macro.js
   Tab 5: Macro — Gemini structured analysis + Google Search
   grounding for cyclical drivers, secular trends, growth estimates
   ============================================================ */

'use strict';

const MacroTab = (() => {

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

    const panel = document.getElementById('tab-macro');
    if (!panel) return;

    panel.innerHTML = `
      <!-- Industry Tag -->
      <div style="margin-bottom:var(--space-5);display:flex;gap:var(--space-2);align-items:center">
        <span class="section-title">Macro <span class="section-title-accent">Dashboard</span></span>
        <span id="industry-tag" class="hhi-badge moderate" style="font-size:11px">Loading…</span>
        <span id="macro-ai-badge" style="margin-left:auto"></span>
      </div>

      <div class="macro-panels">

        <!-- Panel A: Cyclical Drivers -->
        <div>
          <div class="section-title" style="margin-bottom:var(--space-4)">
            Panel A — <span class="section-title-accent">Cyclical Drivers</span>
          </div>
          <div id="cyclical-panel">
            ${Array(4).fill(0).map(() => `<div class="macro-indicator"><div class="skeleton" style="height:100px;border-radius:var(--radius-md)"></div></div>`).join('')}
          </div>
        </div>

        <!-- Panel B: Secular Trends -->
        <div>
          <div class="section-title" style="margin-bottom:var(--space-4)">
            Panel B — <span class="section-title-accent">Secular Trends</span>
          </div>
          <div id="secular-panel">
            ${Array(3).fill(0).map(() => `<div class="secular-trend"><div class="skeleton" style="height:80px;border-radius:var(--radius-md)"></div></div>`).join('')}
          </div>
        </div>

      </div>

      <!-- Growth Estimates -->
      <div class="section-card" style="margin-top:var(--space-6)">
        <div class="section-card-header">
          <div class="section-title">Growth <span class="section-title-accent">Estimates</span></div>
          <span class="section-meta">Segment-level CAGR from research firms</span>
        </div>
        <div id="growth-estimates-panel"><div class="skeleton" style="height:120px;border-radius:var(--radius-md)"></div></div>
      </div>

      <!-- Regulatory Environment -->
      <div class="section-card">
        <div class="section-card-header">
          <div class="section-title">Regulatory <span class="section-title-accent">Environment</span></div>
        </div>
        <div id="regulatory-panel">${Utils.skeletonText(2)}</div>
      </div>

      <!-- Research Sources -->
      <div class="section-card" style="margin-bottom:var(--space-8)">
        <div class="section-card-header">
          <div class="section-title">Research <span class="section-title-accent">Sources</span></div>
        </div>
        <div id="research-sources-panel">${Utils.skeletonRows(3)}</div>
      </div>
    `;

    try {
      const resp = await API.fetchMacro(ticker);
      const q = resp.quantitative || {};
      const analysis = resp.analysis || {};
      const grounding = resp.grounding || {};

      // Industry tag
      const tag = document.getElementById('industry-tag');
      if (tag) tag.textContent = q.industry || q.sector || 'Unknown Industry';

      const badgeEl = document.getElementById('macro-ai-badge');
      if (badgeEl) badgeEl.innerHTML = '<span class="ai-badge">AI-grounded</span>';

      // Panel A: Cyclical Drivers
      const cycEl = document.getElementById('cyclical-panel');
      if (cycEl) {
        const drivers = analysis.cyclical_drivers || [];
        if (drivers.length) {
          cycEl.innerHTML = drivers.map(d => `
            <div class="macro-indicator">
              <div class="macro-indicator-header">
                <span class="macro-indicator-name">${d.indicator}</span>
              </div>
              <div style="font-size:var(--text-xs);color:var(--color-text-muted);line-height:1.6;margin-top:var(--space-1)">
                <strong>Signal:</strong> ${d.current_signal}
              </div>
              <div style="font-size:var(--text-xs);color:var(--color-text-faint);line-height:1.6;margin-top:var(--space-1)">
                <strong>Relevance:</strong> ${d.relevance}
              </div>
            </div>`).join('');
        } else {
          cycEl.innerHTML = '<div class="faint" style="font-size:var(--text-xs)">No cyclical driver data available</div>';
        }
      }

      // Panel B: Secular Trends
      const secEl = document.getElementById('secular-panel');
      if (secEl) {
        const trends = analysis.secular_trends || [];
        if (trends.length) {
          secEl.innerHTML = trends.map(t => `
            <div class="secular-trend">
              <div class="secular-trend-body" style="font-size:var(--text-xs);color:var(--color-text-muted);line-height:1.6">◆ ${t}</div>
            </div>`).join('');
        } else {
          secEl.innerHTML = '<div class="faint" style="font-size:var(--text-xs)">No secular trend data available</div>';
        }
      }

      // Growth Estimates
      const growthEl = document.getElementById('growth-estimates-panel');
      if (growthEl) {
        const estimates = analysis.growth_estimates || [];
        if (estimates.length) {
          growthEl.innerHTML = `
            <div class="data-table-wrap">
              <table class="data-table">
                <thead>
                  <tr><th>Segment</th><th>CAGR</th><th>Source</th></tr>
                </thead>
                <tbody>
                  ${estimates.map(e => `
                    <tr>
                      <td class="text-col">${e.segment}</td>
                      <td class="num positive">${e.cagr}</td>
                      <td class="text-col" style="font-size:10px">${e.source}</td>
                    </tr>`).join('')}
                </tbody>
              </table>
            </div>`;
        } else {
          growthEl.innerHTML = '<div class="faint" style="font-size:var(--text-xs)">No growth estimate data available</div>';
        }
      }

      // Regulatory Environment
      const regEl = document.getElementById('regulatory-panel');
      if (regEl) {
        regEl.innerHTML = `<p style="font-size:var(--text-xs);color:var(--color-text-muted);line-height:1.6">${analysis.regulatory_environment || 'No regulatory data available.'}</p>`;
      }

      // Research Sources
      const srcEl = document.getElementById('research-sources-panel');
      if (srcEl) {
        const sources = analysis.research_sources || [];
        if (sources.length) {
          srcEl.innerHTML = sources.map(s => `
            <div style="padding:var(--space-1) 0;font-size:var(--text-xs);color:var(--color-text-muted)">● ${s}</div>
          `).join('') + renderGrounding(grounding);
        } else {
          srcEl.innerHTML = '<div class="faint" style="font-size:var(--text-xs)">No research sources found</div>' + renderGrounding(grounding);
        }
      }

    } catch (err) {
      panel.innerHTML = Utils.errorHTML('Failed to load macro data: ' + err.message, () => render(ticker));
    }
  }

  return { render };
})();
