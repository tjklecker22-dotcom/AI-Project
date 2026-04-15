/* ============================================================
   TUSK TERMINAL — app.js
   Main app controller, routing, state management
   Rewired for yfinance + Gemini backend (no FMP keys needed)
   ============================================================ */

'use strict';

const App = (() => {

  // ---- State ----
  const state = {
    ticker:      '',
    tab:         'overview',
    loadedTabs:  new Set(),
    priceInterval: null,
    headerCache: {}    // cache overview quantitative for header
  };

  const TABS = [
    { id: 'overview',    label: 'Overview',    module: OverviewTab },
    { id: 'competition', label: 'Competition', module: CompetitionTab },
    { id: 'management',  label: 'Management',  module: ManagementTab },
    { id: 'porters',     label: "Porter's",    module: PortersTab },
    { id: 'macro',       label: 'Macro',       module: MacroTab }
  ];

  // ---- DOM refs ----
  const $ = id => document.getElementById(id);

  // ---- Init ----
  function init() {
    Charts.applyDefaults();
    bindSidebar();
    bindRouting();
    bindGroundingToggle();
    updateMarketStatus();
    setInterval(updateMarketStatus, 60000);

    // Check hash on load
    const route = Utils.getHashRoute();
    if (route.ticker) {
      const tickerInput = $('ticker-input');
      if (tickerInput) tickerInput.value = route.ticker;
    }

    // Run a quick health check on the API
    API.healthCheck().then(result => {
      const statusEl = $('api-status');
      if (statusEl) {
        if (result.status === 'ok') {
          statusEl.textContent = 'API Connected';
          statusEl.className = 'api-status connected';
        } else {
          statusEl.textContent = 'API Offline';
          statusEl.className = 'api-status offline';
        }
      }
    });
  }

  // ---- Sidebar ----
  function bindSidebar() {
    const diveInBtn = $('dive-in-btn');
    if (diveInBtn) diveInBtn.addEventListener('click', handleDiveIn);

    const tickerInput = $('ticker-input');
    if (tickerInput) {
      tickerInput.addEventListener('keydown', e => {
        if (e.key === 'Enter') handleDiveIn();
      });
    }

    // API Keys toggle (kept for any optional key UI)
    const keysToggle = $('keys-toggle');
    const keysBody   = $('keys-body');
    if (keysToggle && keysBody) {
      keysToggle.addEventListener('click', () => {
        keysBody.classList.toggle('collapsed');
        keysToggle.querySelector('.toggle-arrow').textContent =
          keysBody.classList.contains('collapsed') ? '▶' : '▼';
      });
    }

    // Mobile sidebar toggle
    const mobileToggle = $('mobile-sidebar-toggle');
    const sidebar = $('sidebar');
    if (mobileToggle && sidebar) {
      mobileToggle.addEventListener('click', () => sidebar.classList.toggle('open'));
      document.addEventListener('click', e => {
        if (sidebar.classList.contains('open') &&
            !sidebar.contains(e.target) &&
            e.target !== mobileToggle) {
          sidebar.classList.remove('open');
        }
      });
    }

    // Refresh All
    const refreshBtn = $('refresh-all');
    if (refreshBtn) refreshBtn.addEventListener('click', () => {
      if (state.ticker) {
        state.loadedTabs.clear();
        delete state.headerCache[state.ticker];
        switchTab(state.tab, true);
      }
    });
  }

  // ---- Grounding Toggle ----
  function bindGroundingToggle() {
    const toggle = $('grounding-toggle');
    const label  = $('grounding-label');
    if (!toggle) return;

    // Default OFF
    toggle.checked = false;
    API.setUseGrounding(false);

    toggle.addEventListener('change', () => {
      const on = toggle.checked;
      API.setUseGrounding(on);
      if (label) label.textContent = on ? 'ON' : 'OFF';
    });
  }

  // ---- Dive In ----
  function handleDiveIn() {
    const tickerInput = $('ticker-input');
    const ticker = (tickerInput?.value || '').trim().toUpperCase();

    if (!ticker) {
      tickerInput?.focus();
      tickerInput?.classList.add('error');
      setTimeout(() => tickerInput?.classList.remove('error'), 600);
      return;
    }

    // Reset thought signature for new ticker
    API.resetThoughtSignature();

    loadDashboard(ticker);
  }


  // ---- Dashboard ----
  function loadDashboard(ticker) {
    if (!ticker) return;

    state.ticker = ticker;
    state.loadedTabs = new Set();
    state.tab = 'overview';

    // Show dashboard state
    const hero = $('hero');
    const dashMain = $('dash-main');
    if (hero) hero.style.display = 'none';
    if (dashMain) dashMain.style.display = 'flex';

    // Update header with skeleton
    updateHeaderSkeleton(ticker);

    // Set hash
    Utils.setHashRoute(ticker, state.tab);

    // Activate first tab — overview tab render will populate header data too
    switchTab('overview', true);
  }

  function updateHeaderSkeleton(ticker) {
    const tickerEl = $('header-ticker');
    const nameEl   = $('header-name');
    const priceEl  = $('header-price');

    if (tickerEl) tickerEl.textContent = ticker;
    if (nameEl) nameEl.innerHTML = '<span class="skeleton" style="height:12px;width:140px;display:inline-block"></span>';
    if (priceEl) priceEl.textContent = '—';
  }

  // Called by overview tab after it gets data, or on its own
  function updateHeaderFromOverview(q) {
    if (!q) return;
    state.headerCache[q.ticker || state.ticker] = q;

    const nameEl   = $('header-name');
    const priceEl  = $('header-price');
    const changeEl = $('header-change');

    if (nameEl) nameEl.textContent = q.name || state.ticker;
    if (priceEl) priceEl.textContent = q.price ? Utils.fmtPrice(q.price) : '—';

    if (changeEl && q.priceChange != null) {
      const isPositive = q.priceChange >= 0;
      changeEl.className = `header-change ${isPositive ? 'positive' : 'negative'}`;
      changeEl.textContent = `${isPositive ? '+' : ''}${q.priceChange.toFixed(2)}%`;
    }
  }

  // ---- Tab Routing ----
  function bindRouting() {
    window.addEventListener('hashchange', () => {
      const route = Utils.getHashRoute();
      if (route.ticker && route.ticker !== state.ticker) {
        const tickerInput = $('ticker-input');
        if (tickerInput) tickerInput.value = route.ticker;
        API.resetThoughtSignature();
        loadDashboard(route.ticker);
      } else if (route.tab && route.tab !== state.tab) {
        switchTab(route.tab);
      }
    });

    // Tab bar clicks
    document.querySelectorAll('.tab-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const tab = btn.dataset.tab;
        if (tab) switchTab(tab);
      });
    });
  }

  function switchTab(tabId, force = false) {
    const validTab = TABS.find(t => t.id === tabId) ? tabId : 'overview';
    state.tab = validTab;

    // Update tab bar
    document.querySelectorAll('.tab-btn').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.tab === validTab);
    });

    // Show panel
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    const panel = $(`tab-${validTab}`);
    if (panel) panel.classList.add('active');

    // Load if not already loaded
    if (force || !state.loadedTabs.has(validTab)) {
      const tabModule = TABS.find(t => t.id === validTab)?.module;
      if (tabModule && state.ticker) {
        tabModule.render(state.ticker);
        state.loadedTabs.add(validTab);
      }
    }

    // Update hash
    if (state.ticker) Utils.setHashRoute(state.ticker, validTab);
  }

  function loadTicker(ticker) {
    const tickerInput = $('ticker-input');
    if (tickerInput) tickerInput.value = ticker;
    API.resetThoughtSignature();
    loadDashboard(ticker);
  }

  // ---- Market Status ----
  function updateMarketStatus() {
    const el = $('market-status');
    if (!el) return;
    const isOpen = Utils.isMarketHours();
    el.className = `market-status ${isOpen ? 'open' : 'closed'}`;
    el.textContent = isOpen ? 'Market Open' : 'Market Closed';
  }

  // ---- Export PDF (per-tab) ----
  function exportTabPDF() {
    if (!state.ticker) return;
    window.print();
  }

  // ---- Copy KPI Summary ----
  async function copyKPISummary() {
    const ticker = state.ticker;
    if (!ticker) return;

    const kpis = {};
    document.querySelectorAll('.kpi-card').forEach(card => {
      const label = card.querySelector('.kpi-label')?.textContent;
      const value = card.querySelector('.kpi-value')?.textContent;
      if (label && value) kpis[label] = value;
    });

    const text = Utils.buildKPISummary(ticker, kpis);
    const ok = await Utils.copyToClipboard(text);

    const btn = $('copy-kpi-btn');
    if (btn) {
      btn.textContent = ok ? '✓ Copied' : '✗ Failed';
      setTimeout(() => { btn.textContent = 'Copy KPIs'; }, 2000);
    }
  }

  return { init, loadTicker, exportTabPDF, copyKPISummary, updateHeaderFromOverview };
})();

// Boot
document.addEventListener('DOMContentLoaded', App.init);
