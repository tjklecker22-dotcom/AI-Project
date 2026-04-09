"""
Tusk Terminal — Flask API Server v4
- yfinance for all financial data
- Gemini (gemini-1.5-flash) for Porter's, Macro, Segment parsing
- News: newsapi.ai (EventRegistry) → newsapi.org → Google News RSS
- Statista: results pre-fetched per macro request via Perplexity tool layer
  (passed in via X-Statista-Data header as JSON string from client)
- Segments: IR press release scrape → Gemini parse
- Competition: segment-overlap peer scoring
"""

import os, json, re, traceback, asyncio
from datetime import datetime, timedelta
from flask import Flask, jsonify, request
from flask_cors import CORS
import yfinance as yf
import pandas as pd
import requests
from bs4 import BeautifulSoup
import concurrent.futures

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}}, supports_credentials=False)

@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"]  = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type,X-FMP-Key,X-NewsOrg-Key,X-NewsAi-Key,X-Gemini-Key,X-LLM-Key,X-Statista-Data"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    return response

@app.route("/api/<path:path>", methods=["OPTIONS"])
@app.route("/health", methods=["OPTIONS"])
def handle_options(path=""):
    return "", 204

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

# ── Gemini helper ──────────────────────────────────────────────────────────────

def gemini_generate(prompt, api_key, max_tokens=1024):
    """Call Gemini 1.5 Flash. Returns text or None on failure."""
    if not api_key:
        return None
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.3}
        }
        r = requests.post(url, json=body, timeout=20)
        if r.status_code == 200:
            data = r.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        return None
    except Exception:
        return None

def validate_gemini(api_key):
    """Quick validation ping to Gemini."""
    result = gemini_generate("Say OK", api_key, max_tokens=5)
    return "ok" if result else "invalid"

# ── News fetchers ──────────────────────────────────────────────────────────────

def fetch_news_articles(query, news_ai_key="", news_org_key="", n=5):
    """newsapi.ai → newsapi.org → Google News RSS fallback."""
    articles = []

    if news_ai_key:
        try:
            r = requests.get(
                "https://eventregistry.org/api/v1/article/getArticles",
                params={
                    "apiKey": news_ai_key, "keyword": query, "lang": "eng",
                    "articlesSortBy": "rel", "articlesCount": n,
                    "resultType": "articles", "dataType": ["news", "blog"]
                }, timeout=8)
            if r.status_code == 200:
                for a in r.json().get("articles", {}).get("results", []):
                    articles.append({
                        "title": a.get("title", ""),
                        "url": a.get("url", ""),
                        "source": a.get("source", {}).get("title", ""),
                        "date": str(a.get("dateTime", ""))[:10],
                        "body": a.get("body", "")[:400]
                    })
        except Exception:
            pass

    if not articles and news_org_key:
        try:
            r = requests.get(
                "https://newsapi.org/v2/everything",
                params={"q": query, "sortBy": "relevancy", "pageSize": n,
                        "language": "en", "apiKey": news_org_key}, timeout=8)
            if r.status_code == 200:
                for a in r.json().get("articles", []):
                    articles.append({
                        "title": a.get("title", ""),
                        "url": a.get("url", ""),
                        "source": a.get("source", {}).get("name", ""),
                        "date": str(a.get("publishedAt", ""))[:10],
                        "body": a.get("description", "")[:400]
                    })
        except Exception:
            pass

    if not articles:
        try:
            import xml.etree.ElementTree as ET
            rss = requests.get(
                f"https://news.google.com/rss/search?q={requests.utils.quote(query)}&hl=en-US&gl=US&ceid=US:en",
                timeout=6)
            root = ET.fromstring(rss.text)
            for item in root.findall(".//item")[:n]:
                articles.append({
                    "title": item.findtext("title", ""),
                    "url": item.findtext("link", ""),
                    "source": "Google News",
                    "date": item.findtext("pubDate", "")[:16],
                    "body": item.findtext("description", "")[:400]
                })
        except Exception:
            pass

    return articles

# ── Routes ─────────────────────────────────────────────────────────────────────

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "version": "4.0"})


