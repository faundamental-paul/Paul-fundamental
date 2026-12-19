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

G8_CURRENCIES = ["USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"]

# Curated MAIN institutional indicators per G8 currency — every periodicity & release separated individually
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
    if any(k in t for k in ("tariff", "trade war", "customs", "duty", "import tax", "export ban", "wto", "protectionism")):
        return "TRADE / TARIFFS"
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
        "vix": ("VIXCLS", None),
        "vix3m": ("VXVCLS", None),
        "sp500": ("SP500", None),
        "wtiOil": ("DCOILWTICO", None),
        "hySpreadBps": ("BAMLH0A0HYM2", None),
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

    vix = round(float(vals["vix"]), 2) if vals["vix"] is not None else 0.0
    vix3m = round(float(vals["vix3m"]), 2) if vals["vix3m"] is not None else vix
    vix_term_spread = round(vix3m - vix, 2)
    sp500 = round(float(vals["sp500"]), 2) if vals["sp500"] is not None else 0.0
    sp500_chg_pct = round(((sp500 - float(prevs["sp500"])) / float(prevs["sp500"])) * 100.0, 2) if prevs["sp500"] else 0.0
    wti = round(float(vals["wtiOil"]), 2) if vals["wtiOil"] is not None else 0.0
    raw_hy = float(vals["hySpreadBps"]) if vals["hySpreadBps"] is not None else 0.0
    hy_bps = int(round(raw_hy * 100)) if raw_hy < 25 else int(round(raw_hy))

    # Live Gold Spot (XAU/USD) via Stooq free CSV (no hardcoded 2684.5)
    gold_spot = None
    try:
        g_req = urllib.request.Request(
            "https://stooq.com/q/l/?s=xauusd&f=sd2t2ohlcv&h&e=csv",
            headers={"User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(g_req, timeout=6) as g_resp:
            g_lines = [ln.strip() for ln in g_resp.read().decode("utf-8", errors="ignore").splitlines() if ln.strip()]
        if len(g_lines) >= 2:
            g_parts = g_lines[1].split(",")
            if len(g_parts) >= 7 and g_parts[6] not in ("", "N/D"):
                gold_spot = round(float(g_parts[6]), 2)
    except Exception:
        pass

    regime = "RISK-OFF" if (vix >= 19.0 or hy_bps >= 360 or vix_term_spread < 0) else "RISK-ON"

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
        "goldSpot": gold_spot,
        "hySpreadBps": hy_bps,
        "riskSentimentScore": risk_score,
        "riskOffIntensity": risk_off_pct,
    }


def fetch_cftc_cot_all_g8():
    """Fetches official weekly CFTC Commitments of Traders (TFF Futures Only) for all G8 currencies."""
    cftc_codes = {
        "USD": ("098662", "USD INDEX - ICE FUTURES U.S."),
        "EUR": ("099741", "EURO FX - CHICAGO MERCANTILE EXCHANGE"),
        "GBP": ("096742", "BRITISH POUND - CHICAGO MERCANTILE EXCHANGE"),
        "JPY": ("097741", "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE"),
        "CHF": ("092741", "SWISS FRANC - CHICAGO MERCANTILE EXCHANGE"),
        "AUD": ("232741", "AUSTRALIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"),
        "NZD": ("112741", "NZ DOLLAR - CHICAGO MERCANTILE EXCHANGE"),
        "CAD": ("090741", "CANADIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"),
    }
    out = {}

    def _fetch_one_cot(item):
        ccy, (code, name) = item
        try:
            url = (
                "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
                f"?cftc_contract_market_code={code}&$order=report_date_as_yyyy_mm_dd%20DESC&$limit=52"
            )
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                rows = json.loads(resp.read().decode("utf-8", errors="ignore"))
            if not isinstance(rows, list) or not rows:
                return ccy, None

            nets = []
            for r in rows:
                lev_l = int(float(r.get("lev_money_positions_long_all") or 0))
                lev_s = int(float(r.get("lev_money_positions_short_all") or 0))
                am_l = int(float(r.get("asset_mgr_positions_long_all") or 0))
                am_s = int(float(r.get("asset_mgr_positions_short_all") or 0))
                nets.append((lev_l + am_l) - (lev_s + am_s))

            latest = rows[0]
            lev_long = int(float(latest.get("lev_money_positions_long_all") or 0))
            lev_short = int(float(latest.get("lev_money_positions_short_all") or 0))
            am_long = int(float(latest.get("asset_mgr_positions_long_all") or 0))
            am_short = int(float(latest.get("asset_mgr_positions_short_all") or 0))

            long_total = lev_long + am_long
            short_total = lev_short + am_short
            net_total = long_total - short_total
            prev_net = nets[1] if len(nets) > 1 else net_total
            weekly_chg = net_total - prev_net

            min_n, max_n = min(nets), max(nets)
            pct_52w = int(round(((net_total - min_n) / (max_n - min_n)) * 100)) if max_n != min_n else 50
            signal = (
                "CROWDED LONG" if pct_52w >= 85
                else "CROWDED SHORT" if pct_52w <= 15
                else "NET LONG" if net_total > 0
                else "NET SHORT" if net_total < 0
                else "NEUTRAL"
            )
            rep_date = str(latest.get("report_date_as_yyyy_mm_dd") or "")[:10]
            summary = (
                f"Official CFTC TFF report ({rep_date}) for {ccy}: Net institutional positioning is {net_total:+,} contracts "
                f"(52W crowding: {pct_52w}th percentile, weekly change {weekly_chg:+,}). "
                f"Leveraged Funds: {lev_long - lev_short:+,} | Asset Managers: {am_long - am_short:+,}."
            )
            return ccy, {
                "cftcCode": code,
                "contractName": name,
                "reportDate": rep_date,
                "netContracts": net_total,
                "longContracts": long_total,
                "shortContracts": short_total,
                "leveragedFundsNet": lev_long - lev_short,
                "assetManagersNet": am_long - am_short,
                "weeklyChange": weekly_chg,
                "percentile52w": pct_52w,
                "signal": signal,
                "summary": summary,
            }
        except Exception as err:
            print(f"[WARN] CFTC fetch failed for {ccy}: {err}")
            return ccy, None

    with ThreadPoolExecutor(max_workers=8) as ex:
        for ccy, data in ex.map(_fetch_one_cot, cftc_codes.items()):
            if data:
                out[ccy] = data
    print(f"[OK] CFTC COT (TFF) synced live: {len(out)}/8 G8 currencies.")
    return out


def recalculate_dynamic_g8_profiles(existing_profiles, cross_asset, economic_calendar, stories):
    """7-factor institutional scoring engine."""
    base_defaults = {
        "USD": {"bank": "Federal Reserve (FOMC)", "score": 80, "bias": "BULLISH", "stance": "Hawkish Hold", "policy": 4.13, "y10": 4.96, "cpi": 3.68, "unemp": 4.0, "real10y": 1.28, "reerValuation": "FAIR VALUE", "reerDeviationPct": 1.4},
        "CHF": {"bank": "Swiss National Bank (SNB)", "score": 72, "bias": "BULLISH", "stance": "Defensive Floor", "policy": 0.00, "y10": 0.52, "cpi": 1.40, "unemp": 2.6, "real10y": -0.88, "reerValuation": "FAIR VALUE", "reerDeviationPct": 1.8},
        "GBP": {"bank": "Bank of England (BoE)", "score": 62, "bias": "BULLISH", "stance": "Gradual Cut", "policy": 4.00, "y10": 4.65, "cpi": 3.60, "unemp": 4.6, "real10y": 1.05, "reerValuation": "FAIR VALUE", "reerDeviationPct": 1.2},
        "CAD": {"bank": "Bank of Canada (BoC)", "score": 52, "bias": "NEUTRAL", "stance": "Neutral Hold", "policy": 2.75, "y10": 3.48, "cpi": 3.10, "unemp": 6.4, "real10y": 0.38, "reerValuation": "UNDERVALUED", "reerDeviationPct": -3.2},
        "AUD": {"bank": "Reserve Bank of Australia (RBA)", "score": 48, "bias": "NEUTRAL", "stance": "Cautious Hold", "policy": 4.85, "y10": 4.78, "cpi": 4.90, "unemp": 4.9, "real10y": -0.12, "reerValuation": "FAIR VALUE", "reerDeviationPct": -0.8},
        "NZD": {"bank": "Reserve Bank of New Zealand (RBNZ)", "score": 35, "bias": "BEARISH", "stance": "Dovish Easing", "policy": 3.00, "y10": 4.55, "cpi": 3.70, "unemp": 5.7, "real10y": 0.85, "reerValuation": "UNDERVALUED", "reerDeviationPct": -3.5},
        "EUR": {"bank": "European Central Bank (ECB)", "score": 31, "bias": "BEARISH", "stance": "Dovish Easing", "policy": 2.50, "y10": 2.74, "cpi": 3.70, "unemp": 6.6, "real10y": -0.96, "reerValuation": "FAIR VALUE", "reerDeviationPct": -0.5},
        "JPY": {"bank": "Bank of Japan (BoJ)", "score": 27, "bias": "BEARISH", "stance": "Ultra-Gradual", "policy": 1.25, "y10": 1.62, "cpi": 2.30, "unemp": 2.4, "real10y": -0.68, "reerValuation": "UNDERVALUED", "reerDeviationPct": -11.4},
    }

    profiles_out = {}
    scorecards = economic_calendar.get("scorecards", {})
    is_risk_off = cross_asset.get("regime") == "RISK-OFF"
    wti_oil = float(cross_asset.get("wtiOil") or 79.85)

    for ccy in G8_CURRENCIES:
        prof = dict(base_defaults[ccy])
        if isinstance(existing_profiles.get(ccy), dict):
            prof.update(existing_profiles[ccy])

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

        new_score = max(12, min(96, int(base_defaults[ccy]["score"]) + macro_delta + news_and_speech_delta + cot_delta + risk_geo_delta))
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


def _call_gemini_json(prompt, api_key, timeout=30, temp=0.25):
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
        "- 'mostImportantDrivers': array of 8 high-impact institutional drivers currently dictating {ccy} price action.\n"
        "- 'reasons': array of 12 comprehensive, multi-sentence bullet points enumerating BULLISH reasons supporting {ccy}.\n"
        "- 'bearishReasons': array of 8 comprehensive, multi-sentence bullet points enumerating BEARISH risk factors weighing on {ccy}.\n"
        "- 'convictionNote': object with 'level' ('High' | 'Moderate' | 'Low'), 'persistencePct' (number 45-85), 'horizon' (string), 'sizingNote' (3-4 sentences), and 'refuteTrigger' (3-4 sentences).\n"
        "- 'flipRisk': 6-7 sentences detailing exact invalidation triggers."
    )
    return _call_gemini_json(prompt, api_key, timeout=30, temp=0.25)


