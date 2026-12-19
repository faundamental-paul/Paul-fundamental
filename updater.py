"""Autonomous G8 FX Macro & AI Feed Updater — Full Live Parallel Edition."""

from __future__ import annotations

import datetime as dt
import json
import math
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from email.utils import parsedate_to_datetime
from typing import Any

G8 = ["USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"]

TIER1_SOURCES = (
    "reuters",
    "bloomberg",
    "financial times",
    "wall street journal",
    "wsj",
    "cnbc",
    "fxstreet",
    "marketwatch",
    "investing.com",
    "forexlive",
    "dailyfx",
    "actionforex",
    "barron's",
    "barrons",
    "economist",
    "nikkei",
    "zerohedge",
)

DEFAULT_PROFILES: dict[str, dict[str, Any]] = {
    "USD": {
        "bank": "Federal Reserve (FOMC)",
        "score": 80,
        "bias": "BULLISH",
        "stance": "Hawkish Hold",
        "policy": None,
        "y10": 4.96,
        "real10y": 1.28,
        "cpi": 3.68,
        "unemp": 4.0,
        "reerValuation": "FAIR VALUE",
        "reerDeviationPct": 1.4,
        "theRead": "FOMC maintains a data-dependent posture while monitoring core services inflation.",
        "thesisSummary": "US growth and real yields remain a central reference point across G8.",
    },
    "EUR": {
        "bank": "European Central Bank (ECB)",
        "score": 31,
        "bias": "BEARISH",
        "stance": "Dovish Easing",
        "policy": None,
        "y10": 2.74,
        "real10y": -0.96,
        "cpi": 3.70,
        "unemp": 6.6,
        "reerValuation": "FAIR VALUE",
        "reerDeviationPct": -0.5,
        "theRead": "ECB balances sluggish industrial momentum against services price stickiness.",
        "thesisSummary": "Eurozone rate differentials weigh on single-currency carry.",
    },
    "GBP": {
        "bank": "Bank of England (BoE)",
        "score": 62,
        "bias": "BULLISH",
        "stance": "Gradual Cut",
        "policy": None,
        "y10": 4.65,
        "real10y": 1.05,
        "cpi": 3.60,
        "unemp": 4.6,
        "reerValuation": "FAIR VALUE",
        "reerDeviationPct": 1.2,
        "theRead": "BoE MPC remains cautious on domestic wage persistence.",
        "thesisSummary": "Gilt yield support offsets periodic growth moderation.",
    },
    "JPY": {
        "bank": "Bank of Japan (BoJ)",
        "score": 27,
        "bias": "BEARISH",
        "stance": "Ultra-Gradual",
        "policy": None,
        "y10": 1.62,
        "real10y": -0.68,
        "cpi": 2.30,
        "unemp": 2.4,
        "reerValuation": "UNDERVALUED",
        "reerDeviationPct": -11.4,
        "theRead": "BoJ normalizes gradually while watching FX volatility and wage prints.",
        "thesisSummary": "Negative real yields keep funding dynamics in focus.",
    },
    "CHF": {
        "bank": "Swiss National Bank (SNB)",
        "score": 72,
        "bias": "BULLISH",
        "stance": "Defensive Floor",
        "policy": None,
        "y10": 0.52,
        "real10y": -0.88,
        "cpi": 1.40,
        "unemp": 2.6,
        "reerValuation": "FAIR VALUE",
        "reerDeviationPct": 1.8,
        "theRead": "SNB prioritizes price stability and remains ready for FX operations if needed.",
        "thesisSummary": "Safe-haven demand supports CHF during risk-off episodes.",
    },
    "AUD": {
        "bank": "Reserve Bank of Australia (RBA)",
        "score": 48,
        "bias": "NEUTRAL",
        "stance": "Cautious Hold",
        "policy": None,
        "y10": 4.78,
        "real10y": -0.12,
        "cpi": 4.90,
        "unemp": 4.9,
        "reerValuation": "FAIR VALUE",
        "reerDeviationPct": -0.8,
        "theRead": "RBA keeps policy restrictive until underlying inflation cools durably.",
        "thesisSummary": "Commodity beta and VIX sensitivity drive two-way flows.",
    },
    "NZD": {
        "bank": "Reserve Bank of New Zealand (RBNZ)",
        "score": 35,
        "bias": "BEARISH",
        "stance": "Dovish Easing",
        "policy": None,
        "y10": 4.55,
        "real10y": 0.85,
        "cpi": 3.70,
        "unemp": 5.7,
        "reerValuation": "UNDERVALUED",
        "reerDeviationPct": -3.5,
        "theRead": "RBNZ tracks domestic spare capacity and labor market slack.",
        "thesisSummary": "External terms of trade and risk appetite shape NZD.",
    },
    "CAD": {
        "bank": "Bank of Canada (BoC)",
        "score": 52,
        "bias": "NEUTRAL",
        "stance": "Neutral Hold",
        "policy": None,
        "y10": 3.48,
        "real10y": 0.38,
        "cpi": 3.10,
        "unemp": 6.4,
        "reerValuation": "UNDERVALUED",
        "reerDeviationPct": -3.2,
        "theRead": "BoC evaluates inflation and housing transmission meeting by meeting.",
        "thesisSummary": "Crude oil correlation anchors CAD relative to energy importers.",
    },
}