@app.route("/api/validate-keys", methods=["GET"])
def validate_keys():
    fmp_key    = request.headers.get("X-FMP-Key", "")
    news_org   = request.headers.get("X-NewsOrg-Key", "")
    news_ai    = request.headers.get("X-NewsAi-Key", "")
    gemini_key = request.headers.get("X-Gemini-Key", "")
    results    = {}

    if fmp_key:
        try:
            r = requests.get(
                f"https://financialmodelingprep.com/api/v3/profile/AAPL?apikey={fmp_key}",
                timeout=5)
            results["fmp"] = "ok" if r.status_code == 200 and r.json() else "invalid"
        except Exception:
            results["fmp"] = "error"

    if news_org:
        try:
            r = requests.get(
                f"https://newsapi.org/v2/top-headlines?country=us&apiKey={news_org}&pageSize=1",
                timeout=5)
            results["newsOrg"] = "ok" if r.status_code == 200 else "invalid"
        except Exception:
            results["newsOrg"] = "error"

    if news_ai:
        try:
            r = requests.get(
                f"https://eventregistry.org/api/v1/info?apiKey={news_ai}",
                timeout=5)
            results["newsAi"] = "ok" if r.status_code == 200 else "invalid"
        except Exception:
            results["newsAi"] = "error"

    if gemini_key:
        results["gemini"] = validate_gemini(gemini_key)

    return jsonify({"status": "ok", "keys": results})


