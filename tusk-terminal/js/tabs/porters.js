/* ============================================================
   TUSK TERMINAL — tabs/porters.js
   Tab 4: Porter's Five Forces
   ============================================================ */

'use strict';

const PortersTab = (() => {

  let _ticker = '';

  const FORCES = [
    { key: 'newEntrants',   label: "Threat of New Entrants",      icon: '⚡' },
    { key: 'supplierPower', label: "Bargaining Power of Suppliers", icon: '🔗' },
    { key: 'buyerPower',    label: "Bargaining Power of Buyers",    icon: '🛒' },
    { key: 'substitutes',   label: "Threat of Substitutes",         icon: '🔄' },
    { key: 'rivalry',       label: "Competitive Rivalry",           icon: '⚔️' }
  ];

  // ---- Rules-based scoring (no LLM) ----
  function rulesBasedScores(profile, hhi, peerCount, grossMargin, debtEquity) {
    // Each scored 1-3 (Low/Medium/High threat)
    const sector = (profile?.sector || '').toLowerCase();
    const industry = (profile?.industry || '').toLowerCase();

    const isCapex = ['materials', 'utilities', 'energy', 'chemical', 'industrial', 'semiconductor'].some(s =>
      sector.includes(s) || industry.includes(s)
    );
    const isRegulated = ['bank', 'insurance', 'pharma', 'biotech', 'healthcare', 'utility'].some(s =>
      sector.includes(s) || industry.includes(s)
    );
    const isSoftware = ['software', 'tech', 'internet', 'saas'].some(s =>
      sector.includes(s) || industry.includes(s)
    );

    return {
      newEntrants:   isCapex || isRegulated ? 1 : isSoftware ? 3 : 2,
      supplierPower: grossMargin < 0.20 ? 3 : grossMargin < 0.40 ? 2 : 1,
      buyerPower:    isSoftware ? 2 : isCapex ? 1 : 2,
      substitutes:   isSoftware ? 3 : isCapex ? 1 : 2,
      rivalry:       hhi > 2500 ? 1 : hhi > 1500 ? 2 : 3
    };
  }

  function scoreLabel(score) {
    return score <= 1 ? 'Low' : score <= 2 ? 'Medium' : 'High';
  }

  // ---- Static qualitative summaries (rules-based) ----
  function rulesBasedSummaries(ticker, profile, scores) {
    const company = profile?.companyName || ticker;
    const sector  = profile?.sector || 'this sector';
    const industry = profile?.industry || 'this industry';

    return {
      newEntrants: `${company} operates in ${industry}, a segment characterized by ${scores.newEntrants === 1 ? 'high capital intensity, regulatory barriers, or established brand loyalty that significantly limits new entrant viability. Incumbent advantages in scale, technology, and customer relationships create durable moats.' : scores.newEntrants === 2 ? 'moderate entry barriers. While capital requirements and regulatory complexity provide some protection, disruption risk from well-funded startups or adjacent-market players is non-trivial.' : 'low entry barriers. The software-based or asset-light nature of operations enables rapid competitive entry. Network effects and switching costs are the primary moat mechanisms.'}`,

      supplierPower: `Supplier dynamics for ${company} appear ${scores.supplierPower === 1 ? 'favorable. Gross margins above 40% suggest the company maintains pricing power over its input costs, indicating either commodity-based inputs with multiple suppliers or strong long-term contracts that insulate against cost inflation.' : scores.supplierPower === 2 ? 'balanced. Moderate gross margins indicate some exposure to input cost volatility. The company likely has some ability to pass through cost increases but is not immune to supplier concentration risk.' : 'challenging. Thin gross margins suggest significant supplier leverage, potentially indicating dependence on specialized inputs, commodity price exposure, or limited ability to diversify supply relationships.'}`,

      buyerPower: `Buyer concentration and switching costs ${scores.buyerPower === 1 ? 'appear limited in this analysis. Capital-intensive industries often sell to industrial buyers under long-term contracts, reducing churn risk and providing revenue visibility. High switching costs reinforce customer retention.' : scores.buyerPower === 2 ? 'present moderate risk. Buyers have access to alternatives and may exert pricing pressure, particularly in a cost-cutting environment. Differentiated product offerings are the key defense.' : 'create meaningful risk. Enterprise software or consumer-facing businesses can face significant buyer bargaining power, particularly when switching costs are low or when buyers consolidate.'}`,

      substitutes: `The threat of substitute products or services is ${scores.substitutes === 1 ? 'low given the specialized nature of what ' + company + ' produces. Physical infrastructure, regulatory approvals, or application-specific performance requirements make direct substitution difficult on a short-to-medium term horizon.' : scores.substitutes === 2 ? 'moderate. While direct substitutes are limited today, technology disruption or changing customer preferences could enable alternative solutions over a 3-5 year horizon. Management\'s R&D trajectory is key.' : 'elevated. Rapid innovation cycles in this segment mean that today\'s product can be replaced by a better-performing or lower-cost alternative. Continuous R&D investment is essential to maintain relevance.'}`,

      rivalry: `Competitive intensity in ${company}'s market appears ${scores.rivalry === 1 ? 'low. Market concentration (HHI) suggests oligopolistic dynamics with limited price-based competition. Rational industry pricing, high switching costs, or differentiated product positions enable participants to earn above-average returns.' : scores.rivalry === 2 ? 'moderate. The industry contains enough competitors to create pricing pressure in commoditized product lines, but differentiated segments may allow for superior margins. Geographic or application-specific specialization can reduce head-to-head competition.' : 'high. A fragmented competitive landscape with many participants creates significant pricing pressure. Share gains typically come at the expense of margins. Operational efficiency and product differentiation are critical survival factors.'}`
    };
  }

  // ---- LLM-powered analysis ----
  async function llmAnalysis(ticker, profile, description) {
    const prompt = `Analyze Porter's Five Forces for ${profile?.companyName || ticker} (${ticker}).

Company: ${profile?.companyName}
Sector: ${profile?.sector}
Industry: ${profile?.industry}
Description: ${description?.slice(0, 800) || 'Not available'}

For each of the 5 forces, provide:
1. A rating: LOW, MEDIUM, or HIGH threat
2. A 3-5 sentence company-specific qualitative summary

Format your response as JSON:
{
  "newEntrants":   { "rating": "LOW|MEDIUM|HIGH", "summary": "..." },
  "supplierPower": { "rating": "LOW|MEDIUM|HIGH", "summary": "..." },
  "buyerPower":    { "rating": "LOW|MEDIUM|HIGH", "summary": "..." },
  "substitutes":   { "rating": "LOW|MEDIUM|HIGH", "summary": "..." },
  "rivalry":       { "rating": "LOW|MEDIUM|HIGH", "summary": "..." }
}`;

    const result = await API.llmAnalyze(prompt, 'You are an expert equity analyst. Return only valid JSON, no markdown.');
    const cleaned = result.replace(/```json\n?|```\n?/g, '').trim();
    return JSON.parse(cleaned);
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
        <span id="llm-indicator" class="faint" style="font-size:var(--text-xs)"></span>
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
          ${FORCES.map(f => `
            <div class="force-card" id="force-${f.key}">
              <div class="force-card-header">
                <span class="force-name">${f.icon} ${f.label}</span>
                <div class="skeleton" style="height:20px;width:60px;border-radius:var(--radius-full)"></div>
              </div>
              <div class="skeleton skeleton-text"></div>
              <div class="skeleton skeleton-text short"></div>
            </div>`).join('')}
        </div>

      </div>
    `;

    // Load data
    try {
      const [profileData, metricsData] = await Promise.allSettled([
        API.getProfile(ticker),
        API.getKeyMetrics(ticker)
      ]);

      const profile     = profileData.value || {};
      const metrics     = (metricsData.value || [])[0] || {};
      const grossMargin = metrics.grossProfitMargin || 0;
      const debtEquity  = metrics.debtToEquity || 1;

      // HHI proxy: use peer market caps
      let hhi = 1800; // default moderate
      let peerCount = 5;
      try {
        const peers = await API.getStockPeers(ticker);
        peerCount = peers.length;
        const allTickers = [ticker, ...peers.slice(0, 5)];
        const profiles = await Promise.allSettled(allTickers.map(t => API.getProfile(t)));
        const mktCaps  = profiles.map(p => p.value?.mktCap || p.value?.marketCap || 0).filter(v => v > 0);
        if (mktCaps.length > 1) hhi = Utils.calcHHI(mktCaps);
      } catch {}

      let scores, summaries;
      let isLLM = false;

      if (API.hasLLM()) {
        try {
          document.getElementById('llm-indicator').textContent = 'Generating AI analysis…';
          const llmResult = await llmAnalysis(ticker, profile, profile.description);
          scores = {};
          summaries = {};
          FORCES.forEach(f => {
            const r = llmResult[f.key] || {};
            scores[f.key]    = r.rating === 'HIGH' ? 3 : r.rating === 'MEDIUM' ? 2 : 1;
            summaries[f.key] = r.summary || '';
          });
          isLLM = true;
          document.getElementById('llm-indicator').innerHTML = '<span class="ai-badge">✦ AI-generated</span>';
        } catch {
          // Fallback to rules-based
          scores    = rulesBasedScores(profile, hhi, peerCount, grossMargin, debtEquity);
          summaries = rulesBasedSummaries(ticker, profile, scores);
          document.getElementById('llm-indicator').textContent = 'Rules-based (LLM call failed)';
        }
      } else {
        scores    = rulesBasedScores(profile, hhi, peerCount, grossMargin, debtEquity);
        summaries = rulesBasedSummaries(ticker, profile, scores);
        document.getElementById('llm-indicator').innerHTML = '<span class="faint">Rules-based · Add LLM key for AI analysis</span>';
      }

      // Render radar
      Charts.renderPorterRadar('porter-radar', scores);

      // Render force cards
      FORCES.forEach(f => {
        const card = document.getElementById(`force-${f.key}`);
        if (!card) return;
        const score = scores[f.key] || 2;
        card.innerHTML = `
          <div class="force-card-header">
            <span class="force-name">${f.icon} ${f.label}</span>
            ${Utils.forceRatingHTML(score)}
          </div>
          <p class="force-summary">${summaries[f.key] || ''}</p>
          ${isLLM ? '<div class="ai-badge" style="align-self:flex-start">✦ AI-generated</div>' : ''}`;
      });

    } catch (err) {
      const cards = document.getElementById('porter-force-cards');
      if (cards) cards.innerHTML = Utils.errorHTML('Failed to load Porter\'s analysis', () => render(ticker));
    }
  }

  return { render };
})();