def generate_deep_g8_theses_with_ai(profiles, cross_asset, economic_calendar, stories, existing_theses, last_ai_search_at):
    """Generates deep dossiers in parallel (12h cache per currency) to keep workflow fast."""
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

        with ThreadPoolExecutor(max_workers=8) as ex:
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
    if cross_asset.get("goldSpot") is None:
        cross_asset["goldSpot"] = existing.get("crossAsset", {}).get("goldSpot")
    fx_rates = fetch_free_frankfurter_fx_rates()
    stories = fetch_live_news_wire()
    economic_calendar = fetch_economic_calendar_90d(existing.get("economicCalendar", {}).get("scorecards", {}))
    cftc_cot = fetch_cftc_cot_all_g8()
    try:
        with open("overrides.json", "r", encoding="utf-8") as ovf:
            overrides = json.load(ovf)
        if isinstance(overrides, dict):
            sc_map = economic_calendar.get("scorecards", {})
            for ccy, rows_ov in overrides.items():
                if ccy not in sc_map or not isinstance(rows_ov, dict):
                    continue
                for row in sc_map[ccy]:
                    rk = re.sub(r"\s+", " ", (row.get("title") or "").lower()).strip()
                    if rk in rows_ov and isinstance(rows_ov[rk], dict):
                        row.update({k: v for k, v in rows_ov[rk].items() if v is not None})
                        row["source"] = "Manual Override"
    except FileNotFoundError:
        pass
    except Exception as err:
        print(f"[WARN] overrides.json apply issue: {err}")

    updated_profiles = recalculate_dynamic_g8_profiles(existing.get("profiles", {}), cross_asset, economic_calendar, stories)
    for ccy, cot_data in cftc_cot.items():
        if ccy in updated_profiles:
            updated_profiles[ccy]["cot"] = cot_data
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
