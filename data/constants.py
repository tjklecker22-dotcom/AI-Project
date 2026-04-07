"""Shared constants — peer fallbacks, sector FRED series, secular data."""

SEC_HEADERS = {"User-Agent": "NarwhalCapital research@narwhalcapital.com"}
RF_FALLBACK = 0.043   # 10Y Treasury fallback when API unavailable
ERP         = 0.055   # Equity risk premium

# ── Industry peer fallbacks ────────────────────────────────────────────────────
INDUSTRY_PEER_FALLBACKS = {
    "semiconductors": ["NVDA","AMD","INTC","QCOM","AVGO","MU","MRVL","AMAT","LRCX","KLAC"],
    "software-infrastructure": ["MSFT","ORCL","NOW","CRM","ADBE","INTU","WDAY","VEEV","DDOG","SNOW"],
    "internet-content-information": ["GOOGL","META","SNAP","PINS","TWTR","YELP","IAC","ZD"],
    "consumer-electronics": ["AAPL","SONY","SSNLF","HPQ","DELL","LOGI","MSI"],
    "biotechnology": ["AMGN","GILD","BIIB","REGN","VRTX","MRNA","BNTX","ALNY","SGEN","INCY"],
    "medical-devices": ["MDT","ABT","BSX","SYK","EW","ISRG","BDX","HOLX","DXCM"],
    "specialty-chemicals": ["DOW","LYB","ECL","PPG","SHW","RPM","AXTA","HUN","CC","OLN","AVNT","OLIN","EMN","CE"],
    "agricultural-chemicals": ["MOS","CF","NTR","FMC","CTVA","ICL"],
    "commodity-chemicals": ["LYB","OLN","HUN","TROX","VNTR","ASIX","MTRN"],
    "specialty-industrial-machinery": ["ETN","HON","EMR","ROK","PH","ITW","AME","FTV","GNRC","RRX"],
    "oil-gas-e-p": ["XOM","CVX","COP","PXD","EOG","DVN","MRO","APA","FANG","OXY"],
    "oil-gas-refining-marketing": ["VLO","MPC","PSX","DK","PARR","CLMT","DINO"],
    "asset-management": ["BLK","BAM","APO","KKR","CG","BX","ARES","TPG","STEP","AMG"],
    "banks-diversified": ["JPM","BAC","WFC","C","USB","PNC","TFC","KEY","RF","HBAN"],
    "insurance-diversified": ["BRK-B","AIG","MET","PRU","AFL","ALL","CB","TRV","WRB"],
    "real-estate-services": ["CBRE","JLL","CWK","NMRK","MMI","COMP"],
    "internet-retail": ["AMZN","ETSY","EBAY","WISH","FTCH","RH","W"],
    "specialty-retail": ["HD","LOW","TJX","ROST","BBY","GME","DKS","FIVE"],
    "grocery-stores": ["KR","ACI","GO","SFM","WFCL","VLGEA"],
    "telecom-services": ["T","VZ","TMUS","DISH","LUMN","ATUS"],
    "utilities-regulated-electric": ["NEE","DUK","SO","AEP","EXC","SRE","XEL","ED","ES","WEC"],
    "aerospace-defense": ["LMT","RTX","NOC","GD","BA","HII","TDG","L3H","DRS","KTOS"],
    "auto-manufacturers": ["F","GM","TSLA","STLA","TM","HMC","RIVN","LCID"],
}

SECTOR_PEER_FALLBACKS = {
    "Technology": ["AAPL","MSFT","NVDA","GOOGL","META","AMD","INTC","QCOM","AVGO","NOW","CRM","ADBE"],
    "Healthcare": ["JNJ","LLY","ABBV","MRK","PFE","AMGN","GILD","MDT","ABT","TMO"],
    "Financials": ["JPM","BAC","WFC","GS","MS","BLK","BX","C","AXP","V","MA"],
    "Energy": ["XOM","CVX","COP","SLB","EOG","OXY","VLO","MPC","PSX","PXD"],
    "Materials": ["LIN","APD","ECL","SHW","PPG","NEM","FCX","DOW","DD","LYB"],
    "Industrials": ["HON","UPS","CAT","DE","ETN","LMT","RTX","NOC","GD","BA"],
    "Consumer Discretionary": ["AMZN","TSLA","HD","MCD","NKE","LOW","SBUX","TJX","BKNG"],
    "Consumer Staples": ["PG","KO","PEP","COST","WMT","PM","MO","MDLZ","KHC","CL"],
    "Real Estate": ["PLD","AMT","EQIX","CCI","PSA","SPG","O","WELL","DLR","EXR"],
    "Utilities": ["NEE","DUK","SO","AEP","EXC","SRE","D","XEL","ED","WEC"],
    "Communication Services": ["GOOGL","META","NFLX","DIS","CMCSA","T","VZ","CHTR","PARA","WBD"],
}

