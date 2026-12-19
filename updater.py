import json
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

G8_CURRENCIES = ["USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"]
FEED_PATH = "feed.json"
OVERRIDES_PATH = "overrides.json"

STANDARD_G8_PAIRS = [
    ("EUR", "USD"), ("GBP", "USD"), ("AUD", "USD"), ("NZD", "USD"),
    ("USD", "JPY"), ("USD", "CHF"), ("USD", "CAD"),
    ("EUR", "GBP"), ("EUR", "JPY"), ("EUR", "CHF"), ("EUR", "AUD"), ("EUR", "NZD"), ("EUR", "CAD"),
    ("GBP", "JPY"), ("GBP", "CHF"), ("GBP", "AUD"), ("GBP", "NZD"), ("GBP", "CAD"),
    ("AUD", "JPY"), ("AUD", "CHF"), ("AUD", "NZD"), ("AUD", "CAD"),
    ("NZD", "JPY"), ("NZD", "CHF"), ("NZD", "CAD"),
    ("CAD", "JPY"), ("CAD", "CHF"), ("CHF", "JPY"),
]

TV_COUNTRY_MAP = {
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

CFTC_CODES = {
    "USD": ("098662", "USD INDEX - ICE FUTURES U.S."),
    "EUR": ("099741", "EURO FX - CHICAGO MERCANTILE EXCHANGE"),
    "GBP": ("096742", "BRITISH POUND - CHICAGO MERCANTILE EXCHANGE"),
    "JPY": ("097741", "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE"),
    "CHF": ("092741", "SWISS FRANC - CHICAGO MERCANTILE EXCHANGE"),
    "AUD": ("232741", "AUSTRALIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"),
    "NZD": ("112741", "NZ DOLLAR - CHICAGO MERCANTILE EXCHANGE"),
    "CAD": ("090741", "CANADIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"),
}


def load_existing_feed():
    """Loads existing feed.json so cached AI dossiers and newer releases are preserved."""
    if not os.path.exists(FEED_PATH):
        return {}
    try:
        with open(FEED_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def parse_date_safe(date_str):
    """Parses ISO or short weekday dates into UTC datetime for comparison."""
    if not date_str:
        return None
    s = str(date_str).strip()
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        pass
    for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S GMT", "%m-%d-%Y", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(s, fmt)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except Exception:
            continue
    return None


def _http_get_text(url, timeout=8, headers=None):
    """Lightweight HTTP GET helper returning decoded UTF-8 text."""
    req_headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=min(timeout, 5)) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def fetch_fx_rates():
    """Fetches live spot & 1W % change for all 28 G8 pairs from Frankfurter (ECB)."""
    out = {}
    try:
        latest_url = "https://api.frankfurter.app/latest?from=USD&to=EUR,GBP,JPY,CHF,AUD,NZD,CAD"
        latest_data = json.loads(_http_get_text(latest_url, timeout=8))
        rates_now = {"USD": 1.0, **{k: float(v) for k, v in (latest_data.get("rates") or {}).items()}}

        week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
        hist_url = f"https://api.frankfurter.app/{week_ago}?from=USD&to=EUR,GBP,JPY,CHF,AUD,NZD,CAD"
        hist_data = json.loads(_http_get_text(hist_url, timeout=8))
        rates_prev = {"USD": 1.0, **{k: float(v) for k, v in (hist_data.get("rates") or {}).items()}}

        for b, q in STANDARD_G8_PAIRS:
            if b in rates_now and q in rates_now and rates_now[b]:
                spot = rates_now[q] / rates_now[b]
                chg_1w = 0.0
                if b in rates_prev and q in rates_prev and rates_prev[b]:
                    prev_spot = rates_prev[q] / rates_prev[b]
                    if prev_spot:
                        chg_1w = round(((spot - prev_spot) / prev_spot) * 100.0, 2)
                dec = 2 if q == "JPY" else 4
                out[f"{b}/{q}"] = {"spot": round(spot, dec), "chg1wPct": chg_1w}
        print(f"[OK] ECB / Frankfurter FX rates synced (with 1W %): {len(out)} G8 pairs.")
    except Exception as e:
        print(f"[WARN] FX rates fetch failed: {e}")
    return out


def fetch_live_policy_rates(economic_calendar=None):
    """Fetches official central bank policy rates from TradingView calendar, BIS API, then FRED."""
    out = {}
    # 1. Fast & reliable source: TradingView Economic Calendar (never times out on GitHub Actions)
    if isinstance(economic_calendar, dict):
        scorecards = economic_calendar.get("scorecards") or {}
        events = economic_calendar.get("events") or []
        rate_keywords = {
            "USD": ("fed interest rate decision", "federal funds rate", "fomc"),
            "EUR": ("ecb interest rate decision", "deposit facility rate"),
            "GBP": ("boe interest rate decision", "bank rate"),
            "JPY": ("boj interest rate decision", "overnight call rate"),
            "CHF": ("snb interest rate decision", "snb policy rate"),
            "AUD": ("rba interest rate decision", "cash rate"),
            "NZD": ("rbnz interest rate decision", "official cash rate"),
            "CAD": ("boc interest rate decision", "overnight rate"),
        }
        for ccy in G8_CURRENCIES:
            kws = rate_keywords.get(ccy, ())
            # Search events sorted newest-first for an actual rate print
            candidates = [
                ev for ev in events
                if (ev.get("currency") == ccy) and ev.get("actual")
                and any(k in (ev.get("title") or "").lower() for k in kws)
            ]
            candidates.sort(key=lambda x: x.get("lastReleaseUtc") or "", reverse=True)
            for ev in candidates:
                m = re.search(r"(-?\d+(?:\.\d+)?)", str(ev.get("actual")))
                if m:
                    val = round(float(m.group(1)), 2)
                    if -1.0 <= val <= 15.0:
                        out[ccy] = val
                        break
            if ccy not in out:
                # Fallback to scorecard rows
                val = _extract_metric_from_scorecard(scorecards.get(ccy, []), kws)
                if val is not None and -1.0 <= val <= 15.0:
                    out[ccy] = round(val, 2)

    # 2. Official Bank for International Settlements (BIS) Central Bank Policy Rate API (free, no key)
    bis_map = {
        "USD": "US",
        "EUR": "XM",
        "GBP": "GB",
        "JPY": "JP",
        "CHF": "CH",
        "AUD": "AU",
        "NZD": "NZ",
        "CAD": "CA",
    }
    missing_bis = {c: iso for c, iso in bis_map.items() if c not in out}
    if missing_bis:
        def _fetch_bis(item):
            ccy, iso = item
            try:
                url = f"https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.{iso}?lastNObservations=1&format=csv"
                lines = [ln.strip() for ln in _http_get_text(url, timeout=6).splitlines() if ln.strip()]
                if len(lines) >= 2:
                    headers = lines[0].split(",")
                    values = lines[-1].split(",")
                    if "OBS_VALUE" in headers:
                        idx = headers.index("OBS_VALUE")
                        val = round(float(values[idx]), 2)
                        if -1.0 <= val <= 15.0:
                            return ccy, val
            except Exception as e:
                print(f"[WARN] BIS policy rate {ccy} failed: {e}")
            return ccy, None

        with ThreadPoolExecutor(max_workers=8) as ex:
            for ccy, val in ex.map(_fetch_bis, missing_bis.items()):
                if val is not None:
                    out[ccy] = val

    # 3. Fill any remaining missing currencies from FRED
    fred_policy_map = {
        "USD": "DFF",
        "EUR": "ECBDFR",
        "GBP": "IUDSOIA",
        "JPY": "IRSTCI01JPM156N",
        "CHF": "IRSTCI01CHM156N",
        "AUD": "IRSTCI01AUM156N",
        "NZD": "IRSTCI01NZM156N",
        "CAD": "IRSTCI01CAM156N",
    }
    missing = {c: sid for c, sid in fred_policy_map.items() if c not in out}
    if missing:
        def _fetch_one(item):
            ccy, sid = item
            val, _ = fetch_fred_latest(sid)
            if val is not None and -1.0 <= val <= 15.0:
                return ccy, round(val, 2)
            return ccy, None

        with ThreadPoolExecutor(max_workers=8) as ex:
            for ccy, val in ex.map(_fetch_one, missing.items()):
                if val is not None:
                    out[ccy] = val
    print(f"[OK] Official policy rates synced: {out}")
    return out


def fetch_gold_spot_live():
    """Fetches live Gold Spot (XAUUSD) from Stooq CSV."""
    try:
        url = "https://stooq.com/q/l/?s=xauusd&f=sd2t2ohlcv&h&e=csv"
        lines = [ln.strip() for ln in _http_get_text(url, timeout=6).splitlines() if ln.strip()]
        if len(lines) >= 2:
            parts = lines[1].split(",")
            if len(parts) >= 7 and parts[6] not in ("", "N/D"):
                return round(float(parts[6]), 2)
    except Exception:
        pass
    return None


def fetch_fred_latest(series_id):
    """Fetches latest valid value from FRED free CSV with short timeout."""
    try:
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
        lines = [ln.strip() for ln in _http_get_text(url, timeout=5).splitlines() if ln.strip()]
        for ln in reversed(lines[1:]):
            parts = ln.split(",")
            if len(parts) >= 2 and parts[1] not in ("", "."):
                return round(float(parts[1]), 4), parts[0]
    except Exception as e:
        print(f"[WARN] FRED {series_id} failed: {e}")
    return None, None


def fetch_fred_prev_pct(series_id):
    """Fetches latest value and day-over-day % change from FRED free CSV with short timeout."""
    try:
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
        lines = [ln.strip() for ln in _http_get_text(url, timeout=5).splitlines() if ln.strip()]
        valid = []
        for ln in reversed(lines[1:]):
            parts = ln.split(",")
            if len(parts) >= 2 and parts[1] not in ("", "."):
                valid.append(float(parts[1]))
                if len(valid) == 2:
                    break
        if len(valid) == 2 and valid[1]:
            return round(((valid[0] - valid[1]) / valid[1]) * 100.0, 2)
    except Exception as e:
        print(f"[WARN] FRED pct {series_id} failed: {e}")
    return None


def fetch_cross_asset_regime(existing_ca=None):
    """Fetches live VIX, VIX3M, S&P 500 (+ daily %), WTI Oil, HY Spread (FRED) & Gold Spot (Stooq)."""
    prev = existing_ca if isinstance(existing_ca, dict) else {}
    vix, _ = fetch_fred_latest("VIXCLS")
    vix3m, _ = fetch_fred_latest("VXVCLS")
    sp500, _ = fetch_fred_latest("SP500")
    sp500_chg = fetch_fred_prev_pct("SP500")
    wti, _ = fetch_fred_latest("DCOILWTICO")
    hy_raw, _ = fetch_fred_latest("BAMLH0A0HYM2")
    gold = fetch_gold_spot_live()

    vix = vix if vix is not None else prev.get("vix", 18.0)
    vix3m = vix3m if vix3m is not None else prev.get("vix3m", vix)
    sp500 = sp500 if sp500 is not None else prev.get("sp500", 0.0)
    sp500_chg = sp500_chg if sp500_chg is not None else prev.get("sp500ChgPct", 0.0)
    wti = wti if wti is not None else prev.get("wtiOil", 0.0)
    hy_bps = int(round(hy_raw * 100)) if hy_raw is not None else prev.get("hySpreadBps", 320)
    gold = gold if gold is not None else prev.get("goldSpot", 0.0)

    is_risk_off = (vix >= 19.0) or (hy_bps >= 360)
    regime = "RISK-OFF" if is_risk_off else "RISK-ON"
    vix_score = max(0, min(100, int(100 - (vix - 12) * 5)))
    hy_score = max(0, min(100, int(100 - (hy_bps - 250) * 0.45)))
    sentiment = max(5, min(95, int(round(0.55 * vix_score + 0.45 * hy_score))))
    risk_off_intensity = 100 - sentiment

    return {
        "regime": regime,
        "vix": round(float(vix), 2),
        "vix3m": round(float(vix3m), 2),
        "vixTermSpread": round(float(vix3m) - float(vix), 2),
        "sp500": round(float(sp500), 2),
        "sp500ChgPct": sp500_chg,
        "wtiOil": round(float(wti), 2),
        "goldSpot": round(float(gold), 2),
        "hySpreadBps": hy_bps,
        "riskSentimentScore": sentiment,
        "riskOffIntensity": risk_off_intensity,
    }


def fetch_cftc_cot_all_g8(existing_profiles=None):
    """Fetches live weekly CFTC Legacy Futures-Only COT positioning (6dca-aqww) for all G8 currencies."""
    out = {}
    prev_profiles = existing_profiles if isinstance(existing_profiles, dict) else {}

    def _fetch_one(item):
        ccy, (code, name) = item
        try:
            url = (
                "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
                f"?cftc_contract_market_code={code}&$order=report_date_as_yyyy_mm_dd%20DESC&$limit=52"
            )
            rows = json.loads(_http_get_text(url, timeout=10))
            if not rows:
                return ccy, None
            latest = rows[0]
            prev = rows[1] if len(rows) > 1 else latest

            long_now = int(float(latest.get("noncomm_positions_long_all") or 0))
            short_now = int(float(latest.get("noncomm_positions_short_all") or 0))
            net_now = long_now - short_now

            prev_long = int(float(prev.get("noncomm_positions_long_all") or 0))
            prev_short = int(float(prev.get("noncomm_positions_short_all") or 0))
            weekly_chg = net_now - (prev_long - prev_short)

            # Skip empty/zero rows if the API returned a blank record
            if long_now == 0 and short_now == 0:
                return ccy, None

            nets = [
                int(float(r.get("noncomm_positions_long_all") or 0))
                - int(float(r.get("noncomm_positions_short_all") or 0))
                for r in rows
            ]
            min_n, max_n = min(nets), max(nets)
            pct52 = int(round(((net_now - min_n) / (max_n - min_n)) * 100)) if max_n > min_n else 50
            signal = "NET LONG" if net_now > 2500 else ("NET SHORT" if net_now < -2500 else "NEUTRAL")
            if pct52 <= 15 and net_now < 0:
                signal = "CROWDED SHORT"
            elif pct52 >= 85 and net_now > 0:
                signal = "CROWDED LONG"

            return ccy, {
                "cftcCode": code,
                "contractName": name,
                "netContracts": net_now,
                "longContracts": long_now,
                "shortContracts": short_now,
                "leveragedFundsNet": net_now,
                "assetManagersNet": int(float(latest.get("comm_positions_long_all") or 0)) - int(float(latest.get("comm_positions_short_all") or 0)),
                "weeklyChange": weekly_chg,
                "percentile52w": pct52,
                "signal": signal,
                "summary": (
                    f"Live CFTC Legacy COT report ({latest.get('report_date_as_yyyy_mm_dd', '')[:10]}): "
                    f"non-commercial speculative funds stand at {net_now:+,} net contracts "
                    f"({long_now:,} Long / {short_now:,} Short, {pct52}th 52-week percentile), "
                    f"weekly change {weekly_chg:+,}."
                ),
            }
        except Exception as e:
            print(f"[WARN] CFTC {ccy} fetch failed: {e}")
            return ccy, None

    with ThreadPoolExecutor(max_workers=8) as ex:
        for ccy, data in ex.map(_fetch_one, CFTC_CODES.items()):
            if data:
                out[ccy] = data
            elif isinstance(prev_profiles.get(ccy), dict) and prev_profiles[ccy].get("cot"):
                out[ccy] = prev_profiles[ccy]["cot"]
    print(f"[OK] Live CFTC Legacy COT positioning synced: {len(out)}/8 G8 currencies.")
    return out


def fetch_live_y10_yields():
    """Fetches live 10Y sovereign bond yields from FRED free CSV for all G8 currencies."""
    fred_y10_map = {
        "USD": "DGS10",
        "EUR": "IRLTLT01EZM156N",
        "GBP": "IRLTLT01GBM156N",
        "JPY": "IRLTLT01JPM156N",
        "CHF": "IRLTLT01CHM156N",
        "AUD": "IRLTLT01AUM156N",
        "NZD": "IRLTLT01NZM156N",
        "CAD": "IRLTLT01CAM156N",
    }
    out = {}

    def _fetch_one(item):
        ccy, sid = item
        val, _ = fetch_fred_latest(sid)
        return ccy, round(val, 2) if val is not None else None

    with ThreadPoolExecutor(max_workers=8) as ex:
        for ccy, val in ex.map(_fetch_one, fred_y10_map.items()):
            if val is not None:
                out[ccy] = val
    print(f"[OK] Live 10Y yields synced from FRED: {len(out)}/8 G8 currencies.")
    return out


def fetch_live_bis_reer():
    """Fetches official BIS Broad Real Effective Exchange Rate (REER) from FRED and computes 5Y deviation."""
    fred_reer_map = {
        "USD": "RBUSBIS",
        "EUR": "RBXMBIS",
        "GBP": "RBGBBIS",
        "JPY": "RBJPBIS",
        "CHF": "RBCHBIS",
        "AUD": "RBAUBIS",
        "NZD": "RBNZBIS",
        "CAD": "RBCABIS",
    }
    out = {}

    def _fetch_one(item):
        ccy, sid = item
        try:
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
            lines = [ln.strip() for ln in _http_get_text(url, timeout=8).splitlines() if ln.strip()]
            vals = []
            for ln in reversed(lines[1:]):
                parts = ln.split(",")
                if len(parts) >= 2 and parts[1] not in ("", "."):
                    vals.append(float(parts[1]))
                    if len(vals) >= 60:  # ultimii 5 ani (date lunare BIS)
                        break
            if len(vals) >= 12:
                latest = vals[0]
                avg_5y = sum(vals) / len(vals)
                if avg_5y:
                    dev_pct = round(((latest - avg_5y) / avg_5y) * 100.0, 2)
                    label = "UNDERVALUED" if dev_pct <= -3.0 else ("OVERVALUED" if dev_pct >= 3.0 else "FAIR VALUE")
                    return ccy, (label, dev_pct)
        except Exception:
            pass
        return ccy, None

    with ThreadPoolExecutor(max_workers=8) as ex:
        for ccy, res in ex.map(_fetch_one, fred_reer_map.items()):
            if res is not None:
                out[ccy] = res
    print(f"[OK] Live BIS REER synced from FRED: {len(out)}/8 G8 currencies.")
    return out
def _normalize_title_key(title):
    t = (title or "").lower()
    t = t.replace("m/m", "mom").replace("y/y", "yoy").replace("q/q", "qoq")
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    return t


def _classify_pillar(title):
    t = (title or "").lower()
    if any(k in t for k in ("cpi", "ppi", "pce", "inflation", "price", "wage", "earnings", "eci", "cgpi", "deflator")):
        return "INFLATION"
    if any(k in t for k in ("payroll", "nfp", "unemployment", "employment", "jobless", "claimant", "jolts", "adp", "jobs/applications", "labor cost", "labour cost")):
        return "LABOR"
    return "GROWTH"


MAIN_ALLOWED_KEYWORDS = {
    "USD": (
        "core pce", "pce price", "cpi", "inflation rate", "ppi", "producer price",
        "ism services prices", "ism manufacturing prices", "michigan 1y", "michigan inflation", "employment cost index", "eci",
        "gdp", "retail sales", "ism manufacturing pmi", "ism manufacturing new orders", "ism services pmi",
        "durable goods", "industrial production", "consumer confidence", "consumer sentiment", "personal spending",
        "building permits", "housing starts", "current account", "balance of trade",
        "nonfarm payroll", "nfp", "unemployment rate", "average hourly earnings", "jolts", "adp",
        "initial jobless", "continuing jobless", "ism manufacturing employment",
    ),
    "EUR": (
        "hicp", "cpi", "inflation rate", "ppi", "producer price",
        "pmi", "ifo", "gdp", "zew", "retail sales", "industrial production",
        "economic sentiment", "industrial sentiment", "services sentiment", "consumer confidence",
        "current account", "balance of trade", "loans to households", "loans to companies",
        "unemployment change", "unemployment rate", "negotiated wage", "employment change",
    ),
    "GBP": (
        "cpi", "inflation rate", "services inflation", "ppi",
        "gdp", "pmi", "retail sales", "industrial production", "manufacturing production",
        "manufacturing output", "consumer confidence", "factory orders", "current account",
        "balance of trade", "goods trade balance",
        "average earnings", "claimant count", "unemployment rate",
    ),
    "JPY": (
        "tokyo core cpi", "tokyo cpi", "national core cpi", "core-core cpi", "inflation rate", "cgpi", "ppi",
        "tankan", "gdp", "retail sales", "industrial production", "consumer confidence",
        "machinery orders", "current account", "balance of trade", "exports yoy",
        "shunto", "labor cash earnings", "average cash earnings", "unemployment rate", "jobs/applications",
    ),
    "CHF": (
        "cpi", "inflation rate", "producer", "import prices",
        "gdp", "kof", "pmi", "consumer confidence", "retail sales", "current account", "balance of trade",
        "unemployment rate",
    ),
    "AUD": (
        "cpi", "trimmed mean", "weighted median", "ppi", "wage price index",
        "gdp", "retail sales", "consumer confidence", "ai group", "trade balance", "balance of trade",
        "building permits", "building approvals", "current account",
        "employment change", "full-time employment", "unemployment rate", "nab business", "business confidence",
    ),
    "NZD": (
        "cpi", "non-tradables", "inflation expectations",
        "gdp", "dairy", "gdt", "retail sales", "pmi", "anz business", "business confidence",
        "consumer confidence", "building permits", "trade balance", "balance of trade", "current account",
        "employment change", "unemployment rate", "labor cost index", "labour cost index",
    ),
    "CAD": (
        "cpi", "inflation rate", "ppi", "business outlook",
        "gdp", "retail sales", "ivey pmi", "business confidence", "housing starts",
        "trade balance", "balance of trade", "building permits", "current account",
        "employment change", "unemployment rate", "average hourly wages",
    ),
}


def _is_main_indicator(ccy, title):
    t = (title or "").lower()
    if any(bad in t for bad in ("auction", "bill", "bond", "note", "speaks", "speech", "mba ", "redbook", "baker hughes", "api crude", "eia crude")):
        return False
    allowed = MAIN_ALLOWED_KEYWORDS.get(ccy, ())
    return any(kw in t for kw in allowed)


def fetch_forexfactory_xml_backup():
    """Fetches ForexFactory XML (thisweek + nextweek) as backup for recent releases."""
    urls = [
        "https://nfs.faireconomy.media/ff_calendar_thisweek.xml",
        "https://nfs.faireconomy.media/ff_calendar_nextweek.xml",
    ]
    backup = {}
    for ff_url in urls:
        try:
            xml_text = _http_get_text(ff_url, timeout=8)
            root = ET.fromstring(xml_text)
            for ev in root.findall("event"):
                ccy = (ev.findtext("country") or "").strip().upper()
                title = (ev.findtext("title") or "").strip()
                actual = (ev.findtext("actual") or "").strip()
                forecast = (ev.findtext("forecast") or "").strip()
                previous = (ev.findtext("previous") or "").strip()
                date_str = (ev.findtext("date") or "").strip()
                if ccy in G8_CURRENCIES and actual:
                    key = (ccy, _normalize_title_key(title))
                    backup[key] = {
                        "title": title,
                        "actual": actual,
                        "forecast": forecast or "—",
                        "previous": previous or "—",
                        "lastReleaseDate": date_str,
                        "lastReleaseUtc": date_str,
                        "source": "ForexFactory",
                    }
        except Exception:
            continue
    return backup


def fetch_rss_calendar_fallback():
    """Lightweight RSS fallback (Investing / MarketWatch / TradingEconomics) without API keys."""
    rss_urls = [
        "https://www.investing.com/rss/news_285.rss",
        "https://feeds.marketwatch.com/marketwatch/topstories/",
        "https://tradingeconomics.com/rss/news.aspx",
    ]
    items = []
    for url in rss_urls:
        try:
            xml_text = _http_get_text(url, timeout=7)
            root = ET.fromstring(xml_text)
            for it in root.findall(".//item")[:25]:
                title = (it.findtext("title") or "").strip()
                link = (it.findtext("link") or "").strip()
                pub = (it.findtext("pubDate") or "").strip()
                raw_desc = (it.findtext("description") or "").strip()
                desc = re.sub(r"<[^>]+>", " ", raw_desc)
                desc = re.sub(r"\s+", " ", desc).strip()
                if title:
                    items.append({
                        "title": title,
                        "url": link,
                        "publishedAt": pub,
                        "description": desc[:1200] if desc else title,
                    })
        except Exception:
            continue
    return items


def fetch_economic_calendar_90d(existing_scorecards=None):
    """Pulls TradingView Economic Calendar (priority 30d + backup 180d) with FF XML & anti-regression."""
    now_utc = datetime.now(timezone.utc)
    scorecards = {c: [] for c in G8_CURRENCIES}
    existing = existing_scorecards if isinstance(existing_scorecards, dict) else {}
    ff_backup = fetch_forexfactory_xml_backup()
    all_events = []

    windows = [
        (now_utc - timedelta(days=30), now_utc + timedelta(days=14)),   # Priority recent window (avoids TV truncation)
        (now_utc - timedelta(days=180), now_utc - timedelta(days=29)), # Historical window for quarterly indicators
    ]

    for start_dt, end_dt in windows:
        f_iso = start_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        t_iso = end_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        for c_code in TV_COUNTRY_MAP:
            try:
                url = (
                    "https://economic-calendar.tradingview.com/events"
                    f"?from={urllib.parse.quote(f_iso)}&to={urllib.parse.quote(t_iso)}&countries={c_code}"
                )
                raw = _http_get_text(
                    url,
                    timeout=10,
                    headers={"Origin": "https://www.tradingview.com", "Referer": "https://www.tradingview.com/"},
                )
                payload = json.loads(raw)
                for ev in payload.get("result", []):
                    ccy = TV_COUNTRY_MAP.get(str(ev.get("country", "")).upper())
                    if not ccy:
                        continue
                    title = (ev.get("title") or "").strip()
                    actual = "" if ev.get("actual") is None else f"{ev.get('actual')}{ev.get('unit') or ''}"
                    forecast = "" if ev.get("forecast") is None else f"{ev.get('forecast')}{ev.get('unit') or ''}"
                    previous = "" if ev.get("previous") is None else f"{ev.get('previous')}{ev.get('unit') or ''}"
                    imp_num = ev.get("importance", 0)
                    impact = "HIGH" if imp_num >= 1 else ("MEDIUM" if imp_num == 0 else "LOW")
                    if impact == "LOW":
                        continue
                    ts = ev.get("date") or ""
                    all_events.append({
                        "currency": ccy,
                        "title": title,
                        "actual": actual,
                        "forecast": forecast or "—",
                        "previous": previous or "—",
                        "impact": impact,
                        "pillar": _classify_pillar(title),
                        "timestampUtc": ts,
                        "lastReleaseUtc": ts,
                        "lastReleaseDate": ts[:10] if ts else "",
                        "source": "TradingView",
                    })
            except Exception:
                continue

    print(f"[OK] TradingView Economic Calendar synced (per-country): {len(all_events)} real G8 events.")

    # Group by (ccy, normalized_title) keeping newest actual + up to 10-print history
    by_key = {}
    for ev in sorted(all_events, key=lambda x: x.get("lastReleaseUtc") or "", reverse=True):
        key = (ev["currency"], _normalize_title_key(ev["title"]))
        if key not in by_key:
            by_key[key] = {**ev, "history": []}
        if ev.get("actual"):
            if not by_key[key].get("actual"):
                by_key[key]["actual"] = ev["actual"]
                by_key[key]["forecast"] = ev["forecast"]
                by_key[key]["previous"] = ev["previous"]
                by_key[key]["lastReleaseUtc"] = ev["lastReleaseUtc"]
                by_key[key]["lastReleaseDate"] = ev["lastReleaseDate"]
            if len(by_key[key]["history"]) < 10:
                by_key[key]["history"].append({
                    "date": ev["lastReleaseDate"],
                    "actual": ev["actual"],
                    "forecast": ev["forecast"],
                    "previous": ev["previous"],
                })

    # Apply ForexFactory XML backup if newer or missing
    for key, ff_ev in ff_backup.items():
        if key in by_key:
            cur_dt = parse_date_safe(by_key[key].get("lastReleaseUtc"))
            ff_dt = parse_date_safe(ff_ev.get("lastReleaseUtc"))
            if (not by_key[key].get("actual")) or (ff_dt and cur_dt and ff_dt > cur_dt):
                by_key[key]["actual"] = ff_ev["actual"]
                by_key[key]["forecast"] = ff_ev["forecast"]
                by_key[key]["previous"] = ff_ev["previous"]
                by_key[key]["lastReleaseDate"] = ff_ev["lastReleaseDate"]
                by_key[key]["lastReleaseUtc"] = ff_ev["lastReleaseUtc"]
                by_key[key]["source"] = "ForexFactory"

    # Anti-regression against existing scorecards in feed.json
    for ccy in G8_CURRENCIES:
        for old_row in existing.get(ccy, []):
            key = (ccy, _normalize_title_key(old_row.get("title")))
            old_dt = parse_date_safe(old_row.get("lastReleaseUtc") or old_row.get("lastReleaseDate"))
            if key not in by_key and old_row.get("actual"):
                by_key[key] = old_row
            elif key in by_key and old_row.get("actual"):
                new_dt = parse_date_safe(by_key[key].get("lastReleaseUtc") or by_key[key].get("lastReleaseDate"))
                if (not by_key[key].get("actual")) or (old_dt and new_dt and old_dt > new_dt):
                    by_key[key] = old_row

    for (ccy, _), row in by_key.items():
        if row.get("actual") and _is_main_indicator(ccy, row.get("title")):
            scorecards[ccy].append(row)

    for ccy in G8_CURRENCIES:
        scorecards[ccy].sort(
            key=lambda r: (
                0 if (r.get("impact") or "").upper() == "HIGH" else 1,
                -(parse_date_safe(r.get("lastReleaseUtc") or r.get("lastReleaseDate")).timestamp()
                  if parse_date_safe(r.get("lastReleaseUtc") or r.get("lastReleaseDate")) else 0),
            )
        )

    return {"scorecards": scorecards, "events": all_events[:200]}


def _extract_metric_from_scorecard(rows, keywords):
    """Extracts the latest numeric 'actual' value from scorecard rows matching any keyword."""
    for r in rows:
        title_low = (r.get("title") or "").lower()
        if any(k in title_low for k in keywords):
            m = re.search(r"(-?\d+(?:\.\d+)?)", str(r.get("actual") or ""))
            if m:
                try:
                    return round(float(m.group(1)), 2)
                except ValueError:
                    pass
    return None


def _parse_num_simple(val_str):
    if val_str is None:
        return None
    s = str(val_str).strip().replace(",", "")
    if not s or s in ("—", "-", "Pending", "N/A"):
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


def _score_macro_pillar(rows, pillar_name, now_utc):
    """Scores INFLATION / GROWTH / LABOR with extra weight for HIGH impact and <= 7 days old."""
    beats, misses = 0, 0
    weighted_sum = 0.0
    total_weight = 0.0

    for r in rows:
        if (r.get("pillar") or "").upper() != pillar_name:
            continue
        a = _parse_num_simple(r.get("actual"))
        f = _parse_num_simple(r.get("forecast"))
        p = _parse_num_simple(r.get("previous"))
        ref = f if f is not None else p
        if a is None or ref is None:
            continue

        # Ponderea după impact: HIGH cântărește dublu față de MEDIUM
        impact_w = 2.0 if (r.get("impact") or "").upper() == "HIGH" else 1.0

        # Ponderea după prospețime: ultimele 7 zile (NEW) cântăresc 1.8x
        dt = parse_date_safe(r.get("lastReleaseUtc") or r.get("lastReleaseDate"))
        recency_w = 1.8 if (dt and (now_utc - dt).days <= 7) else 1.0
        w = impact_w * recency_w

        title_low = (r.get("title") or "").lower()
        is_inverse = any(k in title_low for k in ("unemployment", "jobless", "claimant"))

        if a > ref:
            if is_inverse:
                misses += 1
                weighted_sum -= w
            else:
                beats += 1
                weighted_sum += w
        elif a < ref:
            if is_inverse:
                beats += 1
                weighted_sum += w
            else:
                misses += 1
                weighted_sum -= w

        total_weight += w

    if total_weight == 0:
        return 50, 0, 0

    pillar_score = max(10, min(95, int(round(50 + (weighted_sum / total_weight) * 40))))
    return pillar_score, beats, misses


def recalculate_dynamic_g8_profiles(existing_profiles, cross_asset, economic_calendar, cot_map, stories=None):
    """Recalculates live policy (TradingView/FRED), cpi, unemp, y10, real10y, BIS REER, COT and full 30-pillar G8 institutional score (1-100)."""
    profiles_out = {}
    scorecards = economic_calendar.get("scorecards", {})
    live_policy_map = fetch_live_policy_rates(economic_calendar)
    live_y10 = fetch_live_y10_yields()
    live_reer = fetch_live_bis_reer()
    us_y2, _ = fetch_fred_latest("DGS2")
    us_curve, _ = fetch_fred_latest("T10Y2Y")
    now_utc = datetime.now(timezone.utc)
    vix = float((cross_asset or {}).get("vix") or 18.0)
    vix3m = float((cross_asset or {}).get("vix3m") or vix)
    vix_term = vix3m - vix
    wti = float((cross_asset or {}).get("wtiOil") or 75.0)
    gold = float((cross_asset or {}).get("goldSpot") or 2600.0)
    hy_bps = float((cross_asset or {}).get("hySpreadBps") or 320.0)
    sp500_chg = float((cross_asset or {}).get("sp500ChgPct") or 0.0)
    is_risk_off = (cross_asset or {}).get("regime") == "RISK-OFF" or vix >= 19.0
    news_list = stories if isinstance(stories, list) else []

    hawk_words = ("hawkish", "restrictive", "price stability", "elevated", "sticky", "patient", "higher-for-longer", "hike", "tight")
    dove_words = ("dovish", "accommodative", "cut", "easing", "slowdown", "contraction", "slack", "recession", "lower")

    def _clamp(val, lo=5, hi=98):
        return max(lo, min(hi, int(round(val))))

    def _sub_score_keywords(rows, keywords):
        """Scores a specific subset of macro releases with HIGH (2x) and <=7d NEW (1.8x) weighting."""
        w_sum, w_tot = 0.0, 0.0
        for r in rows:
            t = (r.get("title") or "").lower()
            if not any(k in t for k in keywords):
                continue
            a = _parse_num_simple(r.get("actual"))
            f = _parse_num_simple(r.get("forecast"))
            p = _parse_num_simple(r.get("previous"))
            ref = f if f is not None else p
            if a is None or ref is None:
                continue
            imp_w = 2.0 if (r.get("impact") or "").upper() == "HIGH" else 1.0
            dt = parse_date_safe(r.get("lastReleaseUtc") or r.get("lastReleaseDate"))
            rec_w = 1.8 if (dt and (now_utc - dt).days <= 7) else 1.0
            w = imp_w * rec_w
            is_inv = any(k in t for k in ("unemployment", "jobless", "claimant"))
            if a > ref:
                w_sum += (-w if is_inv else w)
            elif a < ref:
                w_sum += (w if is_inv else -w)
            w_tot += w
        if w_tot == 0:
            return 50
        return _clamp(50 + (w_sum / w_tot) * 40, 10, 95)

    for ccy in G8_CURRENCIES:
        prof = dict(existing_profiles.get(ccy) or {})
        rows = scorecards.get(ccy, [])

        live_cpi = _extract_metric_from_scorecard(
            rows, ("headline cpi yoy", "hicp headline cpi yoy", "quarterly cpi yoy", "national core cpi yoy", "inflation rate yoy")
        )
        live_unemp = _extract_metric_from_scorecard(rows, ("unemployment rate",))

        if ccy in live_policy_map:
            prof["policy"] = live_policy_map[ccy]
        elif "policy" not in prof:
            prof["policy"] = None
        if live_cpi is not None:
            prof["cpi"] = live_cpi
        if live_unemp is not None:
            prof["unemp"] = live_unemp
        if ccy in live_y10:
            prof["y10"] = live_y10[ccy]
        prof["real10y"] = round(float(prof.get("y10") or 0) - float(prof.get("cpi") or 0), 2)

        if ccy in live_reer:
            prof["reerValuation"], prof["reerDeviationPct"] = live_reer[ccy]

        if ccy in cot_map:
            prof["cot"] = cot_map[ccy]

        policy_v = float(prof.get("policy") or 0.0)
        y10_v = float(prof.get("y10") or 0.0)
        real10_v = float(prof.get("real10y") or 0.0)
        cpi_v = float(prof.get("cpi") or 2.5)
        unemp_v = float(prof.get("unemp") or 4.5)
        hd_score = float((prof.get("hawkDove") or {}).get("score") or 0.0)
        stmt_blob = f"{prof.get('theRead', '')} {prof.get('whatChanged', '')} {prof.get('stance', '')}".lower()
        h_hits = sum(stmt_blob.count(w) for w in hawk_words)
        d_hits = sum(stmt_blob.count(w) for w in dove_words)

        cot = prof.get("cot") or {}
        pct52 = float(cot.get("percentile52w") or 50.0)
        wk_chg = float(cot.get("weeklyChange") or 0.0)
        net_c = float(cot.get("netContracts") or 0.0)
        lev_net = float(cot.get("leveragedFundsNet") or 0.0)
        am_net = float(cot.get("assetManagersNet") or 0.0)

        corr = dict(prof.get("correlations") or {})
        base_vix_beta = float(corr.get("vix") or 0.0)
        base_wti_beta = float(corr.get("wti") or 0.0)
        base_gold_beta = float(corr.get("gold") or 0.0)
        base_sp_beta = float(corr.get("sp500") or 0.0)

        # Ajustare dinamică ușoară a corelațiilor în funcție de regimul live de piață
        regime_mult = 1.15 if is_risk_off else 0.90
        vix_beta = round(max(-0.95, min(0.95, base_vix_beta * regime_mult)), 2)
        wti_beta = round(max(-0.95, min(0.95, base_wti_beta * (1.10 if wti >= 78.0 else 0.95))), 2)
        gold_beta = round(max(-0.95, min(0.95, base_gold_beta * (1.10 if gold >= 2600.0 else 0.95))), 2)
        sp_beta = round(max(-0.95, min(0.95, base_sp_beta * (1.10 if abs(sp500_chg) >= 0.8 else 0.95))), 2)
        prof["correlations"] = {
            "vix": vix_beta,
            "wti": wti_beta,
            "gold": gold_beta,
            "sp500": sp_beta,
        }
        reer_dev = float(prof.get("reerDeviationPct") or 0.0)

        # Macro pillar counts (with HIGH 2x & NEW <=7d 1.8x weighting)
        inf_rel_score, inf_b, inf_m = _score_macro_pillar(rows, "INFLATION", now_utc)
        gro_rel_score, gro_b, gro_m = _score_macro_pillar(rows, "GROWTH", now_utc)
        lab_rel_score, lab_b, lab_m = _score_macro_pillar(rows, "LABOR", now_utc)

        # 7d & 30d Economic Surprise calculations
        b7, m7, b30, m30, hi_b, hi_m = 0, 0, 0, 0, 0, 0
        for r in rows:
            dt = parse_date_safe(r.get("lastReleaseUtc") or r.get("lastReleaseDate"))
            age_days = (now_utc - dt).days if dt else 999
            a = _parse_num_simple(r.get("actual"))
            f = _parse_num_simple(r.get("forecast"))
            p = _parse_num_simple(r.get("previous"))
            ref = f if f is not None else p
            if a is None or ref is None:
                continue
            is_inv = any(k in (r.get("title") or "").lower() for k in ("unemployment", "jobless", "claimant"))
            is_beat = (a < ref) if is_inv else (a > ref)
            is_miss = (a > ref) if is_inv else (a < ref)
            if (r.get("impact") or "").upper() == "HIGH":
                hi_b += int(is_beat)
                hi_m += int(is_miss)
            if age_days <= 30:
                b30 += int(is_beat)
                m30 += int(is_miss)
            if age_days <= 7:
                b7 += int(is_beat)
                m7 += int(is_miss)

        # News wire sentiment (all vs high-impact)
        bull_n, bear_n, bull_hi, bear_hi = 0, 0, 0, 0
        for s in news_list:
            if not isinstance(s, dict):
                continue
            if (s.get("currency") or "").upper() == ccy:
                d = (s.get("dir") or "").upper()
                is_hi = (s.get("impact") or "").upper() == "HIGH"
                if d == "BULLISH":
                    bull_n += 1
                    bull_hi += int(is_hi)
                elif d == "BEARISH":
                    bear_n += 1
                    bear_hi += int(is_hi)

        # ==========================================================
        # 30 LIVE INSTITUTIONAL PILLARS (each scaled 5..98)
        # ==========================================================
        pillars_30 = {
            # --- Monetary Policy & Central Bank (1-5) ---
            "p01_policyRateLevel": _clamp(30 + policy_v * 11.0),
            "p02_hawkDoveMeter": _clamp(50 + hd_score * 5.0),
            "p03_policyStatementTone": _clamp(50 + (h_hits - d_hits) * 4.5),
            "p04_policyStanceBias": 78 if "hawk" in stmt_blob else (24 if "dov" in stmt_blob or "easing" in stmt_blob else 50),
            "p05_cbRateDecisionMomentum": _sub_score_keywords(rows, ("rate decision", "bank rate", "cash rate", "deposit facility", "ocr")),

            # --- Yields, Curve & Carry (6-10) ---
            "p06_nominal10yYield": _clamp(30 + y10_v * 10.5),
            "p07_real10yYield": _clamp(50 + real10_v * 18.0),
            "p08_shortEnd2yProxy": _clamp(32 + (float(us_y2) if (ccy == "USD" and us_y2 is not None) else policy_v) * 11.0),
            "p09_yieldCurve10y2y": _clamp(50 + (float(us_curve) if us_curve is not None else (y10_v - policy_v)) * 18.0),
            "p10_carryAttractiveness": _clamp(40 + policy_v * 7.5 + real10_v * 10.0),

            # --- Inflation Dynamics (11-15) ---
            "p11_headlineCpiLevel": _clamp(50 + (cpi_v - 2.0) * 8.0),
            "p12_inflationReleasesAll": inf_rel_score,
            "p13_coreInflationMomentum": _sub_score_keywords(rows, ("core cpi", "core pce", "trimmed mean", "cpi-trim", "cpi-median", "services cpi")),
            "p14_ppiProducerPrices": _sub_score_keywords(rows, ("ppi", "producer price", "cgpi")),
            "p15_wageInflationPressure": _sub_score_keywords(rows, ("earnings", "wage", "eci", "shunto", "labor cost")),

            # --- Growth & Activity (16-20) ---
            "p16_growthReleasesAll": gro_rel_score,
            "p17_gdpExpansionMomentum": _sub_score_keywords(rows, ("gdp",)),
            "p18_pmiAndBusinessSurveys": _sub_score_keywords(rows, ("pmi", "ism", "ifo", "zew", "tankan", "kof", "nab", "anz", "ivey")),
            "p19_consumerAndRetail": _sub_score_keywords(rows, ("retail sales", "consumer confidence", "consumer sentiment", "personal spending")),
            "p20_tradeAndCurrentAccount": _sub_score_keywords(rows, ("trade balance", "balance of trade", "current account", "exports", "industrial production")),

            # --- Labor Market & Macro Surprises (21-24) ---
            "p21_unemploymentTightness": _clamp(50 + (4.5 - unemp_v) * 10.0),
            "p22_laborReleasesAll": lab_rel_score,
            "p23_economicSurprise7d": _clamp(((b7 - m7) / max(1, b7 + m7)) * 42 + 50, 10, 95),
            "p24_economicSurprise30d": _clamp(((b30 - m30) / max(1, b30 + m30)) * 42 + 50, 10, 95),

            # --- CFTC Positioning, News & Cross-Asset Risk (25-30) ---
            "p25_cftcNetPercentile52w": _clamp(pct52),
            "p26_cftcWeeklyMomentum": _clamp(50 + (wk_chg / 2500.0) * 12.0, 15, 90),
            "p27_cftcSmartMoneyFlow": _clamp(50 + ((lev_net + am_net) / 20000.0) * 12.0, 15, 90),
            "p28_newsWireSentiment": _clamp(((bull_n - bear_n) / max(1, bull_n + bear_n)) * 38 + 50, 15, 95),
            "p29_riskRegimeVixAndCredit": _clamp(50 + ((vix_beta * 22.0) if is_risk_off else (-vix_beta * 14.0)) + (vix_beta * ((hy_bps - 320.0) / 80.0) * 6.0) + (sp_beta * sp500_chg * 2.5) + (vix_term * -1.2)),
            "p30_commoditiesAndBisReer": _clamp(50 + (wti_beta * ((wti - 72.0) / 15.0) * 8.0) + (gold_beta * ((gold - 2500.0) / 300.0) * 6.0) + max(-12.0, min(12.0, -reer_dev * 0.9))),
        }

        if ccy == "USD" and us_y2 is not None:
            prof["y2"] = round(float(us_y2), 2)
        if us_curve is not None:
            prof["yieldCurve10y2y"] = round(float(us_curve), 2)

        # Equal-weighted average of all 30 live pillars (1-100)
        total_score = int(round(sum(pillars_30.values()) / len(pillars_30)))
        prof["score"] = max(5, min(98, total_score))
        prof["bias"] = "BULLISH" if prof["score"] >= 60 else ("BEARISH" if prof["score"] <= 38 else "NEUTRAL")
        prof["scoreBreakdown"] = {
            **pillars_30,
            "pillarCount": len(pillars_30),
            "centralBankPolicy": int(round((pillars_30["p01_policyRateLevel"] + pillars_30["p02_hawkDoveMeter"] + pillars_30["p03_policyStatementTone"]) / 3)),
            "yieldsAndCarry": int(round((pillars_30["p06_nominal10yYield"] + pillars_30["p07_real10yYield"] + pillars_30["p10_carryAttractiveness"]) / 3)),
            "inflationDynamics": pillars_30["p12_inflationReleasesAll"],
            "growthDynamics": pillars_30["p16_growthReleasesAll"],
            "laborAndMacroReleases": pillars_30["p22_laborReleasesAll"],
            "economicSurprise30d": pillars_30["p24_economicSurprise30d"],
            "cftcInstitutionalFlows": pillars_30["p25_cftcNetPercentile52w"],
            "newsSentiment": pillars_30["p28_newsWireSentiment"],
            "reerAndRiskRegime": int(round((pillars_30["p29_riskRegimeVixAndCredit"] + pillars_30["p30_commoditiesAndBisReer"]) / 2)),
            "beatsCount": inf_b + gro_b + lab_b,
            "missesCount": inf_m + gro_m + lab_m,
            "highImpactBeats": hi_b,
            "highImpactMisses": hi_m,
            "highImpactNewsBull": bull_hi,
            "highImpactNewsBear": bear_hi,
        }

        profiles_out[ccy] = prof

    return profiles_out


def apply_overrides(economic_calendar):
    """Optional overrides.json support in repo root."""
    if not os.path.exists(OVERRIDES_PATH):
        return
    try:
        with open(OVERRIDES_PATH, "r", encoding="utf-8") as f:
            ov = json.load(f)
        scorecards = economic_calendar.get("scorecards", {})
        for ccy, items in (ov or {}).items():
            if ccy not in scorecards or not isinstance(items, dict):
                continue
            for row in scorecards[ccy]:
                title = row.get("title")
                if title in items and isinstance(items[title], dict):
                    row.update(items[title])
        print("[OK] overrides.json applied.")
    except Exception as e:
        print(f"[WARN] overrides.json skipped: {e}")


CB_RSS_FEEDS = {
    "USD": "https://www.federalreserve.gov/feeds/press_all.xml",
    "EUR": "https://www.ecb.europa.eu/rss/press.html",
    "GBP": "https://www.bankofengland.co.uk/rss/news",
    "JPY": "https://www.boj.or.jp/en/rss/whatsnew.xml",
    "CHF": "https://www.snb.ch/en/rss/news",
    "AUD": "https://www.rba.gov.au/rss/rss-cb-media-releases.xml",
    "NZD": "https://www.rbnz.govt.nz/rss/news-releases",
    "CAD": "https://www.bankofcanada.ca/content_type/press-releases/feed/",
}


def fetch_central_bank_rss_updates():
    """Fetches latest official central bank RSS items for all G8 currencies."""
    updates = {c: [] for c in G8_CURRENCIES}

    def _fetch_ccy(item):
        ccy, url = item
        items = []
        try:
            xml_text = _http_get_text(url, timeout=8)
            root = ET.fromstring(xml_text)
            for node in root.findall(".//item")[:8]:
                title = (node.findtext("title") or "").strip()
                link = (node.findtext("link") or "").strip()
                pub = (node.findtext("pubDate") or "").strip()
                if title:
                    items.append({"title": title, "url": link, "pubDate": pub})
            if not items:
                for node in root.findall(".//{http://www.w3.org/2005/Atom}entry")[:8]:
                    title_el = node.find("{http://www.w3.org/2005/Atom}title")
                    pub_el = node.find("{http://www.w3.org/2005/Atom}updated")
                    title = (title_el.text or "").strip() if title_el is not None else ""
                    pub = (pub_el.text or "").strip() if pub_el is not None else ""
                    if title:
                        items.append({"title": title, "url": url, "pubDate": pub})
        except Exception as e:
            print(f"[WARN] CB RSS {ccy} failed: {e}")
        return ccy, items

    with ThreadPoolExecutor(max_workers=8) as ex:
        for ccy, items in ex.map(_fetch_ccy, CB_RSS_FEEDS.items()):
            updates[ccy] = items
    return updates

_DISCOVERED_GEMINI_MODELS = None


def _discover_gemini_models(api_key):
    """Queries ListModels once per run so we never hit 404 on retired model names."""
    global _DISCOVERED_GEMINI_MODELS
    if _DISCOVERED_GEMINI_MODELS is not None:
        return _DISCOVERED_GEMINI_MODELS
    found = []
    for ver in ("v1beta", "v1"):
        try:
            url = f"https://generativelanguage.googleapis.com/{ver}/models?key={api_key}"
            data = json.loads(_http_get_text(url, timeout=5))
            for m in data.get("models", []):
                methods = m.get("supportedGenerationMethods") or []
                name = (m.get("name") or "").replace("models/", "")
                if "generateContent" in methods and "flash" in name.lower():
                    found.append((ver, name))
            if found:
                break
        except Exception as e:
            print(f"[WARN] Gemini ListModels ({ver}) failed: {e}")
    # Fallback list if ListModels is unavailable
    if not found:
        found = [
            ("v1beta", "gemini-2.5-flash"),
            ("v1beta", "gemini-2.0-flash"),
        ]
    _DISCOVERED_GEMINI_MODELS = found[:3]
    print(f"[OK] Gemini models discovered: {[m for _, m in _DISCOVERED_GEMINI_MODELS]}")
    return _DISCOVERED_GEMINI_MODELS
            data = json.loads(_http_get_text(url, timeout=10))
            for m in data.get("models", []):
                methods = m.get("supportedGenerationMethods") or []
                name = (m.get("name") or "").replace("models/", "")
                if "generateContent" in methods and "flash" in name.lower():
                    found.append((ver, name))
            if found:
                break
        except Exception as e:
            print(f"[WARN] Gemini ListModels ({ver}) failed: {e}")
    # Fallback list if ListModels is unavailable
    if not found:
        found = [
            ("v1beta", "gemini-2.5-flash"),
            ("v1beta", "gemini-2.0-flash"),
            ("v1beta", "gemini-1.5-flash-latest"),
            ("v1", "gemini-2.5-flash"),
        ]
    _DISCOVERED_GEMINI_MODELS = found
    print(f"[OK] Gemini models discovered: {[m for _, m in found[:5]]}")
    return found


def _call_gemini_json(prompt, api_key):
    """Calls Gemini REST API using auto-discovered working models and returns parsed JSON dict."""
    candidates = _discover_gemini_models(api_key)
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.25, "responseMimeType": "application/json"},
    }).encode("utf-8")
    last_err = None
    for ver, model in candidates:
        url = f"https://generativelanguage.googleapis.com/{ver}/models/{model}:generateContent?key={api_key}"
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
        except Exception as e:
            last_err = e
            continue
    raise last_err


