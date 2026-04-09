"""
Tusk Terminal — Flask API Server v3
Uses yfinance 1.2.1 which handles Yahoo's CSRF cookie/crumb internally.
"""

import os, json, traceback, time
from datetime import datetime, timedelta
from flask import Flask, jsonify, request
from flask_cors import CORS
import yfinance as yf
import pandas as pd
import requests

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# ── helpers ────────────────────────────────────────────────────────────────────

def safe(val, default=None):
    if val is None:
        return default
    try:
        if isinstance(val, float) and val != val:
            return default
    except Exception:
        pass
    return val

def fmt_num(val, decimals=2):
    try:
        v = float(val)
        if v != v:
            return None
        return round(v, decimals)
    except Exception:
        return None

def fmt_large(val):
    try:
        v = float(val)
        if v != v:
            return None
        if abs(v) >= 1e12: return f"${v/1e12:.2f}T"
        if abs(v) >= 1e9:  return f"${v/1e9:.2f}B"
        if abs(v) >= 1e6:  return f"${v/1e6:.2f}M"
        return f"${v:.0f}"
    except Exception:
        return None

def ticker_obj(ticker):
    return yf.Ticker(ticker.upper())

# ── routes ─────────────────────────────────────────────────────────────────────

@app.route('/api/validate-keys', methods=['GET'])
def validate_keys():
    fmp_key  = request.headers.get('X-FMP-Key', '')
    news_org = request.headers.get('X-NewsOrg-Key', '')
    news_ai  = request.headers.get('X-NewsAi-Key', '')
    results  = {}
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

        price    = safe(info.get('currentPrice') or info.get('regularMarketPrice') or info.get('previousClose'))
        prev     = safe(info.get('previousClose') or info.get('regularMarketPreviousClose'))
        pct_chg  = fmt_num((price - prev) / prev * 100) if price and prev else None
        mkt_cap  = safe(info.get('marketCap'))

        # Analyst recommendations
        rec_summary = {}
        try:
            recs = t.recommendations
            if recs is not None and not recs.empty and 'strongBuy' in recs.columns:
                latest = recs.iloc[-1]
                rec_summary = {
                    'strongBuy':  int(safe(latest.get('strongBuy'), 0)),
                    'buy':        int(safe(latest.get('buy'), 0)),
                    'hold':       int(safe(latest.get('hold'), 0)),
                    'sell':       int(safe(latest.get('sell'), 0)),
                    'strongSell': int(safe(latest.get('strongSell'), 0)),
                }
        except Exception:
            pass

        # Rating changes last 90 days
        rating_changes = []
        try:
            upg = t.upgrades_downgrades
            if upg is not None and not upg.empty:
                upg.index = pd.to_datetime(upg.index, utc=True)
                cutoff = pd.Timestamp.now(tz='UTC') - pd.Timedelta(days=90)
                recent = upg[upg.index >= cutoff].reset_index().head(20)
                for _, row in recent.iterrows():
                    rating_changes.append({
                        'date':   str(row.get('GradeDate', row.get('Date', '')))[:10],
                        'firm':   str(row.get('Firm', '')),
                        'from':   str(row.get('FromGrade', '')),
                        'to':     str(row.get('ToGrade', '')),
                        'action': str(row.get('Action', '')),
                    })
        except Exception:
            pass

        # EPS surprises
        eps_surprises = []
        try:
            eh = t.earnings_history
            if eh is not None and not eh.empty:
                for _, row in eh.tail(8).iterrows():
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
            if isinstance(cal, dict):
                ne = cal.get('Earnings Date') or cal.get('earningsDate')
                if ne:
                    next_earnings = str(ne[0] if isinstance(ne, list) else ne)[:10]
            elif cal is not None and hasattr(cal, 'iloc') and not cal.empty:
                next_earnings = str(cal.iloc[0])[:10]
        except Exception:
            pass

        fcf       = safe(info.get('freeCashflow'))
        rev_growth= safe(info.get('revenueGrowth'))

        return jsonify({
            'ticker':      ticker.upper(),
            'name':        safe(info.get('shortName') or info.get('longName'), ticker.upper()),
            'price':       fmt_num(price),
            'priceChange': pct_chg,
            'mktCap':      fmt_large(mkt_cap),
            'pe':          fmt_num(info.get('trailingPE')),
            'fwdPe':       fmt_num(info.get('forwardPE')),
            'evEbitda':    fmt_num(info.get('enterpriseToEbitda')),
            'beta':        fmt_num(info.get('beta')),
            'revGrowth':   fmt_num(rev_growth * 100) if rev_growth else None,
            'fcfYield':    fmt_num(fcf / mkt_cap * 100) if fcf and mkt_cap else None,
            'wk52Low':     fmt_num(info.get('fiftyTwoWeekLow')),
            'wk52High':    fmt_num(info.get('fiftyTwoWeekHigh')),
            'shortPct':    fmt_num(info.get('sharesShort', 0) / info.get('floatShares', 1) * 100) if info.get('floatShares') else None,
            'shortRatio':  fmt_num(info.get('shortRatio')),
            'targetMean':  fmt_num(info.get('targetMeanPrice')),
            'targetLow':   fmt_num(info.get('targetLowPrice')),
            'targetHigh':  fmt_num(info.get('targetHighPrice')),
            'recommendations': rec_summary,
            'ratingChanges':   rating_changes,
            'epsSuprises':     eps_surprises,
            'nextEarnings':    next_earnings,
            'sector':    safe(info.get('sector')),
            'industry':  safe(info.get('industry')),
            'exchange':  safe(info.get('exchange')),
            'currency':  safe(info.get('currency'), 'USD'),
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
        hist = ticker_obj(ticker).history(period=yf_period, interval=interval)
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
        news_org_key = request.headers.get('X-NewsOrg-Key', '')

        if news_org_key:
            try:
                r = requests.get('https://newsapi.org/v2/everything',
                    params={'q': ticker, 'sortBy': 'publishedAt', 'pageSize': 10, 'language': 'en', 'apiKey': news_org_key},
                    timeout=6)
                if r.status_code == 200:
                    for a in r.json().get('articles', [])[:10]:
                        articles.append({'title': a.get('title'), 'url': a.get('url'), 'source': a.get('source', {}).get('name'), 'date': str(a.get('publishedAt', ''))[:10]})
            except Exception:
                pass

        if not articles:
            yf_news = ticker_obj(ticker).news or []
            for n in yf_news[:10]:
                title = n.get('title') or n.get('content', {}).get('title', '')
                url   = n.get('link') or n.get('content', {}).get('canonicalUrl', {}).get('url', '')
                src   = n.get('publisher') or n.get('content', {}).get('provider', {}).get('displayName', '')
                ts    = n.get('providerPublishTime')
                articles.append({
                    'title': title, 'url': url, 'source': src,
                    'date': datetime.fromtimestamp(ts).strftime('%Y-%m-%d') if ts else '',
                })

        if not articles:
            try:
                import xml.etree.ElementTree as ET
                rss = requests.get(f'https://news.google.com/rss/search?q={ticker}+stock&hl=en-US&gl=US&ceid=US:en', timeout=6)
                root = ET.fromstring(rss.text)
                for item in root.findall('.//item')[:10]:
                    articles.append({'title': item.findtext('title',''), 'url': item.findtext('link',''), 'source': 'Google News', 'date': item.findtext('pubDate','')[:16]})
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
        fmp_key = request.headers.get('X-FMP-Key', '')

        peer_tickers = []
        if fmp_key:
            try:
                r = requests.get(f'https://financialmodelingprep.com/api/v4/stock_peers?symbol={ticker.upper()}&apikey={fmp_key}', timeout=5)
                if r.status_code == 200 and r.json():
                    peer_tickers = r.json()[0].get('peersList', [])[:8]
            except Exception:
                pass

        if not peer_tickers:
            peer_map = {
                'AAPL': ['MSFT','GOOGL','META','AMZN','NVDA'],
                'MSFT': ['AAPL','GOOGL','AMZN','META','ORCL'],
                'NVDA': ['AMD','INTC','QCOM','AVGO','TSM'],
                'TSLA': ['F','GM','RIVN','NIO','BMW'],
                'AMZN': ['MSFT','GOOGL','AAPL','WMT','TGT'],
                'GOOGL':['MSFT','META','AAPL','AMZN','SNAP'],
                'META': ['GOOGL','SNAP','PINS','MSFT','NFLX'],
                'JPM':  ['BAC','WFC','GS','MS','C'],
                'LIN':  ['APD','ECL','SHW','PPG','DOW'],
                'SBUX': ['MCD','QSR','DPZ','CMG','YUM'],
                'MCD':  ['SBUX','QSR','DPZ','CMG','YUM'],
            }
            peer_tickers = peer_map.get(ticker.upper(), [])

        def peer_data(tk, inf):
            mktcap = inf.get('marketCap')
            rg = inf.get('revenueGrowth')
            gm = inf.get('grossMargins')
            return {
                'ticker': tk.upper(),
                'name':   safe(inf.get('shortName', tk)),
                'price':  fmt_num(inf.get('currentPrice') or inf.get('regularMarketPrice')),
                'mktCap': fmt_large(mktcap),
                'pe':     fmt_num(inf.get('trailingPE')),
                'fwdPe':  fmt_num(inf.get('forwardPE')),
                'evEbitda': fmt_num(inf.get('enterpriseToEbitda')),
                'revGrowth': fmt_num(rg * 100) if rg else None,
                'beta':   fmt_num(inf.get('beta')),
                'grossMargin': fmt_num(gm * 100) if gm else None,
            }

        main_peer = peer_data(ticker, info)
        peers = []
        for pt in peer_tickers[:6]:
            try:
                pi = yf.Ticker(pt).info
                peers.append(peer_data(pt, pi))
            except Exception:
                continue

        # Relative performance
        all_tickers = [ticker.upper()] + [p['ticker'] for p in peers[:5]]
        rel_perf = []
        try:
            hist_data = yf.download(all_tickers, period='1y', interval='1wk', progress=False, auto_adjust=True)
            close = hist_data['Close'] if 'Close' in hist_data else hist_data
            for tk in all_tickers:
                col = tk if tk in close.columns else None
                if col is None and len(all_tickers) == 1:
                    col = close.columns[0] if not close.empty else None
                if col:
                    series = close[col].dropna()
                    if not series.empty:
                        base = series.iloc[0]
                        rel_perf.append({'ticker': tk, 'data': [[ts.strftime('%Y-%m-%d'), round((v/base-1)*100,2)] for ts,v in series.items()]})
        except Exception:
            pass

        return jsonify({'ticker': ticker.upper(), 'main': main_peer, 'peers': peers, 'segments': [], 'relPerf': rel_perf})
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/management/<ticker>', methods=['GET'])
def management(ticker):
    try:
        t = ticker_obj(ticker)
        info = t.info

        officers = [{'name': o.get('name',''), 'title': o.get('title',''), 'age': o.get('age'), 'pay': fmt_large(o.get('totalPay'))}
                    for o in (info.get('companyOfficers') or [])[:10]]

        insiders = []
        try:
            ins = t.insider_transactions
            if ins is not None and not ins.empty:
                for _, row in ins.head(15).iterrows():
                    insiders.append({
                        'date': str(row.get('Start Date', ''))[:10],
                        'name': str(row.get('Insider', '')),
                        'relation': str(row.get('Relationship', '')),
                        'transaction': str(row.get('Transaction', '')),
                        'shares': fmt_num(row.get('Shares'), 0),
                        'value': fmt_large(row.get('Value')),
                    })
        except Exception:
            pass

        institutions = []
        try:
            inst = t.institutional_holders
            if inst is not None and not inst.empty:
                for _, row in inst.head(10).iterrows():
                    institutions.append({
                        'holder': str(row.get('Holder', '')),
                        'shares': fmt_large(row.get('Shares')),
                        'pctHeld': fmt_num((row.get('% Out') or 0) * 100),
                        'value': fmt_large(row.get('Value')),
                    })
        except Exception:
            pass

        return jsonify({
            'ticker': ticker.upper(),
            'name': safe(info.get('shortName', ticker.upper())),
            'officers': officers, 'insiders': insiders, 'institutions': institutions,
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
        name = safe(info.get('shortName', ticker.upper()))
        sector = safe(info.get('sector', 'General'))
        news_ai_key  = request.headers.get('X-NewsAi-Key', '')
        news_org_key = request.headers.get('X-NewsOrg-Key', '')

        forces   = ['Competitive Rivalry', 'Supplier Power', 'Buyer Power', 'Threat of Substitution', 'Threat of New Entry']
        evidence = {}

        for force in forces:
            query = f'{name} {force} {sector}'
            articles = []
            if news_ai_key:
                try:
                    r = requests.get('https://eventregistry.org/api/v1/article/getArticles',
                        params={'apiKey': news_ai_key, 'keyword': query, 'lang': 'eng', 'articlesSortBy': 'rel', 'articlesCount': 4, 'resultType': 'articles', 'dataType': ['news','blog']},
                        timeout=6)
                    if r.status_code == 200:
                        for a in r.json().get('articles', {}).get('results', []):
                            articles.append({'title': a.get('title'), 'url': a.get('url'), 'source': a.get('source',{}).get('title'), 'date': str(a.get('dateTime',''))[:10]})
                except Exception:
                    pass
            if not articles and news_org_key:
                try:
                    r = requests.get('https://newsapi.org/v2/everything',
                        params={'q': query, 'sortBy': 'relevancy', 'pageSize': 4, 'language': 'en', 'apiKey': news_org_key},
                        timeout=6)
                    if r.status_code == 200:
                        for a in r.json().get('articles', []):
                            articles.append({'title': a.get('title'), 'url': a.get('url'), 'source': a.get('source',{}).get('name'), 'date': str(a.get('publishedAt',''))[:10]})
                except Exception:
                    pass
            if not articles:
                try:
                    import xml.etree.ElementTree as ET
                    rss = requests.get(f'https://news.google.com/rss/search?q={ticker}+{force.replace(" ","+")}+industry&hl=en-US&gl=US&ceid=US:en', timeout=5)
                    root = ET.fromstring(rss.text)
                    for item in root.findall('.//item')[:4]:
                        articles.append({'title': item.findtext('title'), 'url': item.findtext('link'), 'source': 'Google News', 'date': item.findtext('pubDate','')[:16]})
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
        name     = safe(info.get('shortName', ticker.upper()))
        sector   = safe(info.get('sector', 'General'))
        industry = safe(info.get('industry', 'General'))
        news_org_key = request.headers.get('X-NewsOrg-Key', '')
        news_ai_key  = request.headers.get('X-NewsAi-Key', '')

        def fetch_news(query, n=6):
            articles = []
            if news_ai_key:
                try:
                    r = requests.get('https://eventregistry.org/api/v1/article/getArticles',
                        params={'apiKey': news_ai_key, 'keyword': query, 'lang': 'eng', 'articlesSortBy': 'date', 'articlesCount': n, 'resultType': 'articles', 'dataType': ['news']},
                        timeout=6)
                    if r.status_code == 200:
                        for a in r.json().get('articles', {}).get('results', []):
                            articles.append({'title': a.get('title'), 'url': a.get('url'), 'source': a.get('source',{}).get('title'), 'date': str(a.get('dateTime',''))[:10]})
                except Exception:
                    pass
            if not articles and news_org_key:
                try:
                    r = requests.get('https://newsapi.org/v2/everything',
                        params={'q': query, 'sortBy': 'publishedAt', 'pageSize': n, 'language': 'en', 'apiKey': news_org_key},
                        timeout=6)
                    if r.status_code == 200:
                        for a in r.json().get('articles', []):
                            articles.append({'title': a.get('title'), 'url': a.get('url'), 'source': a.get('source',{}).get('name'), 'date': str(a.get('publishedAt',''))[:10]})
                except Exception:
                    pass
            if not articles:
                try:
                    import xml.etree.ElementTree as ET
                    rss = requests.get(f'https://news.google.com/rss/search?q={query.replace(" ","+")}+stock&hl=en-US&gl=US&ceid=US:en', timeout=5)
                    root = ET.fromstring(rss.text)
                    for item in root.findall('.//item')[:n]:
                        articles.append({'title': item.findtext('title',''), 'url': item.findtext('link',''), 'source': 'Google News', 'date': item.findtext('pubDate','')[:16]})
                except Exception:
                    pass
            return articles

        return jsonify({
            'ticker': ticker.upper(), 'sector': sector, 'industry': industry,
            'cyclical': fetch_news(f'{name} {sector} GDP inflation interest rates earnings cycle', 6),
            'secular':  fetch_news(f'{name} {industry} long-term structural trends technology disruption', 6),
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'version': '3.0'})


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))
    app.run(host='0.0.0.0', port=port, debug=False)
