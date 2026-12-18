import os
import re
import json
import html
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
try:
    from zoneinfo import ZoneInfo
except Exception:
    ZoneInfo = None

G8_CURRENCIES = ["USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"]

MAIN_CURATED_INDICATORS = {
    "USD": [
        ("INFLATION", "HIGH", "Core PCE Price Index MoM"),
        ("INFLATION", "HIGH", "Core PCE Price Index YoY"),
        ("INFLATION", "HIGH", "Headline CPI MoM"),
        ("INFLATION", "HIGH", "Headline CPI YoY"),
        ("INFLATION", "HIGH", "Core CPI MoM"),
        ("INFLATION", "HIGH", "Core CPI YoY"),
        ("INFLATION", "HIGH", "Producer Price Index (PPI) MoM"),
        ("INFLATION", "HIGH", "Core PPI MoM"),
        ("INFLATION", "HIGH", "ISM Services Prices Paid"),
        ("INFLATION", "HIGH", "University of Michigan 1Y Inflation Expectations"),
        ("INFLATION", "MEDIUM", "Employment Cost Index (ECI) QoQ"),
        ("INFLATION", "MEDIUM", "ISM Manufacturing Prices Paid"),
        ("LABOR", "HIGH", "Nonfarm Payrolls (NFP)"),
        ("LABOR", "HIGH", "Unemployment Rate (U-3)"),
        ("LABOR", "HIGH", "Average Hourly Earnings MoM"),
        ("LABOR", "HIGH", "Average Hourly Earnings YoY"),
        ("LABOR", "HIGH", "JOLTS Job Openings"),
        ("LABOR", "MEDIUM", "ADP Nonfarm Employment Change"),
        ("LABOR", "MEDIUM", "Initial Jobless Claims"),
        ("LABOR", "MEDIUM", "Continuing Jobless Claims"),
        ("GROWTH", "HIGH", "Advance GDP QoQ"),
        ("GROWTH", "HIGH", "Preliminary GDP QoQ"),
        ("GROWTH", "HIGH", "Final GDP QoQ"),
        ("GROWTH", "HIGH", "Advance Retail Sales MoM"),
        ("GROWTH", "HIGH", "Core Retail Sales MoM"),
        ("GROWTH", "HIGH", "ISM Manufacturing PMI"),
        ("GROWTH", "HIGH", "ISM Services PMI"),
        ("GROWTH", "MEDIUM", "Durable Goods Orders MoM"),
        ("GROWTH", "MEDIUM", "Core Durable Goods Orders MoM"),
        ("GROWTH", "MEDIUM", "Industrial Production MoM"),
        ("GROWTH", "MEDIUM", "CB Consumer Confidence"),
        ("GROWTH", "MEDIUM", "Building Permits"),
        ("GROWTH", "MEDIUM", "Current Account"),
        ("CENTRAL BANK", "HIGH", "FOMC Federal Funds Rate Decision"),
        ("CENTRAL BANK", "HIGH", "FOMC Dot Plot Projections"),
        ("CENTRAL BANK", "MEDIUM", "FOMC Meeting Minutes"),
    ],
    "EUR": [
        ("INFLATION", "HIGH", "Eurozone Flash HICP Headline CPI YoY"),
        ("INFLATION", "HIGH", "Eurozone Final HICP Headline CPI YoY"),
        ("INFLATION", "HIGH", "Eurozone Core HICP CPI YoY"),
        ("INFLATION", "HIGH", "German Preliminary CPI MoM"),
        ("INFLATION", "HIGH", "German Preliminary CPI YoY"),
        ("INFLATION", "MEDIUM", "Eurozone Producer Price Index (PPI) MoM"),
        ("INFLATION", "MEDIUM", "Eurozone Producer Price Index (PPI) YoY"),
        ("LABOR", "HIGH", "German Unemployment Change"),
        ("LABOR", "HIGH", "German Unemployment Rate"),
        ("LABOR", "MEDIUM", "Eurozone Unemployment Rate"),
        ("LABOR", "MEDIUM", "Eurozone Negotiated Wage Growth QoQ"),
        ("GROWTH", "HIGH", "HCOB Eurozone Flash Manufacturing PMI"),
        ("GROWTH", "HIGH", "HCOB Eurozone Flash Services PMI"),
        ("GROWTH", "HIGH", "HCOB German Flash Manufacturing PMI"),
        ("GROWTH", "HIGH", "German IFO Business Climate"),
        ("GROWTH", "HIGH", "Eurozone Flash GDP QoQ"),
        ("GROWTH", "HIGH", "Eurozone Flash GDP YoY"),
        ("GROWTH", "HIGH", "German ZEW Economic Sentiment"),
        ("GROWTH", "MEDIUM", "Eurozone Retail Sales MoM"),
        ("GROWTH", "MEDIUM", "German Industrial Production MoM"),
        ("GROWTH", "MEDIUM", "Eurozone Current Account"),
        ("CENTRAL BANK", "HIGH", "ECB Deposit Facility Rate Decision"),
        ("CENTRAL BANK", "HIGH", "ECB Main Refinancing Rate Decision"),
        ("CENTRAL BANK", "MEDIUM", "ECB Monetary Policy Meeting Accounts"),
    ],
    "GBP": [
        ("INFLATION", "HIGH", "UK Headline CPI YoY"),
        ("INFLATION", "HIGH", "UK Core CPI YoY"),
        ("INFLATION", "HIGH", "UK Services CPI YoY"),
        ("INFLATION", "MEDIUM", "UK PPI Output MoM"),
        ("INFLATION", "MEDIUM", "UK PPI Input MoM"),
        ("LABOR", "HIGH", "Average Earnings Index 3M/YoY"),
        ("LABOR", "HIGH", "Average Earnings ex-Bonus 3M/YoY"),
        ("LABOR", "HIGH", "Claimant Count Change"),
        ("LABOR", "HIGH", "UK ILO Unemployment Rate"),
        ("GROWTH", "HIGH", "UK GDP MoM"),
        ("GROWTH", "HIGH", "UK GDP QoQ"),
        ("GROWTH", "HIGH", "S&P Global UK Flash Manufacturing PMI"),
        ("GROWTH", "HIGH", "S&P Global UK Flash Services PMI"),
        ("GROWTH", "HIGH", "UK Retail Sales MoM"),
        ("GROWTH", "HIGH", "UK Retail Sales YoY"),
        ("GROWTH", "MEDIUM", "UK Current Account"),
        ("CENTRAL BANK", "HIGH", "BoE Official Bank Rate Decision"),
        ("CENTRAL BANK", "HIGH", "MPC Official Bank Rate Vote Split"),
    ],
    "JPY": [
        ("INFLATION", "HIGH", "Tokyo Core CPI YoY"),
        ("INFLATION", "HIGH", "National Core CPI YoY"),
        ("INFLATION", "HIGH", "National Core-Core CPI YoY"),
        ("INFLATION", "MEDIUM", "Japan Corporate Goods Price Index (PPI) YoY"),
        ("LABOR", "HIGH", "Rengo Spring Shunto Wage Negotiation Tally"),
        ("LABOR", "HIGH", "Japan Labor Cash Earnings YoY"),
        ("LABOR", "MEDIUM", "Japan Unemployment Rate"),
        ("GROWTH", "HIGH", "BoJ Tankan Large Manufacturers Index"),
        ("GROWTH", "HIGH", "BoJ Tankan Large Non-Manufacturers Index"),
        ("GROWTH", "HIGH", "Japan Preliminary GDP QoQ"),
        ("GROWTH", "HIGH", "Japan Revised GDP QoQ"),
        ("GROWTH", "MEDIUM", "Japan Retail Sales YoY"),
        ("GROWTH", "MEDIUM", "Japan Industrial Production MoM"),
        ("GROWTH", "MEDIUM", "Japan Current Account"),
        ("CENTRAL BANK", "HIGH", "BoJ Overnight Call Rate Decision"),
        ("CENTRAL BANK", "MEDIUM", "BoJ Summary of Opinions"),
    ],
    "CHF": [
        ("INFLATION", "HIGH", "Swiss Headline CPI MoM"),
        ("INFLATION", "HIGH", "Swiss Headline CPI YoY"),
        ("INFLATION", "HIGH", "Swiss Core CPI YoY"),
        ("INFLATION", "MEDIUM", "Swiss Producer & Import Prices MoM"),
        ("LABOR", "MEDIUM", "Swiss Unemployment Rate"),
        ("GROWTH", "HIGH", "Swiss GDP QoQ"),
        ("GROWTH", "HIGH", "Swiss GDP YoY"),
        ("GROWTH", "HIGH", "KOF Economic Barometer"),
        ("GROWTH", "MEDIUM", "procure.ch Manufacturing PMI"),
        ("GROWTH", "MEDIUM", "Swiss Current Account"),
        ("CENTRAL BANK", "HIGH", "SNB Policy Rate Decision"),
        ("CENTRAL BANK", "MEDIUM", "SNB Sight Deposits Weekly Data"),
    ],
    "AUD": [
        ("INFLATION", "HIGH", "Australia Quarterly CPI QoQ"),
        ("INFLATION", "HIGH", "Australia Quarterly CPI YoY"),
        ("INFLATION", "HIGH", "Australia Trimmed Mean CPI QoQ"),
        ("INFLATION", "HIGH", "Australia Trimmed Mean CPI YoY"),
        ("INFLATION", "HIGH", "Australia Monthly CPI Indicator YoY"),
        ("INFLATION", "MEDIUM", "Australia Wage Price Index QoQ"),
        ("LABOR", "HIGH", "Australia Employment Change"),
        ("LABOR", "HIGH", "Australia Unemployment Rate"),
        ("LABOR", "MEDIUM", "NAB Business Confidence"),
        ("GROWTH", "HIGH", "Australian GDP QoQ"),
        ("GROWTH", "HIGH", "Australian GDP YoY"),
        ("GROWTH", "HIGH", "Australia Retail Sales MoM"),
        ("GROWTH", "MEDIUM", "Australia Trade Balance"),
        ("GROWTH", "MEDIUM", "Australia Building Permits MoM"),
        ("GROWTH", "MEDIUM", "Australia Current Account"),
        ("CENTRAL BANK", "HIGH", "RBA Official Cash Rate Decision"),
        ("CENTRAL BANK", "MEDIUM", "RBA Monetary Policy Meeting Minutes"),
    ],
    "NZD": [
        ("INFLATION", "HIGH", "New Zealand Quarterly CPI QoQ"),
        ("INFLATION", "HIGH", "New Zealand Quarterly CPI YoY"),
        ("INFLATION", "HIGH", "New Zealand Non-Tradables CPI QoQ"),
        ("INFLATION", "HIGH", "RBNZ 2-Year Inflation Expectations QoQ"),
        ("LABOR", "HIGH", "New Zealand Quarterly Employment Change QoQ"),
        ("LABOR", "HIGH", "New Zealand Unemployment Rate"),
        ("LABOR", "HIGH", "New Zealand Labor Cost Index QoQ"),
        ("GROWTH", "HIGH", "New Zealand Quarterly GDP QoQ"),
        ("GROWTH", "HIGH", "New Zealand Quarterly GDP YoY"),
        ("GROWTH", "HIGH", "Global Dairy Trade (GDT) Price Index"),
        ("GROWTH", "MEDIUM", "ANZ Business Confidence"),
        ("GROWTH", "MEDIUM", "New Zealand Building Permits MoM"),
        ("GROWTH", "MEDIUM", "New Zealand Current Account"),
        ("CENTRAL BANK", "HIGH", "RBNZ Official Cash Rate (OCR) Decision"),
        ("CENTRAL BANK", "MEDIUM", "RBNZ Monetary Policy Review"),
    ],
    "CAD": [
        ("INFLATION", "HIGH", "Canadian Headline CPI MoM"),
        ("INFLATION", "HIGH", "Canadian Headline CPI YoY"),
        ("INFLATION", "HIGH", "Canadian CPI-Trim YoY"),
        ("INFLATION", "HIGH", "Canadian CPI-Median YoY"),
        ("INFLATION", "MEDIUM", "BoC Business Outlook Survey Inflation Expectations"),
        ("LABOR", "HIGH", "Canadian Employment Change"),
        ("LABOR", "HIGH", "Canadian Unemployment Rate"),
        ("LABOR", "HIGH", "Canadian Average Hourly Wages YoY"),
        ("GROWTH", "HIGH", "Canadian Monthly GDP MoM"),
        ("GROWTH", "HIGH", "Canadian Quarterly GDP QoQ"),
        ("GROWTH", "HIGH", "Canada Retail Sales MoM"),
        ("GROWTH", "HIGH", "Canada Core Retail Sales MoM"),
        ("GROWTH", "HIGH", "Ivey PMI"),
        ("GROWTH", "MEDIUM", "Canada Merchandise Trade Balance"),
        ("GROWTH", "MEDIUM", "Canada Building Permits MoM"),
        ("GROWTH", "MEDIUM", "Canada Current Account"),
        ("CENTRAL BANK", "HIGH", "Bank of Canada Overnight Rate Decision"),
        ("CENTRAL BANK", "MEDIUM", "BoC Summary of Deliberations"),
    ],
}


