# ================================================================
#  PANEL BUILDER — companion app for Quant AI Pro X v6.0
# ================================================================
#
#  Purpose: let a non-technical user assemble the panel CSV that
#  qapx_v6.py consumes, by picking companies from a searchable list
#  rather than hand-editing a spreadsheet.
#
#  Outputs TWO files, and both matter:
#    1. panel.csv        -> date,ticker,close,volume   (the price data)
#    2. sectors.py       -> the UNIVERSE dict for qapx_v6.py
#
#  The second is the one people forget. Without a sector map, every
#  stock falls to "Other" and sector-neutralisation silently stops
#  working -- the model keeps running and quietly becomes a levered
#  sector bet. The app refuses to let you export without it.
#
#  RUN:  streamlit run panel_builder.py
# ================================================================

from __future__ import annotations

import warnings
warnings.filterwarnings("ignore")

import io
import json
import time
from datetime import datetime

import numpy as np
import pandas as pd
import requests
import streamlit as st

try:
    import yfinance as yf
    YF_OK = True
except Exception:
    YF_OK = False


# ================================================================
#  1. TICKER REGISTRY  (ticker -> company name, sector)
# ================================================================

PSX = {
    "OGDC": ("Oil & Gas Development Company", "Energy"),
    "PPL": ("Pakistan Petroleum", "Energy"),
    "POL": ("Pakistan Oilfields", "Energy"),
    "MARI": ("Mari Petroleum", "Energy"),
    "PSO": ("Pakistan State Oil", "Energy"),
    "APL": ("Attock Petroleum", "Energy"),
    "SHEL": ("Shell Pakistan", "Energy"),
    "HTL": ("Hi-Tech Lubricants", "Energy"),
    "ATRL": ("Attock Refinery", "Energy"),
    "NRL": ("National Refinery", "Energy"),
    "CNERGY": ("Cnergyico PK", "Energy"),
    "HUBC": ("Hub Power Company", "Power"),
    "KAPCO": ("Kot Addu Power", "Power"),
    "NCPL": ("Nishat Chunian Power", "Power"),
    "NPL": ("Nishat Power", "Power"),
    "PKGP": ("Pakgen Power", "Power"),
    "ENGRO": ("Engro Corporation", "Fertiliser"),
    "EFERT": ("Engro Fertilizers", "Fertiliser"),
    "FFC": ("Fauji Fertilizer Company", "Fertiliser"),
    "FATIMA": ("Fatima Fertilizer", "Fertiliser"),
    "AGL": ("Agritech Limited", "Chemicals"),
    "EPCL": ("Engro Polymer & Chemicals", "Chemicals"),
    "LOTCHEM": ("Lotte Chemical Pakistan", "Chemicals"),
    "BERG": ("Berger Paints Pakistan", "Chemicals"),
    "ICL": ("ICI Pakistan / Chemical", "Chemicals"),
    "ARPL": ("Archroma Pakistan", "Chemicals"),
    "LUCK": ("Lucky Cement", "Cement"),
    "DGKC": ("D.G. Khan Cement", "Cement"),
    "MLCF": ("Maple Leaf Cement", "Cement"),
    "CHCC": ("Cherat Cement", "Cement"),
    "PIOC": ("Pioneer Cement", "Cement"),
    "FCCL": ("Fauji Cement", "Cement"),
    "ACPL": ("Attock Cement Pakistan", "Cement"),
    "KOHC": ("Kohat Cement", "Cement"),
    "BWCL": ("Bestway Cement", "Cement"),
    "GWLC": ("Gharibwal Cement", "Cement"),
    "HBL": ("Habib Bank", "Banks"),
    "UBL": ("United Bank", "Banks"),
    "MCB": ("MCB Bank", "Banks"),
    "NBP": ("National Bank of Pakistan", "Banks"),
    "BAHL": ("Bank AL Habib", "Banks"),
    "MEBL": ("Meezan Bank", "Banks"),
    "BAFL": ("Bank Alfalah", "Banks"),
    "AKBL": ("Askari Bank", "Banks"),
    "FABL": ("Faysal Bank", "Banks"),
    "BOP": ("Bank of Punjab", "Banks"),
    "SNBL": ("Soneri Bank", "Banks"),
    "JSBL": ("JS Bank", "Banks"),
    "SNGP": ("Sui Northern Gas Pipelines", "Utilities"),
    "SSGC": ("Sui Southern Gas Company", "Utilities"),
    "TRG": ("TRG Pakistan", "Technology"),
    "SYS": ("Systems Limited", "Technology"),
    "NETSOL": ("NetSol Technologies", "Technology"),
    "AVN": ("Avanceon Limited", "Technology"),
    "TPLP": ("TPL Properties", "Technology"),
    "PTC": ("Pakistan Telecommunication", "Telecom"),
    "ISL": ("International Steels", "Steel"),
    "ASTL": ("Amreli Steels", "Steel"),
    "MUGHAL": ("Mughal Iron & Steel", "Steel"),
    "INIL": ("International Industries", "Steel"),
    "AGHA": ("Agha Steel Industries", "Steel"),
    "INDU": ("Indus Motor Company", "Autos"),
    "HCAR": ("Honda Atlas Cars", "Autos"),
    "PSMC": ("Pak Suzuki Motor", "Autos"),
    "MTL": ("Millat Tractors", "Autos"),
    "AGTL": ("Al-Ghazi Tractors", "Autos"),
    "ATLH": ("Atlas Honda", "Autos"),
    "THALL": ("Thal Limited", "Autos"),
    "LOADS": ("Loads Limited", "Autos"),
    "GTYR": ("General Tyre & Rubber", "Autos"),
    "SEARL": ("The Searle Company", "Pharma"),
    "AGP": ("AGP Limited", "Pharma"),
    "HINOON": ("Highnoon Laboratories", "Pharma"),
    "GLAXO": ("GlaxoSmithKline Pakistan", "Pharma"),
    "ABOT": ("Abbott Laboratories Pakistan", "Pharma"),
    "FEROZ": ("Ferozsons Laboratories", "Pharma"),
    "CPHL": ("Citi Pharma", "Pharma"),
    "HALEON": ("Haleon Pakistan", "Pharma"),
    "NML": ("Nishat Mills", "Textile"),
    "NCL": ("Nishat Chunian", "Textile"),
    "GATM": ("Gul Ahmed Textile Mills", "Textile"),
    "ILP": ("Interloop Limited", "Textile"),
    "KTML": ("Kohinoor Textile Mills", "Textile"),
    "GADT": ("Gadoon Textile Mills", "Textile"),
    "NESTLE": ("Nestle Pakistan", "Food"),
    "UNITY": ("Unity Foods", "Food"),
    "NATF": ("National Foods", "Food"),
    "COLG": ("Colgate-Palmolive Pakistan", "Food"),
    "FFL": ("Fauji Foods", "Food"),
    "PAKT": ("Pakistan Tobacco", "Food"),
    "PKGS": ("Packages Limited", "Misc"),
    "GHGL": ("Ghani Glass", "Misc"),
    "TGL": ("Tariq Glass Industries", "Misc"),
    "PAEL": ("Pak Elektron", "Misc"),
    "SRVI": ("Service Industries", "Misc"),
    "IGIHL": ("IGI Holdings", "Insurance"),
    "JLICL": ("Jubilee Life Insurance", "Insurance"),
}

