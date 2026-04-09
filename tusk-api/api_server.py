"""
Tusk Terminal — Flask API Server
Serves yfinance data server-side to avoid browser CORS/crumb restrictions.
"""

import os, json, traceback, re, time, random
from datetime import datetime, timedelta
from flask import Flask, jsonify, request
from flask_cors import CORS
import yfinance as yf
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# ── yfinance session with proper headers to avoid rate limiting ────────────────
_USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0',
]

def _make_session():
    session = requests.Session()
    session.headers.update({
        'User-Agent': random.choice(_USER_AGENTS),
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
    })
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    session.mount('https://', HTTPAdapter(max_retries=retry))
    return session

# ── helpers ────────────────────────────────────────────────────────────────────

def safe(val, default=None):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return default
    return val

def fmt_num(val, decimals=2):
    try:
        v = float(val)
        if pd.isna(v):
            return None
        return round(v, decimals)
    except Exception:
        return None

def fmt_large(val):
    try:
        v = float(val)
        if pd.isna(v):
            return None
        if abs(v) >= 1e12:
            return f"${v/1e12:.2f}T"
        if abs(v) >= 1e9:
            return f"${v/1e9:.2f}B"
        if abs(v) >= 1e6:
            return f"${v/1e6:.2f}M"
        return f"${v:.0f}"
    except Exception:
        return None

def ticker_obj(ticker):
    """Return a yfinance Ticker with a fresh rotating session."""
    t = yf.Ticker(ticker.upper())
    t._session = _make_session()
    return t

# ── routes ─────────────────────────────────────────────────────────────────────

@app.route('/api/validate-keys', methods=['GET'])
def validate_keys():
    fmp_key = request.headers.get('X-FMP-Key', '')
    news_org = request.headers.get('X-NewsOrg-Key', '')
    news_ai  = request.headers.get('X-NewsAi-Key', '')
    results = {}
    
    if fmp_key:
        try:
            r = requests.get(f'https://financialmodelingprep.com/api/v3/profile/AAPL?apikey={fmp_key}', timeout=5)
            results['fmp'] = 'ok' if r.status_code == 200 and r.json() else 'invalid'
        except Exception:
            results['fmp'] = 'error'
    
    if news_org:
        try:
            r = requests.get(f'https://newsapi.org/v2/top-headlines?country=us&apiKey={news_org}&pageSize=1', timeout=5)
            results['newsOrg'] = 'ok' if r.status_code == 200 else 'invalid'
        except Exception:
            results['newsOrg'] = 'error'
    
    if news_ai:
        try:
            r = requests.get(f'https://eventregistry.org/api/v1/info?apiKey={news_ai}', timeout=5)
            results['newsAi'] = 'ok' if r.status_code == 200 else 'invalid'
        except Exception:
            results['newsAi'] = 'error'
    
    return jsonify({'status': 'ok', 'keys': results})


