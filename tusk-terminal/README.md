# 🦄 Tusk Terminal

**Deep-Dive Equity Research**  
By Narwhal Capital Management

---

## Quick Start

1. Open `tusk-terminal.html` in a browser — or deploy to Vercel/Netlify for firm-wide sharing.
2. Enter your **FMP API key** in the sidebar (required).
3. Optionally enter your **FRED** and **LLM** keys for the Macro and Porter's tabs.
4. Type a ticker (e.g. `LIN`, `NVDA`, `AAPL`) and click **Dive In**.

---

## API Keys

| API | Where to Get | Required? |
|-----|-------------|-----------|
| **Financial Modeling Prep (FMP)** | [financialmodelingprep.com](https://financialmodelingprep.com) | ✅ Required |
| **FRED (Federal Reserve)** | [fred.stlouisfed.org/docs/api/](https://fred.stlouisfed.org/docs/api/fred/) — free | Macro tab |
| **OpenAI / Gemini** | [platform.openai.com](https://platform.openai.com) or [aistudio.google.com](https://aistudio.google.com) | Porter's & Macro AI |

> **Security:** All keys are stored in JavaScript memory only — never in localStorage or on any server. Keys disappear when you close the tab.

### LLM Key Format
- **OpenAI:** Enter your key as-is (`sk-...`)
- **Gemini:** Prefix with `gemini:` → `gemini:AIzaSy...`

---

## Tabs

| Tab | What You Get |
|-----|-------------|
| **Overview** | KPI cards, 52-week range, candlestick chart with earnings markers, analyst gauge, rating changes, EPS surprises, short interest, news |
| **Competition** | Editable peer list, HHI badge, sortable comparison table, relative performance chart, bubble chart, revenue segments (XBRL) |
| **Management** | Executive officers + stock appreciation since joining, DEF 14A link, insider cluster alert, institutional & mutual fund holders |
| **Porter's** | 5-force radar + detail cards. Rules-based by default; AI-generated qualitative analysis with LLM key |
| **Macro** | Industry-specific indicators from FRED (not generic Treasury/CPI), secular trend analysis. Requires FRED key |

---

## Deep Links

Share specific views with firm members:

```
https://your-deploy-url.com/#/AAPL/overview
https://your-deploy-url.com/#/LIN/competition
https://your-deploy-url.com/#/NVDA/macro
```

---

## Deployment

### Vercel (Recommended)
```bash
npx vercel --name tusk-terminal
```

### Netlify
Drag the `tusk-terminal/` folder into [app.netlify.com/drop](https://app.netlify.com/drop).

### Static S3
Upload all files to an S3 bucket with static website hosting enabled. Set `tusk-terminal.html` as the index document.

---

## Data Sources

| Data | Source |
|------|--------|
| Price, fundamentals, analysts | Financial Modeling Prep |
| Macro indicators | FRED (St. Louis Fed) |
| Revenue segments | SEC EDGAR XBRL API |
| DEF 14A proxy filings | SEC EDGAR |
| Qualitative analysis | OpenAI / Gemini (optional) |

All API calls are rate-limited with exponential backoff. Max 4 concurrent requests.

---

## File Structure

```
tusk-terminal/
├── tusk-terminal.html     ← Entry point
├── assets/
│   └── narwhal-logo.jpg   ← Narwhal Capital logo
├── css/
│   └── style.css          ← Design system (amber-gold palette from logo)
├── js/
│   ├── app.js             ← Main controller + routing
│   ├── api.js             ← All API calls with rate limiting
│   ├── charts.js          ← Chart.js + ApexCharts rendering
│   ├── utils.js           ← Formatters, helpers, calculators
│   └── tabs/
│       ├── overview.js
│       ├── competition.js
│       ├── management.js
│       ├── porters.js
│       └── macro.js
└── README.md
```

---

*Tusk Terminal v1.0 · Narwhal Capital Management*