US = {
    "AAPL": ("Apple Inc.", "Technology"), "MSFT": ("Microsoft", "Technology"),
    "NVDA": ("NVIDIA", "Technology"), "AVGO": ("Broadcom", "Technology"),
    "ORCL": ("Oracle", "Technology"), "CRM": ("Salesforce", "Technology"),
    "ADBE": ("Adobe", "Technology"), "CSCO": ("Cisco Systems", "Technology"),
    "AMD": ("AMD", "Technology"), "INTC": ("Intel", "Technology"),
    "GOOGL": ("Alphabet", "Communication"), "META": ("Meta Platforms", "Communication"),
    "NFLX": ("Netflix", "Communication"), "DIS": ("Walt Disney", "Communication"),
    "T": ("AT&T", "Communication"), "VZ": ("Verizon", "Communication"),
    "AMZN": ("Amazon", "Consumer Disc"), "TSLA": ("Tesla", "Consumer Disc"),
    "HD": ("Home Depot", "Consumer Disc"), "MCD": ("McDonald's", "Consumer Disc"),
    "NKE": ("Nike", "Consumer Disc"), "SBUX": ("Starbucks", "Consumer Disc"),
    "LOW": ("Lowe's", "Consumer Disc"), "TJX": ("TJX Companies", "Consumer Disc"),
    "PG": ("Procter & Gamble", "Consumer Staples"), "KO": ("Coca-Cola", "Consumer Staples"),
    "PEP": ("PepsiCo", "Consumer Staples"), "WMT": ("Walmart", "Consumer Staples"),
    "COST": ("Costco", "Consumer Staples"), "MDLZ": ("Mondelez", "Consumer Staples"),
    "CL": ("Colgate-Palmolive", "Consumer Staples"), "PM": ("Philip Morris", "Consumer Staples"),
    "JPM": ("JPMorgan Chase", "Financials"), "BAC": ("Bank of America", "Financials"),
    "WFC": ("Wells Fargo", "Financials"), "GS": ("Goldman Sachs", "Financials"),
    "MS": ("Morgan Stanley", "Financials"), "BLK": ("BlackRock", "Financials"),
    "AXP": ("American Express", "Financials"), "SCHW": ("Charles Schwab", "Financials"),
    "JNJ": ("Johnson & Johnson", "Healthcare"), "UNH": ("UnitedHealth", "Healthcare"),
    "LLY": ("Eli Lilly", "Healthcare"), "PFE": ("Pfizer", "Healthcare"),
    "ABBV": ("AbbVie", "Healthcare"), "MRK": ("Merck", "Healthcare"),
    "TMO": ("Thermo Fisher", "Healthcare"), "AMGN": ("Amgen", "Healthcare"),
    "XOM": ("Exxon Mobil", "Energy"), "CVX": ("Chevron", "Energy"),
    "COP": ("ConocoPhillips", "Energy"), "SLB": ("Schlumberger", "Energy"),
    "EOG": ("EOG Resources", "Energy"), "PSX_US": ("Phillips 66", "Energy"),
    "CAT": ("Caterpillar", "Industrials"), "BA": ("Boeing", "Industrials"),
    "HON": ("Honeywell", "Industrials"), "UPS": ("United Parcel Service", "Industrials"),
    "GE": ("General Electric", "Industrials"), "LMT": ("Lockheed Martin", "Industrials"),
    "RTX": ("RTX Corporation", "Industrials"), "DE": ("Deere & Company", "Industrials"),
    "LIN": ("Linde", "Materials"), "SHW": ("Sherwin-Williams", "Materials"),
    "NEM": ("Newmont", "Materials"), "DOW": ("Dow Inc.", "Materials"),
    "NEE": ("NextEra Energy", "Utilities"), "DUK": ("Duke Energy", "Utilities"),
    "SO": ("Southern Company", "Utilities"), "AEP": ("American Electric Power", "Utilities"),
}

