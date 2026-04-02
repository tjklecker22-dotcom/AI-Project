# Financial Investment Pitch Generator

A Python-based tool that generates comprehensive investment pitches for publicly traded companies using free data sources. Designed to run in Google Colab with a modern Gradio web interface.

## Features

- **Automated Financial Analysis**: Fetches real-time data from Yahoo Finance including market cap, P/E ratios, ROIC/WACC, revenue growth, and more
- **Investment Screening**: Applies customizable screening criteria (US domicile, market cap thresholds, leverage ratios, FCF positivity, etc.)
- **Porter's Five Forces Analysis**: Automatically generates competitive analysis with citations from SEC filings
- **News & Commentary Integration**: Pulls recent news articles and commentary from sources like Seeking Alpha, MarketWatch, and Motley Fool
- **Beautiful Dashboard**: Modern, responsive HTML dashboard with KPI tiles and screening results
- **Detailed Investment Thesis**: Generates comprehensive qualitative analysis covering:
  - Company drivers and positioning
  - Quality & reinvestment runway
  - Valuation framework
  - Catalysts and variant perception
  - Risk factors

## Tech Stack

- **Data Sources**: yfinance, SEC EDGAR API, Google News RSS
- **Web Scraping**: BeautifulSoup, newspaper3k
- **UI**: Gradio web app
- **Analysis**: Pandas for financial calculations
- **Deployment**: Google Colab

## Installation

### Google Colab (Recommended)

1. Upload `colab_pitch.py.py` to Google Colab
2. Run the script - it will automatically install all dependencies
3. The Gradio app will launch with a public URL

### Local Installation

```bash
pip install yfinance pandas gradio feedparser beautifulsoup4 lxml_html_clean newspaper3k requests
```

## Usage

1. **Launch the app** in Google Colab
2. **Enter a ticker symbol** (e.g., AAPL, MSFT, GOOGL)
3. **Select analysis mode**: Quick or Deep
4. **Provide SEC User-Agent** (required for SEC EDGAR access, format: `Your Name your.email@example.com`)
5. **Click Generate** to create the pitch

The output includes:
- **Dashboard Tab**: Visual KPI tiles and screening criteria
- **Narrative Tab**: Detailed investment thesis and analysis
- **Porter's 5 Forces Tab**: Competitive analysis with SEC filing citations
- **Sources Tab**: Links to SEC filings and news/commentary articles

## Key Features

### Conditional Data Display
- Sections gracefully handle missing data
- KPI tiles only appear when data is available
- Qualitative analysis remains intact even with limited numeric data

### Free Data Sources
- No paid APIs required
- Uses Yahoo Finance for financial data
- SEC EDGAR for filings and competitive analysis
- Google News RSS for recent articles

### Customizable Screening Criteria
- US Domicile
- Market Cap >= $1B
- Net Debt/Equity < 35%
- ROIC/WACC > 1.25
- FCF > 0 for last 4 fiscal years
- Revenue 5Y CAGR > 2%
- Dividend Yield > 0.5%

## Output Example

The tool generates a multi-tab interface with:
1. Professional dashboard with color-coded pass/fail indicators
2. Detailed narrative covering company overview, recent changes, and investment thesis
3. Porter's Five Forces with links to primary sources
4. Comprehensive source list for verification

## Limitations

- Data quality depends on Yahoo Finance availability
- Some metrics may be unavailable for certain companies
- SEC EDGAR scraping works best for US-based companies
- Commentary sites may be paywalled or block scraping

## Contributing

Feel free to submit issues or pull requests to improve the tool.

## License

MIT License - feel free to use and modify for your investment research needs.

## Disclaimer

This tool is for educational and research purposes only. It does not constitute investment advice. Always perform your own due diligence before making investment decisions.