def _http_get_text(url: str, timeout: int = 10) -> str:
    """Fetch plain text/JSON/CSV/XML with browser-like headers and error handling."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; AetherG8Updater/3.0)",
            "Accept": "application/json,text/csv,text/xml,application/xml,text/plain,*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def load_existing_feed(path: str = "feed.json") -> dict[str, Any]:
    """Load existing feed.json safely."""
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
    except Exception as exc:
        print(f"[WARN] Could not read {path}: {exc}")
    return {}


def _parse_num(val: Any) -> float | None:
    """Parse numeric values with optional K/M/B/% suffixes."""
    if val is None:
        return None
    s = str(val).strip().replace(",", "")
    if not s or s.lower() in ("—", "-", "pending", "n/a", "scheduled"):
        return None
    m = re.search(r"(-?\d+(?:\.\d+)?)", s)
    if not m:
        return None
    num = float(m.group(1))
    low = s.lower()
    if low.endswith("b"):
        num *= 1e9
    elif low.endswith("m"):
        num *= 1e6
    elif low.endswith("k"):
        num *= 1e3
    return num


def _classify_pillar(title: str) -> str:
    t = title.lower()
    if any(k in t for k in ("cpi", "pce", "ppi", "inflation", "prices", "hicp")):
        return "INFLATION"
    if any(k in t for k in ("payroll", "nfp", "unemployment", "job", "employment", "wage", "earnings", "jolts", "claimant", "adp", "shunto", "labor cost")):
        return "LABOR"
    if any(k in t for k in ("rate decision", "interest rate", "cash rate", "deposit facility", "official bank rate", "overnight rate", "fomc", "ecb", "boe", "boj", "snb", "rba", "rbnz", "boc", "minutes", "sight deposit", "dot plot", "summary of")):
        return "CENTRAL BANK"
    if any(k in t for k in ("spread", "bund", "gilt", "jgb", "auction", "rig count", "ttf", "gas", "tic ", "budget", "intervention", "iron ore", "fonterra", "dairy", "mortgage")):
        return "MARKET CONTEXT"
    return "GROWTH"


# Canonical G8 macroeconomic + Market Context scorecard rows (MoM/YoY/QoQ separated)
MACRO_TABLE_SPEC: dict[str, list[tuple[str, str, str, tuple[str, ...]]]] = {
    "USD": [
        # INFLATION
        ("Core PCE Price Index MoM", "INFLATION", "HIGH", ("core pce", "mom")),
        ("Core PCE Price Index YoY", "INFLATION", "HIGH", ("core pce", "yoy")),
        ("Headline CPI MoM", "INFLATION", "HIGH", ("cpi mom",)),
        ("Headline CPI YoY", "INFLATION", "HIGH", ("cpi yoy",)),
        ("Core CPI MoM", "INFLATION", "HIGH", ("core cpi", "mom")),
        ("Core CPI YoY", "INFLATION", "HIGH", ("core cpi", "yoy")),
        ("PPI MoM", "INFLATION", "HIGH", ("ppi mom",)),
        ("Core PPI MoM", "INFLATION", "HIGH", ("core ppi", "mom")),
        ("ISM Services Prices Paid", "INFLATION", "HIGH", ("ism services prices",)),
        ("UMich 1Y Inflation Expectations", "INFLATION", "HIGH", ("michigan", "inflation")),
        ("Employment Cost Index QoQ", "INFLATION", "MEDIUM", ("employment cost",)),
        ("ISM Manufacturing Prices Paid", "INFLATION", "MEDIUM", ("ism manufacturing prices",)),
        # LABOR
        ("Nonfarm Payrolls (NFP)", "LABOR", "HIGH", ("non farm payrolls", "nonfarm payrolls")),
        ("Unemployment Rate U-3", "LABOR", "HIGH", ("unemployment rate",)),
        ("Average Hourly Earnings MoM", "LABOR", "HIGH", ("average hourly earnings", "mom")),
        ("Average Hourly Earnings YoY", "LABOR", "HIGH", ("average hourly earnings", "yoy")),
        ("JOLTS Job Openings", "LABOR", "HIGH", ("jolts",)),
        ("ADP Nonfarm Employment Change", "LABOR", "MEDIUM", ("adp",)),
        ("Initial Jobless Claims", "LABOR", "MEDIUM", ("initial jobless claims",)),
        ("Continuing Jobless Claims", "LABOR", "MEDIUM", ("continuing jobless claims",)),
        # GROWTH
        ("GDP QoQ (Advance/Prelim/Final)", "GROWTH", "HIGH", ("gdp growth rate qoq", "gdp qoq")),
        ("Retail Sales MoM", "GROWTH", "HIGH", ("retail sales mom",)),
        ("Core Retail Sales MoM", "GROWTH", "HIGH", ("core retail sales", "retail sales ex")),
        ("ISM Manufacturing PMI", "GROWTH", "HIGH", ("ism manufacturing pmi",)),
        ("ISM Services PMI", "GROWTH", "HIGH", ("ism services pmi",)),
        ("Durable Goods Orders MoM", "GROWTH", "MEDIUM", ("durable goods orders mom",)),
        ("Core Durable Goods Orders MoM", "GROWTH", "MEDIUM", ("durable goods orders ex",)),
        ("Industrial Production MoM", "GROWTH", "MEDIUM", ("industrial production mom",)),
        ("CB Consumer Confidence", "GROWTH", "MEDIUM", ("cb consumer confidence",)),
        ("Building Permits", "GROWTH", "MEDIUM", ("building permits",)),
        ("Housing Starts", "GROWTH", "MEDIUM", ("housing starts",)),
        ("Existing / New Home Sales", "GROWTH", "MEDIUM", ("home sales",)),
        ("Current Account", "GROWTH", "MEDIUM", ("current account",)),
        ("Trade Balance", "GROWTH", "MEDIUM", ("balance of trade", "trade balance")),
        # CENTRAL BANK
        ("FOMC Federal Funds Rate Decision", "CENTRAL BANK", "HIGH", ("fed interest rate", "federal funds")),
        ("FOMC Dot Plot Projections", "CENTRAL BANK", "HIGH", ("fomc economic projections", "dot plot")),
        ("FOMC Meeting Minutes", "CENTRAL BANK", "MEDIUM", ("fomc minutes",)),
        # MARKET CONTEXT
        ("US 2Y/10Y Treasury Yield Spread", "MARKET CONTEXT", "HIGH", ("2y/10y", "yield spread")),
        ("US Treasury Auctions (10Y/30Y)", "MARKET CONTEXT", "MEDIUM", ("10-year note auction", "30-year bond auction")),
        ("US HY Credit Spread (BAMLH0A0HYM2)", "MARKET CONTEXT", "HIGH", ("hy spread", "high yield")),
        ("CBOE VIX & VIX3M", "MARKET CONTEXT", "HIGH", ("vix",)),
        ("EIA Crude Oil Inventories", "MARKET CONTEXT", "MEDIUM", ("eia crude", "crude oil stocks")),
        ("Baker Hughes Rig Count", "MARKET CONTEXT", "MEDIUM", ("baker hughes", "rig count")),
        ("TIC Net Long-Term Flows", "MARKET CONTEXT", "MEDIUM", ("tic", "net long-term")),
        ("Federal Budget Balance", "MARKET CONTEXT", "MEDIUM", ("budget balance", "monthly budget")),
    ],
    "EUR": [
        # INFLATION
        ("Eurozone Flash HICP YoY", "INFLATION", "HIGH", ("inflation rate yoy", "hicp")),
        ("Eurozone Core HICP YoY", "INFLATION", "HIGH", ("core inflation rate yoy", "core hicp")),
        ("German Preliminary CPI MoM", "INFLATION", "HIGH", ("germany", "inflation rate mom")),
        ("German Preliminary CPI YoY", "INFLATION", "HIGH", ("germany", "inflation rate yoy")),
        ("Eurozone PPI MoM", "INFLATION", "MEDIUM", ("ppi mom",)),
        ("Eurozone PPI YoY", "INFLATION", "MEDIUM", ("ppi yoy",)),
        # LABOR
        ("German Unemployment Change", "LABOR", "HIGH", ("unemployment change",)),
        ("German Unemployment Rate", "LABOR", "HIGH", ("unemployment rate",)),
        ("Eurozone Unemployment Rate", "LABOR", "MEDIUM", ("euro area", "unemployment rate")),
        ("Eurozone Negotiated Wage Growth QoQ", "LABOR", "MEDIUM", ("negotiated wage", "wage growth")),
        # GROWTH
        ("HCOB Eurozone Flash Manufacturing PMI", "GROWTH", "HIGH", ("manufacturing pmi",)),
        ("HCOB Eurozone Flash Services PMI", "GROWTH", "HIGH", ("services pmi",)),
        ("German IFO Business Climate", "GROWTH", "HIGH", ("ifo business climate",)),
        ("Eurozone Flash GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq",)),
        ("Eurozone Flash GDP YoY", "GROWTH", "HIGH", ("gdp growth rate yoy",)),
        ("German ZEW Economic Sentiment", "GROWTH", "HIGH", ("zew economic sentiment",)),
        ("Eurozone Retail Sales MoM", "GROWTH", "MEDIUM", ("retail sales mom",)),
        ("German Industrial Production MoM", "GROWTH", "MEDIUM", ("industrial production mom",)),
        ("Eurozone Current Account", "GROWTH", "MEDIUM", ("current account",)),
        ("Eurozone Trade Balance", "GROWTH", "MEDIUM", ("balance of trade", "trade balance")),
        ("Eurozone Consumer Confidence", "GROWTH", "MEDIUM", ("consumer confidence",)),
        # CENTRAL BANK
        ("ECB Deposit Facility Rate Decision", "CENTRAL BANK", "HIGH", ("deposit facility", "ecb interest rate")),
        ("ECB Main Refinancing Rate Decision", "CENTRAL BANK", "HIGH", ("refinancing rate",)),
        ("ECB Monetary Policy Meeting Accounts", "CENTRAL BANK", "MEDIUM", ("ecb", "accounts", "minutes")),
        # MARKET CONTEXT
        ("German 10Y Bund Yield", "MARKET CONTEXT", "HIGH", ("bund",)),
        ("BTP–Bund Spread (Italy Risk)", "MARKET CONTEXT", "HIGH", ("btp", "italian 10y")),
        ("TTF European Natural Gas", "MARKET CONTEXT", "MEDIUM", ("ttf", "natural gas")),
        ("ECOFIN / Eurogroup Meetings", "MARKET CONTEXT", "MEDIUM", ("ecofin", "eurogroup")),
    ],
    "GBP": [
        # INFLATION
        ("UK Headline CPI YoY", "INFLATION", "HIGH", ("inflation rate yoy",)),
        ("UK Core CPI YoY", "INFLATION", "HIGH", ("core inflation rate yoy",)),
        ("UK Services CPI YoY", "INFLATION", "HIGH", ("services inflation",)),
        ("UK PPI Output MoM", "INFLATION", "MEDIUM", ("ppi output",)),
        ("UK PPI Input MoM", "INFLATION", "MEDIUM", ("ppi input",)),
        # LABOR
        ("Average Earnings Index 3M/YoY", "LABOR", "HIGH", ("average earnings", "including bonus")),
        ("Average Earnings ex-Bonus 3M/YoY", "LABOR", "HIGH", ("average earnings", "ex bonus")),
        ("Claimant Count Change", "LABOR", "HIGH", ("claimant count",)),
        ("UK ILO Unemployment Rate", "LABOR", "HIGH", ("unemployment rate",)),
        # GROWTH
        ("UK GDP MoM", "GROWTH", "HIGH", ("gdp mom",)),
        ("UK GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq", "gdp qoq")),
        ("S&P Global UK Flash Manufacturing PMI", "GROWTH", "HIGH", ("manufacturing pmi",)),
        ("S&P Global UK Flash Services PMI", "GROWTH", "HIGH", ("services pmi",)),
        ("UK Retail Sales MoM", "GROWTH", "HIGH", ("retail sales mom",)),
        ("UK Retail Sales YoY", "GROWTH", "HIGH", ("retail sales yoy",)),
        ("UK Industrial Production MoM", "GROWTH", "MEDIUM", ("industrial production mom",)),
        ("UK Current Account", "GROWTH", "MEDIUM", ("current account",)),
        ("UK Goods Trade Balance", "GROWTH", "MEDIUM", ("balance of trade", "trade balance")),
        ("GfK Consumer Confidence", "GROWTH", "MEDIUM", ("gfk consumer confidence",)),
        # CENTRAL BANK
        ("BoE Official Bank Rate Decision", "CENTRAL BANK", "HIGH", ("boe interest rate", "official bank rate")),
        ("MPC Bank Rate Vote Split", "CENTRAL BANK", "HIGH", ("mpc", "votes")),
        # MARKET CONTEXT
        ("UK 10Y Gilt Yield", "MARKET CONTEXT", "HIGH", ("gilt",)),
        ("Gilt–Bund & Gilt–Treasury Spreads", "MARKET CONTEXT", "MEDIUM", ("gilt-bund", "gilt spread")),
        ("Halifax / Nationwide House Prices", "MARKET CONTEXT", "MEDIUM", ("halifax", "nationwide", "house price")),
        ("BRC Retail Sales Monitor", "MARKET CONTEXT", "MEDIUM", ("brc retail",)),
    ],
    "JPY": [
        # INFLATION
        ("Tokyo Core CPI YoY", "INFLATION", "HIGH", ("tokyo core cpi",)),
        ("National Core CPI YoY", "INFLATION", "HIGH", ("core inflation rate yoy", "national core cpi")),
        ("National Core-Core CPI YoY", "INFLATION", "HIGH", ("core-core cpi",)),
        ("Japan Corporate Goods Price Index (PPI) YoY", "INFLATION", "MEDIUM", ("ppi yoy", "producer prices")),
        # LABOR
        ("Rengo Spring Shunto Wage Tally", "LABOR", "HIGH", ("shunto", "rengo")),
        ("Japan Labor Cash Earnings YoY", "LABOR", "HIGH", ("cash earnings",)),
        ("Japan Unemployment Rate", "LABOR", "MEDIUM", ("unemployment rate",)),
        ("Jobs/Applications Ratio", "LABOR", "MEDIUM", ("jobs/applications", "job to application")),
        # GROWTH
        ("BoJ Tankan Large Manufacturers Index", "GROWTH", "HIGH", ("tankan large manufacturers",)),
        ("BoJ Tankan Large Non-Manufacturers Index", "GROWTH", "HIGH", ("tankan large non-manufacturers",)),
        ("Japan Preliminary GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq",)),
        ("Japan Retail Sales YoY", "GROWTH", "MEDIUM", ("retail sales yoy",)),
        ("Japan Industrial Production MoM", "GROWTH", "MEDIUM", ("industrial production mom",)),
        ("Japan Machinery Orders MoM", "GROWTH", "MEDIUM", ("machinery orders",)),
        ("Japan Current Account", "GROWTH", "MEDIUM", ("current account",)),
        ("Japan Trade Balance / Exports YoY", "GROWTH", "MEDIUM", ("balance of trade", "exports yoy")),
        # CENTRAL BANK
        ("BoJ Overnight Call Rate Decision", "CENTRAL BANK", "HIGH", ("boj interest rate", "short-term interest")),
        ("BoJ Summary of Opinions", "CENTRAL BANK", "MEDIUM", ("summary of opinions",)),
        # MARKET CONTEXT
        ("Japan 10Y JGB Yield", "MARKET CONTEXT", "HIGH", ("jgb",)),
        ("US–JP 10Y Yield Spread", "MARKET CONTEXT", "HIGH", ("us-jp", "10y spread")),
        ("MoF FX Intervention Risk (155–160)", "MARKET CONTEXT", "HIGH", ("intervention", "mof")),
        ("WTI Crude Oil Energy Import Beta", "MARKET CONTEXT", "MEDIUM", ("wti", "crude oil")),
    ],
    "CHF": [
        # INFLATION
        ("Swiss Headline CPI MoM", "INFLATION", "HIGH", ("inflation rate mom",)),
        ("Swiss Headline CPI YoY", "INFLATION", "HIGH", ("inflation rate yoy",)),
        ("Swiss Core CPI YoY", "INFLATION", "HIGH", ("core inflation rate yoy",)),
        ("Swiss Producer & Import Prices MoM", "INFLATION", "MEDIUM", ("producer and import",)),
        # LABOR
        ("Swiss Unemployment Rate", "LABOR", "MEDIUM", ("unemployment rate",)),
        # GROWTH
        ("Swiss GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq",)),
        ("Swiss GDP YoY", "GROWTH", "HIGH", ("gdp growth rate yoy",)),
        ("KOF Economic Barometer", "GROWTH", "HIGH", ("kof leading", "kof economic")),
        ("procure.ch Manufacturing PMI", "GROWTH", "MEDIUM", ("manufacturing pmi", "procure.ch")),
        ("Swiss Retail Sales YoY", "GROWTH", "MEDIUM", ("retail sales",)),
        ("Swiss Current Account", "GROWTH", "MEDIUM", ("current account",)),
        ("Swiss Trade Balance", "GROWTH", "MEDIUM", ("balance of trade", "trade balance")),
        # CENTRAL BANK
        ("SNB Policy Rate Decision", "CENTRAL BANK", "HIGH", ("snb interest rate", "snb policy rate")),
        ("SNB Sight Deposits Weekly Data", "CENTRAL BANK", "MEDIUM", ("sight deposits",)),
        # MARKET CONTEXT
        ("EUR/CHF Floor & FX Intervention Watch", "MARKET CONTEXT", "HIGH", ("eur/chf", "intervention")),
        ("Gold Safe-Haven Correlation", "MARKET CONTEXT", "MEDIUM", ("gold",)),
        ("VIX Safe-Haven Inflows", "MARKET CONTEXT", "MEDIUM", ("vix",)),
    ],
    "AUD": [
        # INFLATION
        ("Australia Quarterly CPI QoQ", "INFLATION", "HIGH", ("inflation rate qoq",)),
        ("Australia Quarterly CPI YoY", "INFLATION", "HIGH", ("inflation rate yoy",)),
        ("Australia Trimmed Mean CPI QoQ", "INFLATION", "HIGH", ("trimmed mean", "qoq")),
        ("Australia Trimmed Mean CPI YoY", "INFLATION", "HIGH", ("trimmed mean", "yoy")),
        ("Australia Monthly CPI Indicator YoY", "INFLATION", "HIGH", ("monthly cpi",)),
        ("Australia Wage Price Index QoQ", "INFLATION", "MEDIUM", ("wage price index",)),
        # LABOR
        ("Australia Employment Change", "LABOR", "HIGH", ("employment change",)),
        ("Australia Full-Time Employment", "LABOR", "HIGH", ("full time employment", "full-time")),
        ("Australia Unemployment Rate", "LABOR", "HIGH", ("unemployment rate",)),
        ("NAB Business Confidence", "LABOR", "MEDIUM", ("nab business confidence",)),
        # GROWTH
        ("Australian GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq",)),
        ("Australian GDP YoY", "GROWTH", "HIGH", ("gdp growth rate yoy",)),
        ("Australia Retail Sales MoM", "GROWTH", "HIGH", ("retail sales mom",)),
        ("Australia Trade Balance", "GROWTH", "MEDIUM", ("balance of trade", "trade balance")),
        ("Australia Building Permits MoM", "GROWTH", "MEDIUM", ("building permits mom",)),
        ("Australia Current Account", "GROWTH", "MEDIUM", ("current account",)),
        # CENTRAL BANK
        ("RBA Official Cash Rate Decision", "CENTRAL BANK", "HIGH", ("rba interest rate", "cash rate")),
        ("RBA Monetary Policy Meeting Minutes", "CENTRAL BANK", "MEDIUM", ("rba meeting minutes",)),
        # MARKET CONTEXT
        ("China PMI / Iron Ore Demand", "MARKET CONTEXT", "HIGH", ("iron ore", "china pmi")),
        ("Gold Terms-of-Trade Correlation", "MARKET CONTEXT", "MEDIUM", ("gold",)),
        ("AUD–NZD OCR Yield Spread", "MARKET CONTEXT", "MEDIUM", ("aud-nzd", "ocr spread")),
    ],
    "NZD": [
        # INFLATION
        ("NZ Quarterly CPI QoQ", "INFLATION", "HIGH", ("inflation rate qoq",)),
        ("NZ Quarterly CPI YoY", "INFLATION", "HIGH", ("inflation rate yoy",)),
        ("NZ Non-Tradables CPI QoQ", "INFLATION", "HIGH", ("non-tradables",)),
        ("RBNZ 2-Year Inflation Expectations QoQ", "INFLATION", "HIGH", ("inflation expectations",)),
        # LABOR
        ("NZ Quarterly Employment Change QoQ", "LABOR", "HIGH", ("employment change qoq",)),
        ("NZ Unemployment Rate", "LABOR", "HIGH", ("unemployment rate",)),
        ("NZ Labor Cost Index QoQ", "LABOR", "HIGH", ("labor cost index", "labour cost")),
        # GROWTH
        ("NZ Quarterly GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq",)),
        ("NZ Quarterly GDP YoY", "GROWTH", "HIGH", ("gdp growth rate yoy",)),
        ("Global Dairy Trade (GDT) Price Index", "GROWTH", "HIGH", ("gdt price index", "dairy")),
        ("ANZ Business Confidence", "GROWTH", "MEDIUM", ("anz business confidence",)),
        ("NZ Building Permits MoM", "GROWTH", "MEDIUM", ("building permits",)),
        ("NZ Current Account", "GROWTH", "MEDIUM", ("current account",)),
        ("NZ Retail Sales QoQ", "GROWTH", "MEDIUM", ("retail sales",)),
        ("NZ Trade Balance", "GROWTH", "MEDIUM", ("balance of trade", "trade balance")),
        # CENTRAL BANK
        ("RBNZ Official Cash Rate (OCR) Decision", "CENTRAL BANK", "HIGH", ("rbnz interest rate", "ocr")),
        ("RBNZ Monetary Policy Review", "CENTRAL BANK", "MEDIUM", ("monetary policy review", "rbnz statement")),
        # MARKET CONTEXT
        ("Fonterra Dairy Auction Flows", "MARKET CONTEXT", "HIGH", ("fonterra", "dairy auction")),
        ("VIX High-Beta Sensitivity", "MARKET CONTEXT", "MEDIUM", ("vix",)),
        ("China Trade Exposure", "MARKET CONTEXT", "MEDIUM", ("china trade",)),
    ],
    "CAD": [
        # INFLATION
        ("Canadian Headline CPI MoM", "INFLATION", "HIGH", ("inflation rate mom",)),
        ("Canadian Headline CPI YoY", "INFLATION", "HIGH", ("inflation rate yoy",)),
        ("Canadian CPI-Trim YoY", "INFLATION", "HIGH", ("trimmed cpi", "cpi-trim")),
        ("Canadian CPI-Median YoY", "INFLATION", "HIGH", ("median cpi", "cpi-median")),
        ("BoC Business Outlook Inflation Expectations", "INFLATION", "MEDIUM", ("business outlook",)),
        # LABOR
        ("Canadian Employment Change", "LABOR", "HIGH", ("employment change",)),
        ("Canadian Unemployment Rate", "LABOR", "HIGH", ("unemployment rate",)),
        ("Canadian Average Hourly Wages YoY", "LABOR", "HIGH", ("hourly wages",)),
        # GROWTH
        ("Canadian Monthly GDP MoM", "GROWTH", "HIGH", ("gdp mom",)),
        ("Canadian Quarterly GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq",)),
        ("Canada Retail Sales MoM", "GROWTH", "HIGH", ("retail sales mom",)),
        ("Canada Core Retail Sales MoM", "GROWTH", "HIGH", ("retail sales ex autos", "core retail sales")),
        ("Ivey PMI", "GROWTH", "HIGH", ("ivey pmi",)),
        ("Canada Merchandise Trade Balance", "GROWTH", "MEDIUM", ("balance of trade", "trade balance")),
        ("Canada Building Permits MoM", "GROWTH", "MEDIUM", ("building permits mom",)),
        ("Canada Housing Starts", "GROWTH", "MEDIUM", ("housing starts",)),
        ("Canada Current Account", "GROWTH", "MEDIUM", ("current account",)),
        # CENTRAL BANK
        ("Bank of Canada Overnight Rate Decision", "CENTRAL BANK", "HIGH", ("boc interest rate", "overnight rate")),
        ("BoC Summary of Deliberations", "CENTRAL BANK", "MEDIUM", ("summary of deliberations",)),
        # MARKET CONTEXT
        ("WTI Crude Oil (+0.68 Correlation)", "MARKET CONTEXT", "HIGH", ("wti", "crude oil")),
        ("US–Canada Trade & Tariff Policy", "MARKET CONTEXT", "HIGH", ("tariff", "us-canada")),
        ("Canadian Mortgage Renewal Cycle", "MARKET CONTEXT", "MEDIUM", ("mortgage", "housing")),
    ],
}


def fetch_economic_calendar_90d(existing_cal: dict[str, Any] | None = None) -> dict[str, Any]:
    """Fetch live G8 economic calendar from TradingView API (+ ForexFactory XML backup) and maintain rolling 10-print scorecards."""
    existing_cal = existing_cal if isinstance(existing_cal, dict) else {}
    existing_scorecards = existing_cal.get("scorecards") if isinstance(existing_cal.get("scorecards"), dict) else {}
    now = dt.datetime.now(dt.timezone.utc)
    from_str = (now - dt.timedelta(days=30)).strftime("%Y-%m-%dT00:00:00.000Z")
    to_str = (now + dt.timedelta(days=35)).strftime("%Y-%m-%dT23:59:59.000Z")

    country_to_ccy = {
        "US": "USD", "EU": "EUR", "DE": "EUR", "GB": "GBP",
        "JP": "JPY", "CH": "CHF", "AU": "AUD", "NZ": "NZD", "CA": "CAD",
    }
    events: list[dict[str, Any]] = []

    try:
        countries = "US,EU,DE,GB,JP,CH,AU,NZ,CA"
        url = (
            f"https://economic-calendar.tradingview.com/events"
            f"?from={urllib.parse.quote(from_str)}&to={urllib.parse.quote(to_str)}&countries={countries}"
        )
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0",
                "Origin": "https://www.tradingview.com",
                "Referer": "https://www.tradingview.com/",
            },
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
        for row in payload.get("result") or []:
            ccy = country_to_ccy.get(str(row.get("country") or "").upper())
            if ccy not in G8:
                continue
            title = str(row.get("title") or "").strip()
            if not title:
                continue
            imp_raw = row.get("importance")
            impact = "HIGH" if imp_raw == 1 else "MEDIUM" if imp_raw == 0 else "LOW"
            ts_utc = str(row.get("date") or "")
            unit = str(row.get("unit") or "")
            fmt = lambda v: (f"{v}{unit}" if v is not None and str(v) != "" else "")
            events.append({
                "currency": ccy,
                "title": title,
                "pillar": _classify_pillar(title),
                "impact": impact,
                "timestampUtc": ts_utc,
                "date": ts_utc[:10],
                "actual": fmt(row.get("actual")),
                "forecast": fmt(row.get("forecast")),
                "previous": fmt(row.get("previous")),
                "source": "TradingView",
            })
    except Exception as exc:
        print(f"[WARN] TradingView calendar failed: {exc}")

    # Backup: ForexFactory XML if TradingView returned too few events
    if len(events) < 20:
        for ff_url in (
            "https://nfs.faireconomy.media/ff_calendar_thisweek.xml",
            "https://nfs.faireconomy.media/ff_calendar_nextweek.xml",
        ):
            try:
                xml_text = _http_get_text(ff_url, timeout=10)
                root = ET.fromstring(xml_text)
                for ev in root.findall(".//event"):
                    ccy = (ev.findtext("country") or "").strip().upper()
                    if ccy not in G8:
                        continue
                    title = (ev.findtext("title") or "").strip()
                    if not title:
                        continue
                    imp_raw = (ev.findtext("impact") or "Low").strip().upper()
                    impact = "HIGH" if "HIGH" in imp_raw else "MEDIUM" if "MED" in imp_raw else "LOW"
                    date_raw = (ev.findtext("date") or "").strip()
                    ts_iso = ""
                    try:
                        pdt = dt.datetime.strptime(date_raw, "%m-%d-%Y").replace(tzinfo=dt.timezone.utc)
                        ts_iso = pdt.isoformat()
                    except Exception:
                        ts_iso = now.isoformat()
                    events.append({
                        "currency": ccy,
                        "title": title,
                        "pillar": _classify_pillar(title),
                        "impact": impact,
                        "timestampUtc": ts_iso,
                        "date": ts_iso[:10],
                        "actual": (ev.findtext("actual") or "").strip(),
                        "forecast": (ev.findtext("forecast") or "").strip(),
                        "previous": (ev.findtext("previous") or "").strip(),
                        "source": "ForexFactory",
                    })
            except Exception as exc:
                print(f"[WARN] ForexFactory backup failed ({ff_url}): {exc}")

    # Merge rolling 10-print scorecards (seeded with ALL canonical MACRO_TABLE_SPEC + Market Context rows)
    scorecards: dict[str, list[dict[str, Any]]] = {}
    for ccy in G8:
        by_title: dict[str, dict[str, Any]] = {}
        # 1. Seed previous saved rows
        for old_row in existing_scorecards.get(ccy) or []:
            if isinstance(old_row, dict) and old_row.get("title"):
                by_title[str(old_row["title"]).strip().lower()] = dict(old_row)

        # 2. Ensure every canonical HIGH/MEDIUM macro & Market Context row exists
        for label, pillar, impact, _kws in MACRO_TABLE_SPEC.get(ccy, []):
            ckey = label.strip().lower()
            if ckey not in by_title:
                by_title[ckey] = {
                    "title": label,
                    "pillar": pillar,
                    "impact": impact,
                    "actual": "",
                    "forecast": "",
                    "previous": "",
                    "lastReleaseDate": "",
                    "history": [],
                }

        # 3. Match live TradingView / ForexFactory releases into canonical rows or add new ones
        for ev in events:
            if ev["currency"] != ccy or not ev.get("actual"):
                continue
            ev_title_low = ev["title"].strip().lower()
            matched_key = None
            for label, _pillar, _impact, kws in MACRO_TABLE_SPEC.get(ccy, []):
                if all(kw in ev_title_low for kw in kws):
                    matched_key = label.strip().lower()
                    break
            key = matched_key or ev_title_low
            prev_row = by_title.get(key)
            if prev_row:
                old_actual = str(prev_row.get("actual") or "").strip()
                new_actual = str(ev.get("actual") or "").strip()
                hist = list(prev_row.get("history") or [])
                if new_actual and new_actual != old_actual:
                    prev_row["previous"] = old_actual or prev_row.get("previous") or ev.get("previous")
                    prev_row["actual"] = new_actual
                    prev_row["forecast"] = ev.get("forecast") or prev_row.get("forecast") or ""
                    prev_row["lastReleaseDate"] = ev.get("date") or prev_row.get("lastReleaseDate") or ""
                    hist.insert(0, {
                        "date": ev.get("date") or "",
                        "actual": new_actual,
                        "forecast": ev.get("forecast") or "",
                        "previous": prev_row["previous"] or "",
                    })
                    prev_row["history"] = hist[:10]
            else:
                by_title[key] = {
                    "title": ev["title"],
                    "pillar": ev["pillar"],
                    "impact": ev["impact"],
                    "actual": ev["actual"],
                    "forecast": ev.get("forecast") or "",
                    "previous": ev.get("previous") or "",
                    "lastReleaseDate": ev.get("date") or "",
                    "history": [{
                        "date": ev.get("date") or "",
                        "actual": ev["actual"],
                        "forecast": ev.get("forecast") or "",
                        "previous": ev.get("previous") or "",
                    }],
                }
        scorecards[ccy] = list(by_title.values())[:100]

    print(f"[OK] Economic calendar synced: {len(events)} live G8 events (with canonical Macro + Market Context scorecards).")
    return {
        "updatedAt": now.isoformat(),
        "events": events or existing_cal.get("events") or [],
        "scorecards": scorecards,
    }


def fetch_fx_rates() -> dict[str, dict[str, Any]]:
    """Fetch spot FX rates from Frankfurter (ECB upstream) for all G8 pairs."""
    rates: dict[str, dict[str, Any]] = {}
    try:
        symbols = ",".join(c for c in G8 if c != "EUR")
        raw = _http_get_text(f"https://api.frankfurter.app/latest?from=EUR&to={symbols}", timeout=8)
        payload = json.loads(raw)
        eur_rates = payload.get("rates") or {}
        eur_rates["EUR"] = 1.0
        for base in G8:
            for quote in G8:
                if base == quote:
                    continue
                b_val = eur_rates.get(base)
                q_val = eur_rates.get(quote)
                if isinstance(b_val, (int, float)) and isinstance(q_val, (int, float)) and b_val > 0:
                    spot = round(float(q_val) / float(b_val), 5)
                    rates[f"{base}/{quote}"] = {"spot": spot, "source": "ECB/Frankfurter"}
        print(f"[OK] FX rates synced: {len(rates)} G8 pairs.")
    except Exception as exc:
        print(f"[WARN] FX sync failed: {exc}")
    return rates


def fetch_gold_spot() -> float | None:
    """Fetch live Gold futures/spot proxy (GC=F) from Yahoo Finance chart API."""
    try:
        url = "https://query1.finance.yahoo.com/v8/finance/chart/GC=F?interval=1d&range=5d"
        data = json.loads(_http_get_text(url, timeout=8))
        meta = data.get("chart", {}).get("result", [{}])[0].get("meta", {})
        price = meta.get("regularMarketPrice") or meta.get("previousClose")
        if isinstance(price, (int, float)) and price > 0:
            print(f"[OK] Gold Spot (GC=F) synced: ${price:.2f}")
            return round(float(price), 2)
    except Exception as exc:
        print(f"[WARN] Gold Spot sync failed: {exc}")
    return None


def _fetch_yahoo_daily_returns(symbol: str, range_str: str = "3mo") -> dict[str, float]:
    """Fetch daily percentage returns keyed by YYYY-MM-DD from Yahoo Finance chart API."""
    encoded = urllib.parse.quote(symbol, safe="")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?interval=1d&range={range_str}"
    try:
        data = json.loads(_http_get_text(url, timeout=8))
        result = data.get("chart", {}).get("result", [{}])[0]
        timestamps = result.get("timestamp") or []
        closes = result.get("indicators", {}).get("quote", [{}])[0].get("close") or []
        pts: list[tuple[str, float]] = []
        for ts, cl in zip(timestamps, closes):
            if isinstance(ts, (int, float)) and isinstance(cl, (int, float)) and cl > 0:
                date_str = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%d")
                pts.append((date_str, float(cl)))
        rets: dict[str, float] = {}
        for i in range(1, len(pts)):
            prev_close = pts[i - 1][1]
            if prev_close > 0:
                rets[pts[i][0]] = (pts[i][1] - prev_close) / prev_close
        return rets
    except Exception as exc:
        print(f"[WARN] Yahoo returns failed for {symbol}: {exc}")
        return {}


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    """Compute Pearson correlation coefficient safely."""
    n = len(xs)
    if n < 10:
        return None
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if dx == 0 or dy == 0:
        return None
    return round(max(-1.0, min(1.0, num / (dx * dy))), 2)


def fetch_live_correlations() -> dict[str, dict[str, float]]:
    """Compute live 60-day rolling correlations vs WTI, Gold, S&P 500, and VIX for all G8 currencies."""
    factors = {"wti": "CL=F", "gold": "GC=F", "sp500": "^GSPC", "vix": "^VIX"}
    ccy_symbols = {
        "USD": "DX-Y.NYB", "EUR": "EURUSD=X", "GBP": "GBPUSD=X", "JPY": "JPY=X",
        "CHF": "CHF=X", "AUD": "AUDUSD=X", "NZD": "NZDUSD=X", "CAD": "CAD=X",
    }
    invert_ccy = {"JPY", "CHF", "CAD"}
    factor_rets = {k: _fetch_yahoo_daily_returns(sym) for k, sym in factors.items()}
    out: dict[str, dict[str, float]] = {}

    for ccy, sym in ccy_symbols.items():
        c_rets = _fetch_yahoo_daily_returns(sym)
        if not c_rets:
            continue
        if ccy in invert_ccy:
            c_rets = {d: -v for d, v in c_rets.items()}
        corr_map: dict[str, float] = {}
        for f_name, f_rets in factor_rets.items():
            common_dates = sorted(set(c_rets.keys()) & set(f_rets.keys()))[-60:]
            val = _pearson([c_rets[d] for d in common_dates], [f_rets[d] for d in common_dates])
            if val is not None:
                corr_map[f_name] = val
        if corr_map:
            out[ccy] = corr_map

    print(f"[OK] Live rolling correlations synced: {len(out)}/8 G8 currencies.")
    return out


def fetch_live_policy_rates(calendar_events: list[dict[str, Any]] | None = None) -> dict[str, float]:
    """Extract official policy rates from calendar events when available."""
    found: dict[str, float] = {}
    keywords = ("interest rate", "cash rate", "deposit facility", "official bank rate", "overnight rate")
    for ev in calendar_events or []:
        ccy = str(ev.get("currency") or "").upper()
        if ccy not in G8 or ccy in found:
            continue
        title = str(ev.get("title") or "").lower()
        if not any(k in title for k in keywords):
            continue
        raw_val = str(ev.get("actual") or "")
        match = re.search(r"(-?\d+(?:\.\d+)?)\s*%?", raw_val)
        if match:
            try:
                num = float(match.group(1))
                if -2.0 <= num <= 25.0:
                    found[ccy] = round(num, 2)
            except ValueError:
                continue
    print(f"[OK] Official policy rates from calendar: {found}")
    return found


def fetch_next_meetings(calendar_events: list[dict[str, Any]] | None = None) -> dict[str, str]:
    """Extract next upcoming central bank rate-decision date per G8 currency from calendar events."""
    found: dict[str, str] = {}
    now = dt.datetime.now(dt.timezone.utc)
    keywords = ("interest rate", "rate decision", "cash rate", "deposit facility", "official bank rate", "overnight rate")
    for ev in sorted(calendar_events or [], key=lambda e: str(e.get("timestampUtc") or e.get("date") or "")):
        ccy = str(ev.get("currency") or "").upper()
        if ccy not in G8 or ccy in found:
            continue
        title = str(ev.get("title") or "").lower()
        if not any(k in title for k in keywords):
            continue
        ts_raw = str(ev.get("timestampUtc") or ev.get("date") or "").strip()
        if not ts_raw:
            continue
        try:
            ev_dt = dt.datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
            if ev_dt.tzinfo is None:
                ev_dt = ev_dt.replace(tzinfo=dt.timezone.utc)
            if ev_dt >= now - dt.timedelta(hours=12):
                found[ccy] = ev_dt.strftime("%b %d")
        except Exception:
            continue
    print(f"[OK] Next central bank meetings from calendar: {found}")
    return found


def fetch_cftc_legacy_cot() -> dict[str, dict[str, Any]]:
    """Fetch latest CFTC Legacy Futures-Only COT positioning for all G8 currencies."""
    url = (
        "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
        "?$order=report_date_as_yyyy_mm_dd%20DESC&$limit=250"
    )
    name_to_ccy = {
        "USD INDEX": "USD", "EURO FX": "EUR", "BRITISH POUND": "GBP", "JAPANESE YEN": "JPY",
        "SWISS FRANC": "CHF", "AUSTRALIAN DOLLAR": "AUD", "NZ DOLLAR": "NZD", "CANADIAN DOLLAR": "CAD",
    }
    out: dict[str, dict[str, Any]] = {}
    try:
        rows = json.loads(_http_get_text(url, timeout=12))
        if not isinstance(rows, list):
            return out
        for row in rows:
            if not isinstance(row, dict):
                continue
            market = str(row.get("market_and_exchange_names") or "").upper()
            ccy = next((code for label, code in name_to_ccy.items() if label in market), None)
            if not ccy or ccy in out:
                continue
            long_nc = _parse_num(row.get("noncomm_positions_long_all"))
            short_nc = _parse_num(row.get("noncomm_positions_short_all"))
            if long_nc is None or short_nc is None:
                continue
            net = int(round(long_nc - short_nc))
            out[ccy] = {
                "reportDate": str(row.get("report_date_as_yyyy_mm_dd") or "")[:10],
                "longContracts": int(round(long_nc)),
                "shortContracts": int(round(short_nc)),
                "netContracts": net,
                "signal": "NET LONG" if net > 0 else "NET SHORT" if net < 0 else "NEUTRAL",
                "source": "CFTC Legacy",
            }
            if len(out) == len(G8):
                break
        print(f"[OK] Live CFTC Legacy COT positioning synced: {len(out)}/{len(G8)} G8 currencies.")
    except Exception as exc:
        print(f"[WARN] CFTC COT sync failed: {exc}")
    return out


def _classify_news_category(title: str) -> str:
    """Classify a headline into one of the 9 exact dashboard news categories."""
    t = title.lower()
    if any(k in t for k in ("tariff", "trade war", "sanction", "export control", "import duty", "customs", "wto", "protectionism")):
        return "TRADE / TARIFFS"
    if any(k in t for k in ("war", "missile", "attack", "conflict", "middle east", "iran", "israel", "ukraine", "russia", "taiwan", "china sea", "geopolit", "shipping", "red sea", "nato")):
        return "GEOPOLITICS"
    if any(k in t for k in ("oil", "wti", "brent", "crude", "opec", "gold", "silver", "copper", "iron ore", "gas", "lng", "commodity", "commodities", "dairy")):
        return "COMMODITIES"
    if any(k in t for k in ("budget", "deficit", "debt ceiling", "fiscal", "spending", "tax cut", "treasury borrowing", "shutdown", "bond supply", "issuance")):
        return "FISCAL / DEBT"
    if any(k in t for k in ("yield", "bond", "treasury", "bund", "gilt", "jgb", "spread", "auction", "curve", "inversion", "term premium")):
        return "BONDS / YIELDS"
    if any(k in t for k in ("cpi", "pce", "ppi", "inflation", "hicp", "price", "deflation", "disinflation", "core")):
        return "INFLATION"
    if any(k in t for k in ("payroll", "nfp", "unemployment", "job", "employment", "wage", "earnings", "jolts", "labor", "labour", "claimant", "adp")):
        return "LABOR"
    if any(k in t for k in ("gdp", "pmi", "ism", "retail sales", "growth", "recession", "manufacturing", "services", "industrial production", "consumer confidence", "ifo", "zew", "tankan")):
        return "GROWTH"
    return "CENTRAL BANKS"


def fetch_central_bank_rss_updates() -> list[dict[str, Any]]:
    """Fetch fresh English Tier-1 G8 FX macro news across ALL 9 categories and major institutional wires."""
    queries = [
        ("USD", "(Federal Reserve OR FOMC OR Powell OR US CPI OR NFP OR US Treasury OR dollar OR tariffs) when:3d"),
        ("EUR", "(ECB OR Lagarde OR Eurozone OR Bund OR EUR/USD OR HICP OR German economy) when:3d"),
        ("GBP", "(Bank of England OR BoE OR Bailey OR UK CPI OR gilt OR GBP/USD OR UK GDP) when:3d"),
        ("JPY", "(Bank of Japan OR BoJ OR Ueda OR JGB OR yen OR USD/JPY OR Tokyo CPI) when:3d"),
        ("CHF", "(Swiss National Bank OR SNB OR Swiss franc OR CHF OR EUR/CHF) when:3d"),
        ("AUD", "(Reserve Bank of Australia OR RBA OR AUD/USD OR Australian CPI OR iron ore) when:3d"),
        ("NZD", "(Reserve Bank of New Zealand OR RBNZ OR OCR OR NZD/USD OR dairy) when:3d"),
        ("CAD", "(Bank of Canada OR BoC OR Canadian dollar OR CAD OR WTI oil OR crude) when:3d"),
    ]
    items: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    now = dt.datetime.now(dt.timezone.utc)

    bull_words = ("hawkish", "hike", "strong", "beats", "beat", "surge", "rally", "rises", "rise", "gains", "gain", "hot", "resilient", "rebound", "jump", "higher", "support", "safe-haven")
    bear_words = ("dovish", "cut", "cuts", "weak", "miss", "misses", "drop", "falls", "fall", "slump", "slide", "cooling", "slowdown", "recession", "lower", "pressure", "loss", "losses")

    for ccy, query in queries:
        rss_url = (
            "https://news.google.com/rss/search"
            f"?q={urllib.parse.quote(query)}&hl=en-US&gl=US&ceid=US:en"
        )
        try:
            xml_text = _http_get_text(rss_url, timeout=10)
            root = ET.fromstring(xml_text)
        except Exception as exc:
            print(f"[WARN] Google News RSS failed for {ccy}: {exc}")
            continue

        for node in root.findall(".//item")[:25]:
            raw_title = (node.findtext("title") or "").strip()
            link = (node.findtext("link") or "").strip()
            pub_raw = (node.findtext("pubDate") or "").strip()
            source_name = (node.findtext("source") or "").strip()
            if not raw_title:
                continue

            if not source_name and " - " in raw_title:
                source_name = raw_title.rsplit(" - ", 1)[-1].strip()
            src_low = source_name.lower()
            if src_low and not any(t1 in src_low for t1 in TIER1_SOURCES):
                continue

            norm_title = re.sub(r"\s+", " ", raw_title.lower()).strip()
            if norm_title in seen_titles:
                continue
            seen_titles.add(norm_title)

            pub_dt = now
            if pub_raw:
                try:
                    pub_dt = parsedate_to_datetime(pub_raw)
                    if pub_dt.tzinfo is None:
                        pub_dt = pub_dt.replace(tzinfo=dt.timezone.utc)
                except Exception:
                    pub_dt = now
            if (now - pub_dt).total_seconds() > 4 * 86400:
                continue

            category = _classify_news_category(raw_title)
            t_low = raw_title.lower()
            bull_hits = sum(1 for w in bull_words if w in t_low)
            bear_hits = sum(1 for w in bear_words if w in t_low)
            direction = "BULLISH" if bull_hits >= bear_hits else "BEARISH"
            impact = "HIGH" if category in ("CENTRAL BANKS", "INFLATION", "LABOR", "GEOPOLITICS", "TRADE / TARIFFS") else "MEDIUM"

            summary_en = (
                f"{raw_title} (Source: {source_name or 'Tier-1 Wire'}). "
                f"Classified under {category} for {ccy}, this headline feeds directly into front-end rate expectations, "
                f"sovereign yield differentials, and cross-asset positioning across G8 FX desks."
            )
            key_takeaways = [
                f"Policy & Yield Channel: Market desks are evaluating how this {category.lower()} development alters {ccy} front-end rate pricing and 2Y/10Y sovereign spreads.",
                f"Macro Transmission: Follow-through depends on whether upcoming {ccy} releases confirm the directional signal implied by this headline.",
                f"Cross-Asset Confirmation: Monitor correlated moves in equities, credit spreads, WTI crude, and Gold to validate spot FX durability.",
                f"Execution & Positioning: Check CFTC speculative positioning and session liquidity (London/NY) before scaling directional exposure in {ccy} crosses.",
            ]

            items.append({
                "title": raw_title,
                "source": source_name or "Tier-1 Wire",
                "category": category,
                "currency": ccy,
                "dir": direction,
                "impact": impact,
                "publishedAt": pub_dt.astimezone(dt.timezone.utc).isoformat(),
                "currencyImpacts": {ccy: direction},
                "summaryEn": summary_en,
                "keyTakeaways": key_takeaways,
                "url": link,
            })

    items.sort(key=lambda x: str(x.get("publishedAt") or ""), reverse=True)
    print(f"[OK] Tier-1 G8 news wire synced: {len(items)} fresh articles across all 9 categories.")
    return items[:120]


def fetch_fred_cross_asset(existing_cross: dict[str, Any] | None = None) -> dict[str, Any]:
    """Fetch VIX, VIX3M, HY Credit Spread, and WTI Oil from FRED CSV + Gold Spot from Yahoo Finance."""
    out = dict(existing_cross or {})
    series_map = {
        "vix": "VIXCLS",
        "vix3m": "VXVCLS",
        "hySpreadBps": "BAMLH0A0HYM2",
        "wtiOil": "DCOILWTICO",
    }
    for key, sid in series_map.items():
        try:
            csv_text = _http_get_text(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=8)
            vals: list[float] = []
            for ln in csv_text.splitlines():
                ln = ln.strip()
                if not ln or ln.startswith(("DATE", "observation_date")):
                    continue
                parts = ln.split(",")
                if len(parts) == 2 and parts[1] not in ("", "."):
                    try:
                        vals.append(float(parts[1]))
                    except ValueError:
                        continue
            if not vals:
                continue
            val = vals[-1]
            if key == "hySpreadBps":
                val = val * 100.0 if val < 25.0 else val
                out[key] = round(val, 1)
            else:
                out[key] = round(val, 2)
        except Exception as exc:
            print(f"[WARN] FRED {sid} sync failed: {exc}")

    gold = fetch_gold_spot()
    if gold is not None:
        out["goldSpot"] = gold

    vix = float(out.get("vix") or 20.0)
    vix3m = float(out.get("vix3m") or vix)
    hy = float(out.get("hySpreadBps") or 340.0)
    term_spread = round(vix3m - vix, 2)
    out["vixTermSpread"] = term_spread

    is_risk_off = vix >= 19.0 or hy >= 360.0 or term_spread < 0.0
    out["regime"] = "RISK-OFF" if is_risk_off else "RISK-ON"

    sent = 50.0 - (vix - 18.0) * 2.2 - (hy - 340.0) * 0.06 + term_spread * 3.0
    sent_int = int(max(5, min(95, round(sent))))
    out["riskSentimentScore"] = sent_int
    out["riskOffIntensity"] = 100 - sent_int

    print(
        f"[OK] Cross-asset synced: {out['regime']} "
        f"(VIX {vix}, HY {hy} bps, Gold ${out.get('goldSpot', 'n/a')})"
    )
    return out


def fetch_fred_g8_macro() -> dict[str, dict[str, float]]:
    """Fetch official G8 macro series (policy, 10Y yield, CPI YoY, unemployment) from FRED public CSV."""
    series_spec: dict[str, dict[str, tuple[str, bool]]] = {
        "USD": {
            "policy": ("FEDFUNDS", False),
            "y10": ("DGS10", False),
            "cpi": ("CPIAUCSL", True),
            "unemp": ("UNRATE", False),
        },
        "EUR": {
            "policy": ("ECBDFR", False),
            "y10": ("IRLTLT01EZM156N", False),
            "cpi": ("CP0000EZ19M086NEST", True),
            "unemp": ("LRHUTTTTEZM156S", False),
        },
        "GBP": {
            "y10": ("IRLTLT01GBM156N", False),
            "cpi": ("GBRCPIALLMINMEI", True),
            "unemp": ("LRHUTTTTGBM156S", False),
        },
        "JPY": {
            "y10": ("IRLTLT01JPM156N", False),
            "cpi": ("JPNCPIALLMINMEI", True),
            "unemp": ("LRHUTTTTJPM156S", False),
        },
        "CHF": {
            "y10": ("IRLTLT01CHM156N", False),
            "cpi": ("CHECPIALLMINMEI", True),
            "unemp": ("LRHUTTTTCHM156S", False),
        },
        "AUD": {
            "y10": ("IRLTLT01AUM156N", False),
            "cpi": ("AUSCPIALLQINMEI", True),
            "unemp": ("LRHUTTTTAUM156S", False),
        },
        "NZD": {
            "y10": ("IRLTLT01NZM156N", False),
            "cpi": ("NZLCPIALLQINMEI", True),
            "unemp": ("LRUNTTTTNZQ156S", False),
        },
        "CAD": {
            "y10": ("IRLTLT01CAM156N", False),
            "cpi": ("CANCPIALLMINMEI", True),
            "unemp": ("LRHUTTTTCAM156S", False),
        },
    }
    out: dict[str, dict[str, float]] = {}
    points_total = 0

    for ccy, mapping in series_spec.items():
        ccy_data: dict[str, float] = {}
        for field, (sid, is_yoy_index) in mapping.items():
            try:
                csv_text = _http_get_text(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=8)
                vals: list[float] = []
                for ln in csv_text.splitlines():
                    ln = ln.strip()
                    if not ln or ln.startswith(("DATE", "observation_date")):
                        continue
                    parts = ln.split(",")
                    if len(parts) == 2 and parts[1] not in ("", "."):
                        try:
                            vals.append(float(parts[1]))
                        except ValueError:
                            continue
                if not vals:
                    continue
                if is_yoy_index:
                    lookback = 4 if "Q" in sid else 12
                    if len(vals) > lookback and vals[-1 - lookback] > 0:
                        ccy_data[field] = round(((vals[-1] / vals[-1 - lookback]) - 1.0) * 100.0, 2)
                        points_total += 1
                else:
                    ccy_data[field] = round(vals[-1], 2)
                    points_total += 1
            except Exception as exc:
                print(f"[WARN] FRED {sid} sync failed: {exc}")
        if ccy_data:
            out[ccy] = ccy_data

    print(f"[OK] FRED G8 macro synced: {points_total} series points.")
    return out


def _call_gemini_compact(prompt: str, api_key: str, model: str, timeout: int = 45) -> dict[str, Any] | None:
    """Call Gemini generateContent endpoint and parse strict JSON safely."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(model, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.35,
            "maxOutputTokens": 8192,
            "responseMimeType": "application/json",
        },
    }
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
        text = (
            body.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )
        if not text:
            return None
        cleaned = re.sub(r"^`{3}(?:json)?\s*|\s*`{3}$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except Exception as exc:
        print(f"[WARN] Gemini call failed on {model}: {exc}")
        return None


def _build_regime_narrative_fallback(cross_asset: dict[str, Any], cb_items: list[dict[str, Any]]) -> str:
    """Build a rich 500-1000 word fallback risk-regime briefing from live cross-asset & Tier-1 headlines."""
    regime = cross_asset.get("regime", "RISK-OFF")
    vix = cross_asset.get("vix", 20.0)
    vix3m = cross_asset.get("vix3m", vix)
    spread = cross_asset.get("vixTermSpread", 0.0)
    hy = cross_asset.get("hySpreadBps", 340)
    wti = cross_asset.get("wtiOil", 75.0)
    gold = cross_asset.get("goldSpot", 2650.0)
    geo_titles = [
        s.get("title", "") for s in cb_items
        if s.get("category") in ("GEOPOLITICS", "TRADE / TARIFFS", "COMMODITIES", "CENTRAL BANKS")
    ][:6]
    headlines_txt = "; ".join(t for t in geo_titles if t) or "ongoing G8 rate repricing and cross-border trade friction"

    p1 = (
        f"Global Cross-Asset Regime Briefing ({regime}): Markets are currently operating under a {regime} backdrop "
        f"characterized by elevated macro sensitivity across rates, credit, commodities, and G8 spot FX. "
        f"Implied equity volatility sits at VIX {vix} against VIX3M {vix3m} (term spread {spread}), signaling "
        f"that hedging demand is actively priced into front-end protection rather than purely complacent carry. "
        f"High-yield credit spreads at {hy} bps reinforce the discipline required on corporate balance sheets and "
        f"leveraged funding channels, limiting how aggressively systematic accounts can chase pro-cyclical beta."
    )
    p2 = (
        f"Geopolitical & Conflict Transmission: Conflict risks, shipping disruptions, sanctions regimes, and tariff "
        f"negotiations continue to act as non-linear catalysts across global supply chains. Recent Tier-1 wire "
        f"coverage highlights: {headlines_txt}. When military or maritime security risks flare, freight insurance "
        f"and rerouting costs feed directly into import prices, complicating the disinflation path for energy-importing "
        f"economies while forcing sovereign bond desks to reassess tail-risk premia."
    )
    p3 = (
        f"Energy, Commodities & Terms-of-Trade Divergence: With WTI crude near ${wti} and Gold Spot trading around "
        f"${gold}, commodity terms-of-trade are splitting the G8 into clear winners and laggards. Energy exporters "
        f"and reserve-diversification hedges absorb inflows differently than net importers facing twin fiscal and "
        f"current-account constraints. Gold's resilience reflects both real-rate hedging and central-bank reserve "
        f"allocation away from single-jurisdiction duration risk."
    )
    p4 = (
        f"Central Bank Liquidity & Policy Constraints: Major central banks remain constrained by sticky services "
        f"inflation, fiscal issuance supply, and labor-market rigidity. In a {regime} environment, liquidity "
        f"fragments across sessions—London fix flows, New York rates repricing, and Asian commodity opens—meaning "
        f"breakouts without confirmation from front-end swap spreads or credit indices frequently fail."
    )
    p5 = (
        f"Desk Positioning & Execution Playbook: For G8 FX desks, {regime} favors strict correlation checks "
        f"against 60-day rolling VIX and WTI betas, smaller initial sizing around tier-1 releases, and explicit "
        f"invalidation levels tied to credit-spread widening or term-structure normalization. Watch whether VIX "
        f"compresses back below 19 with a positive curve and tighter HY spreads before rotating back into "
        f"full-size risk-on expressions."
    )
    return "\n\n".join([p1, p2, p3, p4, p5])


def _refresh_regime_narrative_with_gemini(
    cross_asset: dict[str, Any],
    cb_items: list[dict[str, Any]],
    api_key: str,
    model: str,
) -> str:
    """Generate a 650-950 word institutional risk-regime explanation covering war, tariffs, yields, COT & flows."""
    fallback = _build_regime_narrative_fallback(cross_asset, cb_items)
    headlines = " | ".join(
        f"[{s.get('category')}] {s.get('title')}"
        for s in cb_items[:14]
        if s.get("title")
    )
    prompt = (
        "Senior Institutional Macro & Cross-Asset Strategist. Write a comprehensive Risk Regime Report "
        "(strictly between 650 and 950 words, 6-7 rich paragraphs separated by \\n\\n). "
        "Explain thoroughly WHY the market is in its current regime: geopolitical conflicts/wars, shipping/trade "
        "tariffs, fiscal deficits, central bank liquidity, sovereign yields, credit spreads (HY), VIX term structure, "
        "WTI oil, Gold, and G8 FX positioning.\n"
        f"Metrics: regime={cross_asset.get('regime')}, VIX={cross_asset.get('vix')}, "
        f"VIX3M={cross_asset.get('vix3m')}, termSpread={cross_asset.get('vixTermSpread')}, "
        f"HY={cross_asset.get('hySpreadBps')} bps, WTI=${cross_asset.get('wtiOil')}, Gold=${cross_asset.get('goldSpot')}.\n"
        f"Live headlines: {headlines}\n"
        "Return STRICT valid JSON: {\"regimeNarrative\": \"...\", \"regimeSummary\": \"1-2 sentence executive summary\"}."
    )
    parsed = _call_gemini_compact(prompt, api_key=api_key, model=model, timeout=45)
    if isinstance(parsed, dict):
        narrative = str(parsed.get("regimeNarrative") or "").strip()
        summary = str(parsed.get("regimeSummary") or "").strip()
        if summary:
            cross_asset["regimeSummary"] = summary
        if len(narrative.split()) >= 350:
            return narrative
    return fallback


def _refresh_single_ccy_ai(
    ccy: str,
    prof: dict[str, Any],
    cross_asset: dict[str, Any],
    cb_items: list[dict[str, Any]],
    latest_global_title: str,
    api_key: str,
    model: str,
    now_dt: dt.datetime,
    now_iso: str,
) -> tuple[str, dict[str, Any] | None, str]:
    """Worker for parallel dual-call Gemini refresh: long-form institutional depth without JSON truncation."""
    ccy_high = [s["title"] for s in cb_items if s.get("currency") == ccy and s.get("impact") == "HIGH"]
    ccy_items = [s["title"] for s in cb_items if s.get("currency") == ccy]
    ccy_latest = ccy_high[0] if ccy_high else (ccy_items[0] if ccy_items else latest_global_title)

    last_headline = str(prof.get("_lastAiHeadline") or "")
    last_ts_raw = str(prof.get("dossierUpdatedAt") or "")
    if last_headline == ccy_latest and last_ts_raw:
        try:
            age_hours = (now_dt - dt.datetime.fromisoformat(last_ts_raw.replace("Z", "+00:00"))).total_seconds() / 3600.0
            if age_hours < 24.0 and len(str(prof.get("thesisSummary") or "")) > 1200:
                print(f"[AI SKIP] {ccy} unchanged ({age_hours:.1f}h old, 24h cache).")
                return ccy, None, ccy_latest
        except Exception:
            pass

    policy_line = f"{prof['policy']}%" if isinstance(prof.get("policy"), (int, float)) else "unverified"
    ccy_headlines = " | ".join((ccy_high or ccy_items)[:4]) or latest_global_title
    base_ctx = (
        f"Currency: {ccy} ({prof.get('bank')}). "
        f"Live metrics: Score={prof.get('score')}/100 ({prof.get('bias')}, {prof.get('stance')}), "
        f"Policy={policy_line}, 10Y={prof.get('y10')}%, Real10Y={prof.get('real10y')}%, "
        f"CPI={prof.get('cpi')}%, Unemp={prof.get('unemp')}%, "
        f"Regime={cross_asset.get('regime')} (VIX {cross_asset.get('vix')}, HY {cross_asset.get('hySpreadBps')} bps, Gold ${cross_asset.get('goldSpot')}). "
        f"Recent headlines: {ccy_headlines}\n"
        "RULE: Never invent unverified policy rates. Return STRICT valid JSON only."
    )

    # Call 1: Deep Institutional Thesis, Policy Statement & 4-Pillar Views
    prompt_narrative = (
        "Senior Institutional FX Macro Strategist. Write a deeply analytical, exhaustive institutional dossier (aim for ~2400 words total).\n"
        f"{base_ctx}\n"
        "Return STRICT valid JSON with keys:\n"
        "- 'thesisHeadline': 1 sharp institutional sentence\n"
        "- 'thesisSummary': 6 detailed paragraphs separated by \\n\\n (~1200 words total, deep macro, policy & yield-curve reasoning)\n"
        "- 'theRead': 4 detailed paragraphs separated by \\n\\n (~600 words total, central bank statement deconstruction)\n"
        "- 'whatChanged': 6-8 sentences\n"
        "- 'rateTriggerGuidance': 6-8 sentences with exact quantitative HIKE / HOLD / CUT triggers\n"
        "- 'committeeDynamics': 5-6 sentences\n"
        "- 'voteSplit': short string (e.g. '11-1 Hold')\n"
        "- 'reerValuation': 'OVERVALUED' | 'FAIR VALUE' | 'UNDERVALUED'\n"
        "- 'reerDeviationPct': number\n"
        "- 'views': {'inflation','growth','labour','risk'} (each 7-8 rich institutional sentences, covering risk-on/risk-off regime transmission in depth)"
    )

    # Call 2: Drivers, Bull/Bear Cases, Conviction, Hawk-Dove & Readability Brief
    prompt_tactical = (
        "Senior Institutional FX Macro Strategist. Write tactical trade & communication analysis (aim for ~1800 words total).\n"
        f"{base_ctx}\n"
        "Return STRICT valid JSON with keys:\n"
        "- 'mostImportantDrivers': array of 8 detailed bullet strings\n"
        "- 'reasons': array of 8 detailed BULLISH bullet strings (each 3-4 sentences)\n"
        "- 'bearishReasons': array of 8 detailed BEARISH bullet strings (each 3-4 sentences)\n"
        "- 'convictionNote': {'level':'High|Moderate|Low','persistencePct':70,'horizon':'...','sizingNote':'5-6 sentences','refuteTrigger':'4-5 sentences'}\n"
        "- 'flipRisk': 5-6 sentences\n"
        "- 'hawkDoveScore': number (-10 to +10)\n"
        "- 'hawkDoveRationale': 8-9 detailed sentences\n"
        "- 'readabilityBrief': {'whatCentralBankIsDoing','whyItMovesCurrency','howDesksTradeIt'} (each 5-6 detailed sentences)"
    )

    part1 = _call_gemini_compact(prompt_narrative, api_key=api_key, model=model, timeout=45)
    part2 = _call_gemini_compact(prompt_tactical, api_key=api_key, model=model, timeout=45)

    if not part1 and not part2:
        return ccy, None, ccy_latest

    merged: dict[str, Any] = {}
    if isinstance(part1, dict):
        merged.update(part1)
    if isinstance(part2, dict):
        merged.update(part2)
    return ccy, merged, ccy_latest


def maybe_refresh_ai_profiles_with_gemini(
    profiles: dict[str, dict[str, Any]],
    cross_asset: dict[str, Any],
    cb_items: list[dict[str, Any]],
) -> None:
    """Refresh all 8 G8 AI dossiers + cross-asset Risk Regime narrative in parallel with SKIP_AI kill-switch."""
    if os.getenv("SKIP_AI", "").strip().lower() in ("1", "true", "yes"):
        print("[AI SKIP] SKIP_AI=1 — Gemini disabled for this run (0 EUR cost).")
        if len(str(cross_asset.get("regimeNarrative") or "").split()) < 300:
            cross_asset["regimeNarrative"] = _build_regime_narrative_fallback(cross_asset, cb_items)
        return

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    if not api_key:
        print("[INFO] GEMINI_API_KEY not set; keeping existing AI narratives.")
        if len(str(cross_asset.get("regimeNarrative") or "").split()) < 300:
            cross_asset["regimeNarrative"] = _build_regime_narrative_fallback(cross_asset, cb_items)
        return

    latest_global_title = cb_items[0]["title"] if cb_items else "No new headline"
    now_dt = dt.datetime.now(dt.timezone.utc)
    now_iso = now_dt.isoformat()

    with ThreadPoolExecutor(max_workers=8) as pool:
        regime_future = pool.submit(_refresh_regime_narrative_with_gemini, cross_asset, cb_items, api_key, model)
        futures = [
            pool.submit(
                _refresh_single_ccy_ai,
                ccy,
                profiles[ccy],
                cross_asset,
                cb_items,
                latest_global_title,
                api_key,
                model,
                now_dt,
                now_iso,
            )
            for ccy in G8
        ]
        try:
            cross_asset["regimeNarrative"] = regime_future.result()
        except Exception as exc:
            print(f"[WARN] Regime AI worker failed: {exc}")
            cross_asset["regimeNarrative"] = _build_regime_narrative_fallback(cross_asset, cb_items)

        for fut in as_completed(futures):
            try:
                ccy, result, ccy_latest = fut.result()
            except Exception as exc:
                print(f"[WARN] Parallel AI worker failed: {exc}")
                continue
            if not result:
                continue

            prof = profiles[ccy]
            for key in (
                "theRead", "whatChanged", "rateTriggerGuidance", "committeeDynamics",
                "voteSplit", "thesisHeadline", "thesisSummary", "flipRisk",
            ):
                val = result.get(key)
                if isinstance(val, str) and val.strip():
                    prof[key] = val.strip()

            if result.get("reerValuation") in ("OVERVALUED", "FAIR VALUE", "UNDERVALUED"):
                prof["reerValuation"] = result["reerValuation"]
            if isinstance(result.get("reerDeviationPct"), (int, float)):
                prof["reerDeviationPct"] = round(float(result["reerDeviationPct"]), 2)

            for list_key in ("mostImportantDrivers", "reasons", "bearishReasons"):
                arr = result.get(list_key)
                if isinstance(arr, list) and arr:
                    prof[list_key] = [str(x).strip() for x in arr if str(x).strip()][:8]

            if isinstance(result.get("views"), dict):
                prof["views"] = {**(prof.get("views") or {}), **result["views"]}
            if isinstance(result.get("convictionNote"), dict):
                prof["convictionNote"] = {**(prof.get("convictionNote") or {}), **result["convictionNote"]}
            if isinstance(result.get("hawkDoveScore"), (int, float)):
                hd = dict(prof.get("hawkDove") or {})
                hd["score"] = round(max(-10.0, min(10.0, float(result["hawkDoveScore"]))), 1)
                if result.get("hawkDoveRationale"):
                    hd["rationale"] = str(result["hawkDoveRationale"]).strip()
                prof["hawkDove"] = hd
            if isinstance(result.get("readabilityBrief"), dict):
                prof["readabilityBrief"] = {**(prof.get("readabilityBrief") or {}), **result["readabilityBrief"]}

            prof["_lastAiHeadline"] = ccy_latest
            prof["policyStatementUpdatedAt"] = now_iso
            prof["dossierUpdatedAt"] = now_iso
            print(f"[OK] AI dossier refreshed for {ccy}.")


def recalculate_dynamic_g8_profiles(
    prev_profiles: dict[str, Any],
    live_policies: dict[str, float],
    live_cot: dict[str, dict[str, Any]],
    live_macro: dict[str, dict[str, float]],
    live_correlations: dict[str, dict[str, float]],
    next_meetings: dict[str, str],
    cross_asset: dict[str, Any],
    scorecards: dict[str, list[dict[str, Any]]],
    stories: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Merge all live data sources into G8 profiles and compute a ~40-factor fundamental score (10-95)."""
    profiles: dict[str, dict[str, Any]] = {}
    is_risk_off = cross_asset.get("regime") == "RISK-OFF"
    wti = float(cross_asset.get("wtiOil") or 75.0)
    vix = float(cross_asset.get("vix") or 20.0)
    vix_term = float(cross_asset.get("vixTermSpread") or 0.0)
    hy_spread = float(cross_asset.get("hySpreadBps") or 340.0)
    gold_spot = float(cross_asset.get("goldSpot") or 2650.0)
    now = dt.datetime.now(dt.timezone.utc)

    peer_y10 = [float((live_macro.get(c) or {}).get("y10") or (prev_profiles.get(c) or {}).get("y10") or DEFAULT_PROFILES[c]["y10"]) for c in G8]
    peer_cpi = [float((live_macro.get(c) or {}).get("cpi") or (prev_profiles.get(c) or {}).get("cpi") or DEFAULT_PROFILES[c]["cpi"]) for c in G8]
    peer_unemp = [float((live_macro.get(c) or {}).get("unemp") or (prev_profiles.get(c) or {}).get("unemp") or DEFAULT_PROFILES[c]["unemp"]) for c in G8]
    avg_y10 = sum(peer_y10) / max(1, len(peer_y10))
    avg_cpi = sum(peer_cpi) / max(1, len(peer_cpi))
    avg_unemp = sum(peer_unemp) / max(1, len(peer_unemp))

    def _age_days(iso_or_date: str) -> float:
        s = str(iso_or_date or "").strip()
        if not s:
            return 999.0
        try:
            dt_val = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
            if dt_val.tzinfo is None:
                dt_val = dt_val.replace(tzinfo=dt.timezone.utc)
            return max(0.0, (now - dt_val).total_seconds() / 86400.0)
        except Exception:
            try:
                dt_val = dt.datetime.fromisoformat(s[:10]).replace(tzinfo=dt.timezone.utc)
                return max(0.0, (now - dt_val).total_seconds() / 86400.0)
            except Exception:
                return 999.0

    def _clamp(v: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, v))

    for ccy in G8:
        base = dict(DEFAULT_PROFILES[ccy])
        prev = prev_profiles.get(ccy) if isinstance(prev_profiles.get(ccy), dict) else {}
        prof = {**base, **prev}

        m = live_macro.get(ccy) or {}
        if isinstance(m.get("y10"), (int, float)):
            prof["y10"] = m["y10"]
        if isinstance(m.get("cpi"), (int, float)):
            prof["cpi"] = m["cpi"]
        if isinstance(m.get("unemp"), (int, float)):
            prof["unemp"] = m["unemp"]

        y10 = float(prof.get("y10") or 0.0)
        cpi = float(prof.get("cpi") or 0.0)
        unemp = float(prof.get("unemp") or 4.5)
        real10y = round(y10 - cpi, 2)
        prof["real10y"] = real10y

        live_policy = live_policies.get(ccy)
        if not isinstance(live_policy, (int, float)) and isinstance(m.get("policy"), (int, float)):
            live_policy = m["policy"]
        policy = round(float(live_policy), 2) if isinstance(live_policy, (int, float)) else None
        prof["policy"] = policy

        if ccy in live_cot:
            prof["cot"] = {**(prof.get("cot") or {}), **live_cot[ccy]}
        if ccy in live_correlations:
            prof["correlations"] = {**(prof.get("correlations") or {}), **live_correlations[ccy]}
        if ccy in next_meetings:
            prof["nextMeeting"] = next_meetings[ccy]

        factors: dict[str, float] = {}
        factors["policy_level"] = _clamp(((policy if policy is not None else 2.5) - 2.5) * 2.2, -5.5, 5.5)
        factors["y10_nominal_level"] = _clamp((y10 - 3.0) * 1.1, -3.5, 3.5)
        factors["y10_vs_g8_avg"] = _clamp((y10 - avg_y10) * 1.4, -3.5, 3.5)
        factors["real10y_level"] = _clamp(real10y * 3.8, -7.5, 7.5)
        policy_spread = ((policy - y10) if policy is not None else 0.0)
        factors["policy_vs_10y_slope"] = _clamp(policy_spread * 0.9, -2.5, 2.5)
        factors["real_rate_carry_edge"] = _clamp((real10y - 0.5) * 1.6, -3.0, 3.0)
        factors["prev_real10y_persistence"] = _clamp(
            (float(prev.get("real10y") if isinstance(prev.get("real10y"), (int, float)) else real10y)) * 1.2,
            -2.5,
            2.5,
        )

        factors["cpi_distance_2pct"] = _clamp((cpi - 2.0) * 1.1, -2.5, 3.0)
        factors["cpi_vs_g8_avg"] = _clamp((cpi - avg_cpi) * 0.9, -2.5, 2.5)
        factors["unemp_level"] = _clamp((4.5 - unemp) * 1.8, -4.5, 4.5)
        factors["unemp_vs_g8_avg"] = _clamp((avg_unemp - unemp) * 1.3, -3.5, 3.5)
        prev_unemp = float(prev.get("unemp") if isinstance(prev.get("unemp"), (int, float)) else unemp)
        factors["unemp_trend_delta"] = _clamp((prev_unemp - unemp) * 3.0, -2.5, 2.5)
        prev_cpi = float(prev.get("cpi") if isinstance(prev.get("cpi"), (int, float)) else cpi)
        factors["cpi_stickiness_delta"] = _clamp((cpi - prev_cpi) * 2.5, -2.5, 2.5)
        factors["inflation_real_buffer"] = _clamp((real10y - max(0.0, cpi - 3.0)) * 1.2, -3.0, 3.0)

        cal_high_recent = cal_high_older = cal_med_recent = cal_med_older = cal_low_recent = cal_prev_momentum = 0.0
        beats = misses = 0
        for row in scorecards.get(ccy) or []:
            a = _parse_num(row.get("actual"))
            f = _parse_num(row.get("forecast"))
            p = _parse_num(row.get("previous"))
            imp = str(row.get("impact") or "LOW").upper()
            age_d = _age_days(str(row.get("lastReleaseDate") or ""))
            if a is not None and p is not None and a != p:
                cal_prev_momentum += 0.6 if a > p else -0.6
            if a is None or f is None or a == f:
                continue
            sign = 1.0 if a > f else -1.0
            beats += 1 if a > f else 0
            misses += 0 if a > f else 1
            if imp == "HIGH":
                if age_d <= 7.0:
                    cal_high_recent += sign * 3.2
                elif age_d <= 21.0:
                    cal_high_older += sign * 1.6
                else:
                    cal_high_older += sign * 0.7
            elif imp == "MEDIUM":
                if age_d <= 7.0:
                    cal_med_recent += sign * 1.7
                elif age_d <= 21.0:
                    cal_med_older += sign * 0.8
                else:
                    cal_med_older += sign * 0.35
            elif age_d <= 10.0:
                cal_low_recent += sign * 0.5

        factors["cal_high_lt_7d"] = _clamp(cal_high_recent, -9.0, 9.0)
        factors["cal_high_older"] = _clamp(cal_high_older, -5.0, 5.0)
        factors["cal_med_recent"] = _clamp(cal_med_recent, -4.5, 4.5)
        factors["cal_med_older"] = _clamp(cal_med_older, -2.5, 2.5)
        factors["cal_low_recent"] = _clamp(cal_low_recent, -1.5, 1.5)
        factors["cal_seq_momentum"] = _clamp(cal_prev_momentum, -3.0, 3.0)
        factors["cal_beat_miss_ratio"] = _clamp((beats - misses) * 0.6, -2.5, 2.5)
        factors["cal_upcoming_event_flag"] = 0.5 if prof.get("nextMeeting") else 0.0

        news_high_recent = news_high_older = news_med_recent = news_cb_policy = news_geo_tariff = news_macro_data = news_volume_tilt = 0.0
        for s in stories:
            if s.get("currency") != ccy:
                continue
            s_dir = 1.0 if s.get("dir") == "BULLISH" else -1.0
            imp = str(s.get("impact") or "MEDIUM").upper()
            age_d = _age_days(str(s.get("publishedAt") or ""))
            cat = str(s.get("category") or "")
            recency = 1.6 if age_d <= 1.0 else 1.25 if age_d <= 3.0 else 1.0 if age_d <= 7.0 else 0.45
            if imp == "HIGH":
                if age_d <= 7.0:
                    news_high_recent += s_dir * 1.4 * recency
                else:
                    news_high_older += s_dir * 0.6 * recency
            elif age_d <= 7.0:
                news_med_recent += s_dir * 0.75 * recency
            if cat in ("CENTRAL BANKS", "BONDS / YIELDS"):
                news_cb_policy += s_dir * 0.55 * recency
            elif cat in ("GEOPOLITICS", "TRADE / TARIFFS", "FISCAL / DEBT"):
                news_geo_tariff += s_dir * 0.45 * recency
            elif cat in ("INFLATION", "LABOR", "GROWTH", "COMMODITIES"):
                news_macro_data += s_dir * 0.4 * recency
            news_volume_tilt += s_dir * 0.15

        factors["news_high_lt_7d"] = _clamp(news_high_recent, -6.5, 6.5)
        factors["news_high_older"] = _clamp(news_high_older, -3.0, 3.0)
        factors["news_med_recent"] = _clamp(news_med_recent, -3.5, 3.5)
        factors["news_cb_yields"] = _clamp(news_cb_policy, -3.0, 3.0)
        factors["news_geo_tariffs"] = _clamp(news_geo_tariff, -2.5, 2.5)
        factors["news_macro_data"] = _clamp(news_macro_data, -2.5, 2.5)
        factors["news_net_flow"] = _clamp(news_volume_tilt, -2.0, 2.0)

        cot = prof.get("cot") or {}
        net_cot = cot.get("netContracts")
        long_cot = float(cot.get("longContracts") or 0.0)
        short_cot = float(cot.get("shortContracts") or 0.0)
        cot_ratio = (long_cot - short_cot) / max(1.0, long_cot + short_cot)
        factors["cot_sign"] = 2.8 if (isinstance(net_cot, (int, float)) and net_cot > 0) else -2.8 if (isinstance(net_cot, (int, float)) and net_cot < 0) else 0.0
        factors["cot_imbalance_ratio"] = _clamp(cot_ratio * 4.5, -2.5, 2.5)

        reer_val = str(prof.get("reerValuation") or "FAIR VALUE").upper()
        reer_dev = float(prof.get("reerDeviationPct") or 0.0)
        factors["reer_valuation_tilt"] = -1.6 if reer_val == "OVERVALUED" else 1.6 if reer_val == "UNDERVALUED" else 0.0
        factors["reer_deviation_stretch"] = _clamp(-reer_dev * 0.14, -2.0, 2.0)
        hd_score = float(((prof.get("hawkDove") or {}).get("score")) or 0.0)
        factors["policy_statement_hawk_dove"] = _clamp(hd_score * 0.45, -4.0, 4.0)

        corrs = prof.get("correlations") or {}
        c_wti = float(corrs.get("wti") or 0.0)
        c_gold = float(corrs.get("gold") or 0.0)
        c_sp = float(corrs.get("sp500") or 0.0)
        c_vix = float(corrs.get("vix") or 0.0)
        if is_risk_off:
            factors["regime_safe_haven_beta"] = 4.2 if ccy in ("USD", "CHF") else -3.5 if ccy in ("AUD", "NZD", "EUR") else -1.0 if ccy == "GBP" else 0.5
        else:
            factors["regime_safe_haven_beta"] = 2.6 if ccy in ("AUD", "GBP", "CAD", "NZD") else -2.0 if ccy in ("JPY", "CHF") else 0.5
        factors["vix_level_pressure"] = _clamp(((vix - 18.0) * 0.25) * (1.0 if ccy in ("USD", "CHF") else -1.0 if ccy in ("AUD", "NZD") else 0.0), -3.0, 3.0)
        factors["vix_term_structure"] = _clamp((-vix_term * 0.6) * (1.0 if ccy in ("USD", "CHF") else -1.0 if ccy in ("AUD", "NZD") else 0.0), -2.0, 2.0)
        factors["hy_credit_spread_pressure"] = _clamp(((hy_spread - 340.0) / 100.0) * (1.5 if ccy in ("USD", "CHF") else -1.5 if ccy in ("AUD", "NZD", "EUR") else 0.0), -2.5, 2.5)
        factors["wti_terms_of_trade"] = _clamp(((wti - 75.0) / 10.0) * (2.2 if ccy == "CAD" else -1.4 if ccy in ("EUR", "JPY") else 0.0), -3.5, 3.5)
        factors["gold_reserve_beta"] = _clamp(((gold_spot - 2600.0) / 250.0) * c_gold * 2.0, -2.5, 2.5)
        factors["corr_composite_tilt"] = _clamp((c_wti * (1.0 if ccy == "CAD" else 0.0) + c_sp * (0.8 if not is_risk_off else -0.8) - c_vix * 0.7), -2.5, 2.5)

        final_score = int(_clamp(round(50.0 + sum(factors.values())), 10, 95))
        prof["score"] = final_score
        prof["bias"] = "BULLISH" if final_score >= 60 else "BEARISH" if final_score <= 40 else "NEUTRAL"
        prof["stance"] = (
            "Hawkish Hold" if final_score >= 70
            else "Gradual / Restrictive" if final_score >= 58
            else "Neutral Hold" if final_score >= 42
            else "Dovish Easing"
        )
        prof["scoreFactorsCount"] = len(factors)
        prof["scoreFactors"] = {k: round(v, 2) for k, v in factors.items()}
        prof["scoreBreakdown"] = {
            "ratesAndYields": int(_clamp(round(50 + sum(factors[k] for k in ("policy_level", "y10_nominal_level", "y10_vs_g8_avg", "real10y_level", "policy_vs_10y_slope", "real_rate_carry_edge", "prev_real10y_persistence")) * 2.2), 10, 95)),
            "inflationAndLabor": int(_clamp(round(50 + sum(factors[k] for k in ("cpi_distance_2pct", "cpi_vs_g8_avg", "unemp_level", "unemp_vs_g8_avg", "unemp_trend_delta", "cpi_stickiness_delta", "inflation_real_buffer")) * 2.6), 10, 95)),
            "calendarSurprises": int(_clamp(round(50 + sum(factors[k] for k in ("cal_high_lt_7d", "cal_high_older", "cal_med_recent", "cal_med_older", "cal_low_recent", "cal_seq_momentum", "cal_beat_miss_ratio", "cal_upcoming_event_flag")) * 2.5), 10, 95)),
            "newsAndCatalysts": int(_clamp(round(50 + sum(factors[k] for k in ("news_high_lt_7d", "news_high_older", "news_med_recent", "news_cb_yields", "news_geo_tariffs", "news_macro_data", "news_net_flow")) * 3.0), 10, 95)),
            "positioningAndPolicyStmt": int(_clamp(round(50 + sum(factors[k] for k in ("cot_sign", "cot_imbalance_ratio", "reer_valuation_tilt", "reer_deviation_stretch", "policy_statement_hawk_dove")) * 3.5), 10, 95)),
            "riskRegimeAndCommodities": int(_clamp(round(50 + sum(factors[k] for k in ("regime_safe_haven_beta", "vix_level_pressure", "vix_term_structure", "hy_credit_spread_pressure", "wti_terms_of_trade", "gold_reserve_beta", "corr_composite_tilt")) * 3.0), 10, 95)),
            "beatsCount": beats,
            "missesCount": misses,
            "factorsEvaluated": len(factors),
        }
        profiles[ccy] = prof

    return profiles


def main() -> None:
    existing = load_existing_feed("feed.json")
    prev_profiles = existing.get("profiles") if isinstance(existing.get("profiles"), dict) else {}
    existing_cal = existing.get("economicCalendar") if isinstance(existing.get("economicCalendar"), dict) else {}

    economic_calendar = fetch_economic_calendar_90d(existing_cal)
    calendar_events = economic_calendar.get("events") or []
    scorecards = economic_calendar.get("scorecards") or {}

    cross_asset = existing.get("crossAsset") if isinstance(existing.get("crossAsset"), dict) else {
        "regime": "RISK-OFF",
        "vix": 20.4,
    }
    cross_asset = fetch_fred_cross_asset(cross_asset)
    live_macro = fetch_fred_g8_macro()
    fx_rates = fetch_fx_rates() or existing.get("fxRates") or {}
    live_policies = fetch_live_policy_rates(calendar_events)
    next_meetings = fetch_next_meetings(calendar_events)
    live_cot = fetch_cftc_legacy_cot()
    live_correlations = fetch_live_correlations()
    cb_items = fetch_central_bank_rss_updates()

    profiles = recalculate_dynamic_g8_profiles(
        prev_profiles,
        live_policies,
        live_cot,
        live_macro,
        live_correlations,
        next_meetings,
        cross_asset,
        scorecards,
        cb_items,
    )
    maybe_refresh_ai_profiles_with_gemini(profiles, cross_asset, cb_items)

    feed = {
        **existing,
        "updatedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
        "crossAsset": cross_asset,
        "economicCalendar": economic_calendar,
        "stories": cb_items or existing.get("stories") or [],
        "fxRates": fx_rates,
        "profiles": profiles,
    }
    with open("feed.json", "w", encoding="utf-8") as f:
        json.dump(feed, f, indent=2, ensure_ascii=False)
    print("[OK] feed.json updated successfully.")


if __name__ == "__main__":
    main()