def maybe_refresh_ai_profiles_with_gemini(profiles, cross_asset, cb_updates):
    """Refreshes AI policy statements, speech scores, readability briefs and dossiers when new CB headlines appear or after 12h."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("[WARN] GEMINI_API_KEY not set; skipping AI refresh.")
        return profiles

    now_iso = datetime.now(timezone.utc).isoformat()
    for ccy in G8_CURRENCIES:
        prof = profiles.get(ccy)
        if not isinstance(prof, dict):
            continue
        cb_items = (cb_updates or {}).get(ccy) or []
        latest_title = cb_items[0]["title"] if cb_items else ""
        prev_title = prof.get("lastCbHeadline", "")
        prev_dossier_dt = parse_date_safe(prof.get("dossierUpdatedAt"))
        hours_since_dossier = (
            (datetime.now(timezone.utc) - prev_dossier_dt).total_seconds() / 3600.0
            if prev_dossier_dt else 999.0
        )

        # Refresh if a NEW official CB headline appeared OR dossier is older than 12 hours
        if (latest_title and latest_title != prev_title) or hours_since_dossier >= 12.0:
            try:
                headlines_txt = "\n".join([f"- {it['title']} ({it.get('pubDate', '')})" for it in cb_items[:5]])
                policy_line = f"{prof.get('policy')}%" if isinstance(prof.get("policy"), (int, float)) else "unverified (do NOT cite a specific rate)"
                prompt = f"""You are an institutional G8 FX Macro Strategist.