@app.route("/api/overview/<ticker>", methods=["GET"])
def overview(ticker):
    try:
        t    = ticker_obj(ticker)
        info = t.info

        price   = safe(info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose"))
        prev    = safe(info.get("previousClose") or info.get("regularMarketPreviousClose"))
        pct_chg = fmt_num((price - prev) / prev * 100) if price and prev else None
        mkt_cap = safe(info.get("marketCap"))

        # Analyst recommendations
        rec_summary = {}
        try:
            recs = t.recommendations
            if recs is not None and not recs.empty and "strongBuy" in recs.columns:
                latest = recs.iloc[-1]
                rec_summary = {
                    "strongBuy":  int(safe(latest.get("strongBuy"),  0)),
                    "buy":        int(safe(latest.get("buy"),        0)),
                    "hold":       int(safe(latest.get("hold"),       0)),
                    "sell":       int(safe(latest.get("sell"),       0)),
                    "strongSell": int(safe(latest.get("strongSell"), 0)),
                }
        except Exception:
            pass

        # Rating changes last 90 days
        rating_changes = []
        try:
            upg = t.upgrades_downgrades
            if upg is not None and not upg.empty:
                upg.index = pd.to_datetime(upg.index, utc=True)
                cutoff = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=90)
                recent = upg[upg.index >= cutoff].reset_index().head(20)
                for _, row in recent.iterrows():
                    rating_changes.append({
                        "date":   str(row.get("GradeDate", row.get("Date", "")))[:10],
                        "firm":   str(row.get("Firm", "")),
                        "from":   str(row.get("FromGrade", "")),
                        "to":     str(row.get("ToGrade", "")),
                        "action": str(row.get("Action", "")),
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
                        "period":   str(row.name)[:10] if hasattr(row, "name") else "",
                        "actual":   fmt_num(row.get("epsActual")),
                        "estimate": fmt_num(row.get("epsEstimate")),
                        "surprise": fmt_num(row.get("epsDifference")),
                    })
        except Exception:
            pass

        # Next earnings
        next_earnings = None
        try:
            cal = t.calendar
            if isinstance(cal, dict):
                ne = cal.get("Earnings Date") or cal.get("earningsDate")
                if ne:
                    next_earnings = str(ne[0] if isinstance(ne, list) else ne)[:10]
            elif cal is not None and hasattr(cal, "iloc") and not cal.empty:
                next_earnings = str(cal.iloc[0])[:10]
        except Exception:
            pass

        fcf        = safe(info.get("freeCashflow"))
        rev_growth = safe(info.get("revenueGrowth"))

        return jsonify({
            "ticker":      ticker.upper(),
            "name":        safe(info.get("shortName") or info.get("longName"), ticker.upper()),
            "price":       fmt_num(price),
            "priceChange": pct_chg,
            "mktCap":      fmt_large(mkt_cap),
            "pe":          fmt_num(info.get("trailingPE")),
            "fwdPe":       fmt_num(info.get("forwardPE")),
            "evEbitda":    fmt_num(info.get("enterpriseToEbitda")),
            "beta":        fmt_num(info.get("beta")),
            "revGrowth":   fmt_num(rev_growth * 100) if rev_growth else None,
            "fcfYield":    fmt_num(fcf / mkt_cap * 100) if fcf and mkt_cap else None,
            "wk52Low":     fmt_num(info.get("fiftyTwoWeekLow")),
            "wk52High":    fmt_num(info.get("fiftyTwoWeekHigh")),
            "shortPct":    fmt_num(info.get("sharesShort", 0) / info.get("floatShares", 1) * 100) if info.get("floatShares") else None,
            "shortRatio":  fmt_num(info.get("shortRatio")),
            "targetMean":  fmt_num(info.get("targetMeanPrice")),
            "targetLow":   fmt_num(info.get("targetLowPrice")),
            "targetHigh":  fmt_num(info.get("targetHighPrice")),
            "recommendations": rec_summary,
            "ratingChanges":   rating_changes,
            "epsSuprises":     eps_surprises,
            "nextEarnings":    next_earnings,
            "sector":    safe(info.get("sector")),
            "industry":  safe(info.get("industry")),
            "exchange":  safe(info.get("exchange")),
            "currency":  safe(info.get("currency"), "USD"),
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/chart/<ticker>", methods=["GET"])
def chart(ticker):
    try:
        period = request.args.get("period", "1y")
        period_map = {
            "1d": ("1d",  "5m"),
            "1m": ("1mo", "1d"),
            "1y": ("1y",  "1d"),
            "5y": ("5y",  "1wk"),
        }
        yf_period, interval = period_map.get(period, ("1y", "1d"))
        hist = ticker_obj(ticker).history(period=yf_period, interval=interval)
        if hist.empty:
            return jsonify({"error": "No chart data"}), 404
        candles = []
        for ts, row in hist.iterrows():
            candles.append({
                "x": int(ts.timestamp() * 1000),
                "o": fmt_num(row["Open"]),
                "h": fmt_num(row["High"]),
                "l": fmt_num(row["Low"]),
                "c": fmt_num(row["Close"]),
                "v": int(safe(row.get("Volume"), 0)),
            })
        return jsonify({"ticker": ticker.upper(), "period": period, "candles": candles})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/news/<ticker>", methods=["GET"])
def news(ticker):
    try:
        t            = ticker_obj(ticker)
        news_org_key = request.headers.get("X-NewsOrg-Key", "")
        news_ai_key  = request.headers.get("X-NewsAi-Key", "")
        articles     = fetch_news_articles(
            f"{ticker} stock earnings", news_ai_key, news_org_key, n=10
        )

        if not articles:
            yf_news = t.news or []
            for n_item in yf_news[:10]:
                title = n_item.get("title") or n_item.get("content", {}).get("title", "")
                url   = n_item.get("link") or n_item.get("content", {}).get("canonicalUrl", {}).get("url", "")
                src   = n_item.get("publisher") or n_item.get("content", {}).get("provider", {}).get("displayName", "")
                ts    = n_item.get("providerPublishTime")
                articles.append({
                    "title": title, "url": url, "source": src,
                    "date": datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts else "",
                    "body": ""
                })

        return jsonify({"ticker": ticker.upper(), "articles": articles})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ── Gap 5: Segment scraper ─────────────────────────────────────────────────────

def scrape_ir_press_release(company_name, website, ticker):
    """
    Try known IR press release URL patterns, find most recent earnings release,
    return its text content. Returns (url, text) or (None, None).
    """
    domain = website.rstrip("/").replace("https://", "").replace("http://", "").split("/")[0]
    ir_paths = [
        f"https://{domain}/investor-relations/press-releases",
        f"https://{domain}/investors/press-releases",
        f"https://{domain}/newsroom",
        f"https://{domain}/news",
        f"https://{domain}/investors/news",
        f"https://investor.{domain}/press-releases",
        f"https://investors.{domain}/press-releases",
        f"https://ir.{domain}/press-releases",
    ]

    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; TuskTerminal/4.0; equity research)"
    }

    press_release_url = None
    for ir_url in ir_paths:
        try:
            r = requests.get(ir_url, headers=headers, timeout=8, allow_redirects=True)
            if r.status_code != 200:
                continue
            soup = BeautifulSoup(r.text, "html.parser")
            # Find links that look like earnings press releases
            earnings_patterns = re.compile(
                r"(quarter|q[1-4]\s*\d{4}|full.?year|annual.?result|fourth.?quarter|"
                r"third.?quarter|second.?quarter|first.?quarter|fiscal|earnings.?result|"
                r"financial.?result|revenue|results)", re.IGNORECASE
            )
            for a in soup.find_all("a", href=True):
                link_text = a.get_text(" ", strip=True)
                if earnings_patterns.search(link_text) or earnings_patterns.search(a["href"]):
                    href = a["href"]
                    if href.startswith("http"):
                        press_release_url = href
                    elif href.startswith("/"):
                        press_release_url = f"https://{domain}{href}"
                    else:
                        press_release_url = f"{ir_url}/{href}"
                    break
            if press_release_url:
                break
        except Exception:
            continue

    # Fallback: Google News RSS for press release link
    if not press_release_url:
        try:
            import xml.etree.ElementTree as ET
            query = f"{company_name} earnings press release revenue segment site:{domain}"
            rss = requests.get(
                f"https://news.google.com/rss/search?q={requests.utils.quote(query)}&hl=en-US&gl=US&ceid=US:en",
                timeout=6)
            root = ET.fromstring(rss.text)
            items = root.findall(".//item")
            if items:
                link = items[0].findtext("link", "")
                if link and domain in link:
                    press_release_url = link
        except Exception:
            pass

    if not press_release_url:
        return None, None

    # Fetch the press release
    try:
        r = requests.get(press_release_url, headers=headers, timeout=10)
        if r.status_code != 200:
            return None, None
        soup = BeautifulSoup(r.text, "html.parser")
        # Remove nav/footer/script noise
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        text = soup.get_text(" ", strip=True)
        # Keep first 6000 chars — enough for segment tables
        return press_release_url, text[:6000]
    except Exception:
        return None, None


