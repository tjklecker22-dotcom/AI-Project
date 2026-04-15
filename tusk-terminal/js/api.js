/* ============================================================
   TUSK TERMINAL — api.js
   All API calls go to the Flask backend (yfinance + Gemini).
   Module-level thought signature accumulator for session-aware
   analysis chain across tabs.
   ============================================================ */

'use strict';

const API = (() => {

  const RAILWAY_URL = 'https://tusk-api-production.up.railway.app';
  const _PORT_TOKEN = '__PORT_5001__';
  const API_BASE = _PORT_TOKEN.startsWith('__') ? RAILWAY_URL : _PORT_TOKEN;

  // ---- Thought signature accumulator ----
  let _thoughtSignature = {};

  // ---- Grounding toggle (default OFF for free tier) ----
  let _useGrounding = false;

  function setUseGrounding(val) { _useGrounding = !!val; }
  function getUseGrounding() { return _useGrounding; }

  function resetThoughtSignature() {
    _thoughtSignature = {};
  }

  function getThoughtSignature() {
    return { ..._thoughtSignature };
  }

  // ---- Gemini API key (server-side via env var) ----
  let _apiKey = '';

  function getApiKey() {
    return _apiKey;
  }

  function setApiKey(key) {
    _apiKey = key;
  }

  function hasApiKey() {
    return !!_apiKey;
  }

  // ---- Core request helper ----
  async function apiPost(endpoint, ticker, extraParams = {}) {
    const response = await fetch(`${API_BASE}${endpoint}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Gemini-Key': getApiKey(),
      },
      body: JSON.stringify({
        ticker: ticker,
        thought_signature: _thoughtSignature,
        use_grounding: _useGrounding,
        ...extraParams
      })
    });

    if (!response.ok) {
      const err = await response.json().catch(() => ({ error: 'Request failed' }));
      throw new Error(err.error || `HTTP ${response.status}`);
    }

    const data = await response.json();

    // Accumulate thought signature from response
    if (data.thought_signature_update) {
      _thoughtSignature = {
        ..._thoughtSignature,
        ...data.thought_signature_update,
        ticker: ticker
      };
    }

    return data;
  }

  async function apiGet(url) {
    const response = await fetch(url);
    if (!response.ok) {
      const err = await response.json().catch(() => ({ error: 'Request failed' }));
      throw new Error(err.error || `HTTP ${response.status}`);
    }
    return response.json();
  }

  // ---- Tab API calls ----

  async function fetchOverview(ticker) {
    return apiPost('/overview', ticker);
  }

  async function fetchChart(ticker, period = '1y') {
    return apiGet(`${API_BASE}/chart?ticker=${encodeURIComponent(ticker)}&period=${encodeURIComponent(period)}`);
  }

  async function fetchCompetition(ticker) {
    return apiPost('/competition', ticker);
  }

  async function fetchPorters(ticker) {
    return apiPost('/porters', ticker);
  }

  async function fetchMacro(ticker) {
    return apiPost('/macro', ticker);
  }

  async function fetchManagement(ticker) {
    return apiPost('/management', ticker);
  }

  async function validateKeys() {
    try {
      const response = await fetch(`${API_BASE}/validate-keys`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      });
      return response.json();
    } catch {
      return { status: 'error' };
    }
  }

  async function healthCheck() {
    try {
      const response = await fetch(`${API_BASE}/health`);
      return response.json();
    } catch {
      return { status: 'error' };
    }
  }

  return {
    resetThoughtSignature,
    getThoughtSignature,
    setUseGrounding,
    getUseGrounding,
    getApiKey,
    setApiKey,
    hasApiKey,
    fetchOverview,
    fetchChart,
    fetchCompetition,
    fetchPorters,
    fetchMacro,
    fetchManagement,
    validateKeys,
    healthCheck,
    API_BASE,
  };
})();