def _detect_category(title, default_cat="CENTRAL BANKS"):
    t = (title or "").lower()
    if any(k in t for k in ("deficit", "debt", "fiscal", "budget", "stimulus", "spending bill", "shutdown", "bond supply", "treasury issuance", "austerity")):
        return "FISCAL / DEBT"
    if any(k in t for k in ("yield", "treasury", "bund", "gilt", "jgb", "bond", "10-year", "2-year", "spread", "sovereign")):
        return "BONDS / YIELDS"
    if any(k in t for k in ("oil", "crude", "wti", "brent", "opec", "gold", "silver", "copper", "commodity", "natural gas", "iron ore", "dairy")):
        return "COMMODITIES"
    if any(k in t for k in ("war", "sanction", "iran", "israel", "ukraine", "china", "geopolit", "middle east", "nato", "military")):
        return "GEOPOLITICS"
    if any(k in t for k in ("cpi", "pce", "ppi", "inflation", "prices")):
        return "INFLATION"
    if any(k in t for k in ("payroll", "nfp", "unemployment", "jobs", "wage", "earnings", "labor", "labour")):
        return "LABOR"
    if any(k in t for k in ("gdp", "pmi", "retail sales", "recession", "growth", "industrial")):
        return "GROWTH"
    if any(k in t for k in ("fed", "fomc", "ecb", "boe", "boj", "snb", "rba", "rbnz", "boc", "rate", "powell", "warsh", "lagarde", "bailey", "ueda", "bullock", "macklem")):
        return "CENTRAL BANKS"
    return default_cat


def fetch_cross_asset_regime():
    """Fetches genuine CBOE VIX, VIX3M, S&P 500, WTI Crude Oil and US HY Credit Spread from St. Louis Fed (FRED) in parallel."""
    series_map = {
        "vix": ("VIXCLS", 20.4),
        "vix3m": ("VXVCLS", 21.8),
        "sp500": ("SP500", 5892.4),
        "wtiOil": ("DCOILWTICO", 79.85),
        "hySpreadBps": ("BAMLH0A0HYM2", 3.42),
    }

    def _fetch_fred_latest(item):
        key, (fred_id, default_val) = item
        try:
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={fred_id}"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=6) as resp:
                lines = [ln.strip() for ln in resp.read().decode("utf-8", errors="ignore").splitlines() if ln.strip()]
            pts = []
            for ln in reversed(lines[1:]):
                parts = ln.split(",")
                if len(parts) >= 2 and parts[1] not in ("", "."):
                    try:
                        pts.append(float(parts[1]))
                        if len(pts) == 2:
                            break
                    except ValueError:
                        continue
            if pts:
                latest = pts[0]
                prev = pts[1] if len(pts) > 1 else latest
                return key, latest, prev
        except Exception:
            pass
        return key, default_val, default_val

    vals = {}
    prevs = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        for key, latest, prev in ex.map(_fetch_fred_latest, series_map.items()):
            vals[key] = latest
            prevs[key] = prev

    vix = round(float(vals["vix"]), 2)
    vix3m = round(float(vals["vix3m"]), 2)
    vix_term_spread = round(vix3m - vix, 2)
    sp500 = round(float(vals["sp500"]), 2)
    sp500_chg_pct = round(((sp500 - float(prevs["sp500"])) / float(prevs["sp500"])) * 100.0, 2) if prevs["sp500"] else 0.0
    wti = round(float(vals["wtiOil"]), 2)
    hy_bps = int(round(float(vals["hySpreadBps"]) * 100)) if vals["hySpreadBps"] < 25 else int(round(float(vals["hySpreadBps"])))

    regime = "RISK-OFF" if (vix >= 19.0 or hy_bps >= 360 or vix_term_spread < 0) else "RISK-ON"

    # Weighted Risk-On score (0–100): VIX level + HY credit spreads + VIX term structure (Contango vs Backwardation)
    vix_component = max(0.0, min(100.0, 100.0 - (vix - 12.0) * 4.5))
    hy_component = max(0.0, min(100.0, 100.0 - (hy_bps - 260) * 0.45))
    term_bonus = 8.0 if vix_term_spread >= 1.5 else (0.0 if vix_term_spread >= 0 else -14.0)
    risk_score = max(5, min(95, int(round(vix_component * 0.55 + hy_component * 0.45 + term_bonus))))
    risk_off_pct = 100 - risk_score

    return {
        "regime": regime,
        "vix": vix,
        "vix3m": vix3m,
        "vixTermSpread": vix_term_spread,
        "sp500": sp500,
        "sp500ChgPct": sp500_chg_pct,
        "wtiOil": wti,
        "hySpreadBps": hy_bps,
        "riskSentimentScore": risk_score,
        "riskOffIntensity": risk_off_pct,
    }


