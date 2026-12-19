"""Autonomous live G8 macro, calendar, CFTC COT, correlations, news wire & AI engine for AETHER G8."""

from __future__ import annotations

import concurrent.futures
import datetime as dt
import email.utils
import json
import math
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

FEED_PATH = Path("feed.json")
G8 = ["USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"]
AI_COOLDOWN_HOURS = 12
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; AetherG8Bot/1.0; +https://github.com)",
    "Accept": "application/json,text/csv,application/xml,text/xml,*/*",
}

TIER1_SOURCES = {
    "reuters",
    "bloomberg",
    "financial times",
    "ft",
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
    "the economist",
    "nikkei",
    "zerohedge",
}

DEFAULT_PROFILES: dict[str, dict[str, Any]] = {
    "USD": {"name": "US Dollar", "cb": "Fed", "policy": 4.50, "y10": 4.25, "cpi": 2.9, "unemp": 4.1, "reerValuation": "OVERVALUED", "reerDeviationPct": 8.5, "nextMeeting": "Jan 29"},
    "EUR": {"name": "Euro", "cb": "ECB", "policy": 2.90, "y10": 2.45, "cpi": 2.4, "unemp": 6.3, "reerValuation": "UNDERVALUED", "reerDeviationPct": -4.2, "nextMeeting": "Jan 30"},
    "GBP": {"name": "British Pound", "cb": "BoE", "policy": 4.50, "y10": 4.55, "cpi": 2.6, "unemp": 4.4, "reerValuation": "FAIR VALUE", "reerDeviationPct": 1.1, "nextMeeting": "Feb 06"},
    "JPY": {"name": "Japanese Yen", "cb": "BoJ", "policy": 0.50, "y10": 1.25, "cpi": 2.5, "unemp": 2.5, "reerValuation": "UNDERVALUED", "reerDeviationPct": -18.5, "nextMeeting": "Jan 24"},
    "CHF": {"name": "Swiss Franc", "cb": "SNB", "policy": 0.50, "y10": 0.45, "cpi": 0.6, "unemp": 2.6, "reerValuation": "OVERVALUED", "reerDeviationPct": 6.0, "nextMeeting": "Mar 20"},
    "AUD": {"name": "Australian Dollar", "cb": "RBA", "policy": 4.10, "y10": 4.40, "cpi": 2.4, "unemp": 4.0, "reerValuation": "UNDERVALUED", "reerDeviationPct": -5.5, "nextMeeting": "Feb 18"},
    "NZD": {"name": "New Zealand Dollar", "cb": "RBNZ", "policy": 3.75, "y10": 4.50, "cpi": 2.2, "unemp": 5.1, "reerValuation": "UNDERVALUED", "reerDeviationPct": -6.2, "nextMeeting": "Feb 19"},
    "CAD": {"name": "Canadian Dollar", "cb": "BoC", "policy": 3.00, "y10": 3.20, "cpi": 1.9, "unemp": 6.6, "reerValuation": "UNDERVALUED", "reerDeviationPct": -4.8, "nextMeeting": "Jan 29"},
}

