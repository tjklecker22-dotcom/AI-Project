/* ============================================================
   TUSK TERMINAL — tabs/porters.js
   Tab 4: Porter's Five Forces — Gemini structured + grounding
   ============================================================ */

'use strict';

const PortersTab = (() => {

  let _ticker = '';

  const FORCE_LABELS = {
    'Competitive Rivalry':           { icon: '⚔️', key: 'rivalry' },
    'Bargaining Power of Suppliers': { icon: '🔗', key: 'supplierPower' },
    'Bargaining Power of Buyers':    { icon: '🛒', key: 'buyerPower' },
    'Threat of Substitutes':         { icon: '🔄', key: 'substitutes' },
    'Threat of New Entrants':        { icon: '⚡', key: 'newEntrants' },
  };

  function ratingToScore(rating) {
    const r = (rating || '').toLowerCase();
    if (r === 'high') return 3;
    if (r === 'medium') return 2;
    return 1;
  }

  function ratingBadge(rating) {
    const r = (rating || '').toLowerCase();
    const cls = r === 'high' ? 'negative' : r === 'medium' ? 'warning' : 'positive';
    const label = r.charAt(0).toUpperCase() + r.slice(1);
    return `<span class="force-rating ${cls}" style="font-size:var(--text-xs);padding:2px 8px;border-radius:var(--radius-full);font-weight:600">${label}</span>`;
  }

  // ---- Render ----
  async function render(ticker) {
    _ticker = ticker;

    const panel = document.getElementById('tab-porters');
    if (!panel) return;

    panel.innerHTML = `
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:var(--space-5)">
        <h2 style="font-size:var(--text-sm);font-weight:700;letter-spacing:0.1em;text-transform:uppercase;color:var(--color-text-muted)">
          Porter's <span style="color:var(--color-primary)">Five Forces</span>
        </h2>
        <span id="llm-indicator" class="faint" style="font-size:var(--text-xs)">Loading AI analysis…</span>
      </div>

      <div class="porter-layout">
        <!-- Radar Chart -->
        <div class="porter-radar-wrap">
          <div class="section-title" style="margin-bottom:var(--space-3)">Threat <span class="section-title-accent">Radar</span></div>
          <canvas id="porter-radar" width="280" height="280"></canvas>
          <div style="display:flex;flex-direction:column;gap:var(--space-1);width:100%;padding-top:var(--space-2)">
            <div style="display:flex;gap:var(--space-3);font-size:var(--text-xs);justify-content:center">
              <span style="color:var(--color-positive)">● Low</span>
              <span style="color:var(--color-warning)">● Medium</span>
              <span style="color:var(--color-negative)">● High</span>
            </div>
          </div>
        </div>

        <!-- Force Cards -->
        <div class="porter-cards" id="porter-force-cards">
          ${Array(5).fill(0).map(() => `
            <div class="force-card">
              <div class="skeleton" style="height:120px;border-radius:var(--radius-md)"></div>
            </div>`).join('')}
        </div>
      </div>

      <!-- Supplementary Analysis -->
      <div class="section-card" style="margin-top:var(--space-5)">
        <div class="section-card-header">
          <div class="section-title">Industry <span class="section-title-accent">Assessment</span></div>
        </div>
        <div id="porters-supplementary">${Utils.skeletonText(3)}</div>
      </div>

      <!-- Grounding Sources -->
      <div id="porters-grounding" style="margin-bottom:var(--space-8)"></div>
    `;

    try {
      const resp = await API.fetchPorters(ticker);
      const analysis = resp.analysis || {};
      const grounding = resp.grounding || {};

      const indicator = document.getElementById('llm-indicator');
      if (indicator) indicator.innerHTML = '<span class="ai-badge">AI-grounded</span>';

      // Build scores for radar chart
      const forces = analysis.porter_forces || [];
      const scores = {
        newEntrants: 2,
        supplierPower: 2,
        buyerPower: 2,
        substitutes: 2,
        rivalry: 2,
      };

      forces.forEach(f => {
        const name = f.force || '';
        // Match force name to key
        const match = Object.entries(FORCE_LABELS).find(([label]) =>
          name.toLowerCase().includes(label.toLowerCase().split(' ')[0]) ||
          label.toLowerCase().includes(name.toLowerCase().split(' ')[0])
        );
        if (match) {
          scores[match[1].key] = ratingToScore(f.rating);
        }
      });

      // Render radar
      if (typeof Charts !== 'undefined' && Charts.renderPorterRadar) {
        Charts.renderPorterRadar('porter-radar', scores);
      }

      // Render force cards
      const cardsEl = document.getElementById('porter-force-cards');
      if (cardsEl) {
        cardsEl.innerHTML = forces.map(f => {
          const name = f.force || 'Unknown Force';
          const matchEntry = Object.entries(FORCE_LABELS).find(([label]) =>
            name.toLowerCase().includes(label.toLowerCase().split(' ')[0]) ||
            label.toLowerCase().includes(name.toLowerCase().split(' ')[0])
          );
          const icon = matchEntry ? matchEntry[1].icon : '●';

          return `
            <div class="force-card">
              <div class="force-card-header">
                <span class="force-name">${icon} ${name}</span>
                ${ratingBadge(f.rating)}
              </div>
              <p class="force-summary">${f.rationale || ''}</p>
              ${f.sources && f.sources.length ? `
                <div style="font-size:10px;color:var(--color-text-faint);margin-top:var(--space-2)">
                  Sources: ${f.sources.join(', ')}
                </div>` : ''}
              <div class="ai-badge" style="align-self:flex-start;margin-top:var(--space-2)">AI-grounded</div>
            </div>`;
        }).join('');
      }

      // Supplementary analysis
      const suppEl = document.getElementById('porters-supplementary');
      if (suppEl) {
        suppEl.innerHTML = `
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:var(--space-4)">
            <div>
              <div class="kpi-label">Supplier Dependencies</div>
              <ul style="font-size:var(--text-xs);color:var(--color-text-muted);padding-left:var(--space-4);line-height:1.8">
                ${(analysis.supplier_dependencies || []).map(d => `<li>${d}</li>`).join('')}
              </ul>
            </div>
            <div>
              <div class="kpi-label">Switching Costs</div>
              <p style="font-size:var(--text-xs);color:var(--color-text-muted);line-height:1.6">${analysis.switching_costs || '—'}</p>
            </div>
          </div>
          <div style="margin-top:var(--space-3)">
            <div class="kpi-label">Overall Industry Attractiveness</div>
            <p style="font-size:var(--text-xs);color:var(--color-text-muted);line-height:1.6">${analysis.overall_industry_attractiveness || '—'}</p>
          </div>`;
      }

      // Grounding
      const groundEl = document.getElementById('porters-grounding');
      if (groundEl) {
        groundEl.innerHTML = renderGrounding(grounding);
      }

    } catch (err) {
      const cards = document.getElementById('porter-force-cards');
      if (cards) cards.innerHTML = Utils.errorHTML("Failed to load Porter's analysis: " + err.message, () => render(ticker));
    }
  }

  function renderGrounding(grounding) {
    if (!grounding || !grounding.sources || !grounding.sources.length) return '';
    return `
      <div class="section-card" style="margin-top:var(--space-3)">
        <details>
          <summary style="font-size:var(--text-xs);color:var(--color-primary);cursor:pointer;padding:var(--space-2)">
            Grounding Sources (${grounding.sources.length})
          </summary>
          <div style="padding:var(--space-2);font-size:var(--text-xs)">
            ${grounding.sources.map(s => `
              <div style="padding:2px 0"><a href="${s.uri}" target="_blank" rel="noopener" style="color:var(--color-text-muted)">${s.title || s.uri}</a></div>
            `).join('')}
          </div>
        </details>
      </div>`;
  }

  return { render };
})();