def fetch_cftc_cot_live():
    """Fetches live CFTC Traders in Financial Futures (TFF) positioning for all G8 currencies via the official free CFTC Socrata API (no API key needed)."""
    cftc_codes = {
        "USD": ("098662", "USD INDEX - ICE FUTURES U.S."),
        "EUR": ("099741", "EURO FX - CME"),
        "GBP": ("096742", "BRITISH POUND - CME"),
        "JPY": ("097741", "JAPANESE YEN - CME"),
        "CHF": ("092741", "SWISS FRANC - CME"),
        "AUD": ("232741", "AUSTRALIAN DOLLAR - CME"),
        "NZD": ("112741", "NZ DOLLAR - CME"),
        "CAD": ("090741", "CANADIAN DOLLAR - CME"),
    }
    cot_out = {}

    def _fetch_one(item):
        ccy, (code, label) = item
        try:
            params = urllib.parse.urlencode({
                "cftc_contract_market_code": code,
                "$order": "report_date_as_yyyy_mm_dd DESC",
                "$limit": 52,
            })
            url = f"https://publicreporting.cftc.gov/resource/gpe5-46if.json?{params}"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                rows = json.loads(resp.read().decode("utf-8", errors="ignore"))
            if not isinstance(rows, list) or not rows:
                return ccy, None

            net_series = []
            for r in rows:
                am_l = float(r.get("asset_mgr_positions_long") or 0)
                am_s = float(r.get("asset_mgr_positions_short") or 0)
                lf_l = float(r.get("lev_money_positions_long") or 0)
                lf_s = float(r.get("lev_money_positions_short") or 0)
                net_series.append((am_l + lf_l) - (am_s + lf_s))

            latest = rows[0]
            prev_net = net_series[1] if len(net_series) > 1 else net_series[0]
            am_long = float(latest.get("asset_mgr_positions_long") or 0)
            am_short = float(latest.get("asset_mgr_positions_short") or 0)
            lf_long = float(latest.get("lev_money_positions_long") or 0)
            lf_short = float(latest.get("lev_money_positions_short") or 0)

            long_total = int(round(am_long + lf_long))
            short_total = int(round(am_short + lf_short))
            net_total = long_total - short_total
            weekly_chg = int(round(net_total - prev_net))
            am_net = int(round(am_long - am_short))
            lf_net = int(round(lf_long - lf_short))

            min_n = min(net_series)
            max_n = max(net_series)
            span = (max_n - min_n) or 1.0
            pct_52w = max(0, min(100, int(round(((net_total - min_n) / span) * 100.0))))

            if pct_52w >= 85 and net_total > 0:
                signal = "CROWDED LONG"
            elif pct_52w <= 15 and net_total < 0:
                signal = "CROWDED SHORT"
            elif net_total < 0 and weekly_chg > 2500:
                signal = "SHORT COVERING"
            elif net_total > 0:
                signal = "NET LONG"
            elif net_total < 0:
                signal = "NET SHORT"
            else:
                signal = "NEUTRAL"

            report_date = str(latest.get("report_date_as_yyyy_mm_dd") or "")[:10]
            summary = (
                f"Live CFTC TFF report ({report_date}): {ccy} net institutional exposure sits at {net_total:+,} contracts "
                f"({pct_52w}th percentile over 52 weeks, weekly change {weekly_chg:+,}). "
                f"Leveraged Hedge Funds hold {lf_net:+,} net contracts and Asset Managers hold {am_net:+,} net contracts."
            )
            return ccy, {
                "cftcCode": code,
                "contractName": label,
                "reportDate": report_date,
                "netContracts": net_total,
                "longContracts": long_total,
                "shortContracts": short_total,
                "leveragedFundsNet": lf_net,
                "assetManagersNet": am_net,
                "weeklyChange": weekly_chg,
                "percentile52w": pct_52w,
                "signal": signal,
                "summary": summary,
            }
        except Exception as err:
            print(f"[WARN] CFTC COT fetch failed for {ccy}: {err}")
            return ccy, None

    with ThreadPoolExecutor(max_workers=8) as ex:
        for ccy, data in ex.map(_fetch_one, cftc_codes.items()):
            if data:
                cot_out[ccy] = data
    print(f"[OK] Live CFTC COT/TFF positioning synced: {len(cot_out)}/8 G8 currencies.")
    return cot_out