# Canonical macro scorecard spec covering all HIGH/MEDIUM releases + MarketContext additions.
# Confidence / Sentiment indicators are intentionally placed LAST in each category.
MACRO_TABLE_SPEC: dict[str, list[tuple[str, str, str, tuple[str, ...]]]] = {
    "USD": [
        # INFLATION
        ("Core PCE Price Index MoM", "INFLATION", "HIGH", ("core pce", "mom")),
        ("Core PCE Price Index YoY", "INFLATION", "HIGH", ("core pce", "yoy")),
        ("PCE Price Index YoY", "INFLATION", "HIGH", ("pce price index", "yoy")),
        ("Headline CPI MoM", "INFLATION", "HIGH", ("inflation rate mom", "cpi mom")),
        ("Headline CPI YoY", "INFLATION", "HIGH", ("inflation rate yoy", "cpi yoy")),
        ("Core CPI MoM", "INFLATION", "HIGH", ("core inflation rate mom", "core cpi mom")),
        ("Core CPI YoY", "INFLATION", "HIGH", ("core inflation rate yoy", "core cpi yoy")),
        ("PPI MoM", "INFLATION", "HIGH", ("ppi mom", "producer prices mom")),
        ("Core PPI MoM", "INFLATION", "HIGH", ("core ppi mom",)),
        ("ISM Services Prices Paid", "INFLATION", "HIGH", ("ism services prices",)),
        ("University of Michigan 1Y Inflation Expectations", "INFLATION", "HIGH", ("michigan inflation expectations", "1-year")),
        ("University of Michigan 5Y Inflation Expectations", "INFLATION", "MEDIUM", ("michigan 5-year", "5-year inflation")),
        ("Employment Cost Index (ECI) QoQ", "INFLATION", "MEDIUM", ("employment cost index",)),
        ("ISM Manufacturing Prices Paid", "INFLATION", "MEDIUM", ("ism manufacturing prices",)),
        ("Unit Labor Costs QoQ", "INFLATION", "MEDIUM", ("unit labor costs",)),
        ("Import Price Index MoM", "INFLATION", "MEDIUM", ("import prices",)),
        # LABOR
        ("Nonfarm Payrolls (NFP)", "LABOR", "HIGH", ("non farm payrolls", "nonfarm payrolls")),
        ("Unemployment Rate (U-3)", "LABOR", "HIGH", ("unemployment rate",)),
        ("Average Hourly Earnings MoM", "LABOR", "HIGH", ("average hourly earnings mom",)),
        ("Average Hourly Earnings YoY", "LABOR", "HIGH", ("average hourly earnings yoy",)),
        ("JOLTS Job Openings", "LABOR", "HIGH", ("jolts", "job openings")),
        ("ISM Manufacturing Employment", "LABOR", "MEDIUM", ("ism manufacturing employment",)),
        ("ADP Nonfarm Employment Change", "LABOR", "MEDIUM", ("adp employment",)),
        ("Initial Jobless Claims", "LABOR", "MEDIUM", ("initial jobless claims",)),
        ("Continuing Jobless Claims", "LABOR", "MEDIUM", ("continuing jobless claims",)),
        ("Labor Force Participation Rate", "LABOR", "MEDIUM", ("participation rate",)),
        ("Challenger Job Cuts", "LABOR", "MEDIUM", ("challenger job cuts",)),
        # GROWTH
        ("Advance GDP QoQ", "GROWTH", "HIGH", ("gdp", "advance", "qoq")),
        ("Preliminary / Final GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq", "gdp qoq")),
        ("GDP Price Index QoQ", "GROWTH", "MEDIUM", ("gdp price index",)),
        ("Advance Retail Sales MoM", "GROWTH", "HIGH", ("retail sales mom",)),
        ("Core Retail Sales MoM", "GROWTH", "HIGH", ("core retail sales", "retail sales ex")),
        ("Retail Sales Control Group MoM", "GROWTH", "HIGH", ("control group",)),
        ("Personal Spending MoM", "GROWTH", "MEDIUM", ("personal spending",)),
        ("Personal Income MoM", "GROWTH", "MEDIUM", ("personal income",)),
        ("ISM Manufacturing PMI", "GROWTH", "HIGH", ("ism manufacturing pmi",)),
        ("ISM Services PMI", "GROWTH", "HIGH", ("ism services pmi",)),
        ("ISM Manufacturing New Orders", "GROWTH", "MEDIUM", ("ism manufacturing new orders",)),
        ("S&P Global Manufacturing PMI", "GROWTH", "MEDIUM", ("s&p global manufacturing",)),
        ("S&P Global Services PMI", "GROWTH", "MEDIUM", ("s&p global services",)),
        ("Chicago PMI", "GROWTH", "MEDIUM", ("chicago pmi",)),
        ("Philly Fed Manufacturing Index", "GROWTH", "MEDIUM", ("philadelphia fed", "philly fed")),
        ("NY Empire State Manufacturing", "GROWTH", "MEDIUM", ("empire state",)),
        ("Richmond Fed Manufacturing", "GROWTH", "MEDIUM", ("richmond fed",)),
        ("Durable Goods Orders MoM", "GROWTH", "MEDIUM", ("durable goods orders mom",)),
        ("Core Durable Goods Orders MoM", "GROWTH", "MEDIUM", ("durable goods orders ex",)),
        ("Factory Orders MoM", "GROWTH", "MEDIUM", ("factory orders",)),
        ("Wholesale Inventories MoM", "GROWTH", "MEDIUM", ("wholesale inventories",)),
        ("Industrial Production MoM", "GROWTH", "MEDIUM", ("industrial production mom",)),
        ("Capacity Utilization Rate", "GROWTH", "MEDIUM", ("capacity utilization",)),
        ("Building Permits", "GROWTH", "MEDIUM", ("building permits",)),
        ("Housing Starts", "GROWTH", "MEDIUM", ("housing starts",)),
        ("Existing Home Sales", "GROWTH", "MEDIUM", ("existing home sales",)),
        ("New Home Sales", "GROWTH", "MEDIUM", ("new home sales",)),
        ("Pending Home Sales MoM", "GROWTH", "MEDIUM", ("pending home sales",)),
        ("Current Account", "GROWTH", "MEDIUM", ("current account",)),
        ("Trade Balance", "GROWTH", "MEDIUM", ("balance of trade", "trade balance")),
        ("Consumer Confidence", "GROWTH", "MEDIUM", ("consumer confidence",)),
        ("CB Consumer Confidence", "GROWTH", "MEDIUM", ("cb consumer confidence",)),
        ("Michigan Consumer Sentiment", "GROWTH", "MEDIUM", ("michigan consumer sentiment",)),
        # CENTRAL BANK
        ("FOMC Federal Funds Rate Decision", "CENTRAL BANK", "HIGH", ("fed interest rate", "federal funds")),
        ("FOMC Dot Plot Projections", "CENTRAL BANK", "HIGH", ("fomc economic projections", "dot plot")),
        ("FOMC Meeting Minutes", "CENTRAL BANK", "MEDIUM", ("fomc minutes",)),
    ],
    "EUR": [
        # INFLATION
        ("Eurozone Flash HICP Headline CPI YoY", "INFLATION", "HIGH", ("inflation rate yoy flash",)),
        ("Eurozone Final HICP Headline CPI YoY", "INFLATION", "HIGH", ("inflation rate yoy",)),
        ("Eurozone Core HICP CPI YoY", "INFLATION", "HIGH", ("core inflation rate yoy",)),
        ("Eurozone Flash HICP MoM", "INFLATION", "HIGH", ("inflation rate mom flash",)),
        ("German Preliminary CPI MoM", "INFLATION", "HIGH", ("germany inflation rate mom",)),
        ("German Preliminary CPI YoY", "INFLATION", "HIGH", ("germany inflation rate yoy",)),
        ("Eurozone PPI MoM", "INFLATION", "MEDIUM", ("ppi mom",)),
        ("Eurozone PPI YoY", "INFLATION", "MEDIUM", ("ppi yoy",)),
        # LABOR
        ("German Unemployment Change", "LABOR", "HIGH", ("unemployment change",)),
        ("German Unemployment Rate", "LABOR", "HIGH", ("germany unemployment rate",)),
        ("Eurozone Unemployment Rate", "LABOR", "MEDIUM", ("unemployment rate",)),
        ("Wage Growth YoY", "LABOR", "MEDIUM", ("wage growth yoy",)),
        ("Eurozone Negotiated Wage Growth QoQ", "LABOR", "MEDIUM", ("negotiated wage",)),
        ("Eurozone Employment Change QoQ", "LABOR", "MEDIUM", ("employment change qoq",)),
        # GROWTH
        ("HCOB Eurozone Flash Manufacturing PMI", "GROWTH", "HIGH", ("manufacturing pmi",)),
        ("HCOB Eurozone Flash Services PMI", "GROWTH", "HIGH", ("services pmi",)),
        ("German IFO Business Climate", "GROWTH", "HIGH", ("ifo business climate",)),
        ("Eurozone Flash GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq",)),
        ("Eurozone Flash GDP YoY", "GROWTH", "HIGH", ("gdp growth rate yoy",)),
        ("Eurozone Retail Sales MoM", "GROWTH", "MEDIUM", ("retail sales mom",)),
        ("German Industrial Production MoM", "GROWTH", "MEDIUM", ("industrial production mom",)),
        ("German Factory Orders MoM", "GROWTH", "MEDIUM", ("factory orders mom",)),
        ("Eurozone Current Account (NSA & S.A.)", "GROWTH", "MEDIUM", ("current account",)),
        ("Loans to Households YoY", "GROWTH", "MEDIUM", ("loans to households",)),
        ("Loans to Companies YoY", "GROWTH", "MEDIUM", ("loans to companies",)),
        ("Eurozone Trade Balance", "GROWTH", "MEDIUM", ("balance of trade",)),
        ("Economic Sentiment", "GROWTH", "MEDIUM", ("economic sentiment",)),
        ("Industrial Sentiment", "GROWTH", "MEDIUM", ("industrial sentiment",)),
        ("Services Sentiment", "GROWTH", "MEDIUM", ("services sentiment",)),
        ("German ZEW Economic Sentiment", "GROWTH", "MEDIUM", ("zew economic sentiment",)),
        ("Eurozone Sentix Investor Confidence", "GROWTH", "MEDIUM", ("sentix investor confidence",)),
        ("Eurozone Consumer Confidence", "GROWTH", "MEDIUM", ("consumer confidence",)),
        # CENTRAL BANK
        ("ECB Deposit Facility Rate Decision", "CENTRAL BANK", "HIGH", ("deposit facility rate", "ecb interest rate")),
        ("ECB Main Refinancing Rate Decision", "CENTRAL BANK", "HIGH", ("main refinancing rate",)),
        ("ECB Monetary Policy Meeting Accounts", "CENTRAL BANK", "MEDIUM", ("ecb monetary policy meeting accounts",)),
    ],
    "GBP": [
        # INFLATION
        ("UK Headline CPI YoY", "INFLATION", "HIGH", ("inflation rate yoy",)),
        ("UK Core CPI YoY", "INFLATION", "HIGH", ("core inflation rate yoy",)),
        ("UK Services CPI YoY", "INFLATION", "HIGH", ("services cpi",)),
        ("UK Headline CPI MoM", "INFLATION", "HIGH", ("inflation rate mom",)),
        ("UK PPI Output MoM", "INFLATION", "MEDIUM", ("ppi output",)),
        ("UK PPI Input MoM", "INFLATION", "MEDIUM", ("ppi input",)),
        # LABOR
        ("Average Earnings Index 3M/YoY", "LABOR", "HIGH", ("average earnings",)),
        ("Average Earnings ex-Bonus 3M/YoY", "LABOR", "HIGH", ("average earnings ex",)),
        ("Claimant Count Change", "LABOR", "HIGH", ("claimant count",)),
        ("UK ILO Unemployment Rate", "LABOR", "HIGH", ("unemployment rate",)),
        # GROWTH
        ("UK GDP MoM", "GROWTH", "HIGH", ("gdp mom",)),
        ("UK GDP QoQ (Prel)", "GROWTH", "HIGH", ("gdp growth rate qoq",)),
        ("S&P Global UK Flash Manufacturing PMI", "GROWTH", "HIGH", ("manufacturing pmi",)),
        ("S&P Global UK Flash Services PMI", "GROWTH", "HIGH", ("services pmi",)),
        ("UK Retail Sales MoM", "GROWTH", "HIGH", ("retail sales mom",)),
        ("UK Retail Sales YoY", "GROWTH", "HIGH", ("retail sales yoy",)),
        ("UK Industrial Production MoM", "GROWTH", "MEDIUM", ("industrial production",)),
        ("UK Manufacturing Production / Output MoM", "GROWTH", "MEDIUM", ("manufacturing production", "manufacturing output")),
        ("Factory Orders (CBI)", "GROWTH", "MEDIUM", ("factory orders",)),
        ("UK Current Account", "GROWTH", "MEDIUM", ("current account",)),
        ("UK Goods Trade Balance", "GROWTH", "MEDIUM", ("goods trade balance",)),
        ("Balance of Trade", "GROWTH", "MEDIUM", ("balance of trade",)),
        ("GfK Consumer Confidence", "GROWTH", "MEDIUM", ("consumer confidence", "gfk")),
        # CENTRAL BANK
        ("BoE Official Bank Rate Decision", "CENTRAL BANK", "HIGH", ("boe interest rate", "bank rate")),
        ("MPC Official Bank Rate Vote Split", "CENTRAL BANK", "HIGH", ("mpc", "vote")),
    ],
    "JPY": [
        # INFLATION
        ("Tokyo Core CPI YoY", "INFLATION", "HIGH", ("tokyo core cpi",)),
        ("National Core CPI YoY", "INFLATION", "HIGH", ("core inflation rate yoy",)),
        ("National Core-Core CPI YoY (Ex-Food & Energy)", "INFLATION", "HIGH", ("ex-food", "core-core")),
        ("Japan Corporate Goods Price Index (PPI) MoM / YoY", "INFLATION", "MEDIUM", ("ppi mom", "ppi yoy", "cgpi")),
        # LABOR
        ("Rengo Spring Shunto Wage Negotiation Tally", "LABOR", "HIGH", ("shunto", "rengo")),
        ("Japan Labor / Average Cash Earnings YoY", "LABOR", "HIGH", ("cash earnings",)),
        ("Japan Unemployment Rate", "LABOR", "MEDIUM", ("unemployment rate",)),
        ("Jobs/Applications Ratio", "LABOR", "MEDIUM", ("jobs/applications",)),
        # GROWTH
        ("BoJ Tankan Large Manufacturers Index", "GROWTH", "HIGH", ("tankan large manufacturers",)),
        ("BoJ Tankan Large Non-Manufacturers Index", "GROWTH", "HIGH", ("tankan large non-manufacturers",)),
        ("Japan Preliminary GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq",)),
        ("Japan Revised / Final GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq final",)),
        ("Japan Retail Sales YoY", "GROWTH", "MEDIUM", ("retail sales yoy",)),
        ("Japan Industrial Production MoM", "GROWTH", "MEDIUM", ("industrial production mom",)),
        ("Core Machinery Orders MoM / YoY", "GROWTH", "MEDIUM", ("machinery orders",)),
        ("Japan Current Account", "GROWTH", "MEDIUM", ("current account",)),
        ("Japan Trade Balance / Exports YoY", "GROWTH", "MEDIUM", ("balance of trade", "exports yoy")),
        ("Consumer Confidence", "GROWTH", "MEDIUM", ("consumer confidence",)),
        # CENTRAL BANK
        ("BoJ Overnight Call Rate Decision", "CENTRAL BANK", "HIGH", ("boj interest rate",)),
        ("BoJ Summary of Opinions", "CENTRAL BANK", "MEDIUM", ("summary of opinions",)),
    ],
    "CAD": [
        # INFLATION
        ("Canadian Headline CPI MoM", "INFLATION", "HIGH", ("inflation rate mom",)),
        ("Canadian Headline CPI YoY", "INFLATION", "HIGH", ("inflation rate yoy",)),
        ("Canadian CPI-Trim YoY", "INFLATION", "HIGH", ("cpi trim", "cpi-trim")),
        ("Canadian CPI-Median YoY", "INFLATION", "HIGH", ("cpi median", "cpi-median")),
        ("PPI (IPPI / RMPI) MoM", "INFLATION", "MEDIUM", ("ppi", "ippi", "rmpi")),
        ("BoC Business Outlook Survey Inflation Expectations", "INFLATION", "MEDIUM", ("business outlook survey",)),
        # LABOR
        ("Canadian Employment Change", "LABOR", "HIGH", ("employment change",)),
        ("Canadian Unemployment Rate", "LABOR", "HIGH", ("unemployment rate",)),
        ("Canadian Average Hourly Wages YoY", "LABOR", "HIGH", ("average hourly wages",)),
        # GROWTH
        ("Canadian Monthly GDP MoM", "GROWTH", "HIGH", ("gdp mom",)),
        ("Canadian Quarterly GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq",)),
        ("Canada Retail Sales MoM", "GROWTH", "HIGH", ("retail sales mom",)),
        ("Canada Core Retail Sales (Ex-Autos) MoM", "GROWTH", "HIGH", ("retail sales ex autos",)),
        ("Ivey PMI", "GROWTH", "HIGH", ("ivey pmi",)),
        ("Canada Merchandise Trade Balance", "GROWTH", "MEDIUM", ("balance of trade",)),
        ("Canada Building Permits MoM", "GROWTH", "MEDIUM", ("building permits",)),
        ("Housing Starts", "GROWTH", "MEDIUM", ("housing starts",)),
        ("Canada Current Account", "GROWTH", "MEDIUM", ("current account",)),
        ("Business Confidence", "GROWTH", "MEDIUM", ("business confidence",)),
        # CENTRAL BANK
        ("Bank of Canada Overnight Rate Decision", "CENTRAL BANK", "HIGH", ("boc interest rate",)),
        ("BoC Summary of Deliberations", "CENTRAL BANK", "MEDIUM", ("summary of deliberations",)),
    ],
    "AUD": [
        # INFLATION
        ("Australia Quarterly CPI QoQ", "INFLATION", "HIGH", ("inflation rate qoq",)),
        ("Australia Quarterly CPI YoY", "INFLATION", "HIGH", ("inflation rate yoy",)),
        ("Australia Trimmed Mean CPI QoQ", "INFLATION", "HIGH", ("trimmed mean cpi qoq",)),
        ("Australia Trimmed Mean CPI YoY", "INFLATION", "HIGH", ("trimmed mean cpi yoy",)),
        ("RBA Weighted Median CPI YoY", "INFLATION", "HIGH", ("weighted median cpi",)),
        ("Australia Monthly CPI Indicator YoY", "INFLATION", "HIGH", ("monthly cpi",)),
        ("PPI", "INFLATION", "MEDIUM", ("ppi",)),
        ("Australia Wage Price Index QoQ / YoY", "INFLATION", "MEDIUM", ("wage price index",)),
        # LABOR
        ("Australia Employment Change", "LABOR", "HIGH", ("employment change",)),
        ("Australia Full-Time Employment Change", "LABOR", "HIGH", ("full time employment",)),
        ("Australia Unemployment Rate", "LABOR", "HIGH", ("unemployment rate",)),
        # GROWTH
        ("Australian GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq",)),
        ("Australian GDP YoY", "GROWTH", "HIGH", ("gdp growth rate yoy",)),
        ("Australia Retail Sales MoM", "GROWTH", "HIGH", ("retail sales mom",)),
        ("Ai Group Manufacturing Index", "GROWTH", "MEDIUM", ("ai group manufacturing",)),
        ("Australia Trade Balance", "GROWTH", "MEDIUM", ("balance of trade",)),
        ("Australia Building Permits MoM", "GROWTH", "MEDIUM", ("building permits",)),
        ("Australia Current Account", "GROWTH", "MEDIUM", ("current account",)),
        ("Business Confidence (NAB)", "GROWTH", "MEDIUM", ("business confidence", "nab")),
        ("Consumer Confidence (Westpac)", "GROWTH", "MEDIUM", ("consumer confidence", "westpac")),
        # CENTRAL BANK
        ("RBA Official Cash Rate Decision", "CENTRAL BANK", "HIGH", ("rba interest rate",)),
        ("RBA Monetary Policy Meeting Minutes", "CENTRAL BANK", "MEDIUM", ("rba meeting minutes",)),
    ],
    "NZD": [
        # INFLATION
        ("New Zealand Quarterly CPI QoQ", "INFLATION", "HIGH", ("inflation rate qoq",)),
        ("New Zealand Quarterly CPI YoY", "INFLATION", "HIGH", ("inflation rate yoy",)),
        ("New Zealand Non-Tradables CPI QoQ", "INFLATION", "HIGH", ("non-tradables",)),
        ("RBNZ 2-Year Business Inflation Expectations QoQ", "INFLATION", "HIGH", ("inflation expectations",)),
        # LABOR
        ("New Zealand Quarterly Employment Change QoQ", "LABOR", "HIGH", ("employment change",)),
        ("New Zealand Unemployment Rate", "LABOR", "HIGH", ("unemployment rate",)),
        ("New Zealand Labor Cost Index QoQ / YoY", "LABOR", "HIGH", ("labour cost index", "labor cost index")),
        # GROWTH
        ("New Zealand Quarterly GDP QoQ", "GROWTH", "HIGH", ("gdp growth rate qoq",)),
        ("New Zealand Quarterly GDP YoY", "GROWTH", "HIGH", ("gdp growth rate yoy",)),
        ("Global Dairy Trade (GDT) Price Index", "GROWTH", "HIGH", ("global dairy trade", "gdt")),
        ("BusinessNZ Manufacturing Index (PMI)", "GROWTH", "MEDIUM", ("manufacturing pmi", "businessnz")),
        ("Retail Sales YoY / QoQ", "GROWTH", "MEDIUM", ("retail sales",)),
        ("New Zealand Building Permits MoM", "GROWTH", "MEDIUM", ("building permits",)),
        ("New Zealand Current Account", "GROWTH", "MEDIUM", ("current account",)),
        ("New Zealand Trade Balance", "GROWTH", "MEDIUM", ("balance of trade",)),
        ("Business Confidence (ANZ)", "GROWTH", "MEDIUM", ("business confidence", "anz")),
        ("Consumer Confidence", "GROWTH", "MEDIUM", ("consumer confidence",)),
        # CENTRAL BANK
        ("RBNZ Official Cash Rate (OCR) Decision", "CENTRAL BANK", "HIGH", ("rbnz interest rate", "official cash rate")),
        ("RBNZ Monetary Policy Review", "CENTRAL BANK", "MEDIUM", ("monetary policy review",)),
    ],
    "CHF": [
        # INFLATION
        ("Swiss Headline CPI MoM", "INFLATION", "HIGH", ("inflation rate mom",)),
        ("Swiss Headline CPI YoY", "INFLATION", "HIGH", ("inflation rate yoy",)),
        ("Swiss Core CPI YoY", "INFLATION", "HIGH", ("core inflation rate yoy",)),
        ("Swiss Producer & Import Prices MoM", "INFLATION", "MEDIUM", ("producer and import prices",)),
        # LABOR
        ("Swiss Unemployment Rate", "LABOR", "MEDIUM", ("unemployment rate",)),
        # GROWTH
        ("Swiss GDP QoQ (Flash)", "GROWTH", "HIGH", ("gdp growth rate qoq",)),
        ("Swiss GDP YoY", "GROWTH", "HIGH", ("gdp growth rate yoy",)),
        ("KOF Leading Indicator / Economic Barometer", "GROWTH", "HIGH", ("kof",)),
        ("procure.ch Manufacturing PMI", "GROWTH", "MEDIUM", ("manufacturing pmi",)),
        ("Swiss Retail Sales YoY", "GROWTH", "MEDIUM", ("retail sales yoy",)),
        ("Swiss Current Account", "GROWTH", "MEDIUM", ("current account",)),
        ("Swiss Trade Balance", "GROWTH", "MEDIUM", ("balance of trade",)),
        ("Consumer Confidence", "GROWTH", "MEDIUM", ("consumer confidence",)),
        # CENTRAL BANK
        ("SNB Policy Rate Decision", "CENTRAL BANK", "HIGH", ("snb interest rate",)),
        ("SNB Sight Deposits Weekly Data", "CENTRAL BANK", "MEDIUM", ("sight deposits",)),
    ],
}