INDIA = {
    "RELIANCE": ("Reliance Industries", "Energy"), "ONGC": ("Oil & Natural Gas Corp", "Energy"),
    "BPCL": ("Bharat Petroleum", "Energy"), "IOC": ("Indian Oil Corp", "Energy"),
    "TCS": ("Tata Consultancy Services", "Technology"), "INFY": ("Infosys", "Technology"),
    "WIPRO": ("Wipro", "Technology"), "HCLTECH": ("HCL Technologies", "Technology"),
    "TECHM": ("Tech Mahindra", "Technology"),
    "HDFCBANK": ("HDFC Bank", "Banks"), "ICICIBANK": ("ICICI Bank", "Banks"),
    "SBIN": ("State Bank of India", "Banks"), "KOTAKBANK": ("Kotak Mahindra Bank", "Banks"),
    "AXISBANK": ("Axis Bank", "Banks"), "INDUSINDBK": ("IndusInd Bank", "Banks"),
    "HINDUNILVR": ("Hindustan Unilever", "Consumer Staples"),
    "ITC": ("ITC Limited", "Consumer Staples"), "NESTLEIND": ("Nestle India", "Consumer Staples"),
    "BRITANNIA": ("Britannia Industries", "Consumer Staples"),
    "MARUTI": ("Maruti Suzuki", "Autos"), "M&M": ("Mahindra & Mahindra", "Autos"),
    "TATAMOTORS": ("Tata Motors", "Autos"), "BAJAJ-AUTO": ("Bajaj Auto", "Autos"),
    "EICHERMOT": ("Eicher Motors", "Autos"), "HEROMOTOCO": ("Hero MotoCorp", "Autos"),
    "SUNPHARMA": ("Sun Pharmaceutical", "Pharma"), "DRREDDY": ("Dr. Reddy's Labs", "Pharma"),
    "CIPLA": ("Cipla", "Pharma"), "DIVISLAB": ("Divi's Laboratories", "Pharma"),
    "ULTRACEMCO": ("UltraTech Cement", "Cement"), "SHREECEM": ("Shree Cement", "Cement"),
    "GRASIM": ("Grasim Industries", "Cement"),
    "TATASTEEL": ("Tata Steel", "Steel"), "JSWSTEEL": ("JSW Steel", "Steel"),
    "HINDALCO": ("Hindalco Industries", "Materials"),
    "NTPC": ("NTPC Limited", "Power"), "POWERGRID": ("Power Grid Corp", "Power"),
    "LT": ("Larsen & Toubro", "Industrials"), "ADANIPORTS": ("Adani Ports", "Industrials"),
    "BHARTIARTL": ("Bharti Airtel", "Telecom"),
}

MARKETS = {
    "Pakistan (PSX)": {"reg": PSX, "suffix": ".KA", "ccy": "PKR",
                       "cost_hint": 60, "psx_native": True},
    "United States":  {"reg": US, "suffix": "", "ccy": "USD",
                       "cost_hint": 8, "psx_native": False},
    "India (NSE)":    {"reg": INDIA, "suffix": ".NS", "ccy": "INR",
                       "cost_hint": 25, "psx_native": False},
}


# ================================================================
#  2. PAGE STYLE
# ================================================================

