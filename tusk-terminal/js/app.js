/* ============================================================
   TUSK TERMINAL — app.js
   Main app controller, routing, state management
   ============================================================ */

'use strict';

const App = (() => {

  // ---- State ----
  const state = {
    ticker:      '',
    tab:         'overview',
    watchlist:   [],
    keysSet:     false,
    loadedTabs:  new Set(),
    priceInterval: null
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
    renderWatchlist();
    updateMarketStatus();
    setInterval(updateMarketStatus, 60000);

    // Check hash on load
    const route = Utils.getHashRoute();
    if (route.ticker) {
      // Restore from URL
      const tickerInput = $('ticker-input');
      if (tickerInput) tickerInput.value = route.ticker;
    }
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

    // API Keys toggle
    const keysToggle = $('keys-toggle');
    const keysBody   = $('keys-body');
    if (keysToggle && keysBody) {
      keysToggle.addEventListener('click', () => {
        keysBody.classList.toggle('collapsed');
        keysToggle.querySelector('.toggle-arrow').textContent =
          keysBody.classList.contains('collapsed') ? '▶' : '▼';
      });
    }

    // Reset keys
    const resetKeys = $('reset-keys');
    if (resetKeys) resetKeys.addEventListener('click', showKeyFields);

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
        switchTab(state.tab, true);
      }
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

    // Validate FMP key
    const fmpKey = $('key-fmp')?.value?.trim();
    if (!state.keysSet && !fmpKey) {
      $('keys-body')?.classList.remove('collapsed');
      $('key-fmp')?.focus();
      showKeyError('FMP API key is required');
      return;
    }

    if (!state.keysSet) {
      const fredKey  = $('key-fred')?.value?.trim();
      const newsKey  = $('key-news')?.value?.trim();
      const llmKey   = $('key-llm')?.value?.trim();
      const gcsKey   = $('key-gcs')?.value?.trim();
      const gcsCX    = $('key-gcs-cx')?.value?.trim();
      API.setKeys({ fmp: fmpKey, fred: fredKey, news: newsKey, llm: llmKey, gcs: gcsKey, gcsCX });
      state.keysSet = true;
      showKeysConfigured();
    }

    loadDashboard(ticker);
  }

  function showKeyError(msg) {
    const el = $('key-error');
    if (el) { el.textContent = msg; el.style.display = 'block'; }
    setTimeout(() => { if (el) el.style.display = 'none'; }, 3000);
  }

  function showKeysConfigured() {
    const keysBody = $('keys-body');
    const configured = $('keys-configured');
    if (keysBody) { keysBody.style.display = 'none'; keysBody.classList.add('collapsed'); }
    if (configured) configured.style.display = 'flex';
    // Also hide the toggle chevron
    const toggle = $('keys-toggle');
    if (toggle) toggle.style.opacity = '0.4';
  }

  function showKeyFields() {
    const keysBody = $('keys-body');
    const configured = $('keys-configured');
    if (keysBody) { keysBody.style.display = 'flex'; keysBody.classList.remove('collapsed'); }
    if (configured) configured.style.display = 'none';
    const toggle = $('keys-toggle');
    if (toggle) toggle.style.opacity = '1';
    state.keysSet = false;
  }

  // ---- Dashboard ----
  function loadDashboard(ticker) {
    if (!ticker) return;

    // Add to watchlist
    if (!state.watchlist.includes(ticker)) {
      state.watchlist.unshift(ticker);
      if (state.watchlist.length > 10) state.watchlist.pop();
      renderWatchlist();
    }

    state.ticker = ticker;
    state.loadedTabs = new Set();
    state.tab = 'overview';

    // Show dashboard state
    const hero = $('hero');
    const dashMain = $('dash-main');
    if (hero) hero.style.display = 'none';
    if (dashMain) dashMain.style.display = 'flex';

    // Update header
    updateHeaderSkeleton(ticker);

    // Load header data
    loadHeaderData(ticker);

    // Set hash
    Utils.setHashRoute(ticker, state.tab);

    // Activate first tab
    switchTab('overview', true);

    // Start price refresh
    startPriceRefresh(ticker);

    // Update watchlist UI
    renderWatchlist();
  }

  function updateHeaderSkeleton(ticker) {
    const tickerEl = $('header-ticker');
    const nameEl   = $('header-name');
    const priceEl  = $('header-price');

    if (tickerEl) tickerEl.textContent = ticker;
    if (nameEl) nameEl.innerHTML = '<span class="skeleton" style="height:12px;width:140px;display:inline-block"></span>';
    if (priceEl) priceEl.textContent = '—';
  }

  async function loadHeaderData(ticker) {
    try {
      const [profile, quote] = await Promise.allSettled([
        API.getProfile(ticker),
        API.getQuote(ticker)
      ]);

      const p = profile.value || {};
      const q = quote.value   || {};

      const nameEl   = $('header-name');
      const priceEl  = $('header-price');
      const changeEl = $('header-change');

      if (nameEl) nameEl.textContent = p.companyName || p.name || ticker;
      if (priceEl) priceEl.textContent = Utils.fmtPrice(q.price || p.price);

      const change    = q.change    || p.changes || 0;
      const changePct = q.changesPercentage || (p.changesPercentage) || 0;
      const sign = change >= 0 ? '+' : '';

      if (changeEl) {
        changeEl.className = `header-change ${change >= 0 ? 'positive' : 'negative'}`;
        changeEl.textContent = `${sign}${change.toFixed(2)} (${sign}${changePct.toFixed(2)}%)`;
      }

      // Today's sparkline: use intraday or just 5-day
      try {
        const to   = new Date().toISOString().slice(0, 10);
        const from = new Date(Date.now() - 5 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);
        const hist = await API.getPriceHistory(ticker, from, to);
        const prices = hist.map(d => d.close || d.adjClose).filter(Boolean);
        if (prices.length > 1) Charts.renderSparkline('header-sparkline', prices);
      } catch {}

    } catch {}
  }

  // ---- Price Auto-Refresh ----
  function startPriceRefresh(ticker) {
    if (state.priceInterval) clearInterval(state.priceInterval);
    state.priceInterval = setInterval(async () => {
      if (!Utils.isMarketHours()) return;
      try {
        const quote = await API.getQuote(ticker);
        if (!quote) return;
        const priceEl = $('header-price');
        const oldPrice = parseFloat(priceEl?.textContent.replace(/[$,]/g, '')) || 0;
        const newPrice = quote.price || 0;

        if (priceEl && newPrice) {
          priceEl.textContent = Utils.fmtPrice(newPrice);
          priceEl.classList.remove('flash-up', 'flash-down');
          void priceEl.offsetWidth; // reflow
          priceEl.classList.add(newPrice > oldPrice ? 'flash-up' : 'flash-down');
          setTimeout(() => priceEl.classList.remove('flash-up', 'flash-down'), 800);
        }
      } catch {}
    }, 60000);
  }

  // ---- Tab Routing ----
  function bindRouting() {
    window.addEventListener('hashchange', () => {
      const route = Utils.getHashRoute();
      if (route.ticker && route.ticker !== state.ticker) {
        const tickerInput = $('ticker-input');
        if (tickerInput) tickerInput.value = route.ticker;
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

  // ---- Watchlist ----
  function renderWatchlist() {
    const el = $('watchlist-items');
    if (!el) return;

    if (!state.watchlist.length) {
      el.innerHTML = '<div class="faint" style="font-size:var(--text-xs);padding:var(--space-2)">Search a ticker to get started</div>';
      return;
    }

    el.innerHTML = state.watchlist.map(t => `
      <div class="watchlist-item ${t === state.ticker ? 'active' : ''}" onclick="App.loadTicker('${t}')">
        <span>${t}</span>
        <button class="watchlist-item-remove" onclick="event.stopPropagation();App.removeFromWatchlist('${t}')" title="Remove">×</button>
      </div>`).join('');
  }

  function loadTicker(ticker) {
    const tickerInput = $('ticker-input');
    if (tickerInput) tickerInput.value = ticker;
    loadDashboard(ticker);
  }

  function removeFromWatchlist(ticker) {
    state.watchlist = state.watchlist.filter(t => t !== ticker);
    renderWatchlist();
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

  return { init, loadTicker, removeFromWatchlist, exportTabPDF, copyKPISummary };
})();

// Boot
document.addEventListener('DOMContentLoaded', App.init);