Currency: {ccy}
Live Metrics: Score={prof.get('score')}/100 ({prof.get('bias')}), Policy Rate={policy_line}, 10Y Yield={prof.get('y10')}%, Real 10Y={prof.get('real10y')}%, CPI={prof.get('cpi')}%, Unemployment={prof.get('unemp')}%, Cross-Asset Regime={cross_asset.get('regime')} (VIX {cross_asset.get('vix')}).
CRITICAL RULE: Do NOT invent or repeat stale/legacy policy rates (such as 5.75% USD or 4.25% CAD). If a policy rate is marked unverified, describe policy stance qualitatively without quoting a stale number.
Recent Official Central Bank Headlines & Speeches:
{headlines_txt or 'No new RSS headline; refresh analysis strictly on live metrics above.'}

Return ONLY valid JSON with these exact keys:
{{
  "voteSplit": "e.g. 11-1 Hold | Unanimous Cut | 7-2 Hold",
  "theRead": "3-4 sentence policy statement analysis",
  "whatChanged": "1-2 sentences on what shifted",
  "committeeDynamics": "1-2 sentences on vote split / board tone",
  "rateTriggerGuidance": "HIKE TRIGGER / HOLD CONDITION / CUT TRIGGER",
  "views": {{
    "inflation": "2 sentences",
    "growth": "2 sentences",
    "labour": "2 sentences",
    "risk": "2 sentences"
  }},
  "hawkDove": {{
    "score": 0.0,
    "label": "STRONG HAWKISH | LEANING HAWKISH | BALANCED / NEUTRAL | LEANING DOVISH | STRONG DOVISH",
    "rationale": "2 sentences explaining the score",
    "latestSpeeches": ["headline 1", "headline 2"]
  }},
  "readabilityBrief": {{
    "whatCentralBankIsDoing": "2 sentences",
    "whyItMovesCurrency": "2 sentences",
    "howDesksTradeIt": "2 sentences"
  }},
  "thesisHeadline": "short institutional headline",
  "thesisSummary": "2-3 sentence summary",
  "mostImportantDrivers": ["driver 1", "driver 2", "driver 3"],
  "reasons": ["bullish reason 1", "bullish reason 2", "bullish reason 3"],
  "bearishReasons": ["bearish risk 1", "bearish risk 2"],
  "convictionNote": {{
    "level": "High | Moderate | Low",
    "persistencePct": 72,
    "horizon": "short horizon",
    "sizingNote": "1-2 sentences",
    "refuteTrigger": "1 sentence invalidation trigger"
  }}
}}"""
                ai_out = _call_gemini_json(prompt, api_key)
                stmt_changed = False
                speech_changed = False
                brief_changed = False
                dossier_changed = False

                for k in ("voteSplit", "theRead", "whatChanged", "committeeDynamics", "rateTriggerGuidance", "views"):
                    if k in ai_out and ai_out[k] and ai_out[k] != prof.get(k):
                        prof[k] = ai_out[k]
                        stmt_changed = True

                if "hawkDove" in ai_out and ai_out["hawkDove"] and ai_out["hawkDove"] != prof.get("hawkDove"):
                    prof["hawkDove"] = ai_out["hawkDove"]
                    speech_changed = True

                if "readabilityBrief" in ai_out and ai_out["readabilityBrief"] and ai_out["readabilityBrief"] != prof.get("readabilityBrief"):
                    prof["readabilityBrief"] = ai_out["readabilityBrief"]
                    brief_changed = True

                for k in ("thesisHeadline", "thesisSummary", "mostImportantDrivers", "reasons", "bearishReasons", "convictionNote"):
                    if k in ai_out and ai_out[k] and ai_out[k] != prof.get(k):
                        prof[k] = ai_out[k]
                        dossier_changed = True

                if latest_title and latest_title != prev_title:
                    prof["lastCbHeadline"] = latest_title
                if stmt_changed:
                    prof["policyStatementUpdatedAt"] = now_iso
                if speech_changed:
                    prof["lastSpeechAt"] = now_iso
                if brief_changed:
                    prof["readabilityUpdatedAt"] = now_iso
                if dossier_changed:
                    prof["dossierUpdatedAt"] = now_iso
                print(f"[OK] Gemini AI checked {ccy} (changed: stmt={stmt_changed}, speech={speech_changed}, brief={brief_changed}, dossier={dossier_changed}).")
            except Exception as e:
                print(f"[WARN] Gemini AI refresh skipped for {ccy}: {e}")

    return profiles


def main():
    existing = load_existing_feed()
    fx_rates = fetch_fx_rates()
    cross_asset = fetch_cross_asset_regime(existing.get("crossAsset"))
    economic_calendar = fetch_economic_calendar_90d((existing.get("economicCalendar") or {}).get("scorecards"))
    apply_overrides(economic_calendar)
    cot_map = fetch_cftc_cot_all_g8(existing.get("profiles"))
    cb_updates = fetch_central_bank_rss_updates()

    stories = existing.get("stories") or []
    rss_items = fetch_rss_calendar_fallback()
    if rss_items:
        seen = {s.get("title") for s in stories if isinstance(s, dict)}
        for it in rss_items:
            if it["title"] not in seen:
                stories.insert(0, {
                    "title": it["title"],
                    "source": "Macro RSS",
                    "category": "CENTRAL BANKS",
                    "currency": "USD",
                    "dir": "BULLISH",
                    "impact": "MEDIUM",
                    "url": it.get("url", ""),
                    "publishedAt": it.get("publishedAt", ""),
                    "summaryEn": it.get("description") or it["title"],
                    "fullArticleText": it.get("description") or "",
                })
        stories = stories[:150]

    profiles = recalculate_dynamic_g8_profiles(existing.get("profiles") or {}, cross_asset, economic_calendar, cot_map, stories)
    profiles = maybe_refresh_ai_profiles_with_gemini(profiles, cross_asset, cb_updates)
    out = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "fxRates": fx_rates or existing.get("fxRates", {}),
        "crossAsset": cross_asset,
        "economicCalendar": economic_calendar,
        "profiles": profiles,
        "stories": stories,
    }

    with open(FEED_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("[OK] feed.json updated successfully.")


if __name__ == "__main__":
    main()