# ── Sector → FRED series (for optional FRED key usage) ────────────────────────
SECTOR_FRED_SERIES = {
    "Technology": [("FEDFUNDS","Fed Funds Rate"),("T10Y2Y","10Y-2Y Spread"),("NAPM","ISM Mfg PMI")],
    "Healthcare": [("FEDFUNDS","Fed Funds Rate"),("CPIMEDSL","CPI Medical"),("HLTHSCPIM156SFRBDAL","Healthcare Prices")],
    "Financials": [("FEDFUNDS","Fed Funds Rate"),("T10Y2Y","Yield Curve"),("BAMLH0A0HYM2","HY Spread")],
    "Energy": [("DCOILWTICO","WTI Crude"),("DHHNGSP","Henry Hub Gas"),("T10Y2Y","10Y-2Y Spread")],
    "Materials": [("PCUOMFGOMFG","PPI Chemicals"),("DCOILWTICO","WTI Crude"),("FEDFUNDS","Fed Funds Rate")],
    "Industrials": [("NAPM","ISM Mfg PMI"),("IPMAN","Industrial Production"),("FEDFUNDS","Fed Funds Rate")],
    "Consumer Discretionary": [("UMCSENT","Consumer Sentiment"),("RSXFS","Retail Sales"),("FEDFUNDS","Fed Funds Rate")],
    "Consumer Staples": [("CPIFABSL","CPI Food"),("UMCSENT","Consumer Sentiment"),("RSXFS","Retail Sales")],
    "Real Estate": [("MORTGAGE30US","30Y Mortgage"),("CSUSHPINSA","Case-Shiller HPI"),("FEDFUNDS","Fed Funds Rate")],
    "Utilities": [("FEDFUNDS","Fed Funds Rate"),("DHHNGSP","Henry Hub Gas"),("T10Y2Y","Yield Curve")],
    "Communication Services": [("FEDFUNDS","Fed Funds Rate"),("UMCSENT","Consumer Sentiment"),("T10Y2Y","Yield Curve")],
}
DEFAULT_FRED_SERIES = [("FEDFUNDS","Fed Funds Rate"),("T10Y2Y","10Y-2Y Spread"),("UNRATE","Unemployment Rate")]

# ── Secular industry data ─────────────────────────────────────────────────────
SECULAR_QUANTITATIVE = {
    "semiconductors": {"market_size":"$700B+ global semiconductor market (2025)","cagr":"8–12% CAGR through 2030","drivers":"AI accelerators, data center build-out, automotive electrification","commodity_tickers":["SI=F","HG=F"],"narrative":"The semiconductor industry is in a structural upcycle driven by AI compute demand, HBM memory, and advanced packaging. TSMC, Samsung, and Intel are investing $300B+ in new fabs. Supply chain localization (CHIPS Act, EU Chips Act) adds complexity but reduces concentration risk."},
    "specialty-chemicals":{"market_size":"$800B global specialty chemicals (2025)","cagr":"4–6% CAGR through 2030","drivers":"Decarbonization, advanced materials, electronics supply chain","commodity_tickers":["CL=F","NG=F","HG=F"],"narrative":"Specialty chemical companies benefit from proprietary formulations and customer switching costs. Energy and feedstock costs tracked via crude oil (CL=F) and natural gas (NG=F) directly impact margins. Decarbonization is driving demand for bio-based and low-VOC chemistries."},
    "agricultural-chemicals":{"market_size":"$250B global ag chemicals (2025)","cagr":"3–5% CAGR through 2030","drivers":"Food security, precision ag, biological solutions","commodity_tickers":["ZW=F","ZC=F"],"narrative":"Agricultural chemical demand is tied to global grain prices (ZW=F wheat, ZC=F corn) and planting seasons. Biologicals and precision agriculture are structural growth themes. Regulatory pressure on conventional chemistries is accelerating formulation R&D."},
    "biotechnology":{"market_size":"$500B global biotech (2025)","cagr":"7–10% CAGR through 2030","drivers":"Gene therapy, AI drug discovery, cell therapies","commodity_tickers":[],"narrative":"Biotech innovation accelerating with CRISPR therapeutics, ADC platforms, and AI-driven drug discovery. IRA pricing provisions create headwinds for large-cap biopharma but increase M&A appetite for innovative biotech assets."},
    "oil-gas-e-p":{"market_size":"$2T global upstream E&P (2025)","cagr":"1–3% CAGR through 2030","drivers":"Energy security, LNG exports, production discipline","commodity_tickers":["CL=F","NG=F"],"narrative":"E&P companies are prioritizing capital returns over growth. WTI (CL=F) and Henry Hub (NG=F) are the primary revenue drivers. LNG export capacity expansion is a medium-term catalyst. Energy transition creates long-term demand uncertainty."},
    "asset-management":{"market_size":"$130T global AUM (2025)","cagr":"5–7% CAGR through 2030","drivers":"Alternatives growth, private credit, passive flows","commodity_tickers":["GC=F"],"narrative":"Alternative investment firms (private equity, credit, infrastructure) are capturing fee-rich AUM from institutional allocators. ETF flows continue to pressure traditional active management fees."},
}
DEFAULT_SECULAR = {"market_size":"N/A","cagr":"N/A","drivers":"General economic growth","commodity_tickers":[],"narrative":"No industry-specific secular data available."}

COMMODITY_NAMES = {
    "CL=F":"WTI Crude Oil","NG=F":"Natural Gas","GC=F":"Gold",
    "SI=F":"Silver","HG=F":"Copper","ZW=F":"Wheat","ZC=F":"Corn","KC=F":"Coffee",
}
