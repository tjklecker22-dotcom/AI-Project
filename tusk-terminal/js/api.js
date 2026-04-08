/* ============================================================
   TUSK TERMINAL — api.js
   All API fetch functions with rate limiting & queuing
   Keys stored in module-scoped variables only (never persisted)
   ============================================================ */

'use strict';

const API = (() => {

  // ---- Key store (in-memory only) ----
  let _fmpKey    = '';
  let _fredKey   = '';
  let _newsKey   = '';
  let _llmKey    = '';
  let _llmType   = 'openai'; // 'openai' | 'gemini'
  let _gcsKey    = '';       // Google Cloud Storage / Custom Search JSON API key
  let _gcsCX     = '';       // Google Custom Search Engine ID

  function setKeys({ fmp, fred, news, llm, gcs, gcsCX }) {
    _fmpKey  = fmp  || '';
    _fredKey = fred || '';
    _newsKey = news || '';
    _gcsKey  = gcs  || '';
    _gcsCX   = gcsCX || '';
    // llm key may be prefixed: "openai:sk-..." or "gemini:AIza..."
    if (llm && llm.startsWith('gemini:')) {
      _llmKey  = llm.slice(7);
      _llmType = 'gemini';
    } else {
      _llmKey  = llm || '';
      _llmType = 'openai';
    }
  }

  function hasLLM()  { return !!_llmKey; }
  function hasFred() { return !!_fredKey; }
  function hasNews() { return !!_newsKey; }
  function hasGCS()  { return !!_gcsKey && !!_gcsCX; }

  // ---- Request Queue with Exponential Backoff ----

  const CONCURRENCY = 4;
  let _active = 0;
  const _queue = [];

  function enqueue(fn) {
    return new Promise((resolve, reject) => {
      _queue.push({ fn, resolve, reject });
      _flush();
    });
  }

  function _flush() {
    while (_active < CONCURRENCY && _queue.length > 0) {
      const { fn, resolve, reject } = _queue.shift();
      _active++;
      fn()
        .then(resolve)
        .catch(reject)
        .finally(() => { _active--; _flush(); });
    }
  }

  async function fetchWithRetry(url, opts = {}, maxRetries = 3) {
    let delay = 500;
    for (let attempt = 0; attempt <= maxRetries; attempt++) {
      try {
        const res = await fetch(url, opts);
        if (res.status === 429) {
          if (attempt < maxRetries) { await sleep(delay); delay *= 2; continue; }
          throw new Error('Rate limit exceeded');
        }
        if (!res.ok) throw new Error(`HTTP ${res.status}: ${res.statusText}`);
        return await res.json();
      } catch (err) {
        if (attempt === maxRetries) throw err;
        await sleep(delay);
        delay *= 2;
      }
    }
  }

  // For HTML/text responses (used in macro scraping)
  async function fetchText(url, opts = {}) {
    const res = await fetch(url, opts);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.text();
  }

  const sleep = ms => new Promise(r => setTimeout(r, ms));

  // ---- FMP Base ----
  // Try /stable first, fall back to /v3 for endpoints not yet on stable
  const FMP_STABLE = 'https://financialmodelingprep.com/stable';
  const FMP_V3     = 'https://financialmodelingprep.com/api/v3';
  const FMP_V4     = 'https://financialmodelingprep.com/api/v4';

  async function fmp(path, params = {}, base = FMP_STABLE) {
    if (!_fmpKey) throw new Error('FMP API key not configured');
    const url = new URL(`${base}${path}`);
    url.searchParams.set('apikey', _fmpKey);
    Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));
    return enqueue(() => fetchWithRetry(url.toString()));
  }

  // Try stable, fall back to v3 silently
  async function fmpAny(path, params = {}) {
    try {
      const r = await fmp(path, params, FMP_STABLE);
      if (r && !(Array.isArray(r) && r.length === 0)) return r;
    } catch {}
    return fmp(path, params, FMP_V3);
  }

  // ---- Core Data ----

  async function getProfile(symbol) {
    // Try /stable/profile first, then v3
    let data;
    try { data = await fmp('/profile', { symbol }, FMP_STABLE); } catch {}
    if (!data || (Array.isArray(data) && !data.length)) {
      data = await fmp('/profile/' + symbol, {}, FMP_V3);
    }
    return Array.isArray(data) ? data[0] : data;
  }

  async function getKeyMetrics(symbol, period = 'annual') {
    let data;
    try { data = await fmp('/key-metrics', { symbol, period, limit: 5 }, FMP_STABLE); } catch {}
    if (!data || !data.length) {
      data = await fmp('/key-metrics/' + symbol, { period, limit: 5 }, FMP_V3);
    }
    return Array.isArray(data) ? data : [];
  }

  async function getFinancialRatios(symbol, period = 'annual') {
    let data;
    try { data = await fmp('/financial-ratios', { symbol, period, limit: 5 }, FMP_STABLE); } catch {}
    if (!data || !data.length) {
      data = await fmp('/ratios/' + symbol, { period, limit: 5 }, FMP_V3);
    }
    return Array.isArray(data) ? data : [];
  }

  async function getIncomeStatement(symbol, period = 'annual', limit = 5) {
    let data;
    try { data = await fmp('/income-statement', { symbol, period, limit }, FMP_STABLE); } catch {}
    if (!data || !data.length) {
      data = await fmp('/income-statement/' + symbol, { period, limit }, FMP_V3);
    }
    return Array.isArray(data) ? data : [];
  }

  async function getBalanceSheet(symbol, period = 'annual', limit = 5) {
    let data;
    try { data = await fmp('/balance-sheet-statement', { symbol, period, limit }, FMP_STABLE); } catch {}
    if (!data || !data.length) {
      data = await fmp('/balance-sheet-statement/' + symbol, { period, limit }, FMP_V3);
    }
    return Array.isArray(data) ? data : [];
  }

  async function getCashFlow(symbol, period = 'annual', limit = 5) {
    let data;
    try { data = await fmp('/cash-flow-statement', { symbol, period, limit }, FMP_STABLE); } catch {}
    if (!data || !data.length) {
      data = await fmp('/cash-flow-statement/' + symbol, { period, limit }, FMP_V3);
    }
    return Array.isArray(data) ? data : [];
  }

  async function getIncomeStatementGrowth(symbol) {
    let data;
    try { data = await fmp('/income-statement-growth', { symbol, limit: 5 }, FMP_STABLE); } catch {}
    if (!data || !data.length) {
      data = await fmp('/income-statement-growth/' + symbol, { limit: 5 }, FMP_V3);
    }
    return Array.isArray(data) ? data : [];
  }

  async function getEarningsSurprises(symbol) {
    let data;
    try { data = await fmp('/earnings-surprises', { symbol }, FMP_STABLE); } catch {}
    if (!data || !data.length) {
      data = await fmp('/earnings-surprises/' + symbol, {}, FMP_V3);
    }
    return Array.isArray(data) ? data : [];
  }

  async function getAnalystEstimates(symbol) {
    let data;
    // /stable endpoint
    try { data = await fmp('/analyst-estimates', { symbol }, FMP_STABLE); } catch {}
    if (!data || !data.length) {
      try { data = await fmp('/analyst-estimates/' + symbol, {}, FMP_V3); } catch {}
    }
    return Array.isArray(data) ? data : [];
  }

  // Analyst price targets — dedicated FMP v4 endpoint
  async function getAnalystPriceTarget(symbol) {
    try {
      const data = await fmp('/price-target', { symbol }, FMP_V4);
      return Array.isArray(data) ? data : [];
    } catch { return []; }
  }

  // Price target summary/consensus
  async function getAnalystPriceTargetSummary(symbol) {
    try {
      const data = await fmp('/price-target-summary', { symbol }, FMP_V4);
      return Array.isArray(data) ? data[0] : (data || null);
    } catch { return null; }
  }

  async function getUpgradesDowngrades(symbol, limit = 20) {
    let data;
    try { data = await fmp('/upgrades-downgrades', { symbol, limit }, FMP_STABLE); } catch {}
    if (!data || !data.length) {
      try { data = await fmp('/upgrades-downgrades', { symbol, limit }, FMP_V4); } catch {}
    }
    return Array.isArray(data) ? data : [];
  }

  // ---- Competition / Peers ----
  async function getStockPeers(symbol) {
    // 1) FMP /stable/stock-peers
    try {
      const data = await fmp('/stock-peers', { symbol }, FMP_STABLE);
      if (Array.isArray(data) && data.length > 0) {
        const peers = data[0]?.peersList || data[0]?.peers || [];
        if (peers.length > 0) return peers;
      }
    } catch {}

    // 2) FMP v4 stock-peers
    try {
      const data = await fmp('/stock_peers', { symbol }, FMP_V4);
      if (Array.isArray(data) && data.length > 0) {
        const peers = data[0]?.peersList || data[0]?.peers || [];
        if (peers.length > 0) return peers;
      }
    } catch {}

    // 3) Derive peers from same SIC sector via EDGAR
    try {
      const profile = await getProfile(symbol);
      const sic = profile?.sic || profile?.sicCode;
      if (sic) {
        const resp = await enqueue(() => fetchWithRetry(
          `https://efts.sec.gov/LATEST/search-index?q=%22${encodeURIComponent(profile.companyName || symbol)}%22&forms=10-K&hits.hits.total.value=true`,
          { headers: EDGAR_HEADERS }
        ));
      }
    } catch {}

    // 4) Use sector + industry from FMP to search for similar companies
    try {
      const profile = await getProfile(symbol);
      const sector  = profile?.sector || '';
      const industry = profile?.industry || '';
      if (sector) {
        const data = await fmp('/stock-screener', {
          sector: sector.replace(/ /g, '%20'),
          marketCapMoreThan: 1000000000,
          limit: 20
        }, FMP_V3);
        if (Array.isArray(data) && data.length > 0) {
          return data
            .map(d => d.symbol)
            .filter(s => s && s !== symbol)
            .slice(0, 8);
        }
      }
    } catch {}

    return [];
  }

  // ---- Key Executives — multi-source ----
  async function getKeyExecutives(symbol) {
    // Source 1: FMP /stable
    let execs = [];
    try {
      const data = await fmp('/key-executives', { symbol }, FMP_STABLE);
      if (Array.isArray(data) && data.length) execs = data;
    } catch {}

    // Source 2: FMP v3 fallback
    if (!execs.length) {
      try {
        const data = await fmp('/key-executives/' + symbol, {}, FMP_V3);
        if (Array.isArray(data) && data.length) execs = data;
      } catch {}
    }

    // Source 3: Enrich with SEC EDGAR DEF 14A structured data
    // (We return what we have — DEF 14A enrichment is done in management.js)
    return execs;
  }

  async function getInsiderTrading(symbol, limit = 50) {
    let data;
    try { data = await fmp('/insider-trading', { symbol, limit }, FMP_STABLE); } catch {}
    if (!data || !data.length) {
      try { data = await fmp('/insider-trading', { symbol, limit }, FMP_V4); } catch {}
    }
    return Array.isArray(data) ? data : [];
  }

  async function getInstitutionalHolders(symbol) {
    let data;
    try { data = await fmp('/institutional-holder', { symbol }, FMP_STABLE); } catch {}
    if (!data || !data.length) {
      try { data = await fmp('/institutional-holder/' + symbol, {}, FMP_V3); } catch {}
    }
    return Array.isArray(data) ? data : [];
  }

  async function getMutualFundHolders(symbol) {
    let data;
    try { data = await fmp('/mutual-fund-holder', { symbol }, FMP_STABLE); } catch {}
    if (!data || !data.length) {
      try { data = await fmp('/mutual-fund-holder/' + symbol, {}, FMP_V3); } catch {}
    }
    return Array.isArray(data) ? data : [];
  }

  // ---- News — multi-source ----
  async function getStockNews(symbol, limit = 10) {
    const articles = [];

    // 1) FMP stock news
    try {
      const data = await fmp('/stock_news', { tickers: symbol, limit }, FMP_STABLE);
      if (Array.isArray(data) && data.length) articles.push(...data);
    } catch {}

    // 2) FMP v3 fallback
    if (!articles.length) {
      try {
        const data = await fmp('/stock_news', { tickers: symbol, limit }, FMP_V3);
        if (Array.isArray(data)) articles.push(...data);
      } catch {}
    }

    // 3) NewsAPI.org if key provided
    if (!articles.length && _newsKey) {
      try {
        const url = `https://newsapi.org/v2/everything?q=${encodeURIComponent(symbol)}&sortBy=publishedAt&pageSize=${limit}&apiKey=${_newsKey}`;
        const data = await enqueue(() => fetchWithRetry(url));
        if (data?.articles?.length) {
          articles.push(...data.articles.map(a => ({
            title: a.title,
            url: a.url,
            text: a.description,
            site: a.source?.name,
            publishedDate: a.publishedAt
          })));
        }
      } catch {}
    }

    // 4) Google News RSS (no key needed) via allorigins proxy
    if (!articles.length) {
      try {
        const rssUrl = `https://news.google.com/rss/search?q=${encodeURIComponent(symbol + ' stock')}&hl=en-US&gl=US&ceid=US:en`;
        const proxyUrl = `https://api.allorigins.win/get?url=${encodeURIComponent(rssUrl)}`;
        const resp = await enqueue(() => fetchWithRetry(proxyUrl));
        const xml = resp?.contents || '';
        const parser = new DOMParser();
        const doc = parser.parseFromString(xml, 'text/xml');
        const items = doc.querySelectorAll('item');
        items.forEach(item => {
          const title = item.querySelector('title')?.textContent;
          const link  = item.querySelector('link')?.textContent;
          const pubDate = item.querySelector('pubDate')?.textContent;
          if (title && link) {
            articles.push({ title, url: link, site: 'Google News', publishedDate: pubDate });
          }
        });
      } catch {}
    }

    return articles.slice(0, limit);
  }

  // ---- Revenue Segmentation — enhanced ----
  async function getRevenueSegmentation(symbol) {
    const result = { product: [], geo: [] };

    // FMP v4 product segmentation
    try {
      const data = await fmp('/revenue-product-segmentation', { symbol, datatype: 'annual' }, FMP_V4);
      if (data && (Array.isArray(data) ? data.length : Object.keys(data).length)) {
        result.product = Array.isArray(data) ? data : [data];
      }
    } catch {}

    // FMP stable fallback
    if (!result.product.length) {
      try {
        const data = await fmp('/revenue-product-segmentation', { symbol }, FMP_STABLE);
        if (Array.isArray(data) && data.length) result.product = data;
      } catch {}
    }

    // Geographic segmentation
    try {
      const data = await fmp('/revenue-geographic-segmentation', { symbol, datatype: 'annual' }, FMP_V4);
      if (data && (Array.isArray(data) ? data.length : Object.keys(data).length)) {
        result.geo = Array.isArray(data) ? data : [data];
      }
    } catch {}

    if (!result.geo.length) {
      try {
        const data = await fmp('/revenue-geographic-segmentation', { symbol }, FMP_STABLE);
        if (Array.isArray(data) && data.length) result.geo = data;
      } catch {}
    }

    return result;
  }

  async function getEarningCalendar(symbol) {
    try {
      let data;
      try { data = await fmp('/earning_calendar', { symbol }, FMP_STABLE); } catch {}
      if (!data || !data.length) {
        data = await fmp('/earning_calendar', { symbol }, FMP_V3);
      }
      return Array.isArray(data) ? data : [];
    } catch { return []; }
  }

  // ---- Price History ----
  async function getPriceHistory(symbol, from, to) {
    const params = { symbol };
    if (from) params.from = from;
    if (to)   params.to   = to;

    let data;
    try {
      data = await fmp('/historical-price-eod/full', params, FMP_STABLE);
    } catch {}

    if (!data?.historical?.length) {
      try {
        data = await fmp('/historical-price-full/' + symbol, { from, to }, FMP_V3);
      } catch {}
    }

    return (data?.historical || []).reverse();
  }

  async function getQuote(symbol) {
    let data;
    try { data = await fmp('/quote', { symbol }, FMP_STABLE); } catch {}
    if (!data || (Array.isArray(data) && !data.length)) {
      data = await fmp('/quote/' + symbol, {}, FMP_V3);
    }
    return Array.isArray(data) ? data[0] : data;
  }

  // Short interest from FMP v4
  async function getShortFloat(symbol) {
    try {
      const data = await fmp('/short-float', { symbol }, FMP_V4);
      return Array.isArray(data) ? data[0] : (data || null);
    } catch { return null; }
  }

  // ---- FRED ----
  async function getFredSeries(seriesId, limit = 60) {
    if (!_fredKey) throw new Error('FRED API key not configured');
    const url = new URL('https://api.stlouisfed.org/fred/series/observations');
    url.searchParams.set('series_id', seriesId);
    url.searchParams.set('api_key', _fredKey);
    url.searchParams.set('file_type', 'json');
    url.searchParams.set('sort_order', 'desc');
    url.searchParams.set('limit', limit);
    const data = await enqueue(() => fetchWithRetry(url.toString()));
    return (data?.observations || []).reverse().map(o => ({
      date: o.date,
      value: parseFloat(o.value)
    })).filter(o => !isNaN(o.value));
  }

  // ---- SEC EDGAR ----
  const EDGAR_HEADERS = { 'User-Agent': 'TuskTerminal research@narwhalcapital.com' };

  async function getEdgarSubmissions(cik) {
    const padded = String(cik).padStart(10, '0');
    return enqueue(() => fetchWithRetry(
      `https://data.sec.gov/submissions/CIK${padded}.json`,
      { headers: EDGAR_HEADERS }
    ));
  }

  async function getEdgarXBRL(cik) {
    const padded = String(cik).padStart(10, '0');
    return enqueue(() => fetchWithRetry(
      `https://data.sec.gov/api/xbrl/companyfacts/CIK${padded}.json`,
      { headers: EDGAR_HEADERS }
    ));
  }

  async function getCIKFromProfile(symbol) {
    try {
      const profile = await getProfile(symbol);
      if (profile?.cik) return profile.cik;
    } catch {}

    // Fallback: EDGAR company search
    try {
      const data = await enqueue(() => fetchWithRetry(
        `https://efts.sec.gov/LATEST/search-index?q=%22${encodeURIComponent(symbol)}%22&forms=10-K`,
        { headers: EDGAR_HEADERS }
      ));
      const hit = data?.hits?.hits?.[0]?._source;
      if (hit?.entity_id) return hit.entity_id.replace(/^CIK/, '').replace(/^0+/, '');
    } catch {}

    return null;
  }

  async function getLatestDEF14A(cik) {
    try {
      const subs = await getEdgarSubmissions(cik);
      const filings = subs?.filings?.recent;
      if (!filings) return null;
      const idx = filings.form?.findIndex(f => f === 'DEF 14A');
      if (idx == null || idx < 0) return null;
      const accession = filings.accessionNumber?.[idx]?.replace(/-/g, '');
      const date = filings.filingDate?.[idx];
      const doc  = filings.primaryDocument?.[idx];
      return {
        url: `https://www.sec.gov/Archives/edgar/data/${parseInt(cik)}/${accession}/${doc}`,
        date
      };
    } catch { return null; }
  }

  // Fetch XBRL segment data for revenue breakdown from 10-K
  async function getRevenueSegmentsFromXBRL(cik) {
    try {
      const xbrl = await getEdgarXBRL(cik);
      const facts = xbrl?.facts?.['us-gaap'];
      if (!facts) return [];

      // Look for all segment-related revenue keys
      const candidateKeys = Object.keys(facts).filter(k =>
        (k.includes('Revenue') || k.includes('Sales') || k.includes('NetRevenue')) &&
        (k.includes('Segment') || k.includes('Product') || k.includes('Geographic') ||
         k === 'RevenueFromContractWithCustomerExcludingAssessedTax' ||
         k === 'Revenues' || k === 'SalesRevenueNet')
      );

      const allSegments = {};

      for (const key of candidateKeys) {
        const units = facts[key]?.units?.USD || [];
        // Annual 10-K filings with segment dimension
        const annual = units.filter(u => u.form === '10-K' && u.segment && u.segment !== 'us-gaap');

        if (annual.length > 0) {
          // Find most recent end date
          const latestEnd = annual.reduce((max, u) => u.end > max ? u.end : max, '');
          // Get all segments for that period
          const latestPeriod = annual.filter(u => u.end === latestEnd);

          latestPeriod.forEach(u => {
            const segName = u.segment?.replace(/.*:/, '').replace(/_/g, ' ').trim();
            if (segName && !allSegments[segName]) {
              allSegments[segName] = { label: segName, value: u.val };
            }
          });
        }
      }

      return Object.values(allSegments).filter(s => s.value > 0);
    } catch { return []; }
  }

  // ---- Google Cloud Storage / Custom Search JSON API ----
  // Can be used for: storing/retrieving research artifacts, custom search
  async function gcsSearch(query, num = 5) {
    if (!_gcsKey || !_gcsCX) throw new Error('Google CSE key/CX not configured');
    const url = new URL('https://www.googleapis.com/customsearch/v1');
    url.searchParams.set('key', _gcsKey);
    url.searchParams.set('cx', _gcsCX);
    url.searchParams.set('q', query);
    url.searchParams.set('num', num);
    const data = await enqueue(() => fetchWithRetry(url.toString()));
    return data?.items || [];
  }

  // Use Google CSE to search for industry market research (GrandView, MarketsAndMarkets, etc.)
  async function searchIndustryResearch(industryTerm, num = 5) {
    if (!hasGCS()) return [];
    const query = `${industryTerm} market size CAGR forecast 2024 2025 2026 2030 site:grandviewresearch.com OR site:marketsandmarkets.com OR site:mordorintelligence.com OR site:statista.com`;
    return gcsSearch(query, num);
  }

  // ---- Macro: Industry projections scraping ----
  // Fetch structured market research snippets via CORS proxy / Google RSS
  async function getIndustryProjections(industryTerm) {
    const results = [];

    // 1) Google News RSS for industry reports
    try {
      const queries = [
        `${industryTerm} market forecast 2025 2026`,
        `${industryTerm} industry outlook CAGR growth`
      ];
      for (const q of queries) {
        const rssUrl = `https://news.google.com/rss/search?q=${encodeURIComponent(q)}&hl=en-US&gl=US&ceid=US:en`;
        const proxyUrl = `https://api.allorigins.win/get?url=${encodeURIComponent(rssUrl)}`;
        try {
          const resp = await enqueue(() => fetchWithRetry(proxyUrl));
          const xml = resp?.contents || '';
          const parser = new DOMParser();
          const doc = parser.parseFromString(xml, 'text/xml');
          const items = doc.querySelectorAll('item');
          items.forEach(item => {
            const title = item.querySelector('title')?.textContent;
            const link  = item.querySelector('link')?.textContent;
            const pubDate = item.querySelector('pubDate')?.textContent;
            const desc = item.querySelector('description')?.textContent;
            if (title) {
              results.push({
                title,
                url: link,
                snippet: desc ? desc.replace(/<[^>]*>/g, '').slice(0, 200) : '',
                source: 'Google News',
                date: pubDate
              });
            }
          });
        } catch {}
      }
    } catch {}

    // 2) GrandView Research RSS (they have a public feed)
    try {
      const gvrUrl = `https://www.grandviewresearch.com/press-release/search?q=${encodeURIComponent(industryTerm)}`;
      // Use allorigins proxy to fetch GVR results
      const proxyUrl = `https://api.allorigins.win/get?url=${encodeURIComponent(
        `https://www.grandviewresearch.com/rss/industry-reports.xml`
      )}`;
      const resp = await enqueue(() => fetchWithRetry(proxyUrl));
      const xml = resp?.contents || '';
      if (xml) {
        const parser = new DOMParser();
        const doc = parser.parseFromString(xml, 'text/xml');
        const items = Array.from(doc.querySelectorAll('item'))
          .filter(item => {
            const title = item.querySelector('title')?.textContent || '';
            return title.toLowerCase().includes(industryTerm.toLowerCase().split(' ')[0]);
          });
        items.slice(0, 3).forEach(item => {
          const title = item.querySelector('title')?.textContent;
          const link  = item.querySelector('link')?.textContent;
          const desc  = item.querySelector('description')?.textContent || '';
          if (title) {
            results.push({
              title,
              url: link,
              snippet: desc.replace(/<[^>]*>/g, '').slice(0, 300),
              source: 'Grand View Research',
              date: item.querySelector('pubDate')?.textContent
            });
          }
        });
      }
    } catch {}

    // 3) Google Custom Search for market research (if GCS key available)
    if (hasGCS()) {
      try {
        const items = await searchIndustryResearch(industryTerm, 5);
        items.forEach(item => {
          results.push({
            title: item.title,
            url: item.link,
            snippet: item.snippet,
            source: item.displayLink,
            date: item.pagemap?.metatags?.[0]?.['article:published_time'] || ''
          });
        });
      } catch {}
    }

    return results.slice(0, 10);
  }

  // ---- LLM Analysis ----
  async function llmAnalyze(prompt, systemPrompt = '') {
    if (!_llmKey) throw new Error('LLM key not configured');

    if (_llmType === 'openai') {
      const res = await fetch('https://api.openai.com/v1/chat/completions', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${_llmKey}`
        },
        body: JSON.stringify({
          model: 'gpt-4o-mini',
          messages: [
            { role: 'system', content: systemPrompt || 'You are a financial analyst.' },
            { role: 'user', content: prompt }
          ],
          max_tokens: 1200,
          temperature: 0.3
        })
      });
      const data = await res.json();
      return data?.choices?.[0]?.message?.content || '';
    }

    if (_llmType === 'gemini') {
      const res = await fetch(
        `https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key=${_llmKey}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            contents: [{ parts: [{ text: (systemPrompt ? systemPrompt + '\n\n' : '') + prompt }] }],
            generationConfig: { maxOutputTokens: 1200, temperature: 0.3 }
          })
        }
      );
      const data = await res.json();
      return data?.candidates?.[0]?.content?.parts?.[0]?.text || '';
    }

    return '';
  }

  // ---- Multi-peer data fetch ----
  async function getPeerProfiles(peers) {
    return Promise.allSettled(peers.map(p => getProfile(p)));
  }

  async function getPeerKeyMetrics(peers) {
    return Promise.allSettled(peers.map(p => getKeyMetrics(p)));
  }

  async function getPeerPriceHistory(peers, from, to) {
    return Promise.allSettled(peers.map(p => getPriceHistory(p, from, to)));
  }

  // ---- Macro indicator mapping ----
  const MACRO_MAPS = {
    chemicals: [
      { id: 'MHHNGSP', label: 'Natural Gas (Henry Hub)', unit: '$/MMBtu', panel: 'cyclical' },
      { id: 'IPMAN',   label: 'Manufacturing Output Index', unit: 'Index', panel: 'cyclical' },
      { id: 'DGORDER', label: 'Durable Goods Orders', unit: '$B', panel: 'cyclical' },
      { id: 'MANEMP',  label: 'Manufacturing Employment', unit: 'Thousands', panel: 'cyclical' },
      { id: 'PPIACO',  label: 'Producer Price Index (All Commodities)', unit: 'Index', panel: 'cyclical' }
    ],
    materials: [
      { id: 'IPMAN',   label: 'Manufacturing Output Index', unit: 'Index', panel: 'cyclical' },
      { id: 'MHHNGSP', label: 'Natural Gas Price', unit: '$/MMBtu', panel: 'cyclical' },
      { id: 'PPIACO',  label: 'PPI All Commodities', unit: 'Index', panel: 'cyclical' },
      { id: 'DGORDER', label: 'Durable Goods Orders', unit: '$B', panel: 'cyclical' }
    ],
    housing: [
      { id: 'HOUST',        label: 'Housing Starts', unit: 'Thousands', panel: 'cyclical' },
      { id: 'PERMIT',       label: 'Building Permits', unit: 'Thousands', panel: 'cyclical' },
      { id: 'MORTGAGE30US', label: '30-Year Mortgage Rate', unit: '%', panel: 'cyclical' },
      { id: 'CSUSHPINSA',   label: 'Case-Shiller Home Price Index', unit: 'Index', panel: 'cyclical' }
    ],
    semiconductor: [
      { id: 'IPMINE',  label: 'Electronic Computer Mfg Output', unit: 'Index', panel: 'cyclical' },
      { id: 'DGORDER', label: 'Durable Goods Orders', unit: '$B', panel: 'cyclical' },
      { id: 'MANEMP',  label: 'Manufacturing Employment', unit: 'Thousands', panel: 'cyclical' }
    ],
    technology: [
      { id: 'DGORDER', label: 'Durable Goods Orders', unit: '$B', panel: 'cyclical' },
      { id: 'UMCSENT', label: 'Consumer Sentiment', unit: 'Index', panel: 'cyclical' },
      { id: 'GDPC1',   label: 'Real GDP', unit: '$B', panel: 'cyclical' }
    ],
    energy: [
      { id: 'DCOILWTICO', label: 'WTI Crude Oil', unit: '$/bbl', panel: 'cyclical' },
      { id: 'MHHNGSP',    label: 'Natural Gas Price', unit: '$/MMBtu', panel: 'cyclical' },
      { id: 'IPMINE',     label: 'Mining & Utilities Output', unit: 'Index', panel: 'cyclical' }
    ],
    consumer: [
      { id: 'UMCSENT', label: 'Consumer Sentiment', unit: 'Index', panel: 'cyclical' },
      { id: 'RSAFS',   label: 'Retail Sales', unit: '$B', panel: 'cyclical' },
      { id: 'CPIAUCSL', label: 'CPI (All Items)', unit: 'Index', panel: 'cyclical' }
    ],
    healthcare: [
      { id: 'HLTHSCPCHCSA', label: 'Health Care Price Index', unit: 'Index', panel: 'cyclical' },
      { id: 'CPIAUCSL',     label: 'CPI All Items', unit: 'Index', panel: 'cyclical' },
      { id: 'UMCSENT',      label: 'Consumer Sentiment', unit: 'Index', panel: 'cyclical' }
    ],
    financial: [
      { id: 'DFF',    label: 'Federal Funds Rate', unit: '%', panel: 'cyclical' },
      { id: 'T10Y2Y', label: '10Y-2Y Treasury Spread', unit: '%', panel: 'cyclical' },
      { id: 'GDPC1',  label: 'Real GDP', unit: '$B', panel: 'cyclical' }
    ],
    default: [
      { id: 'GDPC1',    label: 'Real GDP', unit: '$B', panel: 'cyclical' },
      { id: 'CPIAUCSL', label: 'CPI (All Items)', unit: 'Index', panel: 'cyclical' },
      { id: 'DFF',      label: 'Federal Funds Rate', unit: '%', panel: 'cyclical' },
      { id: 'UMCSENT',  label: 'Consumer Sentiment', unit: 'Index', panel: 'cyclical' }
    ]
  };

  function getMacroSeries(industry, sector) {
    const combined = ((industry || '') + ' ' + (sector || '')).toLowerCase();
    if (combined.includes('chemical')) return MACRO_MAPS.chemicals;
    if (combined.includes('material')) return MACRO_MAPS.materials;
    if (combined.includes('homebuilder') || combined.includes('real estate') || combined.includes('reit')) return MACRO_MAPS.housing;
    if (combined.includes('semiconductor') || combined.includes('chip')) return MACRO_MAPS.semiconductor;
    if (combined.includes('software') || combined.includes('tech') || combined.includes('internet')) return MACRO_MAPS.technology;
    if (combined.includes('oil') || combined.includes('gas') || combined.includes('energy') || combined.includes('mining')) return MACRO_MAPS.energy;
    if (combined.includes('consumer') || combined.includes('retail') || combined.includes('staple')) return MACRO_MAPS.consumer;
    if (combined.includes('health') || combined.includes('pharma') || combined.includes('biotech') || combined.includes('medical')) return MACRO_MAPS.healthcare;
    if (combined.includes('bank') || combined.includes('insurance') || combined.includes('financ')) return MACRO_MAPS.financial;
    return MACRO_MAPS.default;
  }

  // ---- Secular trends ----
  const SECULAR_TRENDS = {
    chemicals: [
      { title: 'Energy Transition', body: 'The chemical industry faces structural pressure from decarbonization mandates. Carbon pricing regimes in Europe and pending U.S. legislation are increasing input costs for energy-intensive processes. Companies investing in green hydrogen and bio-based feedstocks are positioned to capture share as the transition accelerates.' },
      { title: 'Specialty vs. Commodity Split', body: 'Secular margin compression in commodity chemicals is driving capital allocation toward specialty segments. High-value products with application-specific formulations command pricing power and are less subject to Asian cost competition. This structural shift rewards R&D-intensive players.' },
      { title: 'Supply Chain Regionalization', body: 'Post-pandemic supply chain reshoring is creating demand for domestic chemical capacity. Onshoring of semiconductor fabs, EV battery manufacturing, and pharmaceutical APIs creates captive demand for specialty chemical inputs, providing long-term volume tailwinds.' }
    ],
    materials: [
      { title: 'Infrastructure Supercycle', body: 'Global infrastructure investment — driven by the U.S. IRA, EU Green Deal, and emerging market urbanization — represents a multi-decade demand catalyst for structural materials. Steel, aluminum, and engineered materials for renewable energy infrastructure are key beneficiaries.' },
      { title: 'Lightweighting & Electrification', body: 'EV adoption is accelerating demand for advanced high-strength steel, aluminum, and composite materials while reducing traditional auto steel volumes per vehicle. Companies with advanced material platforms positioned for vehicle lightweighting have structural tailwinds.' }
    ],
    semiconductor: [
      { title: 'AI Infrastructure Buildout', body: 'Hyperscaler capital expenditure on AI training and inference infrastructure represents a generational demand wave. Data center power density requirements are escalating, driving demand for advanced packaging, high-bandwidth memory, and power management semiconductors.' },
      { title: 'Geopolitical Fragmentation', body: 'U.S.-China tech decoupling is forcing semiconductor supply chain regionalization. CHIPS Act subsidies and allied-nation fab investments are reshaping the competitive landscape. Companies with diversified fab relationships and geopolitically neutral positioning have structural advantages.' }
    ],
    default: [
      { title: 'Digitalization & AI Adoption', body: 'Accelerating adoption of AI tools across industries is restructuring labor costs, productivity curves, and competitive moats. Companies that successfully embed AI into their operating model will compress costs while improving product quality.' },
      { title: 'ESG & Regulatory Trajectory', body: 'Tightening environmental, social, and governance standards are raising the compliance cost baseline across industries. Companies with proactive ESG positioning are increasingly rewarded with lower cost of capital and preferential treatment from large institutional investors.' }
    ]
  };

  function getSecularTrends(industry, sector) {
    const combined = ((industry || '') + ' ' + (sector || '')).toLowerCase();
    if (combined.includes('chemical')) return SECULAR_TRENDS.chemicals;
    if (combined.includes('material')) return SECULAR_TRENDS.materials;
    if (combined.includes('semiconductor') || combined.includes('chip')) return SECULAR_TRENDS.semiconductor;
    return SECULAR_TRENDS.default;
  }

  return {
    setKeys, hasLLM, hasFred, hasNews, hasGCS,
    getProfile, getKeyMetrics, getFinancialRatios,
    getIncomeStatement, getBalanceSheet, getCashFlow,
    getIncomeStatementGrowth,
    getEarningsSurprises, getAnalystEstimates,
    getAnalystPriceTarget, getAnalystPriceTargetSummary,
    getUpgradesDowngrades, getStockPeers, getKeyExecutives,
    getInsiderTrading, getInstitutionalHolders, getMutualFundHolders,
    getStockNews, getRevenueSegmentation, getEarningCalendar,
    getPriceHistory, getQuote, getShortFloat,
    getFredSeries, getEdgarSubmissions, getEdgarXBRL,
    getCIKFromProfile, getLatestDEF14A, getRevenueSegmentsFromXBRL,
    getIndustryProjections, gcsSearch, searchIndustryResearch,
    llmAnalyze, getPeerProfiles, getPeerKeyMetrics, getPeerPriceHistory,
    getMacroSeries, getSecularTrends
  };
})();