st.set_page_config(page_title="Panel Builder · Quant AI Pro X",
                   page_icon="⬡", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=DM+Sans:wght@300;400;500;600&display=swap');
*, html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
.stApp { background:#080c14; color:#dde4f0; }
div[data-testid="stSidebar"] { background:#0c1220; border-right:1px solid #182035; }
.sec-head { font-family:'DM Mono',monospace; font-size:.78rem; font-weight:500;
            color:#00c896; letter-spacing:2px; text-transform:uppercase;
            border-bottom:1px solid #182035; padding-bottom:.4rem; margin-bottom:1rem; }
.kpi-card { background:#0e1626; border:1px solid #182035; border-radius:10px; padding:1rem 1.2rem; }
.kpi-val { font-family:'DM Mono',monospace; font-size:1.45rem; color:#00c896; }
.kpi-lbl { color:#4b6082; font-size:.68rem; text-transform:uppercase;
           letter-spacing:1px; margin-top:.2rem; }
.kpi-sub { color:#4b6082; font-size:.7rem; }
.strip-info { background:#031a14; border:1px solid #064e3b; border-radius:6px;
              padding:.6rem 1rem; color:#34d399; font-size:.82rem; margin-bottom:.8rem; }
.strip-warn { background:#1a1003; border:1px solid #78350f; border-radius:6px;
              padding:.6rem 1rem; color:#fbbf24; font-size:.82rem; margin-bottom:.8rem; }
.strip-err  { background:#2d0a0a; border:1px solid #7f1d1d; border-radius:6px;
              padding:.6rem 1rem; color:#f87171; font-size:.82rem; margin-bottom:.8rem; }
</style>
""", unsafe_allow_html=True)


def kpi(col, label, value, sub=""):
    col.markdown(f"<div class='kpi-card'><div class='kpi-val'>{value}</div>"
                 f"<div class='kpi-sub'>{sub}</div>"
                 f"<div class='kpi-lbl'>{label}</div></div>", unsafe_allow_html=True)


# ================================================================
#  3. FETCHERS
# ================================================================

PSX_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
    "X-Requested-With": "XMLHttpRequest",
    "Referer": "https://dps.psx.com.pk/",
    "Accept": "application/json, text/javascript, */*; q=0.01",
}


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_psx(ticker: str, years: int):
    start = pd.Timestamp.now() - pd.Timedelta(days=365 * years)
    for url in (f"https://dps.psx.com.pk/historical/{ticker}",
                f"https://dps.psx.com.pk/timeseries/eod/{ticker}"):
        try:
            r = requests.get(url, headers=PSX_HEADERS, timeout=12)
            if r.status_code in (429, 503, 502):
                time.sleep(1.5)
                continue
            r.raise_for_status()
            p = r.json()
            rows = (p.get("data") or p.get("quotes") or p.get("history")
                    or (p if isinstance(p, list) else None))
            if not rows or len(rows) < 60:
                continue
            df = pd.DataFrame(rows)
            df.columns = [str(c).lower().strip() for c in df.columns]
            cm = {}
            for c in df.columns:
                if any(k in c for k in ("date", "time")):
                    cm[c] = "date"
                elif any(k in c for k in ("close", "last", "ltp")):
                    cm[c] = "close"
                elif "vol" in c:
                    cm[c] = "volume"
            df = df.rename(columns=cm)
            if not {"date", "close", "volume"}.issubset(df.columns):
                continue
            df["date"] = pd.to_datetime(df["date"], errors="coerce")
            df = df.dropna(subset=["date"])
            df = df[["date", "close", "volume"]].apply(
                lambda s: pd.to_numeric(s, errors="coerce") if s.name != "date" else s)
            df = df.dropna()
            df = df[df["date"] >= start]
            if len(df) >= 60:
                df["ticker"] = ticker
                return df
        except Exception:
            continue
    return None


@st.cache_data(ttl=1800, show_spinner=False)
def yf_selftest():
    """Can this host reach Yahoo at all? Distinguishes 'no network' from
    'ticker has no data' -- two problems with completely different fixes."""
    if not YF_OK:
        return False, "yfinance is not installed (add it to requirements.txt, then Reboot app)"
    try:
        d = yf.download("AAPL", period="1mo", progress=False, auto_adjust=True)
        if d is None or d.empty:
            return False, "Reached yfinance but AAPL returned no rows — Yahoo is blocking this host"
        return True, f"OK — AAPL returned {len(d)} rows"
    except Exception as e:
        return False, f"{type(e).__name__}: {str(e)[:160]}"


def _wide_to_long(d, wanted):
    """Convert a yf.download frame to long format WITHOUT .stack().
    stack() changed behaviour across pandas 2.x and silently returns
    the wrong shape on some versions — this loop is version-proof."""
    if d is None or d.empty:
        return pd.DataFrame()
    if not isinstance(d.columns, pd.MultiIndex):
        d = pd.concat({c: d[[c]].rename(columns={c: wanted[0]}) for c in d.columns}, axis=1)
        d.columns = pd.MultiIndex.from_tuples([(a, wanted[0]) for a, _ in d.columns])
    lvl0 = set(d.columns.get_level_values(0))
    if "Close" not in lvl0:
        return pd.DataFrame()
    close = d["Close"]
    vol = d["Volume"] if "Volume" in lvl0 else close * np.nan
    if isinstance(close, pd.Series):
        close = close.to_frame(wanted[0])
        vol = vol.to_frame(wanted[0])
    out = []
    for t in close.columns:
        v = vol[t] if t in vol.columns else pd.Series(np.nan, index=close.index)
        f = pd.DataFrame({"date": close.index, "ticker": t,
                          "close": close[t].values, "volume": v.values})
        f = f.dropna(subset=["close"])
        if len(f) >= 60:
            out.append(f)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_yf(symbols: tuple, years: int, adjust: bool):
    """Bulk download, then per-ticker retry for whatever the bulk call
    missed. Returns (panel, diagnostics) -- never silently empty."""
    diag = []
    if not YF_OK:
        return pd.DataFrame(), [{"ticker": "ALL", "rows": 0,
                                 "status": "yfinance not installed"}]

    panel = pd.DataFrame()
    try:
        d = yf.download(list(symbols), period=f"{years}y", auto_adjust=adjust,
                        progress=False, threads=True)
        panel = _wide_to_long(d, list(symbols))
    except Exception as e:
        diag.append({"ticker": "BULK", "rows": 0,
                     "status": f"bulk failed: {type(e).__name__}: {str(e)[:80]}"})

    got = set(panel["ticker"].unique()) if not panel.empty else set()
    missing = [s for s in symbols if s not in got]

    # per-ticker retry for the stragglers
    extra = []
    for s in missing[:80]:
        try:
            h = yf.Ticker(s).history(period=f"{years}y", auto_adjust=adjust)
            if h is None or h.empty:
                diag.append({"ticker": s, "rows": 0, "status": "no rows returned"})
                continue
            h = h.reset_index()
            dcol = "Date" if "Date" in h.columns else h.columns[0]
            f = pd.DataFrame({"date": pd.to_datetime(h[dcol]), "ticker": s,
                              "close": pd.to_numeric(h["Close"], errors="coerce"),
                              "volume": pd.to_numeric(h.get("Volume", np.nan),
                                                      errors="coerce")}).dropna(subset=["close"])
            if len(f) < 60:
                diag.append({"ticker": s, "rows": len(f), "status": "under 60 rows — too short"})
                continue
            extra.append(f)
            diag.append({"ticker": s, "rows": len(f), "status": "ok (per-ticker retry)"})
        except Exception as e:
            diag.append({"ticker": s, "rows": 0,
                         "status": f"{type(e).__name__}: {str(e)[:60]}"})

    if extra:
        panel = pd.concat([panel] + extra, ignore_index=True) if not panel.empty \
                else pd.concat(extra, ignore_index=True)
    for t in got:
        diag.append({"ticker": t, "rows": int((panel["ticker"] == t).sum()),
                     "status": "ok (bulk)"})
    return panel, diag


# ================================================================
#  4. VALIDATION  — the gate between "a CSV" and "a usable panel"
# ================================================================

def validate(panel: pd.DataFrame, sectors: dict, min_names=30, min_days=504):
    """Returns (issues, stats). issues = list of (severity, message)."""
    issues = []
    close = panel.pivot_table(index="date", columns="ticker", values="close")
    n_names, n_days = close.shape[1], close.shape[0]

    if n_names < min_names:
        issues.append(("error",
            f"Only **{n_names} names**. Cross-sectional ranking needs breadth — "
            f"below ~{min_names} the per-date ranking is mostly noise and the "
            f"information ratio cannot materialise. Add more names."))
    if n_days < min_days:
        issues.append(("error",
            f"Only **{n_days} trading days** (~{n_days/252:.1f} years). The 12-1 "
            f"momentum signal alone needs 252 days before it produces a value, and "
            f"walk-forward validation needs several years on top. Extend history."))

    cov = close.notna().mean()
    thin = cov[cov < 0.60]
    if len(thin):
        issues.append(("warning",
            f"{len(thin)} names have under 60% date coverage "
            f"({', '.join(thin.index[:6])}{'...' if len(thin) > 6 else ''}). "
            f"These will be dropped by the risk model."))

    rets = close.pct_change()
    jumps = (rets.abs() > 0.15).sum()
    bad = jumps[jumps > 3]
    if len(bad):
        issues.append(("warning",
            f"{len(bad)} names show more than 3 single-day moves above 15% "
            f"({', '.join(bad.index[:6])}). Usually unadjusted splits, bonus "
            f"shares or rights issues — not real returns."))

    zero_vol = (panel["volume"] <= 0).mean()
    if zero_vol > 0.05:
        issues.append(("warning",
            f"{zero_vol*100:.1f}% of rows have zero volume — untraded days. "
            f"Quant AI Pro X masks these, but heavy illiquidity limits what you "
            f"can actually trade."))

    missing_sec = [t for t in close.columns if t not in sectors]
    if missing_sec:
        issues.append(("error",
            f"{len(missing_sec)} tickers have no sector mapping "
            f"({', '.join(missing_sec[:6])}). Without it, sector-neutralisation "
            f"silently stops working and the model becomes a sector bet."))

    sec_counts = pd.Series([sectors.get(t, "Other") for t in close.columns]).value_counts()
    thin_sec = sec_counts[sec_counts < 3]
    if len(thin_sec):
        issues.append(("warning",
            f"Sectors with fewer than 3 names cannot be neutralised: "
            f"{', '.join(thin_sec.index)}. Either add names or merge them."))

    dup = panel.duplicated(subset=["date", "ticker"]).sum()
    if dup:
        issues.append(("error", f"{dup} duplicate date/ticker rows. Deduplicate before export."))

    stats = {
        "names": n_names, "days": n_days,
        "coverage": float(close.notna().mean().mean()),
        "start": close.index.min(), "end": close.index.max(),
        "sectors": int(sec_counts.shape[0]),
        "mean_rho": float(np.nanmean(
            rets.corr().values[np.triu_indices(n_names, 1)])) if n_names > 2 else np.nan,
    }
    return issues, stats


# ================================================================
#  5. SIDEBAR
# ================================================================

with st.sidebar:
    st.markdown("#### ⬡ PANEL BUILDER")
    st.caption("Builds the CSV that Quant AI Pro X consumes")
    st.divider()

    market = st.selectbox("Market", list(MARKETS.keys()), index=0)
    cfg = MARKETS[market]
    years = st.selectbox("History (years)", [3, 5, 7, 10], index=1)

    if cfg["psx_native"]:
        source = st.radio("Source", ["PSX (dps.psx.com.pk)", "Yahoo Finance (.KA)"], index=0)
    else:
        source = "Yahoo Finance"
        st.markdown("<div class='strip-info'>Yahoo Finance, split- and "
                    "dividend-adjusted.</div>", unsafe_allow_html=True)

    adjust = st.toggle("Auto-adjust for splits & dividends", value=True,
                       help="Leave ON. Unadjusted prices create fake ±50% return "
                            "spikes that corrupt momentum and volatility signals.")
    st.divider()
    st.caption(f"Currency: **{cfg['ccy']}** · suggested cost: "
               f"**{cfg['cost_hint']} bps** round trip")


# ================================================================
#  6. MAIN
# ================================================================

st.markdown(
    "<h1 style='font-family:DM Mono,monospace;font-size:1.75rem;color:#00c896;"
    "margin-bottom:0;letter-spacing:-1px'>⬡ PANEL BUILDER</h1>"
    "<p style='font-family:DM Mono,monospace;font-size:.72rem;color:#2d3f5c;"
    "margin-top:.2rem'>PICK COMPANIES → FETCH PRICES → VALIDATE → EXPORT</p>",
    unsafe_allow_html=True)

reg = cfg["reg"]
reg_df = pd.DataFrame(
    [{"Ticker": t, "Company": v[0], "Sector": v[1]} for t, v in reg.items()]
).sort_values(["Sector", "Ticker"]).reset_index(drop=True)

tab_pick, tab_fetch, tab_export = st.tabs(
    ["1️⃣ Choose companies", "2️⃣ Fetch & validate", "3️⃣ Export"])

# ---------------- TAB 1 : PICK ----------------------------------
with tab_pick:
    st.markdown('<div class="sec-head">◈ SELECT YOUR UNIVERSE</div>',
                unsafe_allow_html=True)

    c1, c2, c3 = st.columns([2, 1, 1])
    search = c1.text_input("Search by ticker, company or sector", "")
    sector_filter = c2.multiselect("Filter sector", sorted(reg_df["Sector"].unique()))
    preset = c3.selectbox("Quick preset", ["— none —", "Select all",
                                           "Largest sectors only", "Clear all"])

    view = reg_df.copy()
    if search:
        s = search.lower()
        view = view[view.apply(lambda r: s in " ".join(map(str, r)).lower(), axis=1)]
    if sector_filter:
        view = view[view["Sector"].isin(sector_filter)]

    if "picked" not in st.session_state or st.session_state.get("mkt") != market:
        st.session_state["picked"] = set(reg_df["Ticker"])
        st.session_state["mkt"] = market
    if preset == "Select all":
        st.session_state["picked"] = set(reg_df["Ticker"])
    elif preset == "Clear all":
        st.session_state["picked"] = set()
    elif preset == "Largest sectors only":
        big = reg_df["Sector"].value_counts()
        big = big[big >= 5].index
        st.session_state["picked"] = set(reg_df[reg_df["Sector"].isin(big)]["Ticker"])

    view = view.assign(Include=[t in st.session_state["picked"] for t in view["Ticker"]])
    edited = st.data_editor(
        view[["Include", "Ticker", "Company", "Sector"]],
        use_container_width=True, hide_index=True, height=430,
        column_config={"Include": st.column_config.CheckboxColumn("✓", width="small"),
                       "Ticker": st.column_config.TextColumn(disabled=True),
                       "Company": st.column_config.TextColumn(disabled=True, width="large"),
                       "Sector": st.column_config.TextColumn(disabled=True)},
        key=f"editor_{market}")

    picked = set(st.session_state["picked"])
    picked -= set(view["Ticker"])
    picked |= set(edited[edited["Include"]]["Ticker"])
    st.session_state["picked"] = picked

    sel = sorted(picked)
    c = st.columns(4)
    kpi(c[0], "Selected", f"{len(sel)}", f"of {len(reg_df)} available")
    n_sec = len({reg[t][1] for t in sel}) if sel else 0
    kpi(c[1], "Sectors", f"{n_sec}")
    thin = 0
    if sel:
        sc = pd.Series([reg[t][1] for t in sel]).value_counts()
        thin = int((sc < 3).sum())
    kpi(c[2], "Thin sectors", f"{thin}", "<3 names, cannot neutralise")
    kpi(c[3], "Status", "✅ OK" if len(sel) >= 30 else "⚠️ Too few",
        "need ≥30 for cross-section")

    if len(sel) < 30:
        st.markdown(
            "<div class='strip-warn'>Fewer than 30 names. This tool ranks stocks "
            "<b>against each other</b> — with a small universe the ranking is noise, "
            "and no amount of model quality fixes it. Breadth is the input, not a "
            "nice-to-have.</div>", unsafe_allow_html=True)

    st.markdown("**Add tickers not in the list** (comma-separated). "
                "You must supply a sector for each.")
    ca, cb = st.columns(2)
    custom_t = ca.text_input("Extra tickers", "", placeholder="ABCD, EFGH")
    custom_s = cb.text_input("Sector for those", "", placeholder="Cement")
    custom = {}
    if custom_t.strip() and custom_s.strip():
        for t in [x.strip().upper() for x in custom_t.split(",") if x.strip()]:
            custom[t] = (t, custom_s.strip())
    st.session_state["custom"] = custom

# ---------------- TAB 2 : FETCH ---------------------------------
with tab_fetch:
    st.markdown('<div class="sec-head">◈ FETCH PRICE HISTORY</div>',
                unsafe_allow_html=True)
    sel = sorted(st.session_state.get("picked", set())) + \
          sorted(st.session_state.get("custom", {}).keys())

    if not sel:
        st.markdown("<div class='strip-warn'>Nothing selected — go back to step 1."
                    "</div>", unsafe_allow_html=True)
    else:
        st.write(f"Ready to fetch **{len(sel)}** tickers · {years} years · {source}")

        if st.button("🔌 Test connection first", use_container_width=True):
            ok, msg = yf_selftest()
            st.markdown(f"<div class='strip-{'info' if ok else 'err'}'>"
                        f"<b>Yahoo Finance:</b> {msg}</div>", unsafe_allow_html=True)

        if st.button("⬇ FETCH DATA", type="primary", use_container_width=True):
            frames, failed, diag = [], [], []
            panel = pd.DataFrame()

            if source.startswith("PSX"):
                prog = st.progress(0.0)
                for i, t in enumerate(sel):
                    d = fetch_psx(t, years)
                    if d is not None:
                        frames.append(d)
                        diag.append({"ticker": t, "rows": len(d), "status": "ok (PSX)"})
                    else:
                        failed.append(t)
                        diag.append({"ticker": t, "rows": 0,
                                     "status": "PSX endpoint returned nothing"})
                    prog.progress((i + 1) / len(sel), text=f"{t} ({i+1}/{len(sel)})")
                prog.empty()
                panel = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
            else:
                with st.spinner("Downloading from Yahoo Finance..."):
                    syms = tuple(f"{t}{cfg['suffix']}" for t in sel)
                    panel, diag = fetch_yf(syms, years, adjust)
                if panel is not None and not panel.empty and cfg["suffix"]:
                    panel["ticker"] = panel["ticker"].str.replace(
                        cfg["suffix"], "", regex=False)
                got = set(panel["ticker"]) if panel is not None and not panel.empty else set()
                failed = sorted(set(sel) - got)

            st.session_state["diag"] = pd.DataFrame(diag) if diag else pd.DataFrame()

            if panel is None or panel.empty:
                ok, msg = (True, "") if source.startswith("PSX") else yf_selftest()
                if source.startswith("PSX"):
                    reason = ("PSX endpoints (dps.psx.com.pk) did not respond. They are "
                              "frequently blocked from cloud hosts. Switch the source to "
                              "Yahoo Finance in the sidebar.")
                elif not ok:
                    reason = f"Yahoo Finance is unreachable from this host — {msg}"
                else:
                    reason = ("Yahoo Finance is reachable, but none of your selected "
                              "tickers returned data. For PSX, Yahoo only covers large "
                              "caps — try OGDC, LUCK, HBL, MCB, ENGRO, PSO, FFC, MEBL. "
                              "See the diagnostics table below for the exact reason "
                              "per ticker.")
                st.markdown(f"<div class='strip-err'>❌ No data returned.<br>{reason}"
                            f"</div>", unsafe_allow_html=True)
            else:
                panel["date"] = pd.to_datetime(panel["date"])
                try:
                    panel["date"] = panel["date"].dt.tz_localize(None)
                except (TypeError, AttributeError):
                    panel["date"] = panel["date"].dt.tz_convert(None)
                panel = panel[["date", "ticker", "close", "volume"]].dropna(subset=["close"])
                panel["volume"] = panel["volume"].fillna(0)
                panel = panel.drop_duplicates(subset=["date", "ticker"])
                st.session_state["panel"] = panel
                st.session_state["failed"] = failed
                st.markdown(f"<div class='strip-info'>✅ Loaded "
                            f"<b>{panel['ticker'].nunique()}</b> tickers, "
                            f"<b>{len(panel):,}</b> rows.</div>", unsafe_allow_html=True)

        dg = st.session_state.get("diag")
        if dg is not None and not dg.empty:
            with st.expander("🔍 Per-ticker diagnostics — why each ticker succeeded or failed",
                             expanded=("panel" not in st.session_state)):
                st.dataframe(dg.sort_values("rows"), use_container_width=True,
                             hide_index=True)

    panel = st.session_state.get("panel")
    if panel is not None and not panel.empty:
        allreg = {**{t: v for t, v in reg.items()},
                  **st.session_state.get("custom", {})}
        sectors = {t: allreg[t][1] for t in panel["ticker"].unique() if t in allreg}
        issues, stats = validate(panel, sectors)
        st.session_state["sectors"] = sectors

        st.markdown('<div class="sec-head">◈ PANEL SUMMARY</div>', unsafe_allow_html=True)
        c = st.columns(5)
        kpi(c[0], "Names", f"{stats['names']}")
        kpi(c[1], "Trading days", f"{stats['days']}", f"~{stats['days']/252:.1f} years")
        kpi(c[2], "Coverage", f"{stats['coverage']*100:.0f}%")
        kpi(c[3], "Sectors", f"{stats['sectors']}")
        kpi(c[4], "Mean ρ", f"{stats['mean_rho']:.3f}" if np.isfinite(stats['mean_rho']) else "—",
            "diversification headroom")

        failed = st.session_state.get("failed", [])
        if failed:
            st.markdown(f"<div class='strip-warn'>{len(failed)} tickers returned no "
                        f"data: {', '.join(failed[:12])}"
                        f"{'...' if len(failed) > 12 else ''}</div>",
                        unsafe_allow_html=True)

        st.markdown('<div class="sec-head">◈ VALIDATION</div>', unsafe_allow_html=True)
        blockers = [m for s, m in issues if s == "error"]
        if not issues:
            st.markdown("<div class='strip-info'>✅ No issues found. Panel is ready "
                        "to export.</div>", unsafe_allow_html=True)
        for sev, msg in issues:
            st.markdown(f"<div class='strip-{'err' if sev=='error' else 'warn'}'>"
                        f"{msg}</div>", unsafe_allow_html=True)
        st.session_state["blockers"] = blockers

        st.markdown('<div class="sec-head">◈ PREVIEW</div>', unsafe_allow_html=True)
        st.dataframe(panel.tail(12), use_container_width=True, hide_index=True)

# ---------------- TAB 3 : EXPORT --------------------------------
with tab_export:
    panel = st.session_state.get("panel")
    if panel is None or panel.empty:
        st.markdown("<div class='strip-warn'>Fetch data first (step 2)."
                    "</div>", unsafe_allow_html=True)
    else:
        blockers = st.session_state.get("blockers", [])
        sectors = st.session_state.get("sectors", {})

        if blockers:
            st.markdown(f"<div class='strip-err'>⛔ {len(blockers)} blocking issue(s) "
                        "from validation. You can still export, but the results in "
                        "Quant AI Pro X will not be trustworthy — fix these first."
                        "</div>", unsafe_allow_html=True)

        st.markdown('<div class="sec-head">◈ FILE 1 — PANEL CSV</div>',
                    unsafe_allow_html=True)
        st.markdown("Upload this in Quant AI Pro X under *Data Source → Panel CSV*.")
        csv = panel.sort_values(["date", "ticker"]).to_csv(index=False)
        st.download_button("⬇ Download panel.csv", csv,
                           f"panel_{market.split()[0].lower()}_{datetime.now():%Y%m%d}.csv",
                           "text/csv", type="primary", use_container_width=True)

        st.markdown('<div class="sec-head">◈ FILE 2 — SECTOR MAP</div>',
                    unsafe_allow_html=True)
        st.markdown(
            "<div class='strip-warn'>Do not skip this. Paste the block below over the "
            "<code>UNIVERSE</code> dict at the top of <code>qapx_v6.py</code>. Without "
            "it every stock is labelled \"Other\", sector-neutralisation stops working, "
            "and your stock picks quietly become a sector bet.</div>",
            unsafe_allow_html=True)
        lines = ["UNIVERSE = {"]
        for sec in sorted(set(sectors.values())):
            lines.append(f"    # {sec}")
            row = [f'"{t}": "{s}"' for t, s in sorted(sectors.items()) if s == sec]
            for i in range(0, len(row), 3):
                lines.append("    " + ", ".join(row[i:i+3]) + ",")
        lines.append("}")
        code = "\n".join(lines)
        st.code(code, language="python")
        st.download_button("⬇ Download sectors.py", code, "sectors.py", "text/plain",
                           use_container_width=True)

        st.markdown('<div class="sec-head">◈ SETTINGS TO USE IN QUANT AI PRO X</div>',
                    unsafe_allow_html=True)
        st.markdown(f"""
| Setting | Value | Why |
|---|---|---|
| Round-trip cost | **{cfg['cost_hint']} bps** | typical for {market} |
| Turnover cap | **1.00 on first run**, then 0.20 | no existing book to preserve |
| Max weight per name | 5% | with {len(sectors)} names |
| Horizon / rebalance | 21 / 21 | monthly, matches the signal decay |
| Configurations tried | count honestly | feeds the Deflated Sharpe |
""")

        st.markdown('<div class="sec-head">◈ SAVE THIS UNIVERSE</div>',
                    unsafe_allow_html=True)
        st.download_button(
            "⬇ Download universe.json (reload it next time)",
            json.dumps({"market": market, "years": years,
                        "tickers": sorted(sectors.keys()),
                        "sectors": sectors,
                        "built": datetime.now().isoformat()}, indent=2),
            "universe.json", "application/json", use_container_width=True)

st.markdown(
    "<div style='margin-top:2.5rem;padding-top:1rem;border-top:1px solid #182035;"
    "font-family:DM Mono,monospace;font-size:.7rem;color:#2d3f5c;text-align:center'>"
    "PANEL BUILDER · companion to Quant AI Pro X v6.0</div>",
    unsafe_allow_html=True)