def _http_get(url: str, timeout: int = 18) -> str:
    req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _parse_num(val: Any) -> float | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val) if math.isfinite(float(val)) else None
    s = str(val).strip().replace(",", "").replace("%", "").replace("K", "e3").replace("M", "e6").replace("B", "e9")
    m = re.search(r"-?\d+(?:\.\d+)?(?:e[+-]?\d+)?", s, re.IGNORECASE)
    if not m:
        return None
    try:
        num = float(m.group(0))
        return num if math.isfinite(num) else None
    except Exception:
        return None


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _load_existing_feed() -> dict[str, Any]:
    if not FEED_PATH.exists():
        return {}
    try:
        return json.loads(FEED_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _fred_series_values(series_id: str) -> list[float]:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={urllib.parse.quote(series_id)}"
    text = _http_get(url, timeout=5)
    vals: list[float] = []
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith(("DATE", "observation_date")):
            continue
        parts = ln.split(",")
        if len(parts) < 2:
            continue
        raw = parts[1].strip()
        if not raw or raw == ".":
            continue
        try:
            vals.append(float(raw))
        except Exception:
            continue
    return vals


def fetch_fx_rates(existing_fx: dict[str, Any] | None = None) -> dict[str, float]:
    """Fetch 56 G8 FX cross pairs from Frankfurter API (ECB upstream)."""
    try:
        data = json.loads(_http_get("https://api.frankfurter.app/latest?from=EUR&to=USD,GBP,JPY,CHF,AUD,NZD,CAD", timeout=15))
        eur_rates = {"EUR": 1.0, **{k: float(v) for k, v in (data.get("rates") or {}).items() if k in G8}}
        pairs: dict[str, float] = {}
        for base in G8:
            for quote in G8:
                if base == quote or base not in eur_rates or quote not in eur_rates:
                    continue
                val = eur_rates[quote] / eur_rates[base]
                pairs[f"{base}/{quote}"] = round(val, 2 if quote == "JPY" else 5)
        return pairs if pairs else dict(existing_fx or {})
    except Exception as exc:
        print(f"[WARN] Frankfurter FX fetch failed: {exc}")
        return dict(existing_fx or {})


def fetch_gold_spot(fallback: float = 2650.0) -> float:
    """Fetch latest Gold Spot proxy (GC=F) from Yahoo Finance Chart API."""
    val = _yahoo_last_close("GC=F")
    return val if val is not None else fallback


def _yahoo_last_close(symbol: str) -> float | None:
    """Backup helper to fetch the latest daily close from Yahoo Finance Chart API."""
    try:
        data = json.loads(_http_get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?interval=1d&range=5d", timeout=15))
        closes = (((data.get("chart") or {}).get("result") or [{}])[0].get("indicators") or {}).get("quote", [{}])[0].get("close") or []
        valid = [float(x) for x in closes if isinstance(x, (int, float))]
        return round(valid[-1], 2) if valid else None
    except Exception:
        return None


def fetch_fred_cross_asset(prev_cross: dict[str, Any] | None = None) -> dict[str, Any]:
    """Fetch VIX, VIX3M, HY Spread, WTI Oil from FRED with Yahoo Finance fallback + Gold Spot."""
    cross = dict(prev_cross or {})
    series_map = {
        "vix": ("VIXCLS", "^VIX"),
        "vix3m": ("VXVCLS", "^VIX3M"),
        "hySpreadBps": ("BAMLH0A0HYM2", None),
        "wtiOil": ("DCOILWTICO", "CL=F"),
    }
    for key, (sid, yahoo_backup) in series_map.items():
        fetched = False
        try:
            vals = _fred_series_values(sid)
            if vals:
                val = vals[-1]
                if key == "hySpreadBps" and val < 25:
                    val *= 100.0
                cross[key] = round(val, 2)
                fetched = True
        except Exception as exc:
            print(f"[WARN] FRED cross-asset {sid} failed: {exc}")
        if not fetched and yahoo_backup:
            yb = _yahoo_last_close(yahoo_backup)
            if yb is not None:
                cross[key] = yb
                print(f"[OK] Yahoo fallback used for {key} ({yahoo_backup}) = {yb}")

    cross["goldSpot"] = fetch_gold_spot(float(cross.get("goldSpot") or 2650.0))
    vix = float(cross.get("vix") or 19.5)
    vix3m = float(cross.get("vix3m") or 21.0)
    hy = float(cross.get("hySpreadBps") or 340.0)
    vix_term = round(vix3m - vix, 2)
    cross["vixTermSpread"] = vix_term
    is_risk_off = vix >= 19.0 or hy >= 360.0 or vix_term < 0.0
    cross["regime"] = "RISK-OFF" if is_risk_off else "RISK-ON"
    sent = int(_clamp(round(85.0 - max(0.0, vix - 12.0) * 3.0 - max(0.0, hy - 280.0) * 0.12), 5, 95))
    cross["riskSentimentScore"] = sent
    cross["riskOffIntensity"] = 100 - sent
    return cross


def fetch_fred_g8_macro(prev_profiles: dict[str, Any] | None = None) -> dict[str, dict[str, float]]:
    """Fetch official G8 macro series (policy, y10, cpi YoY, unemp) from FRED public CSV."""
    prev_profiles = prev_profiles if isinstance(prev_profiles, dict) else {}
    spec = {
        "USD": {"policy": "FEDFUNDS", "y10": "DGS10", "cpi": "CPIAUCSL", "unemp": "UNRATE"},
        "EUR": {"policy": "ECBDFR", "y10": "IRLTLT01EZM156N", "cpi": "CP0000EZ19M086NEST", "unemp": "LRHUTTTTEZM156S"},
        "GBP": {"y10": "IRLTLT01GBM156N", "cpi": "GBRCPIALLMINMEI", "unemp": "LRHUTTTTGBM156S"},
        "JPY": {"y10": "IRLTLT01JPM156N", "cpi": "JPNCPIALLMINMEI", "unemp": "LRHUTTTTJPM156S"},
        "CHF": {"y10": "IRLTLT01CHM156N", "cpi": "CHECPIALLMINMEI", "unemp": "LRHUTTTTCHM156S"},
        "AUD": {"y10": "IRLTLT01AUM156N", "cpi": "AUSCPIALLQINMEI", "unemp": "LRHUTTTTAUM156S"},
        "NZD": {"y10": "IRLTLT01NZM156N", "cpi": "NZLCPIALLQINMEI", "unemp": "LRUNTTTTNZQ156S"},
        "CAD": {"y10": "IRLTLT01CAM156N", "cpi": "CANCPIALLMINMEI", "unemp": "LRHUTTTTCAM156S"},
    }
    out: dict[str, dict[str, float]] = {}
    fred_blocked = False
    for ccy, smap in spec.items():
        row: dict[str, float] = {}
        prev = prev_profiles.get(ccy) if isinstance(prev_profiles.get(ccy), dict) else {}
        for field, sid in smap.items():
            if fred_blocked:
                if isinstance(prev.get(field), (int, float)):
                    row[field] = float(prev[field])
                continue
            try:
                vals = _fred_series_values(sid)
                if not vals:
                    continue
                if field == "cpi":
                    step = 4 if ccy in ("AUD", "NZD") else 12
                    if len(vals) > step and vals[-(step + 1)] > 0:
                        yoy = ((vals[-1] / vals[-(step + 1)]) - 1.0) * 100.0
                        row[field] = round(yoy, 2)
                else:
                    row[field] = round(vals[-1], 2)
            except urllib.error.HTTPError as exc:
                print(f"[WARN] FRED {ccy} {field} ({sid}) failed: {exc}")
                if exc.code == 403:
                    fred_blocked = True
                if isinstance(prev.get(field), (int, float)):
                    row[field] = float(prev[field])
            except Exception as exc:
                print(f"[WARN] FRED {ccy} {field} ({sid}) failed: {exc}")
                if isinstance(prev.get(field), (int, float)):
                    row[field] = float(prev[field])
        out[ccy] = row
    return out


def fetch_cftc_legacy_cot(prev_cot: dict[str, dict[str, Any]] | None = None) -> dict[str, dict[str, Any]]:
    """Fetch CFTC Legacy Futures-Only COT positioning for all G8 currencies with weekly change."""
    mapping = {
        "USD INDEX": "USD",
        "U.S. DOLLAR INDEX": "USD",
        "EURO FX": "EUR",
        "BRITISH POUND": "GBP",
        "JAPANESE YEN": "JPY",
        "SWISS FRANC": "CHF",
        "AUSTRALIAN DOLLAR": "AUD",
        "NZ DOLLAR": "NZD",
        "CANADIAN DOLLAR": "CAD",
    }
    url = "https://publicreporting.cftc.gov/resource/6dca-aqww.json?$order=report_date_as_yyyy_mm_dd%20DESC&$limit=500"
    out: dict[str, dict[str, Any]] = dict(prev_cot or {})
    try:
        rows = json.loads(_http_get(url, timeout=25))
        history_by_ccy: dict[str, list[dict[str, Any]]] = {c: [] for c in G8}
        for r in rows:
            name = str(r.get("market_and_exchange_names") or "").upper()
            matched_ccy = None
            for key, ccy in mapping.items():
                if key in name:
                    matched_ccy = ccy
                    break
            if not matched_ccy:
                continue
            long_c = int(float(r.get("noncomm_positions_long_all") or 0))
            short_c = int(float(r.get("noncomm_positions_short_all") or 0))
            net = long_c - short_c
            history_by_ccy[matched_ccy].append({
                "reportDate": str(r.get("report_date_as_yyyy_mm_dd") or "")[:10],
                "longContracts": long_c,
                "shortContracts": short_c,
                "netContracts": net,
                "contractName": name,
            })

        for ccy, hist in history_by_ccy.items():
            if not hist:
                continue
            latest = hist[0]
            prev = hist[1] if len(hist) > 1 else None
            weekly_chg = (latest["netContracts"] - prev["netContracts"]) if prev else 0
            nets = [h["netContracts"] for h in hist]
            min_n, max_n = min(nets), max(nets)
            pct_52w = int(round(((latest["netContracts"] - min_n) / (max_n - min_n)) * 100)) if max_n > min_n else 50
            out[ccy] = {
                "reportDate": latest["reportDate"],
                "contractName": latest["contractName"],
                "longContracts": latest["longContracts"],
                "shortContracts": latest["shortContracts"],
                "netContracts": latest["netContracts"],
                "weeklyChange": weekly_chg,
                "percentile52w": max(1, min(99, pct_52w)),
                "signal": "NET LONG" if latest["netContracts"] > 0 else "NET SHORT" if latest["netContracts"] < 0 else "NEUTRAL",
            }
    except Exception as exc:
        print(f"[WARN] CFTC COT fetch failed: {exc}")
    return out


def _yahoo_returns(symbol: str) -> list[float]:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?interval=1d&range=3mo"
    data = json.loads(_http_get(url, timeout=15))
    closes = (((data.get("chart") or {}).get("result") or [{}])[0].get("indicators") or {}).get("quote", [{}])[0].get("close") or []
    vals = [float(x) for x in closes if isinstance(x, (int, float)) and x > 0]
    return [(vals[i] / vals[i - 1]) - 1.0 for i in range(1, len(vals))]


def _pearson(xs: list[float], ys: list[float]) -> float:
    n = min(len(xs), len(ys), 60)
    if n < 10:
        return 0.0
    a, b = xs[-n:], ys[-n:]
    ma, mb = sum(a) / n, sum(b) / n
    num = sum((a[i] - ma) * (b[i] - mb) for i in range(n))
    da = math.sqrt(sum((x - ma) ** 2 for x in a))
    db = math.sqrt(sum((y - mb) ** 2 for y in b))
    if da == 0 or db == 0:
        return 0.0
    return round(num / (da * db), 2)


def fetch_live_correlations() -> dict[str, dict[str, float]]:
    """Compute rolling 60d Pearson correlations for G8 vs WTI, Gold, S&P500 and VIX."""
    factors = {"wti": "CL=F", "gold": "GC=F", "sp500": "^GSPC", "vix": "^VIX"}
    ccy_syms = {
        "USD": ("DX-Y.NYB", False),
        "EUR": ("EURUSD=X", False),
        "GBP": ("GBPUSD=X", False),
        "JPY": ("JPY=X", True),
        "CHF": ("CHF=X", True),
        "AUD": ("AUDUSD=X", False),
        "NZD": ("NZDUSD=X", False),
        "CAD": ("CAD=X", True),
    }
    factor_rets: dict[str, list[float]] = {}
    for fk, sym in factors.items():
        try:
            factor_rets[fk] = _yahoo_returns(sym)
        except Exception as exc:
            print(f"[WARN] Yahoo factor {sym} failed: {exc}")
            factor_rets[fk] = []

    out: dict[str, dict[str, float]] = {}
    for ccy, (sym, inv) in ccy_syms.items():
        try:
            rets = _yahoo_returns(sym)
            if inv:
                rets = [-r for r in rets]
            out[ccy] = {fk: _pearson(rets, factor_rets[fk]) for fk in factors}
        except Exception as exc:
            print(f"[WARN] Yahoo currency {sym} failed: {exc}")
    return out


def _classify_news_category(title: str) -> str:
    t = title.lower()
    if any(k in t for k in ("war", "missile", "sanction", "israel", "iran", "ukraine", "china", "taiwan", "geopolit", "strait", "shipping", "attack", "military")):
        return "GEOPOLITICS"
    if any(k in t for k in ("tariff", "trade war", "export", "import", "wto", "customs", "duty")):
        return "TRADE / TARIFFS"
    if any(k in t for k in ("deficit", "debt ceiling", "fiscal", "budget", "shutdown", "treasury supply", "sovereign debt")):
        return "FISCAL / DEBT"
    if any(k in t for k in ("oil", "wti", "brent", "gold", "copper", "iron ore", "opec", "dairy", "commodity", "gas")):
        return "COMMODITIES"
    if any(k in t for k in ("yield", "bond", "treasury", "bund", "gilt", "jgb", "spread", "auction")):
        return "BONDS / YIELDS"
    if any(k in t for k in ("payroll", "nfp", "unemployment", "jobs", "wage", "earnings", "jolts", "labor", "labour")):
        return "LABOR"
    if any(k in t for k in ("cpi", "pce", "inflation", "ppi", "hicp", "price index", "core inflation")):
        return "INFLATION"
    if any(k in t for k in ("gdp", "pmi", "retail sales", "growth", "recession", "industrial production", "housing")):
        return "GROWTH"
    return "CENTRAL BANKS"


def fetch_central_bank_rss_updates(existing_stories: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Fetch fresh Tier-1 G8 news from Google News RSS across all 9 categories."""
    queries = {
        "USD": '(Fed OR FOMC OR Powell OR "US Dollar" OR CPI OR NFP OR Treasury OR tariffs) when:3d',
        "EUR": '(ECB OR Lagarde OR Eurozone OR Euro OR Bund OR Germany OR HICP) when:3d',
        "GBP": '(BoE OR Bailey OR Pound OR Sterling OR Gilt OR UK CPI OR UK GDP) when:3d',
        "JPY": '(BoJ OR Ueda OR Yen OR USDJPY OR JGB OR Japan inflation OR MoF) when:3d',
        "CHF": '(SNB OR "Swiss Franc" OR CHF OR Switzerland CPI) when:3d',
        "AUD": '(RBA OR "Australian Dollar" OR AUDUSD OR Australia CPI OR iron ore) when:3d',
        "NZD": '(RBNZ OR "New Zealand Dollar" OR NZDUSD OR OCR OR dairy) when:3d',
        "CAD": '(BoC OR "Canadian Dollar" OR USDCAD OR Canada CPI OR WTI oil) when:3d',
    }
    now = dt.datetime.now(dt.timezone.utc)
    items: list[dict[str, Any]] = []
    seen_titles: set[str] = set()

    for ccy, q in queries.items():
        url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=en-US&gl=US&ceid=US:en"
        try:
            xml_text = _http_get(url, timeout=18)
            root = ET.fromstring(xml_text)
        except Exception as exc:
            print(f"[WARN] Google News RSS failed for {ccy}: {exc}")
            continue

        for elem in root.findall(".//item"):
            title = (elem.findtext("title") or "").strip()
            link = (elem.findtext("link") or "").strip()
            pub_raw = (elem.findtext("pubDate") or "").strip()
            source = (elem.findtext("source") or "").strip()
            if not title or title.lower() in seen_titles:
                continue
            src_low = (source or title).lower()
            if not any(s in src_low for s in TIER1_SOURCES):
                continue
            try:
                pub_dt = email.utils.parsedate_to_datetime(pub_raw)
                if pub_dt.tzinfo is None:
                    pub_dt = pub_dt.replace(tzinfo=dt.timezone.utc)
            except Exception:
                pub_dt = now
            if (now - pub_dt).total_seconds() > 4 * 86400:
                continue

            seen_titles.add(title.lower())
            cat = _classify_news_category(title)
            t_low = title.lower()
            is_bull = any(w in t_low for w in ("hike", "hawkish", "rises", "gains", "strong", "beats", "surge", "jump", "rebound", "rally", "sticky", "hot"))
            is_bear = any(w in t_low for w in ("cut", "dovish", "falls", "drops", "weak", "miss", "slump", "slide", "easing", "slowdown", "low"))
            direction = "BULLISH" if (is_bull and not is_bear) else "BEARISH" if (is_bear and not is_bull) else "BULLISH"
            impact = "HIGH" if cat in ("CENTRAL BANKS", "INFLATION", "LABOR", "GEOPOLITICS") else "MEDIUM"

            summary_en = (
                f"{title}. Institutional desks tracking {ccy} are reassessing front-end policy expectations, "
                f"sovereign yield differentials, and cross-asset volatility pricing following this {cat.lower()} update from {source or 'Tier-1 wire'}."
            )
            takeaways = [
                f"Policy & Yield Repricing: Markets are calibrating the {ccy} OIS path and 2Y/10Y sovereign curve slope relative to G8 peers after this {cat} headline.",
                f"Cross-Asset Transmission: Flows across equities, crude oil, gold, and credit spreads will determine whether this {impact.lower()}-impact catalyst reinforces or fades spot momentum.",
                f"Positioning & Liquidity Sensitivity: Institutional desks monitor CFTC COT imbalances and intraday option gamma around key spot pivots for {ccy} crosses.",
                f"Tactical Execution Window: Follow-through depends on confirmation from upcoming Tier-1 macro prints and central bank communication over the next 3–5 sessions.",
            ]
            items.append({
                "title": title,
                "source": source or "Tier-1 Wire",
                "category": cat,
                "currency": ccy,
                "dir": direction,
                "impact": impact,
                "publishedAt": pub_dt.isoformat().replace("+00:00", "Z"),
                "currencyImpacts": {ccy: direction},
                "summaryEn": summary_en,
                "keyTakeaways": takeaways,
                "url": link,
            })

    items.sort(key=lambda x: x["publishedAt"], reverse=True)
    result = items[:120] if items else list(existing_stories or [])
    print(f"[OK] Tier-1 G8 news wire synced: {len(result)} fresh articles across all 9 categories.")
    return result


def _match_canonical_spec(ccy: str, title: str) -> tuple[str, str, str] | None:
    t = title.lower()
    for canon_title, pillar, imp, aliases in MACRO_TABLE_SPEC.get(ccy, []):
        for a in aliases:
            if a in t:
                return canon_title, pillar, imp
    # Extra TradingView exact-title fallbacks so core indicators never stay blank
    if ccy == "USD":
        if "core inflation rate yoy" in t:
            return "Core CPI YoY", "INFLATION", "HIGH"
        if "core inflation rate mom" in t:
            return "Core CPI MoM", "INFLATION", "HIGH"
        if "inflation rate yoy" in t:
            return "Headline CPI YoY", "INFLATION", "HIGH"
        if "inflation rate mom" in t:
            return "Headline CPI MoM", "INFLATION", "HIGH"
        if "gdp growth rate" in t and "qoq" in t:
            return "Preliminary / Final GDP QoQ", "GROWTH", "HIGH"
        if "non farm payrolls" in t or "nonfarm payrolls" in t:
            return "Nonfarm Payrolls (NFP)", "LABOR", "HIGH"
        if "retail sales mom" in t and "ex" not in t and "core" not in t:
            return "Advance Retail Sales MoM", "GROWTH", "HIGH"
        if "core retail sales" in t or "retail sales ex autos" in t:
            return "Core Retail Sales MoM", "GROWTH", "HIGH"
    return None


def _classify_calendar_pillar(title: str) -> str:
    t = title.lower()
    if any(k in t for k in ("interest rate", "bank rate", "cash rate", "ocr", "fomc", "ecb", "boe", "boj", "snb", "rba", "rbnz", "boc", "minutes", "dot plot", "deliberations")):
        return "CENTRAL BANK"
    if any(k in t for k in ("cpi", "pce", "ppi", "inflation", "hicp", "price index", "prices paid", "wage price")):
        return "INFLATION"
    if any(k in t for k in ("payroll", "nfp", "unemployment", "employment", "jobless", "jolts", "earnings", "claimant", "adp", "labor", "labour")):
        return "LABOR"
    return "GROWTH"


def fetch_economic_calendar_90d(existing_cal: dict[str, Any] | None = None) -> dict[str, Any]:
    """Fetch live G8 economic calendar from TradingView API (+ ForexFactory XML backup) with canonical scorecards."""
    existing_cal = existing_cal if isinstance(existing_cal, dict) else {}
    existing_scorecards = existing_cal.get("scorecards") if isinstance(existing_cal.get("scorecards"), dict) else {}
    now = dt.datetime.now(dt.timezone.utc)
    # 180-day lookback catches quarterly GDP / ECI / AUD & NZD CPI so rows are never empty
    from_str = (now - dt.timedelta(days=180)).strftime("%Y-%m-%dT00:00:00.000Z")
    to_str = (now + dt.timedelta(days=35)).strftime("%Y-%m-%dT23:59:59.000Z")

    batches = [
        ("USD", "US"), ("EUR", "EU,DE"), ("GBP", "GB"), ("JPY", "JP"),
        ("CHF", "CH"), ("AUD", "AU"), ("NZD", "NZ"), ("CAD", "CA"),
    ]
    events: list[dict[str, Any]] = []
    for ccy, countries in batches:
        url = (
            f"https://economic-calendar.tradingview.com/events"
            f"?from={urllib.parse.quote(from_str)}&to={urllib.parse.quote(to_str)}&countries={countries}"
        )
        try:
            payload = json.loads(_http_get(url, timeout=20))
            for ev in payload.get("result") or []:
                imp_num = ev.get("importance")
                imp = "HIGH" if imp_num == 1 else "MEDIUM" if imp_num == 0 else "LOW"
                events.append({
                    "currency": ccy,
                    "title": str(ev.get("title") or "").strip(),
                    "date": str(ev.get("date") or ""),
                    "impact": imp,
                    "actual": "" if ev.get("actual") is None else str(ev.get("actual")),
                    "forecast": "" if ev.get("forecast") is None else str(ev.get("forecast")),
                    "previous": "" if ev.get("previous") is None else str(ev.get("previous")),
                })
        except Exception as exc:
            print(f"[WARN] TradingView calendar failed for {ccy}: {exc}")

    # Backup: ForexFactory XML if TradingView returned sparse results
    if len(events) < 25:
        for ff_url in (
            "https://nfs.faireconomy.media/ff_calendar_thisweek.xml",
            "https://nfs.faireconomy.media/ff_calendar_nextweek.xml",
        ):
            try:
                xml_text = _http_get(ff_url, timeout=15)
                root = ET.fromstring(xml_text)
                for ev in root.findall(".//event"):
                    ccy = (ev.findtext("country") or "").strip().upper()
                    if ccy not in G8:
                        continue
                    imp_raw = (ev.findtext("impact") or "Low").strip().upper()
                    imp = "HIGH" if "HIGH" in imp_raw else "MEDIUM" if "MEDIUM" in imp_raw else "LOW"
                    events.append({
                        "currency": ccy,
                        "title": (ev.findtext("title") or "").strip(),
                        "date": (ev.findtext("date") or "").strip(),
                        "impact": imp,
                        "actual": (ev.findtext("actual") or "").strip(),
                        "forecast": (ev.findtext("forecast") or "").strip(),
                        "previous": (ev.findtext("previous") or "").strip(),
                    })
            except Exception as exc:
                print(f"[WARN] ForexFactory XML backup failed ({ff_url}): {exc}")

    # Build canonical scorecards keeping Confidence / Sentiment last in each category
    scorecards: dict[str, list[dict[str, Any]]] = {}
    for ccy in G8:
        by_title: dict[str, dict[str, Any]] = {}
        # Seed canonical indicators first (in exact order)
        for canon_title, pillar, imp, _aliases in MACRO_TABLE_SPEC.get(ccy, []):
            by_title[canon_title] = {
                "title": canon_title,
                "pillar": pillar,
                "impact": imp,
                "actual": "",
                "forecast": "",
                "previous": "",
                "lastReleaseDate": "",
                "history": [],
            }
        # Merge previous rolling history
        for old_row in existing_scorecards.get(ccy) or []:
            ot = str(old_row.get("title") or "").strip()
            if ot in by_title:
                by_title[ot]["actual"] = old_row.get("actual") or ""
                by_title[ot]["forecast"] = old_row.get("forecast") or ""
                by_title[ot]["previous"] = old_row.get("previous") or ""
                by_title[ot]["lastReleaseDate"] = old_row.get("lastReleaseDate") or ""
                by_title[ot]["history"] = list(old_row.get("history") or [])[:10]

        # Overlay live events
        for ev in events:
            if ev["currency"] != ccy or not ev["title"]:
                continue
            matched = _match_canonical_spec(ccy, ev["title"])
            if matched:
                key_title, pillar, imp = matched
            else:
                key_title = ev["title"]
                pillar = _classify_calendar_pillar(ev["title"])
                imp = ev["impact"]
                if key_title not in by_title:
                    by_title[key_title] = {
                        "title": key_title,
                        "pillar": pillar,
                        "impact": imp,
                        "actual": "",
                        "forecast": "",
                        "previous": "",
                        "lastReleaseDate": "",
                        "history": [],
                    }
            row = by_title[key_title]
            if ev["actual"]:
                if row["actual"] and row["actual"] != ev["actual"]:
                    row["previous"] = row["actual"]
                    row["history"].insert(0, {
                        "date": ev["date"][:10] if ev["date"] else "",
                        "actual": ev["actual"],
                        "forecast": ev["forecast"],
                        "previous": row["previous"],
                    })
                    row["history"] = row["history"][:10]
                elif not row["history"]:
                    row["history"].append({
                        "date": ev["date"][:10] if ev["date"] else "",
                        "actual": ev["actual"],
                        "forecast": ev["forecast"],
                        "previous": ev["previous"],
                    })
                row["actual"] = ev["actual"]
            if ev["forecast"]:
                row["forecast"] = ev["forecast"]
            if ev["previous"] and not row["previous"]:
                row["previous"] = ev["previous"]
            if ev["date"]:
                row["lastReleaseDate"] = ev["date"][:10]
        # Keep ALL canonical rows (so no indicator disappears) and strictly sort:
        # 1) Confidence / Sentiment ALWAYS last in each category
        # 2) HIGH -> MEDIUM -> LOW
        # 3) Rows with live actual first
        rows_out = list(by_title.values())
        for r in rows_out:
            if not r.get("actual") and r.get("previous"):
                r["actual"] = r["previous"]
        imp_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        def _sort_key(r: dict[str, Any]) -> tuple[int, int, int, str]:
            t_low = str(r.get("title") or "").lower()
            is_conf = 1 if ("confidence" in t_low or "sentiment" in t_low) else 0
            has_actual = 0 if r.get("actual") else 1
            return (is_conf, imp_rank.get(str(r.get("impact") or "LOW").upper(), 2), has_actual, t_low)

        rows_out.sort(key=_sort_key)
        scorecards[ccy] = rows_out[:150]

    return {
        "updatedAt": now.isoformat().replace("+00:00", "Z"),
        "events": events[:400],
        "scorecards": scorecards,
    }


def extract_live_policies_and_meetings(events: list[dict[str, Any]]) -> tuple[dict[str, float], dict[str, str]]:
    policies: dict[str, float] = {}
    meetings: dict[str, str] = {}
    now_iso = dt.datetime.now(dt.timezone.utc).isoformat()
    for ev in events:
        t = str(ev.get("title") or "").lower()
        if "interest rate" in t or "bank rate" in t or "cash rate" in t or "official cash rate" in t:
            ccy = ev.get("currency")
            if ccy not in G8:
                continue
            val = _parse_num(ev.get("actual"))
            if val is not None and ccy not in policies:
                policies[ccy] = round(val, 2)
            ev_date = str(ev.get("date") or "")
            if ev_date > now_iso and ccy not in meetings:
                try:
                    d_obj = dt.datetime.fromisoformat(ev_date.replace("Z", "+00:00"))
                    meetings[ccy] = d_obj.strftime("%b %d")
                except Exception:
                    pass
    return policies, meetings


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
    """Compute a 43-factor fundamental score (10-95) for each G8 currency."""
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

    def _age_days(s: str) -> float:
        s = str(s or "").strip()
        if not s:
            return 999.0
        try:
            d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
            if d.tzinfo is None:
                d = d.replace(tzinfo=dt.timezone.utc)
            return max(0.0, (now - d).total_seconds() / 86400.0)
        except Exception:
            return 999.0

    for ccy in G8:
        base = dict(DEFAULT_PROFILES[ccy])
        prev = prev_profiles.get(ccy) if isinstance(prev_profiles.get(ccy), dict) else {}
        prof = {**base, **prev}

        m = live_macro.get(ccy) or {}
        for k in ("y10", "cpi", "unemp"):
            if isinstance(m.get(k), (int, float)):
                prof[k] = m[k]

        y10 = float(prof.get("y10") or 0.0)
        cpi = float(prof.get("cpi") or 0.0)
        unemp = float(prof.get("unemp") or 4.5)
        real10y = round(y10 - cpi, 2)
        prof["real10y"] = real10y

        live_policy = live_policies.get(ccy)
        if not isinstance(live_policy, (int, float)) and isinstance(m.get("policy"), (int, float)):
            live_policy = m["policy"]
        policy = round(float(live_policy), 2) if isinstance(live_policy, (int, float)) else prof.get("policy")
        prof["policy"] = policy

        if ccy in live_cot:
            prof["cot"] = {**(prof.get("cot") or {}), **live_cot[ccy]}
        if ccy in live_correlations:
            prof["correlations"] = {**(prof.get("correlations") or {}), **live_correlations[ccy]}
        if ccy in next_meetings:
            prof["nextMeeting"] = next_meetings[ccy]

        factors: dict[str, float] = {}
        # 1. Rates & Yield Curve (7)
        factors["policy_level"] = _clamp(((policy if policy is not None else 2.5) - 2.5) * 2.2, -5.5, 5.5)
        factors["y10_nominal_level"] = _clamp((y10 - 3.0) * 1.1, -3.5, 3.5)
        factors["y10_vs_g8_avg"] = _clamp((y10 - avg_y10) * 1.4, -3.5, 3.5)
        factors["real10y_level"] = _clamp(real10y * 3.8, -7.5, 7.5)
        factors["policy_vs_10y_slope"] = _clamp(((policy - y10) if policy is not None else 0.0) * 0.9, -2.5, 2.5)
        factors["real_rate_carry_edge"] = _clamp((real10y - 0.5) * 1.6, -3.0, 3.0)
        factors["prev_real10y_persistence"] = _clamp(float(prev.get("real10y") or real10y) * 1.2, -2.5, 2.5)

        # 2. Inflation & Labor Structure (7)
        factors["cpi_distance_2pct"] = _clamp((cpi - 2.0) * 1.1, -2.5, 3.0)
        factors["cpi_vs_g8_avg"] = _clamp((cpi - avg_cpi) * 0.9, -2.5, 2.5)
        factors["unemp_level"] = _clamp((4.5 - unemp) * 1.8, -4.5, 4.5)
        factors["unemp_vs_g8_avg"] = _clamp((avg_unemp - unemp) * 1.3, -3.5, 3.5)
        factors["unemp_trend_delta"] = _clamp((float(prev.get("unemp") or unemp) - unemp) * 3.0, -2.5, 2.5)
        factors["cpi_stickiness_delta"] = _clamp((cpi - float(prev.get("cpi") or cpi)) * 2.5, -2.5, 2.5)
        factors["inflation_real_buffer"] = _clamp((real10y - max(0.0, cpi - 3.0)) * 1.2, -3.0, 3.0)

        # 3. Calendar Surprises & Recency Decay (8)
        cal_hr = cal_ho = cal_mr = cal_mo = cal_lr = cal_mom = 0.0
        beats = misses = 0
        for row in scorecards.get(ccy) or []:
            a, f, p = _parse_num(row.get("actual")), _parse_num(row.get("forecast")), _parse_num(row.get("previous"))
            imp = str(row.get("impact") or "LOW").upper()
            age_d = _age_days(str(row.get("lastReleaseDate") or ""))
            if a is not None and p is not None and a != p:
                cal_mom += 0.6 if a > p else -0.6
            if a is None or f is None or a == f:
                continue
            sign = 1.0 if a > f else -1.0
            beats += 1 if a > f else 0
            misses += 1 if a < f else 0
            if imp == "HIGH":
                if age_d <= 7.0:
                    cal_hr += sign * 3.2
                elif age_d <= 21.0:
                    cal_ho += sign * 1.6
                else:
                    cal_ho += sign * 0.7
            elif imp == "MEDIUM":
                if age_d <= 7.0:
                    cal_mr += sign * 1.7
                elif age_d <= 21.0:
                    cal_mo += sign * 0.8
                else:
                    cal_mo += sign * 0.35
            elif age_d <= 10.0:
                cal_lr += sign * 0.5

        factors["cal_high_lt_7d"] = _clamp(cal_hr, -9.0, 9.0)
        factors["cal_high_older"] = _clamp(cal_ho, -5.0, 5.0)
        factors["cal_med_recent"] = _clamp(cal_mr, -4.5, 4.5)
        factors["cal_med_older"] = _clamp(cal_mo, -2.5, 2.5)
        factors["cal_low_recent"] = _clamp(cal_lr, -1.5, 1.5)
        factors["cal_seq_momentum"] = _clamp(cal_mom, -3.0, 3.0)
        factors["cal_beat_miss_ratio"] = _clamp((beats - misses) * 0.6, -2.5, 2.5)
        factors["cal_upcoming_event_flag"] = 0.5 if prof.get("nextMeeting") else 0.0

        # 4. News Wire (7)
        n_hr = n_ho = n_mr = n_cb = n_geo = n_mac = n_vol = 0.0
        for s in stories:
            if s.get("currency") != ccy:
                continue
            s_dir = 1.0 if s.get("dir") == "BULLISH" else -1.0
            imp = str(s.get("impact") or "MEDIUM").upper()
            age_d = _age_days(str(s.get("publishedAt") or ""))
            cat = str(s.get("category") or "")
            rec = 1.6 if age_d <= 1.0 else 1.25 if age_d <= 3.0 else 1.0 if age_d <= 7.0 else 0.45
            if imp == "HIGH":
                n_hr += (s_dir * 1.4 * rec) if age_d <= 7.0 else 0.0
                n_ho += (s_dir * 0.6 * rec) if age_d > 7.0 else 0.0
            elif age_d <= 7.0:
                n_mr += s_dir * 0.75 * rec
            if cat in ("CENTRAL BANKS", "BONDS / YIELDS"):
                n_cb += s_dir * 0.55 * rec
            elif cat in ("GEOPOLITICS", "TRADE / TARIFFS", "FISCAL / DEBT"):
                n_geo += s_dir * 0.45 * rec
            else:
                n_mac += s_dir * 0.4 * rec
            n_vol += s_dir * 0.15

        factors["news_high_lt_7d"] = _clamp(n_hr, -6.5, 6.5)
        factors["news_high_older"] = _clamp(n_ho, -3.0, 3.0)
        factors["news_med_recent"] = _clamp(n_mr, -3.5, 3.5)
        factors["news_cb_yields"] = _clamp(n_cb, -3.0, 3.0)
        factors["news_geo_tariffs"] = _clamp(n_geo, -2.5, 2.5)
        factors["news_macro_data"] = _clamp(n_mac, -2.5, 2.5)
        factors["news_net_flow"] = _clamp(n_vol, -2.0, 2.0)

        # 5. Positioning, REER & Policy Statement (5)
        cot = prof.get("cot") or {}
        net_cot = cot.get("netContracts")
        lc = float(cot.get("longContracts") or 0.0)
        sc = float(cot.get("shortContracts") or 0.0)
        factors["cot_sign"] = 2.8 if (isinstance(net_cot, (int, float)) and net_cot > 0) else -2.8 if (isinstance(net_cot, (int, float)) and net_cot < 0) else 0.0
        factors["cot_imbalance_ratio"] = _clamp(((lc - sc) / max(1.0, lc + sc)) * 4.5, -2.5, 2.5)
        reer_val = str(prof.get("reerValuation") or "FAIR VALUE").upper()
        factors["reer_valuation_tilt"] = -1.6 if reer_val == "OVERVALUED" else 1.6 if reer_val == "UNDERVALUED" else 0.0
        factors["reer_deviation_stretch"] = _clamp(-float(prof.get("reerDeviationPct") or 0.0) * 0.14, -2.0, 2.0)
        factors["policy_statement_hawk_dove"] = _clamp(float(((prof.get("hawkDove") or {}).get("score")) or 0.0) * 0.45, -4.0, 4.0)

        # 6. Risk Regime & Correlations (7)
        corrs = prof.get("correlations") or {}
        c_wti, c_gold, c_sp, c_vix = float(corrs.get("wti") or 0.0), float(corrs.get("gold") or 0.0), float(corrs.get("sp500") or 0.0), float(corrs.get("vix") or 0.0)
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


def _call_gemini_compact(prompt: str, api_key: str, model: str) -> dict[str, Any]:
    """Call Gemini REST API and return parsed JSON."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(model)}:generateContent?key={urllib.parse.quote(api_key)}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 8192,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    raw = data["candidates"][0]["content"]["parts"][0]["text"].strip()
    cleaned = re.sub(r"^`{3}(?:json)?\s*|\s*`{3}$", "", raw, flags=re.IGNORECASE | re.DOTALL).strip()
    return json.loads(cleaned)


def _hours_since(iso_ts: str) -> float:
    s = str(iso_ts or "").strip()
    if not s:
        return 9999.0
    try:
        dt_val = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt_val.tzinfo is None:
            dt_val = dt_val.replace(tzinfo=dt.timezone.utc)
        return max(0.0, (dt.datetime.now(dt.timezone.utc) - dt_val).total_seconds() / 3600.0)
    except Exception:
        return 9999.0


def _refresh_regime_narrative(cross_asset: dict[str, Any], stories: list[dict[str, Any]], api_key: str, model: str) -> None:
    regime = cross_asset.get("regime", "RISK-OFF")
    vix = cross_asset.get("vix", 20.0)
    hy = cross_asset.get("hySpreadBps", 340.0)
    wti = cross_asset.get("wtiOil", 75.0)
    gold = cross_asset.get("goldSpot", 2650.0)
    geo_heads = [s["title"] for s in stories if s.get("category") in ("GEOPOLITICS", "TRADE / TARIFFS", "COMMODITIES")][:8]

    fallback = (
        f"Global cross-asset conditions are currently anchored in a {regime} regime with CBOE VIX at {vix}, "
        f"US high-yield credit spreads near {hy} bps, WTI crude oil trading around ${wti}/bbl, and spot gold at ${gold}/oz. "
        f"Institutional FX desks are balancing elevated geopolitical risk premiums, tariff rhetoric, sovereign debt supply, "
        f"and shifting central bank reaction functions across the G8 complex.\n\n"
        f"Volatility term structure and credit pricing remain the primary transmission valves for currency flows. "
        f"When equity volatility rises or credit spreads widen, funding and high-beta currencies face systematic deleveraging "
        f"as carry trades unwind into safe-haven liquidity pools such as USD and CHF. Conversely, any sustained compression in "
        f"VIX alongside steady growth data restores appetite for higher-yielding pro-cyclical exposures.\n\n"
        f"Energy and commodity dynamics continue to diverge across net importers and net exporters. Elevated crude oil prices "
        f"act as an implicit terms-of-trade tax on EUR and JPY while providing relative support to CAD, whereas persistent gold "
        f"demand reflects ongoing central bank reserve diversification and geopolitical hedging.\n\n"
        f"Key active headlines shaping the tape include: " + ("; ".join(geo_heads) if geo_heads else "ongoing central bank repricing and sovereign yield volatility") + "."
    )
    cross_asset["regimeSummary"] = f"{regime} regime driven by VIX {vix}, HY {hy} bps, WTI ${wti}, Gold ${gold}."
    prev_narrative = str(cross_asset.get("regimeNarrative") or "")
    if not prev_narrative or len(prev_narrative) < 300:
        cross_asset["regimeNarrative"] = fallback

    if not api_key or os.getenv("SKIP_AI", "1") == "1":
        return

    # Cooldown 12h pentru regimeNarrative (păstrează textul AI existent)
    age_h = _hours_since(str(cross_asset.get("_regimeAiUpdatedAt") or ""))
    if age_h < AI_COOLDOWN_HOURS and len(prev_narrative) > 500:
        print(f"[SKIP] regimeNarrative AI cooldown active ({age_h:.1f}h / {AI_COOLDOWN_HOURS}h) — 0 € cost.")
        return

    try:
        prompt = (
            f"Write a JSON object with key 'regimeNarrative' (650-950 words, 6 paragraphs separated by \\n\\n) explaining why global markets are in {regime} "
            f"(VIX={vix}, HY={hy}bps, WTI=${wti}, Gold=${gold}). Include wars, geopolitics, tariffs, debt, liquidity, commodities and FX playbook. "
            f"Recent headlines: {geo_heads}. Output strictly JSON."
        )
        res = _call_gemini_compact(prompt, api_key, model)
        if isinstance(res.get("regimeNarrative"), str) and len(res["regimeNarrative"]) > 300:
            cross_asset["regimeNarrative"] = res["regimeNarrative"]
            cross_asset["_regimeAiUpdatedAt"] = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
    except Exception as exc:
        print(f"[WARN] Gemini regimeNarrative failed: {exc}")


def _refresh_single_ccy_ai(ccy: str, prof: dict[str, Any], stories: list[dict[str, Any]], api_key: str, model: str) -> dict[str, Any]:
    if not api_key or os.getenv("SKIP_AI", "1") == "1":
        return prof
    ccy_heads = [s["title"] for s in stories if s.get("currency") == ccy][:8]
    latest_head = ccy_heads[0] if ccy_heads else ""

    # Cooldown 12h per valută: NU mai plătești din oră în oră chiar dacă apar știri noi
    age_h = _hours_since(str(prof.get("dossierUpdatedAt") or ""))
    has_long_text = len(str(prof.get("thesisSummary") or "")) >= 2200
    if has_long_text and age_h < AI_COOLDOWN_HOURS:
        print(f"[SKIP] {ccy} AI cooldown active ({age_h:.1f}h / {AI_COOLDOWN_HOURS}h) — 0 € cost.")
        return prof
    if has_long_text and prof.get("_lastAiHeadline") == latest_head:
        return prof

    context = (
        f"Currency={ccy} ({prof.get('cb')}), Score={prof.get('score')}/100, Bias={prof.get('bias')}, "
        f"Stance={prof.get('stance')}, Policy={prof.get('policy')}%, 10Y={prof.get('y10')}%, "
        f"Real10Y={prof.get('real10y')}%, CPI={prof.get('cpi')}%, Unemp={prof.get('unemp')}%, "
        f"REER={prof.get('reerValuation')} ({prof.get('reerDeviationPct')}%), "
        f"NextMeeting={prof.get('nextMeeting')}, COT={prof.get('cot')}, Correlations={prof.get('correlations')}. "
        f"Recent Tier-1 headlines: {ccy_heads}."
    )

    try:
        # Apel 1: Narativ & Policy Statement (~1.800–2.200 cuvinte)
        p1 = (
            f"You are a Managing Director of G10 FX Macro Strategy at a Tier-1 investment bank. Write an exhaustive institutional dossier for {ccy}. "
            f"Context: {context}\n"
            f"Return STRICT JSON (no markdown fences) with these exact keys:\n"
            f"- thesisHeadline: 1 sharp institutional headline sentence.\n"
            f"- thesisSummary: 6-7 rich paragraphs separated by \\n\\n (1,000-1,250 words total) covering monetary policy, yield curve, inflation, labor, growth, geopolitics, tariffs, and FX flows.\n"
            f"- theRead: 3-4 rich paragraphs separated by \\n\\n (500-650 words total) deconstructing the latest central bank policy statement, forward guidance tone, and hidden hawk/dove signals.\n"
            f"- whatChanged: 6-8 detailed sentences explaining the latest macro/policy shift.\n"
            f"- rateTriggerGuidance: 6-8 sentences with explicit quantitative thresholds for HIKE / HOLD / CUT.\n"
            f"- committeeDynamics: 5-7 sentences detailing hawks vs doves inside the {prof.get('cb')} committee.\n"
            f"- voteSplit: short string (e.g., '11-1 Hold' or '5-4 Cut').\n"
            f"- reerValuation: 'OVERVALUED' | 'FAIR VALUE' | 'UNDERVALUED'.\n"
            f"- reerDeviationPct: number.\n"
            f"- views: object with keys 'inflation', 'growth', 'labour', 'risk' (each 6-7 detailed sentences)."
        )

        # Apel 2: Tactic, Drivers & Risk (~1.300–1.800 cuvinte)
        p2 = (
            f"You are a Managing Director of G10 FX Macro Strategy writing the tactical playbook for {ccy}. "
            f"Context: {context}\n"
            f"Return STRICT JSON (no markdown fences) with these exact keys:\n"
            f"- mostImportantDrivers: array of 8 detailed bullet strings.\n"
            f"- reasons: array of 12 detailed multi-sentence BULLISH bullet strings.\n"
            f"- bearishReasons: array of 8 detailed multi-sentence BEARISH bullet strings.\n"
            f"- convictionNote: object with keys 'level' ('HIGH'|'MEDIUM'|'LOW'), 'persistencePct' (int 10-95), 'horizon' (string), 'sizingNote' (4-5 sentences), 'refuteTrigger' (4-5 sentences).\n"
            f"- flipRisk: 6-7 sentences describing exact macro/geopolitical events that would flip the {ccy} bias.\n"
            f"- hawkDoveScore: number between -10 (max dovish) and +10 (max hawkish).\n"
            f"- hawkDoveRationale: 8-10 sentences justifying the hawk/dove score from statement language and macro data.\n"
            f"- readabilityBrief: object with keys 'whatCentralBankIsDoing', 'whyItMovesCurrency', 'howDesksTradeIt' (each 6-7 sentences)."
        )

        r1 = _call_gemini_compact(p1, api_key, model)
        r2 = _call_gemini_compact(p2, api_key, model)

        for res in (r1, r2):
            if isinstance(res, dict):
                prof.update({k: v for k, v in res.items() if v is not None and v != ""})

        if "hawkDoveScore" in prof:
            prof["hawkDove"] = {
                **(prof.get("hawkDove") or {}),
                "score": prof["hawkDoveScore"],
                "rationale": prof.get("hawkDoveRationale", ""),
            }

        prof["_lastAiHeadline"] = latest_head
        prof["dossierUpdatedAt"] = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
    except Exception as exc:
        print(f"[WARN] Gemini AI failed for {ccy}: {exc}")
    return prof


def main() -> None:
    existing = _load_existing_feed()
    existing_profiles = existing.get("profiles") if isinstance(existing.get("profiles"), dict) else {}
    fx_rates = fetch_fx_rates(existing.get("fxRates"))
    cross_asset = fetch_fred_cross_asset(existing.get("crossAsset"))
    live_macro = fetch_fred_g8_macro(existing_profiles)
    live_cot = fetch_cftc_legacy_cot({
        c: (existing_profiles.get(c).get("cot") if isinstance(existing_profiles.get(c), dict) else None) or {}
        for c in G8
    })
    live_correlations = fetch_live_correlations()
    cal = fetch_economic_calendar_90d(existing.get("economicCalendar"))
    live_policies, next_meetings = extract_live_policies_and_meetings(cal.get("events") or [])
    stories = fetch_central_bank_rss_updates(existing.get("stories"))

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip() or "gemini-2.0-flash"

    _refresh_regime_narrative(cross_asset, stories, api_key, model)

    profiles = recalculate_dynamic_g8_profiles(
        prev_profiles=existing.get("profiles") or {},
        live_policies=live_policies,
        live_cot=live_cot,
        live_macro=live_macro,
        live_correlations=live_correlations,
        next_meetings=next_meetings,
        cross_asset=cross_asset,
        scorecards=cal.get("scorecards") or {},
        stories=stories,
    )

    if api_key and os.getenv("SKIP_AI", "1") != "1":
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            futs = {ex.submit(_refresh_single_ccy_ai, ccy, profiles[ccy], stories, api_key, model): ccy for ccy in G8}
            for fut in concurrent.futures.as_completed(futs):
                ccy = futs[fut]
                profiles[ccy] = fut.result()

    feed = {
        "updatedAt": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "fxRates": fx_rates,
        "crossAsset": cross_asset,
        "profiles": profiles,
        "economicCalendar": cal,
        "stories": stories,
    }
    FEED_PATH.write_text(json.dumps(feed, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] Saved feed.json successfully ({len(stories)} stories, {len(fx_rates)} FX pairs).")


if __name__ == "__main__":
    main()