@app.route('/api/overview/<ticker>', methods=['GET'])
def overview(ticker):
    try:
        t = ticker_obj(ticker)
        info = t.info
        if not info or info.get('regularMarketPrice') is None and info.get('currentPrice') is None and info.get('previousClose') is None:
            return jsonify({'error': f'No data for {ticker.upper()}'}), 404

        # Price
        price = safe(info.get('currentPrice') or info.get('regularMarketPrice') or info.get('previousClose'))
        prev_close = safe(info.get('previousClose') or info.get('regularMarketPreviousClose'))
        price_change = fmt_num((price - prev_close) / prev_close * 100) if price and prev_close else None

        # KPIs
        mkt_cap = safe(info.get('marketCap'))
        pe = fmt_num(info.get('trailingPE'))
        fwd_pe = fmt_num(info.get('forwardPE'))
        ev_ebitda = fmt_num(info.get('enterpriseToEbitda'))
        beta = fmt_num(info.get('beta'))
        
        # Revenue growth
        rev_growth = fmt_num(info.get('revenueGrowth', 0) * 100) if info.get('revenueGrowth') else None
        
        # FCF yield
        fcf = safe(info.get('freeCashflow'))
        fcf_yield = fmt_num(fcf / mkt_cap * 100) if fcf and mkt_cap else None
        
        # 52-week range
        wk52_low  = fmt_num(info.get('fiftyTwoWeekLow'))
        wk52_high = fmt_num(info.get('fiftyTwoWeekHigh'))

        # Short interest
        shares_short = safe(info.get('sharesShort'))
        float_shares  = safe(info.get('floatShares'))
        short_ratio   = fmt_num(info.get('shortRatio'))
        short_pct     = fmt_num(shares_short / float_shares * 100) if shares_short and float_shares else None

        # Analyst targets
        target_mean = fmt_num(info.get('targetMeanPrice'))
        target_low  = fmt_num(info.get('targetLowPrice'))
        target_high = fmt_num(info.get('targetHighPrice'))

        # Analyst recommendations
        rec_summary = {}
        try:
            recs = t.recommendations
            if recs is not None and not recs.empty:
                # Get latest period
                latest = recs.iloc[-1] if 'strongBuy' in recs.columns else None
                if latest is not None:
                    rec_summary = {
                        'strongBuy':  int(safe(latest.get('strongBuy', 0), 0)),
                        'buy':        int(safe(latest.get('buy', 0), 0)),
                        'hold':       int(safe(latest.get('hold', 0), 0)),
                        'sell':       int(safe(latest.get('sell', 0), 0)),
                        'strongSell': int(safe(latest.get('strongSell', 0), 0)),
                    }
        except Exception:
            pass

        # Analyst upgrades/downgrades (last 90 days)
        rating_changes = []
        try:
            upgrades = t.upgrades_downgrades
            if upgrades is not None and not upgrades.empty:
                cutoff = datetime.now() - timedelta(days=90)
                upgrades.index = pd.to_datetime(upgrades.index)
                recent = upgrades[upgrades.index >= cutoff].reset_index()
                for _, row in recent.head(20).iterrows():
                    rating_changes.append({
                        'date': str(row.get('GradeDate', row.get('Date', '')))[:10],
                        'firm': str(row.get('Firm', '')),
                        'from': str(row.get('FromGrade', '')),
                        'to':   str(row.get('ToGrade', '')),
                        'action': str(row.get('Action', '')),
                    })
        except Exception:
            pass

        # EPS surprises (last 8 quarters)
        eps_surprises = []
        try:
            earnings = t.earnings_history
            if earnings is not None and not earnings.empty:
                for _, row in earnings.tail(8).iterrows():
                    eps_surprises.append({
                        'period':   str(row.name)[:10] if hasattr(row, 'name') else '',
                        'actual':   fmt_num(row.get('epsActual')),
                        'estimate': fmt_num(row.get('epsEstimate')),
                        'surprise': fmt_num(row.get('epsDifference')),
                    })
        except Exception:
            pass

        # Next earnings
        next_earnings = None
        try:
            cal = t.calendar
            if cal is not None:
                if isinstance(cal, dict):
                    ne = cal.get('Earnings Date') or cal.get('earningsDate')
                    if ne:
                        next_earnings = str(ne[0])[:10] if isinstance(ne, (list, pd.DatetimeTZDtype)) else str(ne)[:10]
                elif hasattr(cal, 'iloc'):
                    ne = cal.iloc[0] if not cal.empty else None
                    if ne is not None:
                        next_earnings = str(ne)[:10]
        except Exception:
            pass

        return jsonify({
            'ticker': ticker.upper(),
            'name':   safe(info.get('shortName') or info.get('longName'), ticker.upper()),
            'price':  fmt_num(price),
            'priceChange': price_change,
            'mktCap': fmt_large(mkt_cap),
            'pe':     pe,
            'fwdPe':  fwd_pe,
            'evEbitda': ev_ebitda,
            'beta':   beta,
            'revGrowth': rev_growth,
            'fcfYield': fcf_yield,
            'wk52Low':  wk52_low,
            'wk52High': wk52_high,
            'shortPct': short_pct,
            'shortRatio': short_ratio,
            'targetMean': target_mean,
            'targetLow':  target_low,
            'targetHigh': target_high,
            'recommendations': rec_summary,
            'ratingChanges': rating_changes,
            'epsSuprises': eps_surprises,
            'nextEarnings': next_earnings,
            'sector': safe(info.get('sector')),
            'industry': safe(info.get('industry')),
            'exchange': safe(info.get('exchange')),
            'currency': safe(info.get('currency'), 'USD'),
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/chart/<ticker>', methods=['GET'])
def chart(ticker):
    try:
        period = request.args.get('period', '1y')
        period_map = {
            '1d': ('1d',  '5m'),
            '1m': ('1mo', '1d'),
            '1y': ('1y',  '1d'),
            '5y': ('5y',  '1wk'),
        }
        yf_period, interval = period_map.get(period, ('1y', '1d'))
        
        t = ticker_obj(ticker)
        hist = t.history(period=yf_period, interval=interval)
        
        if hist.empty:
            return jsonify({'error': 'No chart data'}), 404
        
        candles = []
        for ts, row in hist.iterrows():
            candles.append({
                'x': int(ts.timestamp() * 1000),
                'o': fmt_num(row['Open']),
                'h': fmt_num(row['High']),
                'l': fmt_num(row['Low']),
                'c': fmt_num(row['Close']),
                'v': int(safe(row.get('Volume'), 0)),
            })
        
        return jsonify({'ticker': ticker.upper(), 'period': period, 'candles': candles})
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/news/<ticker>', methods=['GET'])
def news(ticker):
    try:
        articles = []
        
        # Try newsapi.org first
        news_org_key = request.headers.get('X-NewsOrg-Key', '')
        if news_org_key:
            try:
                r = requests.get(
                    'https://newsapi.org/v2/everything',
                    params={'q': ticker, 'sortBy': 'publishedAt', 'pageSize': 10, 'language': 'en', 'apiKey': news_org_key},
                    timeout=6
                )
                if r.status_code == 200:
                    for a in r.json().get('articles', [])[:10]:
                        articles.append({'title': a.get('title'), 'url': a.get('url'), 'source': a.get('source', {}).get('name'), 'date': str(a.get('publishedAt', ''))[:10]})
            except Exception:
                pass

        # Fallback: yfinance news
        if not articles:
            t = ticker_obj(ticker)
            yf_news = t.news or []
            for n in yf_news[:10]:
                articles.append({
                    'title': n.get('title') or n.get('content', {}).get('title', ''),
                    'url': n.get('link') or n.get('content', {}).get('canonicalUrl', {}).get('url', ''),
                    'source': n.get('publisher') or n.get('content', {}).get('provider', {}).get('displayName', ''),
                    'date': datetime.fromtimestamp(n['providerPublishTime']).strftime('%Y-%m-%d') if n.get('providerPublishTime') else '',
                })

        # Fallback: Google News RSS
        if not articles:
            try:
                rss = requests.get(f'https://news.google.com/rss/search?q={ticker}+stock&hl=en-US&gl=US&ceid=US:en', timeout=6)
                import xml.etree.ElementTree as ET
                root = ET.fromstring(rss.text)
                for item in root.findall('.//item')[:10]:
                    articles.append({
                        'title': item.findtext('title', ''),
                        'url':   item.findtext('link', ''),
                        'source': 'Google News',
                        'date':  item.findtext('pubDate', '')[:16],
                    })
            except Exception:
                pass

        return jsonify({'ticker': ticker.upper(), 'articles': articles})
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/competition/<ticker>', methods=['GET'])
def competition(ticker):
    try:
        t = ticker_obj(ticker)
        info = t.info
        
        peers = []
        # Try to get peers from yfinance recommendations (as proxy for peers) or use sector peers
        peer_tickers = []
        
        # Common peer detection: use company's sector and get related symbols
        # Try via FMP if key available
        fmp_key = request.headers.get('X-FMP-Key', '')
        if fmp_key:
            try:
                r = requests.get(f'https://financialmodelingprep.com/api/v4/stock_peers?symbol={ticker.upper()}&apikey={fmp_key}', timeout=5)
                if r.status_code == 200:
                    data = r.json()
                    if data and isinstance(data, list) and data[0].get('peersList'):
                        peer_tickers = data[0]['peersList'][:8]
            except Exception:
                pass
        
        # Fallback: hardcoded common peers by ticker
        if not peer_tickers:
            peer_map = {
                'AAPL': ['MSFT','GOOGL','META','AMZN','NVDA'],
                'MSFT': ['AAPL','GOOGL','AMZN','META','ORCL'],
                'NVDA': ['AMD','INTC','QCOM','AVGO','TSM'],
                'TSLA': ['F','GM','RIVN','NIO','BMW'],
                'AMZN': ['MSFT','GOOGL','AAPL','WMT','TGT'],
                'GOOGL': ['MSFT','META','AAPL','AMZN','SNAP'],
                'META': ['GOOGL','SNAP','PINS','TWTR','MSFT'],
                'JPM':  ['BAC','WFC','GS','MS','C'],
                'LIN':  ['APD','ECL','SHW','PPG','DOW'],
                'SBUX': ['MCD','QSR','DPZ','CMG','YUM'],
                'MCD':  ['SBUX','QSR','DPZ','CMG','YUM'],
            }
            peer_tickers = peer_map.get(ticker.upper(), [])
        
        for pt in peer_tickers[:6]:
            try:
                pi = yf.Ticker(pt).info
                peers.append({
                    'ticker': pt,
                    'name':   safe(pi.get('shortName', pt)),
                    'price':  fmt_num(pi.get('currentPrice') or pi.get('regularMarketPrice')),
                    'mktCap': fmt_large(pi.get('marketCap')),
                    'pe':     fmt_num(pi.get('trailingPE')),
                    'fwdPe':  fmt_num(pi.get('forwardPE')),
                    'evEbitda': fmt_num(pi.get('enterpriseToEbitda')),
                    'revGrowth': fmt_num((pi.get('revenueGrowth') or 0) * 100),
                    'beta':   fmt_num(pi.get('beta')),
                    'grossMargin': fmt_num((pi.get('grossMargins') or 0) * 100),
                })
            except Exception:
                continue
        
        # Add the main ticker itself to the top
        main_info = info
        main_peer = {
            'ticker': ticker.upper(),
            'name':   safe(main_info.get('shortName', ticker.upper())),
            'price':  fmt_num(main_info.get('currentPrice') or main_info.get('regularMarketPrice')),
            'mktCap': fmt_large(main_info.get('marketCap')),
            'pe':     fmt_num(main_info.get('trailingPE')),
            'fwdPe':  fmt_num(main_info.get('forwardPE')),
            'evEbitda': fmt_num(main_info.get('enterpriseToEbitda')),
            'revGrowth': fmt_num((main_info.get('revenueGrowth') or 0) * 100),
            'beta':   fmt_num(main_info.get('beta')),
            'grossMargin': fmt_num((main_info.get('grossMargins') or 0) * 100),
        }
        
        # Revenue segments (try EDGAR or FMP)
        segments = []
        
        # Relative performance (1yr)
        all_tickers = [ticker.upper()] + [p['ticker'] for p in peers[:5]]
        rel_perf = []
        try:
            hist_data = yf.download(all_tickers, period='1y', interval='1d', progress=False, auto_adjust=True)
            if not hist_data.empty:
                close = hist_data['Close'] if 'Close' in hist_data else hist_data
                for tk in all_tickers:
                    if tk in close.columns:
                        series = close[tk].dropna()
                        if not series.empty:
                            base = series.iloc[0]
                            perf_pct = [(ts.strftime('%Y-%m-%d'), round((v/base-1)*100, 2)) for ts, v in series.items()]
                            rel_perf.append({'ticker': tk, 'data': perf_pct})
        except Exception:
            pass
        
        return jsonify({
            'ticker': ticker.upper(),
            'main': main_peer,
            'peers': peers,
            'segments': segments,
            'relPerf': rel_perf,
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/management/<ticker>', methods=['GET'])
def management(ticker):
    try:
        t = ticker_obj(ticker)
        info = t.info

        # Officers
        officers = []
        for o in (info.get('companyOfficers') or [])[:10]:
            officers.append({
                'name': o.get('name', ''),
                'title': o.get('title', ''),
                'age': o.get('age'),
                'pay': fmt_large(o.get('totalPay')),
            })

        # Insider transactions
        insiders = []
        try:
            ins = t.insider_transactions
            if ins is not None and not ins.empty:
                for _, row in ins.head(15).iterrows():
                    insiders.append({
                        'date': str(row.get('Start Date', row.get('startDate', '')))[:10],
                        'name': str(row.get('Insider', row.get('insider', ''))),
                        'relation': str(row.get('Relationship', row.get('relationship', ''))),
                        'transaction': str(row.get('Transaction', row.get('transaction', ''))),
                        'shares': fmt_num(row.get('Shares', row.get('shares')), 0),
                        'value': fmt_large(row.get('Value', row.get('value'))),
                    })
        except Exception:
            pass

        # Institutional holders
        institutions = []
        try:
            inst = t.institutional_holders
            if inst is not None and not inst.empty:
                for _, row in inst.head(10).iterrows():
                    institutions.append({
                        'holder': str(row.get('Holder', '')),
                        'shares': fmt_large(row.get('Shares')),
                        'pctHeld': fmt_num(row.get('% Out', 0) * 100),
                        'value': fmt_large(row.get('Value')),
                    })
        except Exception:
            pass

        return jsonify({
            'ticker': ticker.upper(),
            'name': safe(info.get('shortName', ticker.upper())),
            'officers': officers,
            'insiders': insiders,
            'institutions': institutions,
            'defProxy': f'https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&company={ticker.upper()}&type=DEF+14A&dateb=&owner=include&count=5',
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/porters/<ticker>', methods=['GET'])
def porters(ticker):
    try:
        t = ticker_obj(ticker)
        info = t.info
        news_ai_key  = request.headers.get('X-NewsAi-Key', '')
        news_org_key = request.headers.get('X-NewsOrg-Key', '')
        fmp_key      = request.headers.get('X-FMP-Key', '')
        
        sector   = safe(info.get('sector', 'General'))
        industry = safe(info.get('industry', 'General'))
        name     = safe(info.get('shortName', ticker.upper()))
        
        forces = ['Competitive Rivalry', 'Supplier Power', 'Buyer Power', 'Threat of Substitution', 'Threat of New Entry']
        evidence = {}
        
        for force in forces:
            query = f'{name} {force} competitive analysis {sector}'
            articles = []
            
            # Try newsapi.ai
            if news_ai_key:
                try:
                    r = requests.get('https://eventregistry.org/api/v1/article/getArticles', params={
                        'apiKey': news_ai_key, 'keyword': query, 'lang': 'eng',
                        'articlesSortBy': 'rel', 'articlesSortByAsc': False, 'articlesCount': 4,
                        'resultType': 'articles', 'dataType': ['news', 'blog'],
                    }, timeout=6)
                    if r.status_code == 200:
                        for a in r.json().get('articles', {}).get('results', []):
                            articles.append({'title': a.get('title'), 'url': a.get('url'), 'source': a.get('source', {}).get('title'), 'date': str(a.get('dateTime', ''))[:10]})
                except Exception:
                    pass
            
            # Try newsapi.org
            if not articles and news_org_key:
                try:
                    r = requests.get('https://newsapi.org/v2/everything', params={
                        'q': query, 'sortBy': 'relevancy', 'pageSize': 4, 'language': 'en', 'apiKey': news_org_key
                    }, timeout=6)
                    if r.status_code == 200:
                        for a in r.json().get('articles', []):
                            articles.append({'title': a.get('title'), 'url': a.get('url'), 'source': a.get('source', {}).get('name'), 'date': str(a.get('publishedAt', ''))[:10]})
                except Exception:
                    pass
            
            # Fallback: Google News RSS
            if not articles:
                try:
                    rss = requests.get(f'https://news.google.com/rss/search?q={ticker}+{force.replace(" ", "+")}+industry&hl=en-US&gl=US&ceid=US:en', timeout=5)
                    import xml.etree.ElementTree as ET
                    root = ET.fromstring(rss.text)
                    for item in root.findall('.//item')[:4]:
                        articles.append({'title': item.findtext('title'), 'url': item.findtext('link'), 'source': 'Google News', 'date': item.findtext('pubDate', '')[:16]})
                except Exception:
                    pass
            
            evidence[force] = articles
        
        return jsonify({'ticker': ticker.upper(), 'forces': forces, 'evidence': evidence})
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/macro/<ticker>', methods=['GET'])
def macro(ticker):
    try:
        t = ticker_obj(ticker)
        info = t.info
        sector   = safe(info.get('sector', 'General'))
        industry = safe(info.get('industry', 'General'))
        name     = safe(info.get('shortName', ticker.upper()))
        news_org_key = request.headers.get('X-NewsOrg-Key', '')
        news_ai_key  = request.headers.get('X-NewsAi-Key', '')

        def fetch_news(query, n=5):
            articles = []
            if news_ai_key:
                try:
                    r = requests.get('https://eventregistry.org/api/v1/article/getArticles', params={
                        'apiKey': news_ai_key, 'keyword': query, 'lang': 'eng',
                        'articlesSortBy': 'date', 'articlesCount': n,
                        'resultType': 'articles', 'dataType': ['news'],
                    }, timeout=6)
                    if r.status_code == 200:
                        for a in r.json().get('articles', {}).get('results', []):
                            articles.append({'title': a.get('title'), 'url': a.get('url'), 'source': a.get('source', {}).get('title'), 'date': str(a.get('dateTime', ''))[:10]})
                except Exception:
                    pass
            if not articles and news_org_key:
                try:
                    r = requests.get('https://newsapi.org/v2/everything', params={
                        'q': query, 'sortBy': 'publishedAt', 'pageSize': n, 'language': 'en', 'apiKey': news_org_key
                    }, timeout=6)
                    if r.status_code == 200:
                        for a in r.json().get('articles', []):
                            articles.append({'title': a.get('title'), 'url': a.get('url'), 'source': a.get('source', {}).get('name'), 'date': str(a.get('publishedAt', ''))[:10]})
                except Exception:
                    pass
            if not articles:
                try:
                    rss = requests.get(f'https://news.google.com/rss/search?q={query.replace(" ", "+")}&hl=en-US&gl=US&ceid=US:en', timeout=5)
                    import xml.etree.ElementTree as ET
                    root = ET.fromstring(rss.text)
                    for item in root.findall('.//item')[:n]:
                        articles.append({'title': item.findtext('title'), 'url': item.findtext('link'), 'source': 'Google News', 'date': item.findtext('pubDate', '')[:16]})
                except Exception:
                    pass
            return articles

        cyclical   = fetch_news(f'{name} {sector} GDP inflation interest rates earnings cycle', 6)
        secular    = fetch_news(f'{name} {industry} long-term structural trends technology disruption', 6)

        return jsonify({
            'ticker': ticker.upper(),
            'sector': sector,
            'industry': industry,
            'cyclical': cyclical,
            'secular': secular,
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'version': '1.0'})


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))
    app.run(host='0.0.0.0', port=port, debug=False)