def parse_segments_with_gemini(text, company_name, gemini_key):
    """Send press release text to Gemini, extract segment revenue JSON."""
    if not text or not gemini_key:
        return []
    prompt = f"""You are a financial data extraction assistant.
Below is text from a recent earnings press release for {company_name}.

Extract the product or business segment names and their revenue contributions.
Return ONLY a JSON array like:
[{{"segment": "Segment Name", "revenue": "$X.XB or null", "pct": 42.5 or null, "period": "Q4 2024 or FY2024"}}]

Rules:
- Include only segments with actual revenue figures or percentages
- If only percentages are given, set revenue to null
- If only dollar amounts, set pct to null
- Return [] if no segment breakdown is found
- No markdown, no explanation — raw JSON only

Press release text:
{text}
"""
    result = gemini_generate(prompt, gemini_key, max_tokens=512)
    if not result:
        return []
    try:
        # Extract JSON array from response
        match = re.search(r"\[.*\]", result, re.DOTALL)
        if match:
            return json.loads(match.group())
    except Exception:
        pass
    return []


@app.route("/api/segments/<ticker>", methods=["GET"])
def segments(ticker):
    try:
        gemini_key = request.headers.get("X-Gemini-Key", "")
        t    = ticker_obj(ticker)
        info = t.info
        company_name = safe(info.get("shortName") or info.get("longName"), ticker.upper())
        website      = safe(info.get("website"), "")

        segs = []
        pr_url = None

        if website:
            pr_url, pr_text = scrape_ir_press_release(company_name, website, ticker)
            if pr_text and gemini_key:
                segs = parse_segments_with_gemini(pr_text, company_name, gemini_key)

        # Fallback: generic news search
        if not segs:
            try:
                import xml.etree.ElementTree as ET
                query = f"{company_name} revenue segment breakdown quarterly results"
                rss = requests.get(
                    f"https://news.google.com/rss/search?q={requests.utils.quote(query)}&hl=en-US&gl=US&ceid=US:en",
                    timeout=6)
                root = ET.fromstring(rss.text)
                for item in root.findall(".//item")[:3]:
                    fallback_url = item.findtext("link", "")
                    if fallback_url:
                        try:
                            fr = requests.get(fallback_url, timeout=8,
                                headers={"User-Agent": "Mozilla/5.0"})
                            soup = BeautifulSoup(fr.text, "html.parser")
                            for tag in soup(["script", "style", "nav", "footer"]):
                                tag.decompose()
                            fallback_text = soup.get_text(" ", strip=True)[:5000]
                            if gemini_key:
                                segs = parse_segments_with_gemini(fallback_text, company_name, gemini_key)
                            if segs:
                                pr_url = fallback_url
                                break
                        except Exception:
                            continue
            except Exception:
                pass

        return jsonify({
            "ticker": ticker.upper(),
            "company": company_name,
            "segments": segs,
            "source": pr_url,
            "note": "Sourced from IR press release" if pr_url else "No segment data found"
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ── Gap 6: Competition with segment-matched peers ─────────────────────────────

def get_peer_segments_quick(peer_ticker, peer_name, gemini_key):
    """Lightweight segment fetch for a single peer — returns top 3 segment names."""
    try:
        pi = yf.Ticker(peer_ticker).info
        website = safe(pi.get("website"), "")
        if not website or not gemini_key:
            return []
        _, pr_text = scrape_ir_press_release(peer_name, website, peer_ticker)
        if not pr_text:
            return []
        prompt = f"""From this earnings press release text for {peer_name}, list ONLY the top 3 business/product segment names as a JSON array of strings. Example: ["Cloud", "Devices", "Services"]. Return [] if not found. No explanation.

Text: {pr_text[:3000]}"""
        result = gemini_generate(prompt, gemini_key, max_tokens=128)
        if result:
            match = re.search(r"\[.*?\]", result, re.DOTALL)
            if match:
                return json.loads(match.group())
    except Exception:
        pass
    return []


def segment_overlap_score(seg_names_a, seg_names_b):
    """Simple token-level Jaccard similarity between two lists of segment names."""
    if not seg_names_a or not seg_names_b:
        return 0.0
    tokens_a = set(" ".join(seg_names_a).lower().split())
    tokens_b = set(" ".join(seg_names_b).lower().split())
    # Remove generic stop words
    stop = {"and", "the", "of", "in", "for", "by", "to", "a", "an", "&", "other",
            "segment", "business", "products", "services", "solutions", "group"}
    tokens_a -= stop
    tokens_b -= stop
    if not tokens_a or not tokens_b:
        return 0.0
    inter = tokens_a & tokens_b
    union = tokens_a | tokens_b
    return round(len(inter) / len(union), 2)


@app.route("/api/competition/<ticker>", methods=["GET"])
def competition(ticker):
    try:
        t          = ticker_obj(ticker)
        info       = t.info
        fmp_key    = request.headers.get("X-FMP-Key", "")
        gemini_key = request.headers.get("X-Gemini-Key", "")

        company_name = safe(info.get("shortName") or info.get("longName"), ticker.upper())

        # ── Peer list: FMP → yfinance industry fallback ──
        peer_tickers = []
        if fmp_key:
            try:
                r = requests.get(
                    f"https://financialmodelingprep.com/api/v4/stock_peers?symbol={ticker.upper()}&apikey={fmp_key}",
                    timeout=5)
                if r.status_code == 200 and r.json():
                    peer_tickers = r.json()[0].get("peersList", [])[:8]
            except Exception:
                pass

        if not peer_tickers:
            peer_map = {
                "AAPL": ["MSFT", "GOOGL", "META", "AMZN", "NVDA"],
                "MSFT": ["AAPL", "GOOGL", "AMZN", "META", "ORCL"],
                "NVDA": ["AMD", "INTC", "QCOM", "AVGO", "TSM"],
                "TSLA": ["F", "GM", "RIVN", "NIO", "BMW"],
                "AMZN": ["MSFT", "GOOGL", "AAPL", "WMT", "TGT"],
                "GOOGL": ["MSFT", "META", "AAPL", "AMZN", "SNAP"],
                "META": ["GOOGL", "SNAP", "PINS", "MSFT", "NFLX"],
                "JPM":  ["BAC", "WFC", "GS", "MS", "C"],
                "LIN":  ["APD", "ECL", "SHW", "PPG", "DOW"],
                "SBUX": ["MCD", "QSR", "DPZ", "CMG", "YUM"],
                "MCD":  ["SBUX", "QSR", "DPZ", "CMG", "YUM"],
            }
            peer_tickers = peer_map.get(ticker.upper(), [])

        def peer_data(tk, inf):
            mktcap = inf.get("marketCap")
            rg     = inf.get("revenueGrowth")
            gm     = inf.get("grossMargins")
            return {
                "ticker":      tk.upper(),
                "name":        safe(inf.get("shortName", tk)),
                "price":       fmt_num(inf.get("currentPrice") or inf.get("regularMarketPrice")),
                "mktCap":      fmt_large(mktcap),
                "pe":          fmt_num(inf.get("trailingPE")),
                "fwdPe":       fmt_num(inf.get("forwardPE")),
                "evEbitda":    fmt_num(inf.get("enterpriseToEbitda")),
                "revGrowth":   fmt_num(rg * 100) if rg else None,
                "beta":        fmt_num(inf.get("beta")),
                "grossMargin": fmt_num(gm * 100) if gm else None,
            }

        main_peer = peer_data(ticker, info)
        peers     = []
        for pt in peer_tickers[:6]:
            try:
                pi = yf.Ticker(pt).info
                peers.append(peer_data(pt, pi))
            except Exception:
                continue

        # ── Relative performance ──
        all_tickers = [ticker.upper()] + [p["ticker"] for p in peers[:5]]
        rel_perf    = []
        try:
            hist_data = yf.download(
                all_tickers, period="1y", interval="1wk",
                progress=False, auto_adjust=True)
            close = hist_data["Close"] if "Close" in hist_data else hist_data
            for tk in all_tickers:
                col = tk if tk in close.columns else None
                if col is None and len(all_tickers) == 1:
                    col = close.columns[0] if not close.empty else None
                if col:
                    series = close[col].dropna()
                    if not series.empty:
                        base = series.iloc[0]
                        rel_perf.append({
                            "ticker": tk,
                            "data": [
                                [ts.strftime("%Y-%m-%d"), round((v / base - 1) * 100, 2)]
                                for ts, v in series.items()
                            ]
                        })
        except Exception:
            pass

        # ── Gap 6: Segment overlap scoring (parallel, lightweight) ──
        main_segs_resp = requests.get(
            f"http://localhost:{os.environ.get('PORT', 5001)}/api/segments/{ticker}",
            headers={k: v for k, v in request.headers if k.startswith("X-")},
            timeout=30
        )
        main_seg_names = []
        if main_segs_resp.status_code == 200:
            main_segs_data = main_segs_resp.json().get("segments", [])
            main_seg_names = [s.get("segment", "") for s in main_segs_data if s.get("segment")]

        def fetch_peer_segs(p):
            name = p.get("name", p["ticker"])
            segs = get_peer_segments_quick(p["ticker"], name, gemini_key) if gemini_key else []
            score = segment_overlap_score(main_seg_names, segs)
            return p["ticker"], segs, score

        if gemini_key and main_seg_names and peers:
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
                results = list(ex.map(fetch_peer_segs, peers))
            # Attach overlap info to peers
            for tk, segs, score in results:
                for p in peers:
                    if p["ticker"] == tk:
                        p["sharedSegments"] = segs
                        p["segmentOverlap"] = score
            # Sort by overlap score descending
            peers.sort(key=lambda p: p.get("segmentOverlap", 0), reverse=True)

        return jsonify({
            "ticker":     ticker.upper(),
            "main":       main_peer,
            "peers":      peers,
            "relPerf":    rel_perf,
            "mainSegments": main_seg_names,
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ── Gap 3: Porter's 5 Forces with Gemini scoring ──────────────────────────────

@app.route("/api/porters/<ticker>", methods=["GET"])
def porters(ticker):
    try:
        t            = ticker_obj(ticker)
        info         = t.info
        name         = safe(info.get("shortName", ticker.upper()))
        sector       = safe(info.get("sector", "General"))
        industry     = safe(info.get("industry", "General"))
        news_ai_key  = request.headers.get("X-NewsAi-Key", "")
        news_org_key = request.headers.get("X-NewsOrg-Key", "")
        gemini_key   = request.headers.get("X-Gemini-Key", "")

        force_configs = [
            {
                "name": "Competitive Rivalry",
                "query": f"{name} {industry} competitive rivalry market share competitors"
            },
            {
                "name": "Supplier Power",
                "query": f"{name} {sector} supplier power raw material cost supply chain"
            },
            {
                "name": "Buyer Power",
                "query": f"{name} customer pricing power demand elasticity buyer"
            },
            {
                "name": "Threat of Substitution",
                "query": f"{name} {industry} substitute products alternatives disruption"
            },
            {
                "name": "Threat of New Entry",
                "query": f"{name} {industry} new entrants barriers to entry regulation capital"
            },
        ]

        force_results = []
        for fc in force_configs:
            articles = fetch_news_articles(fc["query"], news_ai_key, news_org_key, n=5)

            # Build article text for Gemini context
            article_context = "\n".join([
                f"- [{a['source']}] {a['title']}: {a.get('body', '')}"
                for a in articles[:5]
            ])

            score    = None
            rationale = None
            if gemini_key:
                prompt = f"""You are an equity research analyst evaluating Porter's Five Forces.

Company: {name}
Industry: {industry}
Force: {fc['name']}

Recent news context:
{article_context if article_context else 'No news available.'}

Task:
1. Rate the intensity of this force from 1 (very low) to 10 (very high) for {name}.
2. Write exactly 2 sentences of rationale citing specific evidence from the news or your knowledge.

Respond in this exact format:
SCORE: <number>
RATIONALE: <two sentences>"""
                result = gemini_generate(prompt, gemini_key, max_tokens=200)
                if result:
                    score_match = re.search(r"SCORE:\s*(\d+(?:\.\d+)?)", result)
                    rat_match   = re.search(r"RATIONALE:\s*(.+)", result, re.DOTALL)
                    if score_match:
                        score = float(score_match.group(1))
                    if rat_match:
                        rationale = rat_match.group(1).strip()[:400]

            force_results.append({
                "name":      fc["name"],
                "score":     score,
                "rationale": rationale,
                "articles":  articles,
            })

        return jsonify({
            "ticker":  ticker.upper(),
            "company": name,
            "forces":  force_results,
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ── Gap 4: Macro with Gemini + Statista data ──────────────────────────────────

@app.route("/api/macro/<ticker>", methods=["GET"])
def macro(ticker):
    try:
        t            = ticker_obj(ticker)
        info         = t.info
        name         = safe(info.get("shortName", ticker.upper()))
        sector       = safe(info.get("sector", "General"))
        industry     = safe(info.get("industry", "General"))
        news_org_key = request.headers.get("X-NewsOrg-Key", "")
        news_ai_key  = request.headers.get("X-NewsAi-Key", "")
        gemini_key   = request.headers.get("X-Gemini-Key", "")

        # Statista data passed from frontend (pre-fetched via Perplexity tool layer)
        # Header: X-Statista-Data = JSON string of [{title, content, score}]
        statista_raw   = request.headers.get("X-Statista-Data", "")
        statista_stats = []
        if statista_raw:
            try:
                statista_stats = json.loads(statista_raw)[:5]
            except Exception:
                pass

        # Fetch cyclical and secular news in parallel
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            fut_cyc = ex.submit(fetch_news_articles,
                f"{name} {sector} GDP inflation interest rates earnings cycle", news_ai_key, news_org_key, 6)
            fut_sec = ex.submit(fetch_news_articles,
                f"{name} {industry} long-term structural trends technology disruption", news_ai_key, news_org_key, 6)
            cyclical_articles = fut_cyc.result()
            secular_articles  = fut_sec.result()

        cyclical_summary = None
        secular_summary  = None

        if gemini_key:
            cyc_context = "\n".join([
                f"- [{a['source']}] {a['title']}: {a.get('body', '')}"
                for a in cyclical_articles[:5]
            ])
            sec_context = "\n".join([
                f"- [{a['source']}] {a['title']}: {a.get('body', '')}"
                for a in secular_articles[:5]
            ])
            stat_context = "\n".join([
                f"- [Statista] {s.get('omnipub_title', s.get('title',''))}: {s.get('content','')[:300]}"
                for s in statista_stats
            ]) if statista_stats else ""

            cyc_prompt = f"""You are an equity research analyst writing a macro analysis for {name} ({industry}).

Cyclical news context:
{cyc_context if cyc_context else 'No news available.'}

{f'Statista industry data:{chr(10)}{stat_context}' if stat_context else ''}

Write a 3-4 sentence summary of the near-term (0-18 month) cyclical headwinds and tailwinds for {name} in {industry}.
Be specific — cite industry names, percentages, and figures where available from the context above.
Do not use bullet points. Plain prose only."""

            sec_prompt = f"""You are an equity research analyst writing a macro analysis for {name} ({industry}).

Secular/structural news context:
{sec_context if sec_context else 'No news available.'}

{f'Statista industry data:{chr(10)}{stat_context}' if stat_context else ''}

Write a 3-4 sentence summary of the 3-5 year secular structural shifts affecting {name} in {industry}.
Reference market size, technology disruption, regulatory trends, or demographic shifts where supported by the data above.
Do not use bullet points. Plain prose only."""

            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
                fut_cs = ex.submit(gemini_generate, cyc_prompt, gemini_key, 350)
                fut_ss = ex.submit(gemini_generate, sec_prompt, gemini_key, 350)
                cyclical_summary = fut_cs.result()
                secular_summary  = fut_ss.result()

        return jsonify({
            "ticker":          ticker.upper(),
            "sector":          sector,
            "industry":        industry,
            "cyclical":        cyclical_articles,
            "secular":         secular_articles,
            "cyclicalSummary": cyclical_summary,
            "secularSummary":  secular_summary,
            "statistaStats":   statista_stats,
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/management/<ticker>", methods=["GET"])
def management(ticker):
    try:
        t    = ticker_obj(ticker)
        info = t.info

        officers = [
            {"name": o.get("name", ""), "title": o.get("title", ""),
             "age": o.get("age"), "pay": fmt_large(o.get("totalPay"))}
            for o in (info.get("companyOfficers") or [])[:10]
        ]

        insiders = []
        try:
            ins = t.insider_transactions
            if ins is not None and not ins.empty:
                for _, row in ins.head(15).iterrows():
                    insiders.append({
                        "date":        str(row.get("Start Date", ""))[:10],
                        "name":        str(row.get("Insider", "")),
                        "relation":    str(row.get("Relationship", "")),
                        "transaction": str(row.get("Transaction", "")),
                        "shares":      fmt_num(row.get("Shares"), 0),
                        "value":       fmt_large(row.get("Value")),
                    })
        except Exception:
            pass

        institutions = []
        try:
            inst = t.institutional_holders
            if inst is not None and not inst.empty:
                for _, row in inst.head(10).iterrows():
                    institutions.append({
                        "holder":   str(row.get("Holder", "")),
                        "shares":   fmt_large(row.get("Shares")),
                        "pctHeld":  fmt_num((row.get("% Out") or 0) * 100),
                        "value":    fmt_large(row.get("Value")),
                    })
        except Exception:
            pass

        return jsonify({
            "ticker":       ticker.upper(),
            "name":         safe(info.get("shortName", ticker.upper())),
            "officers":     officers,
            "insiders":     insiders,
            "institutions": institutions,
            "defProxy":     f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&company={ticker.upper()}&type=DEF+14A&dateb=&owner=include&count=5",
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    app.run(host="0.0.0.0", port=port, debug=False)