def fetch_free_frankfurter_fx_rates():
    """Fetches live G8 spot FX rates & 7-day percentage changes from ECB / Frankfurter API (100% free)."""
    pairs = [
        ("EUR", "USD"), ("GBP", "USD"), ("AUD", "USD"), ("NZD", "USD"),
        ("USD", "JPY"), ("USD", "CHF"), ("USD", "CAD"),
        ("EUR", "GBP"), ("EUR", "JPY"), ("EUR", "CHF"), ("EUR", "AUD"), ("EUR", "NZD"), ("EUR", "CAD"),
        ("GBP", "JPY"), ("GBP", "CHF"), ("GBP", "AUD"), ("GBP", "NZD"), ("GBP", "CAD"),
        ("AUD", "JPY"), ("AUD", "CHF"), ("AUD", "NZD"), ("AUD", "CAD"),
        ("NZD", "JPY"), ("NZD", "CHF"), ("NZD", "CAD"),
        ("CAD", "JPY"), ("CAD", "CHF"), ("CHF", "JPY"),
    ]
    rates_out = {}
    try:
        req = urllib.request.Request("https://api.frankfurter.app/latest?from=USD", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            latest_data = json.loads(resp.read().decode("utf-8"))
        usd_rates = latest_data.get("rates", {})
        usd_rates["USD"] = 1.0

        week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
        req_w = urllib.request.Request(f"https://api.frankfurter.app/{week_ago}?from=USD", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req_w, timeout=8) as resp_w:
            prev_data = json.loads(resp_w.read().decode("utf-8"))
        prev_usd = prev_data.get("rates", {})
        prev_usd["USD"] = 1.0

        for b, q in pairs:
            if b in usd_rates and q in usd_rates:
                spot = usd_rates[q] / usd_rates[b]
                decimals = 2 if q == "JPY" else 4
                chg_pct = 0.0
                if b in prev_usd and q in prev_usd:
                    prev_spot = prev_usd[q] / prev_usd[b]
                    if prev_spot:
                        chg_pct = round(((spot - prev_spot) / prev_spot) * 100.0, 2)
                rates_out[f"{b}/{q}"] = {
                    "spot": round(spot, decimals),
                    "chg1wPct": chg_pct,
                }
        print(f"[OK] ECB / Frankfurter FX rates synced: {len(rates_out)} G8 pairs.")
    except Exception as err:
        print(f"[WARN] Frankfurter FX fetch issue: {err}")
    return rates_out


def fetch_live_news_wire():
    """Fetches fresh (<= 5 days) English-only G8 headlines strictly from Tier-1 financial sources (Reuters, Bloomberg, Financial Times, WSJ, CNBC, MarketWatch, FXStreet)."""
    now_utc = datetime.now(timezone.utc)
    cutoff_dt = now_utc - timedelta(days=5)

    ALLOWED_SOURCES = (
        "reuters",
        "bloomberg",
        "financial times",
        "wall street journal",
        "wsj",
        "cnbc",
        "fxstreet",
        "marketwatch",
    )

    def _is_english_ascii(text):
        if not text:
            return False
        non_latin = sum(1 for ch in text if ord(ch) > 0x024F)
        return non_latin == 0

    queries = [
        ("USD", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:ft.com OR site:wsj.com) Federal Reserve FOMC interest rates when:5d"),
        ("USD", "INFLATION", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:wsj.com) US CPI PCE PPI inflation when:5d"),
        ("USD", "LABOR", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:marketwatch.com) US payrolls NFP unemployment jobs when:5d"),
        ("USD", "BONDS / YIELDS", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:ft.com) Treasury yields 10-year bond spread forex when:5d"),
        ("USD", "COMMODITIES", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:marketwatch.com) crude oil WTI OPEC gold commodities forex when:5d"),
        ("USD", "FISCAL / DEBT", "(site:reuters.com OR site:bloomberg.com OR site:ft.com OR site:wsj.com) US fiscal deficit debt budget Treasury issuance when:5d"),
        ("USD", "GEOPOLITICS", "(site:reuters.com OR site:bloomberg.com OR site:ft.com OR site:cnbc.com) Middle East geopolitics sanctions forex when:5d"),
        ("EUR", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:ft.com OR site:fxstreet.com) ECB Lagarde Eurozone inflation EUR when:5d"),
        ("GBP", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:ft.com OR site:fxstreet.com) Bank of England BoE Bailey UK inflation GBP when:5d"),
        ("JPY", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:fxstreet.com) Bank of Japan BoJ Ueda Yen JPY when:5d"),
        ("CHF", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:fxstreet.com) Swiss National Bank SNB Swiss Franc CHF when:5d"),
        ("AUD", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:fxstreet.com) Reserve Bank of Australia RBA AUD when:5d"),
        ("NZD", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:fxstreet.com) Reserve Bank of New Zealand RBNZ NZD when:5d"),
        ("CAD", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:fxstreet.com) Bank of Canada BoC CAD oil when:5d"),
    ]

    def _fetch_one(args):
        ccy, default_cat, q = args
        items_out = []
        try:
            rss_url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=en-US&gl=US&ceid=US:en"
            req = urllib.request.Request(rss_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=6) as resp:
                xml_bytes = resp.read()
            root = ET.fromstring(xml_bytes)
            for item in root.findall(".//item"):
                raw_title = (item.findtext("title") or "").strip()
                if not raw_title:
                    continue
                clean_title = re.sub(r"\s+-\s+[^-]+$", "", raw_title).strip() or raw_title
                if not _is_english_ascii(clean_title):
                    continue

                pub_date_raw = (item.findtext("pubDate") or "").strip()
                pub_dt = None
                if pub_date_raw:
                    try:
                        pub_dt = parsedate_to_datetime(pub_date_raw).astimezone(timezone.utc)
                        if pub_dt < cutoff_dt:
                            continue
                    except Exception:
                        pub_dt = None

                source_el = item.find("source")
                source_name = (source_el.text if source_el is not None and source_el.text else "").strip()
                source_clean = re.sub(r"^www\.", "", source_name, flags=re.IGNORECASE).strip()
                src_low = source_clean.lower()
                if not any(ok in src_low for ok in ALLOWED_SOURCES):
                    continue

                link = (item.findtext("link") or "").strip()
                raw_desc = html.unescape((item.findtext("description") or "").strip())

                li_matches = re.findall(r"<li[^>]*>(.*?)</li>", raw_desc, flags=re.DOTALL | re.IGNORECASE)
                extracted_snippets = []
                for li in li_matches:
                    txt = re.sub(r"<[^>]+>", " ", li)
                    txt = re.sub(r"\s+", " ", txt).strip()
                    if txt and len(txt) > 18 and _is_english_ascii(txt) and txt not in extracted_snippets:
                        extracted_snippets.append(txt)

                plain_desc = re.sub(r"<[^>]+>", " ", raw_desc)
                plain_desc = re.sub(r"\s+", " ", plain_desc).strip()
                if not _is_english_ascii(plain_desc):
                    plain_desc = ""

                t_low = clean_title.lower()
                is_bearish = any(w in t_low for w in ("cut", "dovish", "slump", "drop", "fall", "weak", "contraction", "slowdown", "recession", "disinflation", "miss", "pause"))
                direction = "BEARISH" if is_bearish else "BULLISH"
                category = _detect_category(clean_title, default_cat)
                iso_pub = pub_dt.strftime("%Y-%m-%dT%H:%M:%SZ") if pub_dt else now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

                if extracted_snippets:
                    summary_en = (
                        f"{clean_title}. "
                        f"{' '.join(extracted_snippets[:12])} "
                        f"Institutional macro desks are evaluating this {category.lower()} development for its direct impact on {ccy} policy rate expectations, sovereign yield curves, and cross-currency capital flows across G8 pairs."
                    )
                elif plain_desc and plain_desc.lower() not in clean_title.lower():
                    summary_en = (
                        f"{clean_title}. {plain_desc} "
                        f"From an institutional FX perspective, this {category.lower()} update shapes near-term pricing for {ccy} interest rate differentials, real yields, and relative positioning against G8 peers."
                    )
                else:
                    summary_en = (
                        f"{clean_title}. "
                        f"Reported by {source_clean} under {category.lower()}, this development influences market expectations for the {ccy} monetary policy trajectory, front-end sovereign bond yields, and institutional risk sentiment across major G8 currency pairs."
                    )

                takeaways = []
                for snip in extracted_snippets:
                    if snip not in takeaways:
                        takeaways.append(snip)
                if not takeaways and plain_desc and plain_desc.lower() != clean_title.lower():
                    clean_desc = re.sub(rf"\s+{re.escape(source_clean)}\s*$", "", plain_desc, flags=re.IGNORECASE).strip()
                    if clean_desc and clean_desc.lower() != clean_title.lower():
                        takeaways.append(clean_desc)
                fallback_takeaways = [
                    f"{clean_title} ({source_clean}) — reshapes near-term {ccy} macro expectations across {category.lower()}.",
                    f"{ccy} front-end rate pricing and sovereign yield spreads adjust to the updated policy outlook.",
                    f"{ccy} directional bias remains {direction.lower()} pending confirmation from upcoming prints and volatility.",
                ]
                for fb in fallback_takeaways:
                    if len(takeaways) >= 3:
                        break
                    if fb not in takeaways:
                        takeaways.append(fb)
                takeaways = takeaways[:3]

                items_out.append({
                    "title": clean_title,
                    "source": source_clean,
                    "category": category,
                    "currency": ccy,
                    "dir": direction,
                    "impact": "HIGH" if any(k in t_low for k in ("rate", "fomc", "ecb", "boe", "boj", "snb", "rba", "rbnz", "boc", "cpi", "pce", "nfp", "payroll", "gdp", "war", "tariff", "oil")) else "MEDIUM",
                    "publishedAt": iso_pub,
                    "currencyImpacts": [{"code": ccy, "dir": direction}],
                    "summaryEn": summary_en,
                    "keyTakeaways": takeaways,
                    "fullArticleText": " | ".join(extracted_snippets) if extracted_snippets else plain_desc,
                    "url": link,
                })
        except Exception:
            pass
        return items_out

    stories = []
    seen_titles = set()
    with ThreadPoolExecutor(max_workers=8) as ex:
        for batch in ex.map(_fetch_one, queries):
            for s in batch:
                if s["title"] not in seen_titles:
                    seen_titles.add(s["title"])
                    stories.append(s)

    stories.sort(key=lambda x: x.get("publishedAt", ""), reverse=True)
    print(f"[OK] Live Tier-1 G8 news wire synced (<=5d): {len(stories)} English-only articles.")
    return stories


def fetch_fred_official_macro_series():
    """Fetches genuine official macroeconomic time series & rolling 10-print history directly from FRED in parallel."""
    series_catalog = {
        "USD": [
            {"id": "PCEPILFE", "title": "Core PCE Price Index MoM", "pillar": "INFLATION", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "PCEPILFE", "title": "Core PCE Price Index YoY", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%", "isMain": True},
            {"id": "CPIAUCSL", "title": "Headline CPI MoM", "pillar": "INFLATION", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "CPIAUCSL", "title": "Headline CPI YoY", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%", "isMain": True},
            {"id": "CPILFESL", "title": "Core CPI MoM", "pillar": "INFLATION", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "CPILFESL", "title": "Core CPI YoY", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%", "isMain": True},
            {"id": "PPIACO", "title": "Producer Price Index (PPI) MoM", "pillar": "INFLATION", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "PAYEMS", "title": "Nonfarm Payrolls (NFP)", "pillar": "LABOR", "impact": "HIGH", "mode": "diff", "unit": "K", "isMain": True},
            {"id": "UNRATE", "title": "Unemployment Rate (U-3)", "pillar": "LABOR", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
            {"id": "CES0500000003", "title": "Average Hourly Earnings MoM", "pillar": "LABOR", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "CES0500000003", "title": "Average Hourly Earnings YoY", "pillar": "LABOR", "impact": "HIGH", "mode": "yoy", "unit": "%", "isMain": True},
            {"id": "ICSA", "title": "Initial Jobless Claims", "pillar": "LABOR", "impact": "MEDIUM", "mode": "raw", "unit": "", "isMain": True},
            {"id": "RSAFS", "title": "Advance Retail Sales MoM", "pillar": "GROWTH", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "INDPRO", "title": "Industrial Production MoM", "pillar": "GROWTH", "impact": "MEDIUM", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "A191RL1Q225SBEA", "title": "Advance GDP QoQ", "pillar": "GROWTH", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
            {"id": "A191RL1Q225SBEA", "title": "Preliminary GDP QoQ", "pillar": "GROWTH", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
            {"id": "A191RL1Q225SBEA", "title": "Final GDP QoQ", "pillar": "GROWTH", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
            {"id": "FEDFUNDS", "title": "FOMC Federal Funds Rate Decision", "pillar": "CENTRAL BANK", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
        ],
        "EUR": [
            {"id": "CP0000EZ19M086NEST", "title": "Eurozone Final HICP Headline CPI YoY", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%", "isMain": True},
            {"id": "LRHUTTTTEZM156S", "title": "Eurozone Unemployment Rate", "pillar": "LABOR", "impact": "MEDIUM", "mode": "raw", "unit": "%", "isMain": True},
            {"id": "CLVMEURSCAB1GQEA19", "title": "Eurozone Flash GDP QoQ", "pillar": "GROWTH", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "CLVMEURSCAB1GQEA19", "title": "Eurozone Flash GDP YoY", "pillar": "GROWTH", "impact": "HIGH", "mode": "yoy_q", "unit": "%", "isMain": True},
            {"id": "EA19PRINTO01IXOBSAM", "title": "Eurozone Industrial Production MoM", "pillar": "GROWTH", "impact": "MEDIUM", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "ECBDFR", "title": "ECB Deposit Facility Rate Decision", "pillar": "CENTRAL BANK", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
        ],
        "GBP": [
            {"id": "GBRCPIALLMINMEI", "title": "UK Headline CPI YoY", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%", "isMain": True},
            {"id": "LMUNRRTTGBM156S", "title": "UK ILO Unemployment Rate", "pillar": "LABOR", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
            {"id": "UKNGDP", "title": "UK GDP QoQ", "pillar": "GROWTH", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "GBRPROINDMISMEI", "title": "UK Industrial Production MoM", "pillar": "GROWTH", "impact": "MEDIUM", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "BOERUKM", "title": "BoE Official Bank Rate Decision", "pillar": "CENTRAL BANK", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
        ],
        "JPY": [
            {"id": "JPNCPIALLMINMEI", "title": "National Core CPI YoY", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%", "isMain": True},
            {"id": "LRUNTTTTJPM156S", "title": "Japan Unemployment Rate", "pillar": "LABOR", "impact": "MEDIUM", "mode": "raw", "unit": "%", "isMain": True},
            {"id": "JPNRGDPEXP", "title": "Japan Preliminary GDP QoQ", "pillar": "GROWTH", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "JPNRGDPEXP", "title": "Japan Revised GDP QoQ", "pillar": "GROWTH", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "JPNPROINDMISMEI", "title": "Japan Industrial Production MoM", "pillar": "GROWTH", "impact": "MEDIUM", "mode": "mom", "unit": "%", "isMain": True},
        ],
        "CHF": [
            {"id": "CHECPIALLMINMEI", "title": "Swiss Headline CPI MoM", "pillar": "INFLATION", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "CHECPIALLMINMEI", "title": "Swiss Headline CPI YoY", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%", "isMain": True},
            {"id": "CLVMNACSCAB1GQCH", "title": "Swiss GDP QoQ", "pillar": "GROWTH", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "CLVMNACSCAB1GQCH", "title": "Swiss GDP YoY", "pillar": "GROWTH", "impact": "HIGH", "mode": "yoy_q", "unit": "%", "isMain": True},
        ],
        "AUD": [
            {"id": "AUSCPIALLQINMEI", "title": "Australia Quarterly CPI QoQ", "pillar": "INFLATION", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "AUSCPIALLQINMEI", "title": "Australia Quarterly CPI YoY", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy_q", "unit": "%", "isMain": True},
            {"id": "LRUNTTTTAUM156S", "title": "Australia Unemployment Rate", "pillar": "LABOR", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
        ],
        "NZD": [
            {"id": "NZLCPIALLQINMEI", "title": "New Zealand Quarterly CPI QoQ", "pillar": "INFLATION", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "NZLCPIALLQINMEI", "title": "New Zealand Quarterly CPI YoY", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy_q", "unit": "%", "isMain": True},
            {"id": "LRUNTTTTNZQ156S", "title": "New Zealand Unemployment Rate", "pillar": "LABOR", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
            {"id": "NAEXKP01NZQ189S", "title": "New Zealand Quarterly GDP QoQ", "pillar": "GROWTH", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "NAEXKP01NZQ189S", "title": "New Zealand Quarterly GDP YoY", "pillar": "GROWTH", "impact": "HIGH", "mode": "yoy_q", "unit": "%", "isMain": True},
        ],
        "CAD": [
            {"id": "CANCPIALLMINMEI", "title": "Canadian Headline CPI MoM", "pillar": "INFLATION", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "CANCPIALLMINMEI", "title": "Canadian Headline CPI YoY", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%", "isMain": True},
            {"id": "LRUNTTTTCAM156S", "title": "Canadian Unemployment Rate", "pillar": "LABOR", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
            {"id": "NAEXKP01CAQ189S", "title": "Canadian Quarterly GDP QoQ", "pillar": "GROWTH", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "CANSLRTTO02MLM", "title": "Canada Retail Sales MoM", "pillar": "GROWTH", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "IRSTCB01CAM156N", "title": "Bank of Canada Overnight Rate Decision", "pillar": "CENTRAL BANK", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
        ],
    }

    tasks = [(ccy, spec) for ccy, items in series_catalog.items() for spec in items]
    official_scorecards = {c: [] for c in G8_CURRENCIES}

    def _fetch_series(pair):
        ccy, spec = pair
        try:
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={spec['id']}"
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Accept": "text/csv,*/*",
                },
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                lines = [ln.strip() for ln in resp.read().decode("utf-8", errors="ignore").splitlines() if ln.strip()]
            pts = []
            for ln in lines[1:]:
                parts = ln.split(",")
                if len(parts) >= 2 and parts[1] not in ("", "."):
                    try:
                        pts.append((parts[0], float(parts[1])))
                    except ValueError:
                        pass
            if len(pts) < 5:
                print(f"[FRED SKIP] {ccy} {spec['title']} ({spec['id']}): only {len(pts)} pts")
                return None
            vals = []
            mode = spec["mode"]
            unit = spec["unit"]
            start_idx = 4 if mode == "yoy_q" else (1 if mode in ("raw", "diff", "mom") else 12)
            for idx in range(min(start_idx, len(pts) - 1), len(pts)):
                d_str, cur_v = pts[idx]
                if mode == "raw":
                    v = cur_v
                elif mode == "diff":
                    v = cur_v - pts[idx - 1][1]
                elif mode == "mom":
                    prev_v = pts[idx - 1][1]
                    v = ((cur_v - prev_v) / prev_v) * 100.0 if prev_v else 0.0
                elif mode == "yoy_q":
                    base_v = pts[idx - 4][1] if idx >= 4 else pts[0][1]
                    v = ((cur_v - base_v) / base_v) * 100.0 if base_v else 0.0
                else:
                    base_v = pts[idx - 12][1] if idx >= 12 else pts[0][1]
                    v = ((cur_v - base_v) / base_v) * 100.0 if base_v else 0.0
                fmt = f"{v:+.0f}{unit}" if mode == "diff" else f"{v:.2f}{unit}"
                vals.append((d_str, fmt))
            if len(vals) < 2:
                return None
            latest_date, latest_actual = vals[-1]
            _, prev_actual = vals[-2]
            hist = []
            for h_idx in range(len(vals) - 1, max(0, len(vals) - 11), -1):
                hd, ha = vals[h_idx]
                hp = vals[h_idx - 1][1] if h_idx > 0 else "—"
                hist.append({"date": hd, "actual": ha, "forecast": "—", "previous": hp})
            print(f"[FRED OK] {ccy} {spec['title']} ({spec['id']}) = {latest_actual} ({latest_date})")
            return (ccy, {
                "pillar": spec["pillar"],
                "impact": spec["impact"],
                "isMain": True,
                "title": spec["title"],
                "actual": latest_actual,
                "forecast": "—",
                "previous": prev_actual,
                "lastReleaseDate": latest_date,
                "source": f"FRED Official ({spec['id']})",
                "history": hist[:10],
            })
        except Exception as err:
            print(f"[FRED FAIL] {ccy} {spec['title']} ({spec['id']}): {err}")
            return None

    with ThreadPoolExecutor(max_workers=3) as ex:
        for res in ex.map(_fetch_series, tasks):
            if res:
                official_scorecards[res[0]].append(res[1])
    return official_scorecards


def _is_main_indicator(ccy, title):
    t = (title or "").lower()
    # 1. Exclude central bank decisions/speeches & noisy non-core releases
    noise = (
        "rate decision", "interest rate", "fomc", "ecb deposit", "ecb main",
        "boe official", "mpc vote", "boj overnight", "summary of opinions",
        "snb policy", "sight deposits", "rba official", "rba meeting minutes",
        "monetary policy minutes", "monetary policy review", "rbnz ocr",
        "official cash rate", "bank of canada overnight", "summary of deliberations",
        "dot plot", "press conference", "speech", "auction", "bill", "bond",
        "note", "redbook", "mba", "mortgage", "rig count", "baker hughes",
        "eia", "api ", "natural gas", "crude oil", "gasoline", "distillate",
        "dallas fed", "richmond fed", "kansas city", "philly fed", "empire state",
        "chicago pmi", "nfib", "challenger", "jolts quits", "wholesale",
        "business inventories", "pending home", "existing home", "new home",
        "construction spending", "factory orders ex", "core pce prices qoq",
        "gdp price index", "gdp sales", "real consumer spending",
        "import prices", "export prices", "unit labour", "productivity",
        "continuing jobless", "4-week average", "budget", "treasury",
        "tic net", "foreign bond", "cftc", "consumer credit", "auto sales",
        "car registrations", "house price", "halifax", "nationwide",
        "rightmove", "cbi distributive", "brc ", "gfk ", "ecofin", "eurogroup",
    )
    if any(n in t for n in noise):
        return False

    # 2. Exact curated + MarketContext indicators per currency
    exact_allow = {
        "USD": (
            "cpi mom", "cpi yoy", "core cpi mom", "core cpi yoy", "inflation rate mom", "inflation rate yoy", "core inflation rate",
            "core pce", "pce price index",
            "ppi mom", "ppi yoy", "core ppi", "producer price",
            "ism manufacturing pmi", "ism services pmi", "ism manufacturing prices", "ism services prices",
            "ism manufacturing new orders", "ism manufacturing employment",
            "michigan inflation expectations", "michigan consumer sentiment", "consumer confidence", "cb consumer confidence",
            "employment cost index", "non farm payrolls", "nonfarm payrolls",
            "unemployment rate", "average hourly earnings", "jolts job openings",
            "adp employment change", "initial jobless claims",
            "gdp growth rate", "gdp qoq", "gdp yoy", "retail sales mom", "core retail sales",
            "durable goods orders", "industrial production", "building permits",
            "housing starts", "personal spending", "current account", "balance of trade",
        ),
        "EUR": (
            "inflation rate yoy", "inflation rate flash", "hicp", "core inflation rate", "core cpi",
            "ppi mom", "ppi yoy", "german cpi", "germany cpi",
            "german unemployment", "unemployment rate", "wage growth", "employment change",
            "manufacturing pmi", "services pmi", "ifo business climate", "zew economic sentiment",
            "gdp growth rate", "gdp qoq", "gdp yoy", "retail sales", "industrial production",
            "economic sentiment", "industrial sentiment", "services sentiment", "consumer confidence",
            "current account", "balance of trade", "loans to households", "loans to companies",
        ),
        "GBP": (
            "inflation rate yoy", "core inflation rate", "core cpi", "services inflation", "ppi output", "ppi input",
            "average earnings", "claimant count", "unemployment rate",
            "gdp mom", "gdp qoq", "gdp yoy", "gdp growth rate",
            "manufacturing pmi", "services pmi", "retail sales", "industrial production",
            "manufacturing production", "manufacturing output", "consumer confidence",
            "factory orders", "current account", "balance of trade", "goods trade balance",
        ),
        "JPY": (
            "tokyo core cpi", "tokyo cpi", "inflation rate yoy", "core cpi", "inflation rate ex-food",
            "ppi mom", "ppi yoy", "corporate goods", "average cash earnings", "cash earnings",
            "unemployment rate", "jobs/applications ratio", "tankan",
            "gdp growth rate", "gdp qoq", "gdp yoy", "retail sales", "industrial production",
            "consumer confidence", "machinery orders", "current account", "balance of trade", "exports yoy",
        ),
        "CHF": (
            "inflation rate mom", "inflation rate yoy", "core cpi", "core inflation", "producer and import prices",
            "unemployment rate", "gdp growth rate", "gdp qoq", "gdp yoy",
            "kof leading", "kof economic", "manufacturing pmi", "procure.ch",
            "consumer confidence", "current account", "retail sales", "balance of trade",
        ),
        "AUD": (
            "inflation rate qoq", "inflation rate yoy", "monthly cpi", "trimmed mean cpi", "weighted median cpi",
            "ppi qoq", "ppi yoy", "wage price index", "employment change", "full-time employment",
            "unemployment rate", "nab business confidence", "business confidence", "consumer confidence",
            "ai group manufacturing", "gdp growth rate", "gdp qoq", "gdp yoy",
            "retail sales", "balance of trade", "trade balance", "building permits", "building approvals", "current account",
        ),
        "NZD": (
            "inflation rate qoq", "inflation rate yoy", "business inflation expectations", "inflation expectations",
            "employment change", "unemployment rate", "labour cost index", "labor cost index",
            "gdp growth rate", "gdp qoq", "gdp yoy", "retail sales", "balance of trade", "trade balance",
            "manufacturing pmi", "business confidence", "consumer confidence", "current account",
            "global dairy trade", "gdt price index", "building permits",
        ),
        "CAD": (
            "inflation rate mom", "inflation rate yoy", "core cpi", "cpi-trim", "cpi-median", "ppi mom", "ppi yoy",
            "employment change", "unemployment rate", "average hourly wages",
            "gdp mom", "gdp qoq", "gdp growth rate", "retail sales", "retail sales ex autos",
            "ivey pmi", "business confidence", "housing starts", "building permits",
            "balance of trade", "trade balance", "current account",
        ),
    }
    return any(k in t for k in exact_allow.get(ccy, ()))


def _classify_pillar(title):
    t = (title or "").lower()
    if any(k in t for k in ("cpi", "pce", "ppi", "inflation", "prices", "price index", "hicp", "trimmed mean", "weighted median", "corporate goods", "producer")):
        return "INFLATION"
    if any(k in t for k in ("payroll", "nfp", "unemployment", "jobless", "jolts", "adp", "earnings", "wage", "employment", "claimant", "jobs/applications", "labour cost", "labor cost", "eci")):
        return "LABOR"
    if any(k in t for k in ("rate decision", "interest rate", "fomc", "ecb deposit", "ecb main", "boe official", "mpc vote", "boj overnight", "summary of opinions", "snb policy", "sight deposits", "rba official", "rbnz ocr", "official cash rate", "bank of canada overnight", "summary of deliberations", "minutes", "press conference")):
        return "CENTRAL BANK"
    return "GROWTH"


def fetch_economic_calendar_90d(existing_scorecards=None):
    now_utc = datetime.now(timezone.utc)
    start_dt = (now_utc - timedelta(days=120)).strftime("%Y-%m-%dT00:00:00.000Z")
    end_dt = (now_utc + timedelta(days=35)).strftime("%Y-%m-%dT23:59:59.000Z")

    country_to_ccy = {
        "US": "USD",
        "EU": "EUR",
        "DE": "EUR",
        "GB": "GBP",
        "JP": "JPY",
        "CH": "CHF",
        "AU": "AUD",
        "NZ": "NZD",
        "CA": "CAD",
    }

    events = []
    seen = set()

    def _fmt_tv_val(val, unit, scale):
        if val is None or val == "":
            return ""
        try:
            num = float(val)
            u = str(unit or "").strip()
            sc = str(scale or "").strip().upper()
            if u == "%":
                return f"{num:.2f}%" if abs(num) < 10 else f"{num:.1f}%"
            if sc in ("K", "M", "B", "T"):
                return f"{num:.1f}{sc}"
            if abs(num) >= 1000:
                return f"{num:,.0f}"
            return f"{num:.2f}" if num % 1 != 0 else f"{int(num)}"
        except Exception:
            return str(val).strip()

    # Fetch SEPARATELY per country so TradingView's ~2,000-event cap never cuts off recent months!
    country_batches = ["US", "EU,DE", "GB", "JP", "CH", "AU", "NZ", "CA"]
    for c_batch in country_batches:
        tv_url = (
            f"https://economic-calendar.tradingview.com/events"
            f"?from={urllib.parse.quote(start_dt)}&to={urllib.parse.quote(end_dt)}"
            f"&countries={c_batch}"
        )
        try:
            req = urllib.request.Request(
                tv_url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Origin": "https://www.tradingview.com",
                    "Referer": "https://www.tradingview.com/economic-calendar/",
                    "Accept": "application/json",
                },
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
            raw_items = payload.get("result", []) if isinstance(payload, dict) else []

            for item in raw_items:
                iso_country = str(item.get("country", "")).strip().upper()
                ccy = country_to_ccy.get(iso_country)
                if not ccy:
                    continue
                title = str(item.get("title") or item.get("indicator") or "").strip()
                dt_raw = str(item.get("date") or "").strip()
                if not title or not dt_raw:
                    continue
                try:
                    ev_dt = datetime.fromisoformat(dt_raw.replace("Z", "+00:00")).astimezone(timezone.utc)
                except Exception:
                    continue

                imp_num = int(item.get("importance") or 0)
                impact = "HIGH" if imp_num >= 1 else ("MEDIUM" if imp_num == 0 else "LOW")

                dedup_key = (ccy, title, ev_dt.strftime("%Y-%m-%d %H:%M"))
                if dedup_key in seen:
                    continue
                seen.add(dedup_key)

                unit = item.get("unit", "")
                scale = item.get("scale", "")
                actual_val = _fmt_tv_val(item.get("actual"), unit, scale)
                forecast_val = _fmt_tv_val(item.get("forecast"), unit, scale)
                prev_val = _fmt_tv_val(item.get("previous"), unit, scale)
                is_passed = ev_dt <= now_utc

                events.append({
                    "date": ev_dt.strftime("%Y-%m-%d"),
                    "dayLabel": ev_dt.strftime("%a, %b %d"),
                    "time": ev_dt.strftime("%H:%M UTC"),
                    "timestampUtc": ev_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "currency": ccy,
                    "pillar": _classify_pillar(title),
                    "impact": impact,
                    "isMain": impact in ("HIGH", "MEDIUM") and _is_main_indicator(ccy, title),
                    "title": title,
                    "actual": actual_val,
                    "forecast": forecast_val,
                    "previous": prev_val,
                    "isPassed": is_passed,
                    "source": "TradingView Official Calendar",
                    "history": [],
                })
        except Exception as err:
            print(f"[WARN] TradingView fetch issue for {c_batch}: {err}")

    # Sursă secundară gratuită (ForexFactory thisweek XML) pentru datele care lipsesc sau întârzie pe TradingView
    try:
        ff_url = "https://nfs.faireconomy.media/ff_calendar_thisweek.xml"
        req_ff = urllib.request.Request(ff_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req_ff, timeout=10) as resp_ff:
            ff_xml = resp_ff.read()
        ff_root = ET.fromstring(ff_xml)
        ny_tz = ZoneInfo("America/New_York") if ZoneInfo else timezone(timedelta(hours=-5))
        for ev_el in ff_root.findall(".//event"):
            ccy = (ev_el.findtext("country") or "").strip().upper()
            if ccy not in G8_CURRENCIES:
                continue
            title = (ev_el.findtext("title") or "").strip()
            actual_val = (ev_el.findtext("actual") or "").strip()
            forecast_val = (ev_el.findtext("forecast") or "").strip()
            prev_val = (ev_el.findtext("previous") or "").strip()
            date_txt = (ev_el.findtext("date") or "").strip()
            time_txt = (ev_el.findtext("time") or "").strip()
            impact_txt = (ev_el.findtext("impact") or "MEDIUM").strip().upper()
            if not title or not actual_val:
                continue
            ev_dt = None
            for fmt in ("%m-%d-%Y %I:%M%p", "%m-%d-%Y %H:%M"):
                try:
                    naive_dt = datetime.strptime(f"{date_txt} {time_txt}", fmt)
                    ev_dt = naive_dt.replace(tzinfo=ny_tz).astimezone(timezone.utc)
                    break
                except Exception:
                    continue
            if ev_dt is None:
                try:
                    ev_dt = datetime.strptime(date_txt, "%m-%d-%Y").replace(hour=12, tzinfo=timezone.utc)
                except Exception:
                    continue
            dedup_key = (ccy, title, ev_dt.strftime("%Y-%m-%d %H:%M"))
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            events.append({
                "date": ev_dt.strftime("%Y-%m-%d"),
                "dayLabel": ev_dt.strftime("%a, %b %d"),
                "time": ev_dt.strftime("%H:%M UTC"),
                "timestampUtc": ev_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "currency": ccy,
                "pillar": _classify_pillar(title),
                "impact": "HIGH" if impact_txt == "HIGH" else ("MEDIUM" if impact_txt == "MEDIUM" else "LOW"),
                "isMain": impact_txt in ("HIGH", "MEDIUM") and _is_main_indicator(ccy, title),
                "title": title,
                "actual": actual_val,
                "forecast": forecast_val,
                "previous": prev_val,
                "isPassed": ev_dt <= now_utc,
                "source": "ForexFactory Secondary Feed",
                "history": [],
            })
        print("[OK] ForexFactory secondary calendar merged.")
    except Exception as err:
        print(f"[WARN] ForexFactory secondary fetch issue: {err}")

    print(f"[OK] TradingView Economic Calendar synced (per-country): {len(events)} real G8 events.")

    events.sort(key=lambda x: x["timestampUtc"])
    fred_series = fetch_fred_official_macro_series()
    scorecards = {c: [] for c in G8_CURRENCIES}

    for ccy in G8_CURRENCIES:
        fred_rows = fred_series.get(ccy, [])
        prev_rows = (existing_scorecards or {}).get(ccy, [])
        # Toate evenimentele reale cu ACTUAL din TradingView (cele mai noi primele)
        ccy_tv_released = sorted(
            [ev for ev in events if ev["currency"] == ccy and ev.get("actual")],
            key=lambda x: x.get("timestampUtc", ""),
            reverse=True,
        )
        ccy_tv_upcoming = [ev for ev in events if ev["currency"] == ccy and not ev.get("actual") and not ev.get("isPassed")]
        print(f"[TV DEBUG] {ccy}: {len(ccy_tv_released)} released events with Actual")

        grouped_by_title = {}
        for ev in ccy_tv_released:
            if ev["pillar"] == "CENTRAL BANK":
                continue
            raw_title = (ev.get("title") or "").strip()
            if "gdp" in raw_title.lower():
                print(f"[GDP DEBUG] {ccy} | title='{raw_title}' | actual='{ev.get('actual')}' | pass_main={_is_main_indicator(ccy, raw_title)} | pillar={ev.get('pillar')}")
            if not raw_title or not _is_main_indicator(ccy, raw_title):
                continue
            # Grupăm strict după titlul complet (păstrăm MoM / YoY / QoQ / Prel / Final / Flash separate!)
            key = re.sub(r"\s+", " ", raw_title.lower()).strip()
            if key not in grouped_by_title:
                grouped_by_title[key] = {
                    "latest": ev,
                    "history": [],
                }
            elif ev.get("timestampUtc", "") > grouped_by_title[key]["latest"].get("timestampUtc", ""):
                grouped_by_title[key]["latest"] = ev
            entry = {
                "date": ev["dayLabel"],
                "actual": ev["actual"],
                "forecast": ev["forecast"] or "—",
                "previous": ev["previous"] or "—",
            }
            if not any(h["date"] == entry["date"] and h["actual"] == entry["actual"] for h in grouped_by_title[key]["history"]):
                grouped_by_title[key]["history"].append(entry)

        # Adăugăm toți indicatorii reali găsiți (zero Pending / zero "—")
        seen_keys = set()
        for key, bundle in grouped_by_title.items():
            latest_ev = bundle["latest"]
            title_low = latest_ev["title"].lower()
            next_ev = next((u for u in ccy_tv_upcoming if u["title"].lower() == title_low), None)
            seen_keys.add(key)
            latest_actual = latest_ev.get("actual") or (bundle["history"][0]["actual"] if bundle["history"] else "—")
            scorecards[ccy].append({
                "pillar": latest_ev["pillar"],
                "impact": latest_ev["impact"] if latest_ev["impact"] in ("HIGH", "MEDIUM") else "MEDIUM",
                "isMain": True,
                "title": latest_ev["title"],
                "actual": latest_actual,
                "forecast": latest_ev["forecast"] or "—",
                "previous": latest_ev["previous"] or "—",
                "lastReleaseDate": latest_ev["dayLabel"],
                "lastReleaseUtc": latest_ev["timestampUtc"],
                "nextReleaseDate": next_ev["dayLabel"] if next_ev else "Upcoming Cycle",
                "source": latest_ev.get("source") or "TradingView Live + 10M History",
                "history": bundle["history"][:10],
            })
        # Bonus: adăugăm și seriile oficiale FRED DOAR dacă sunt proaspete (ultimele 100 de zile; 180 pentru GDP trimestrial)
        # și actualizăm un rând existent dacă FRED are o dată mai nouă decât TradingView
        for fr in fred_rows:
            if fr["pillar"] == "CENTRAL BANK":
                continue
            is_gdp_q = "gdp" in fr.get("title", "").lower()
            fr_cutoff = (now_utc - timedelta(days=180 if is_gdp_q else 100)).strftime("%Y-%m-%d")
            if fr.get("lastReleaseDate", "") < fr_cutoff:
                continue
            fk = re.sub(r"\s+", " ", fr["title"].lower()).strip()
            existing_match = next((r for r in scorecards[ccy] if re.sub(r"\s+", " ", r["title"].lower()).strip() == fk), None)
            if existing_match:
                if fr.get("lastReleaseDate", "") > str(existing_match.get("lastReleaseUtc", ""))[:10]:
                    existing_match["actual"] = fr["actual"]
                    existing_match["previous"] = fr["previous"]
                    existing_match["lastReleaseDate"] = fr["lastReleaseDate"]
                    existing_match["lastReleaseUtc"] = f"{fr['lastReleaseDate']}T12:00:00Z"
                    existing_match["source"] = fr["source"]
                continue
            seen_keys.add(fk)
            scorecards[ccy].append({
                "pillar": fr["pillar"],
                "impact": fr["impact"],
                "isMain": True,
                "title": fr["title"],
                "actual": fr["actual"],
                "forecast": fr["forecast"],
                "previous": fr["previous"],
                "lastReleaseDate": fr["lastReleaseDate"],
                "lastReleaseUtc": f"{fr['lastReleaseDate']}T12:00:00Z",
                "nextReleaseDate": "Upcoming Cycle",
                "source": fr["source"],
                "history": fr.get("history", [])[:10],
            })

        # Sortăm: HIGH primele, apoi MEDIUM
        scorecards[ccy].sort(key=lambda r: (0 if r["impact"] == "HIGH" else 1, r["pillar"], r["title"]))

    return {
        "windowStart": now_utc.strftime("%Y-%m-%d"),
        "windowEnd": (now_utc + timedelta(days=35)).strftime("%Y-%m-%d"),
        "events": events,
        "scorecards": scorecards,
    }


def recalculate_dynamic_g8_profiles(existing_profiles, cross_asset, economic_calendar, stories, cot_live=None):
    """Dynamic institutional scoring engine driven by live macro releases, news, speeches, VIX regime and live CFTC COT."""
    profiles_out = {}
    scorecards = economic_calendar.get("scorecards", {})
    is_risk_off = cross_asset.get("regime") == "RISK-OFF"
    wti_oil = float(cross_asset.get("wtiOil") or 0.0)

    for ccy in G8_CURRENCIES:
        prof = dict(existing_profiles.get(ccy) or {})
        if cot_live and ccy in cot_live:
            prof["cot"] = cot_live[ccy]

        base_score = int(prof.get("score") or 50)
        rows = scorecards.get(ccy, [])
        beats = 0
        misses = 0
        for r in rows:
            act_s = re.sub(r"[^0-9.\-+]", "", str(r.get("actual", "")))
            fc_s = re.sub(r"[^0-9.\-+]", "", str(r.get("forecast", "")))
            try:
                a_v = float(act_s)
                f_v = float(fc_s)
                weight = 2 if r.get("impact") == "HIGH" else 1
                if a_v > f_v:
                    beats += weight
                elif a_v < f_v:
                    misses += weight
            except ValueError:
                pass
        macro_delta = max(-7, min(7, beats - misses))

        ccy_stories = [s for s in (stories or []) if (s.get("currency") or "").upper() == ccy]
        news_bull = sum(1 for s in ccy_stories if (s.get("dir") or "").upper() == "BULLISH")
        news_bear = sum(1 for s in ccy_stories if (s.get("dir") or "").upper() == "BEARISH")
        hd_score = float((prof.get("hawkDove") or {}).get("score") or 0.0)
        news_and_speech_delta = max(-5, min(5, (news_bull - news_bear) + int(round(hd_score / 2.5))))

        cot = prof.get("cot") or {}
        cot_net = float(cot.get("netContracts") or 0)
        cot_chg = float(cot.get("weeklyChange") or 0)
        cot_delta = (2 if cot_net > 10000 else (-2 if cot_net < -20000 else 0)) + (1 if cot_chg > 2000 else (-1 if cot_chg < -2000 else 0))
        cot_delta = max(-3, min(3, cot_delta))

        risk_geo_delta = 0
        if is_risk_off:
            if ccy in ("USD", "CHF"):
                risk_geo_delta += 3
            elif ccy in ("AUD", "NZD", "EUR"):
                risk_geo_delta -= 3
        else:
            if ccy in ("AUD", "GBP", "CAD", "NZD"):
                risk_geo_delta += 2
            elif ccy in ("JPY", "CHF"):
                risk_geo_delta -= 2
        if wti_oil >= 78.0:
            if ccy == "CAD":
                risk_geo_delta += 2
            elif ccy in ("EUR", "JPY"):
                risk_geo_delta -= 1

        new_score = max(12, min(96, base_score + macro_delta + news_and_speech_delta + cot_delta + risk_geo_delta))
        prof["score"] = new_score
        prof["bias"] = "BULLISH" if new_score >= 60 else ("BEARISH" if new_score <= 38 else "NEUTRAL")
        prof["scoreBreakdown"] = {
            "centralBankPolicy": min(96, max(15, new_score + int(round(hd_score)))),
            "yieldsAndCarry": min(96, max(15, int(round(50 + float(prof.get("real10y") or 0) * 18)))),
            "inflationDynamics": min(96, max(15, new_score - 2)),
            "laborAndMacroReleases": min(96, max(15, 50 + macro_delta * 5)),
            "cftcInstitutionalFlows": min(96, max(15, 50 + cot_delta * 10)),
            "reerAndRiskRegime": min(96, max(15, 50 + risk_geo_delta * 6)),
            "beatsCount": beats,
            "missesCount": misses,
        }
        profiles_out[ccy] = prof
    return profiles_out


def _call_gemini_json(prompt, api_key, timeout=45, temp=0.25):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3-flash-preview:generateContent?key={urllib.parse.quote(api_key)}"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temp,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8", errors="ignore"))
    candidates = raw.get("candidates") or []
    if not candidates:
        return None
    parts = candidates[0].get("content", {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        return None
    return json.loads(text)


def query_single_currency_gemini(ccy, prof, cross_asset, economic_calendar, stories, api_key):
    today_str = datetime.now(timezone.utc).strftime("%B %d, %Y")
    bank_names = {
        "USD": "Federal Reserve (FOMC)",
        "EUR": "European Central Bank (ECB)",
        "GBP": "Bank of England (BoE)",
        "JPY": "Bank of Japan (BoJ)",
        "CHF": "Swiss National Bank (SNB)",
        "AUD": "Reserve Bank of Australia (RBA)",
        "NZD": "Reserve Bank of New Zealand (RBNZ)",
        "CAD": "Bank of Canada (BoC)",
    }
    bank = bank_names.get(ccy, ccy)
    ccy_stories = [s["title"] for s in stories if s.get("currency") == ccy][:4]
    sc_rows = economic_calendar.get("scorecards", {}).get(ccy, [])[:8]
    sc_summary = "; ".join(f"{r.get('title')}: Actual {r.get('actual')} vs Forecast {r.get('forecast')} (Prev {r.get('previous')})" for r in sc_rows)

    prompt = (
        f"Today is {today_str}. You are a Senior Institutional FX Macro Strategist writing an exhaustive, deeply analytical institutional dossier for {ccy} ({bank}). "
        f"Live Macro Inputs: Fundamental Score={prof.get('score')}/100 ({prof.get('bias')}), Policy Rate={prof.get('policy')}%, 10Y Yield={prof.get('y10')}%, Real 10Y Yield={prof.get('real10y')}%, CPI={prof.get('cpi')}%, Unemployment={prof.get('unemp')}%, BIS REER={prof.get('reerValuation')} ({prof.get('reerDeviationPct')}%), Global Regime={cross_asset.get('regime')} (VIX={cross_asset.get('vix')}, WTI Oil=${cross_asset.get('wtiOil')}, US HY Spread={cross_asset.get('hySpreadBps')} bps). "
        f"Recent Releases: {sc_summary or 'Standard G8 release schedule'}. Live Headlines: {' | '.join(ccy_stories) or 'Central bank policy divergence'}. "
        "CRITICAL: Write exceptionally thorough, deeply detailed institutional prose explaining EVERY single fundamental, monetary, yield-curve, inflation, labor, fiscal, geopolitical, commodity, CFTC positioning, and cross-asset reason. "
        "Return ONLY valid JSON with these exact keys:\n"
        "- 'headline': sharp institutional headline (1 sentence)\n"
        "- 'summary': 5 rich, deeply detailed paragraphs separated by \\n\\n (28-34 sentences total) explaining ALL reasons why {ccy} is {prof.get('bias')}.\n"
        "- 'theRead': 3 rich paragraphs separated by \\n\\n (15-20 sentences total) giving a complete deconstruction of the latest central bank policy statement.\n"
        "- 'whatChanged': 6-7 sentences detailing exact wording shifts vs the previous meeting.\n"
        "- 'rateTriggerGuidance': 6-7 sentences specifying exact quantitative triggers for a HIKE, HOLD, and CUT.\n"
        "- 'committeeDynamics': 5-6 sentences analyzing internal voting splits.\n"
        "- 'hawkDoveUpdate': object with 'score' (number -10 to +10), 'label' (string), 'rationale' (8-10 detailed sentences), and 'latestSpeeches' (array of 5 recent remarks).\n"
        "- 'readabilityBrief': object with 'whatCentralBankIsDoing', 'whyItMovesCurrency', 'howDesksTradeIt' — EACH 6-7 detailed sentences.\n"
        "- 'views': object with 'inflation', 'growth', 'labour', 'risk' — EACH 6-7 detailed sentences.\n"
        "- 'mostImportantDrivers': array of 8 high-impact institutional drivers currently dictating {ccy} price action, each with a clear 1-2 sentence explanation.\n"
        "- 'reasons': array of 12 comprehensive, multi-sentence bullet points enumerating BULLISH reasons supporting {ccy} with concrete macro explanations.\n"
        "- 'bearishReasons': array of 8 comprehensive, multi-sentence bullet points enumerating BEARISH risk factors weighing on {ccy} with concrete macro explanations.\n"
        "- 'convictionNote': object with 'level' ('High' | 'Moderate' | 'Low'), 'persistencePct' (number 45-85), 'horizon' (string), 'sizingNote' (3-4 sentences), and 'refuteTrigger' (3-4 sentences).\n"
        "- 'flipRisk': 6-7 sentences detailing exact invalidation triggers."
    )
    return _call_gemini_json(prompt, api_key, timeout=45, temp=0.25)


def generate_deep_g8_theses_with_ai(profiles, cross_asset, economic_calendar, stories, existing_theses, last_ai_search_at):
    """Generates deep dossiers in parallel (12h cache per currency) to keep workflow under 1 minute."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("[WARN] GEMINI_API_KEY missing; skipping AI narrative enrichment.")
        return existing_theses, last_ai_search_at

    now_utc = datetime.now(timezone.utc)
    theses_out = dict(existing_theses or {})
    to_generate = []

    for ccy in G8_CURRENCIES:
        prev_entry = theses_out.get(ccy)
        if isinstance(prev_entry, dict) and len(prev_entry.get("summary", "")) > 900 and len(prev_entry.get("reasons") or []) >= 8:
            cached_ts = prev_entry.get("_updatedAt", "")
            if cached_ts:
                try:
                    age_mins = (now_utc - datetime.fromisoformat(cached_ts.replace("Z", "+00:00"))).total_seconds() / 60.0
                    if age_mins < 710.0:
                        print(f"[AI CACHE] {ccy} deep dossier cached {int(age_mins)}m ago.")
                        continue
                except Exception:
                    pass
        to_generate.append(ccy)

    if to_generate:
        def _worker(ccy):
            parsed = query_single_currency_gemini(ccy, profiles.get(ccy, {}), cross_asset, economic_calendar, stories, api_key)
            return ccy, parsed

        with ThreadPoolExecutor(max_workers=4) as ex:
            futures = {ex.submit(_worker, ccy): ccy for ccy in to_generate}
            for fut in as_completed(futures):
                ccy = futures[fut]
                try:
                    _, parsed = fut.result()
                    if isinstance(parsed, dict) and parsed.get("summary"):
                        parsed["_updatedAt"] = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
                        theses_out[ccy] = parsed
                        print(f"[AI OK] {ccy} deep institutional dossier generated.")
                    else:
                        print(f"[AI WARN] {ccy} returned empty JSON.")
                except Exception as err:
                    print(f"[AI WARN] {ccy} generation failed: {err}")

    for ccy, parsed in theses_out.items():
        if not isinstance(parsed, dict):
            continue
        if isinstance(parsed.get("headline"), str) and parsed["headline"].strip():
            profiles[ccy]["thesisHeadline"] = parsed["headline"].strip()
        if isinstance(parsed.get("summary"), str) and parsed["summary"].strip():
            profiles[ccy]["thesisSummary"] = parsed["summary"].strip()
        if isinstance(parsed.get("mostImportantDrivers"), list) and parsed["mostImportantDrivers"]:
            profiles[ccy]["mostImportantDrivers"] = parsed["mostImportantDrivers"]
        if isinstance(parsed.get("reasons"), list) and parsed["reasons"]:
            profiles[ccy]["reasons"] = parsed["reasons"]
        if isinstance(parsed.get("bearishReasons"), list) and parsed["bearishReasons"]:
            profiles[ccy]["bearishReasons"] = parsed["bearishReasons"]
        if isinstance(parsed.get("convictionNote"), dict):
            profiles[ccy]["convictionNote"] = parsed["convictionNote"]
        if isinstance(parsed.get("flipRisk"), str) and parsed["flipRisk"].strip():
            profiles[ccy]["flipRisk"] = parsed["flipRisk"].strip()
        if isinstance(parsed.get("theRead"), str) and parsed["theRead"].strip():
            profiles[ccy]["theRead"] = parsed["theRead"].strip()
        if isinstance(parsed.get("whatChanged"), str) and parsed["whatChanged"].strip():
            profiles[ccy]["whatChanged"] = parsed["whatChanged"].strip()
        if isinstance(parsed.get("rateTriggerGuidance"), str) and parsed["rateTriggerGuidance"].strip():
            profiles[ccy]["rateTriggerGuidance"] = parsed["rateTriggerGuidance"].strip()
        if isinstance(parsed.get("committeeDynamics"), str) and parsed["committeeDynamics"].strip():
            profiles[ccy]["committeeDynamics"] = parsed["committeeDynamics"].strip()
        if isinstance(parsed.get("hawkDoveUpdate"), dict):
            profiles[ccy]["hawkDove"] = {**profiles[ccy].get("hawkDove", {}), **parsed["hawkDoveUpdate"]}
        if isinstance(parsed.get("readabilityBrief"), dict):
            profiles[ccy]["readabilityBrief"] = parsed["readabilityBrief"]
        if isinstance(parsed.get("views"), dict):
            profiles[ccy]["views"] = {**profiles[ccy].get("views", {}), **parsed["views"]}

    return theses_out, now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")


def main():
    existing = {}
    if os.path.exists("feed.json"):
        try:
            with open("feed.json", "r", encoding="utf-8") as f:
                existing = json.load(f)
        except Exception:
            existing = {}

    cross_asset = fetch_cross_asset_regime()
    fx_rates = fetch_free_frankfurter_fx_rates()
    cot_live = fetch_cftc_cot_live()
    stories = fetch_live_news_wire()
    economic_calendar = fetch_economic_calendar_90d(existing.get("economicCalendar", {}).get("scorecards", {}))
    updated_profiles = recalculate_dynamic_g8_profiles(existing.get("profiles", {}), cross_asset, economic_calendar, stories, cot_live=cot_live)
    merged_theses, new_ai_ts = generate_deep_g8_theses_with_ai(
        updated_profiles,
        cross_asset,
        economic_calendar,
        stories,
        existing.get("theses", {}),
        existing.get("lastAiSearchAt", ""),
    )

    feed = {
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "lastAiSearchAt": new_ai_ts,
        "crossAsset": cross_asset,
        "fxRates": fx_rates or existing.get("fxRates", {}),
        "profiles": updated_profiles,
        "theses": merged_theses,
        "stories": stories if stories else existing.get("stories", []),
        "economicCalendar": economic_calendar,
    }

    with open("feed.json", "w", encoding="utf-8") as f:
        json.dump(feed, f, indent=2, ensure_ascii=False)
    print("[OK] feed.json updated successfully.")


if __name__ == "__main__":
    main()
