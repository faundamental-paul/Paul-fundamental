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
    if any(k in t for k in ("payroll", "nfp", "unemployment", "job", "employment", "wage", "earnings", "jolts", "claimant", "adp")):
        return "LABOR"
    if any(k in t for k in ("rate decision", "interest rate", "cash rate", "deposit facility", "official bank rate", "overnight rate", "fomc", "ecb", "boe", "boj", "snb", "rba", "rbnz", "boc", "minutes")):
        return "CENTRAL BANK"
    return "GROWTH"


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
                    impact = (ev.findtext("impact") or "LOW").strip().upper()
                    if impact not in ("HIGH", "MEDIUM", "LOW"):
                        impact = "LOW"
                    events.append({
                        "currency": ccy,
                        "title": title,
                        "pillar": _classify_pillar(title),
                        "impact": impact,
                        "timestampUtc": "",
                        "date": (ev.findtext("date") or "").strip(),
                        "actual": (ev.findtext("actual") or "").strip(),
                        "forecast": (ev.findtext("forecast") or "").strip(),
                        "previous": (ev.findtext("previous") or "").strip(),
                        "source": "ForexFactory",
                    })
            except Exception as exc:
                print(f"[WARN] ForexFactory XML failed ({ff_url}): {exc}")

    # Merge rolling 10-print scorecards
    scorecards: dict[str, list[dict[str, Any]]] = {}
    for ccy in G8:
        by_title: dict[str, dict[str, Any]] = {}
        for old_row in existing_scorecards.get(ccy) or []:
            if isinstance(old_row, dict) and old_row.get("title"):
                by_title[str(old_row["title"]).strip().lower()] = dict(old_row)

        for ev in events:
            if ev["currency"] != ccy or not ev.get("actual"):
                continue
            key = ev["title"].strip().lower()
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
        scorecards[ccy] = list(by_title.values())[:60]

    print(f"[OK] Economic calendar synced: {len(events)} live G8 events (with FF backup & rolling scorecards).")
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

    for ccy, q in queries:
        url = (
            f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}"
            "&hl=en-US&gl=US&ceid=US:en"
        )
        try:
            xml_text = _http_get_text(url, timeout=10)
            root = ET.fromstring(xml_text)
            for item in root.findall(".//item")[:40]:
                raw_title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub_raw = (item.findtext("pubDate") or "").strip()
                source_el = item.find("source")
                source = (source_el.text or "").strip() if source_el is not None else ""
                if " - " in raw_title:
                    title_part, trailing = raw_title.rsplit(" - ", 1)
                    if not source or trailing.lower() == source.lower():
                        raw_title = title_part.strip()
                        source = source or trailing.strip()
                low_src = source.lower()
                if not any(t1 in low_src for t1 in TIER1_SOURCES):
                    continue
                norm_title = re.sub(r"\W+", " ", raw_title.lower()).strip()
                if not norm_title or norm_title in seen_titles:
                    continue
                seen_titles.add(norm_title)

                pub_iso = now.isoformat()
                if pub_raw:
                    try:
                        pdt = parsedate_to_datetime(pub_raw)
                        if pdt.tzinfo is None:
                            pdt = pdt.replace(tzinfo=dt.timezone.utc)
                        if (now - pdt).total_seconds() > 3 * 86400:
                            continue
                        pub_iso = pdt.isoformat()
                    except Exception:
                        pass

                cat = _classify_news_category(raw_title)
                low_t = raw_title.lower()
                direction = "BULLISH" if any(w in low_t for w in ("hawkish", "hike", "surge", "jump", "beat", "strong", "gain", "rise", "rally", "sticky", "rebound", "climb")) else "BEARISH"
                impact = "HIGH" if any(w in low_t for w in ("fed", "fomc", "ecb", "boe", "boj", "snb", "rba", "rbnz", "boc", "cpi", "inflation", "nfp", "payroll", "rate", "cut", "hike", "tariff", "war", "gdp", "yield", "oil")) else "MEDIUM"
                items.append({
                    "title": raw_title,
                    "source": source or "Tier-1 Wire",
                    "url": link,
                    "publishedAt": pub_iso,
                    "category": cat,
                    "currency": ccy,
                    "dir": direction,
                    "impact": impact,
                    "currencyImpacts": [{"code": ccy, "dir": direction}],
                    "summaryEn": (
                        f"{raw_title} — reported by {source or 'Tier-1 Wire'}. "
                        f"Categorized under {cat} with {impact.lower()} market sensitivity for {ccy}. "
                        f"Institutional desks monitor this development for shifts in central bank rate-path pricing, "
                        f"front-end sovereign yield differentials, and cross-asset volatility transmission."
                    ),
                    "keyTakeaways": [
                        f"Headline driver ({cat}): {raw_title} ({source or 'Tier-1 Wire'}).",
                        f"Policy & yield curve angle: Reprices near-term {ccy} monetary policy expectations and sovereign spread dynamics relative to G8 peers.",
                        f"Cross-asset & flow watch: Assesses spillover into FX implied volatility, risk sentiment (VIX / HY spreads), and institutional CFTC positioning.",
                        f"Tactical desk implication: Monitor upcoming tier-1 {ccy} data releases and central bank commentary for confirmation of directional follow-through.",
                    ],
                })
        except Exception as exc:
            print(f"[WARN] Tier-1 news RSS failed for {ccy}: {exc}")

    items.sort(key=lambda x: x.get("publishedAt") or "", reverse=True)
    print(f"[OK] Tier-1 G8 news wire synced: {len(items)} fresh articles across all 9 categories.")
    return items


def fetch_fred_cross_asset(prev_cross_asset: dict[str, Any]) -> dict[str, Any]:
    """Fetch free public FRED CSV series for VIX, VIX3M, HY Spread, WTI & live Gold Spot."""
    out = dict(prev_cross_asset or {"regime": "RISK-OFF", "vix": 20.4, "vix3m": 21.8, "hySpreadBps": 342, "wtiOil": 79.85, "goldSpot": 2684.5})
    series_map = {
        "vix": "VIXCLS",
        "vix3m": "VXVCLS",
        "hySpreadBps": "BAMLH0A0HYM2",
        "wtiOil": "DCOILWTICO",
    }
    for key, sid in series_map.items():
        try:
            csv_text = _http_get_text(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=8)
            lines = [ln.strip() for ln in csv_text.splitlines() if ln.strip() and not ln.startswith(("DATE", "observation_date"))]
            for ln in reversed(lines):
                parts = ln.split(",")
                if len(parts) == 2 and parts[1] not in ("", "."):
                    try:
                        val = float(parts[1])
                    except ValueError:
                        continue
                    out[key] = round(val * 100) if (key == "hySpreadBps" and val < 25) else round(val, 2)
                    break
        except Exception as exc:
            print(f"[WARN] FRED {sid} sync failed: {exc}")

    live_gold = fetch_gold_spot()
    if live_gold is not None:
        out["goldSpot"] = live_gold

    vix = float(out.get("vix") or 20.0)
    hy = float(out.get("hySpreadBps") or 340)
    out["vixTermSpread"] = round(float(out.get("vix3m") or vix) - vix, 2)
    out["regime"] = "RISK-OFF" if (vix >= 19.0 or hy >= 360) else "RISK-ON"
    sentiment = max(5, min(95, round(100 - ((vix - 12) * 3.2 + (hy - 280) * 0.12))))
    out["riskSentimentScore"] = sentiment
    out["riskOffIntensity"] = 100 - sentiment
    print(f"[OK] Cross-asset synced: {out['regime']} (VIX {vix}, HY {hy} bps, Gold ${out.get('goldSpot')})")
    return out


def _fetch_fred_latest_value(series_id: str, timeout: int = 8) -> float | None:
    """Fetch the latest non-empty numeric value from a public FRED CSV series."""
    try:
        csv_text = _http_get_text(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}", timeout=timeout)
        lines = [ln.strip() for ln in csv_text.splitlines() if ln.strip() and not ln.startswith(("DATE", "observation_date"))]
        for ln in reversed(lines):
            parts = ln.split(",")
            if len(parts) == 2 and parts[1] not in ("", "."):
                try:
                    return float(parts[1])
                except ValueError:
                    continue
    except Exception as exc:
        print(f"[WARN] FRED {series_id} failed: {exc}")
    return None


def _fetch_fred_yoy_pct(series_id: str, timeout: int = 8) -> float | None:
    """Compute YoY % change from a monthly index series on FRED."""
    try:
        csv_text = _http_get_text(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}", timeout=timeout)
        rows: list[float] = []
        for ln in csv_text.splitlines():
            ln = ln.strip()
            if not ln or ln.startswith(("DATE", "observation_date")):
                continue
            parts = ln.split(",")
            if len(parts) == 2 and parts[1] not in ("", "."):
                try:
                    rows.append(float(parts[1]))
                except ValueError:
                    continue
        if len(rows) >= 13 and rows[-13] > 0:
            return round(((rows[-1] / rows[-13]) - 1.0) * 100.0, 2)
    except Exception as exc:
        print(f"[WARN] FRED YoY {series_id} failed: {exc}")
    return None


def fetch_fred_g8_macro() -> dict[str, dict[str, float]]:
    """Fetch official live G8 macro series (10Y yields, CPI, unemployment, policy) from FRED."""
    spec: dict[str, dict[str, tuple[str, str]]] = {
        "USD": {"policy": ("FEDFUNDS", "level"), "y10": ("DGS10", "level"), "cpi": ("CPIAUCSL", "yoy"), "unemp": ("UNRATE", "level")},
        "EUR": {"policy": ("ECBDFR", "level"), "y10": ("IRLTLT01EZM156N", "level"), "cpi": ("CP0000EZ19M086NEST", "yoy"), "unemp": ("LRHUTTTTEZM156S", "level")},
        "GBP": {"y10": ("IRLTLT01GBM156N", "level"), "cpi": ("GBRCPIALLMINMEI", "yoy"), "unemp": ("LRHUTTTTGBM156S", "level")},
        "JPY": {"y10": ("IRLTLT01JPM156N", "level"), "cpi": ("JPNCPIALLMINMEI", "yoy"), "unemp": ("LRHUTTTTJPM156S", "level")},
        "CHF": {"y10": ("IRLTLT01CHM156N", "level"), "cpi": ("CHECPIALLMINMEI", "yoy"), "unemp": ("LRHUTTTTCHM156S", "level")},
        "AUD": {"y10": ("IRLTLT01AUM156N", "level"), "cpi": ("AUSCPIALLQINMEI", "yoy"), "unemp": ("LRHUTTTTAUM156S", "level")},
        "NZD": {"y10": ("IRLTLT01NZM156N", "level"), "cpi": ("NZLCPIALLQINMEI", "yoy"), "unemp": ("LRUNTTTTNZQ156S", "level")},
        "CAD": {"y10": ("IRLTLT01CAM156N", "level"), "cpi": ("CANCPIALLMINMEI", "yoy"), "unemp": ("LRHUTTTTCAM156S", "level")},
    }
    out: dict[str, dict[str, float]] = {}
    for ccy, fields in spec.items():
        data: dict[str, float] = {}
        for field_name, (sid, mode) in fields.items():
            val = _fetch_fred_yoy_pct(sid) if mode == "yoy" else _fetch_fred_latest_value(sid)
            if isinstance(val, (int, float)):
                data[field_name] = round(float(val), 2)
        out[ccy] = data
    print(f"[OK] FRED G8 macro synced: {sum(len(v) for v in out.values())} series points.")
    return out


def _call_gemini_compact(prompt: str, api_key: str, model: str, timeout: int = 45) -> dict[str, Any] | None:
    """Call Gemini generateContent using the configured GEMINI_MODEL env var."""
    if not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(model)}:generateContent?key={urllib.parse.quote(api_key)}"
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.25,
            "maxOutputTokens": 8192,
            "responseMimeType": "application/json",
        },
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
        text = (
            payload.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )
        if not text:
            return None
        text = re.sub(r"^`{3}(?:json)?\s*|\s*`{3}$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except urllib.error.HTTPError as exc:
        print(f"[WARN] Gemini HTTP {exc.code} on {model}")
    except Exception as exc:
        print(f"[WARN] Gemini call failed on {model}: {exc}")
    return None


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

    # Call 2: Drivers, Bull/Bear Cases, Conviction, Hawk-Dove & Readability Brief
    prompt_tactical = (
        "Senior Institutional FX Macro Strategist. Write tactical trade & communication analysis (aim for ~1200 words total).\n"
        f"{base_ctx}\n"
        "Return STRICT valid JSON with keys:\n"
        "- 'mostImportantDrivers': array of 6 detailed bullet strings\n"
        "- 'reasons': array of 8 detailed BULLISH bullet strings (each 2-3 sentences)\n"
        "- 'bearishReasons': array of 6 detailed BEARISH bullet strings (each 2-3 sentences)\n"
        "- 'convictionNote': {'level':'High|Moderate|Low','persistencePct':70,'horizon':'...','sizingNote':'4-5 sentences','refuteTrigger':'3-4 sentences'}\n"
        "- 'flipRisk': 4-5 sentences\n"
        "- 'hawkDoveScore': number (-10 to +10)\n"
        "- 'hawkDoveRationale': 6-7 detailed sentences\n"
        "- 'readabilityBrief': {'whatCentralBankIsDoing','whyItMovesCurrency','howDesksTradeIt'} (each 4-5 detailed sentences)"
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
    """Refresh all 8 G8 AI dossiers in parallel with SKIP_AI kill-switch and 24h Smart Skip."""
    if os.getenv("SKIP_AI", "").strip().lower() in ("1", "true", "yes"):
        print("[AI SKIP] SKIP_AI=1 — Gemini disabled for this run (0 EUR cost).")
        return

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    if not api_key:
        print("[INFO] GEMINI_API_KEY not set; keeping existing AI narratives.")
        return

    latest_global_title = cb_items[0]["title"] if cb_items else "No new headline"
    now_dt = dt.datetime.now(dt.timezone.utc)
    now_iso = now_dt.isoformat()

    with ThreadPoolExecutor(max_workers=8) as pool:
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
    """Merge all live data sources into G8 profiles and recompute multi-factor 1-100 scores."""
    profiles: dict[str, dict[str, Any]] = {}
    is_risk_off = cross_asset.get("regime") == "RISK-OFF"
    wti = float(cross_asset.get("wtiOil") or 75.0)
    now = dt.datetime.now(dt.timezone.utc)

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

        prof["real10y"] = round(float(prof.get("y10") or 0) - float(prof.get("cpi") or 0), 2)

        live_policy = live_policies.get(ccy)
        if not isinstance(live_policy, (int, float)) and isinstance(m.get("policy"), (int, float)):
            live_policy = m["policy"]
        prof["policy"] = round(float(live_policy), 2) if isinstance(live_policy, (int, float)) else None

        if ccy in live_cot:
            prof["cot"] = {**(prof.get("cot") or {}), **live_cot[ccy]}
        if ccy in live_correlations:
            prof["correlations"] = {**(prof.get("correlations") or {}), **live_correlations[ccy]}
        if ccy in next_meetings:
            prof["nextMeeting"] = next_meetings[ccy]

        # Multi-factor scoring engine (1-100)
        score = 50.0
        score += max(-15.0, min(15.0, float(prof["real10y"]) * 8.5))
        score += max(-6.0, min(6.0, (float(prof.get("y10") or 3.0) - 3.0) * 2.5))
        if isinstance(prof.get("policy"), (int, float)):
            score += max(-10.0, min(10.0, (float(prof["policy"]) - 2.5) * 4.0))
        score += max(-10.0, min(10.0, (4.5 - float(prof.get("unemp") or 4.5)) * 4.0))

        # Recent macro releases (HIGH-impact < 7 days weighted 2.5x)
        release_delta = 0.0
        beats = 0
        misses = 0
        for row in scorecards.get(ccy) or []:
            a = _parse_num(row.get("actual"))
            f = _parse_num(row.get("forecast"))
            if a is None or f is None or a == f:
                continue
            weight = 1.0
            if str(row.get("impact") or "").upper() == "HIGH":
                date_str = str(row.get("lastReleaseDate") or "")
                try:
                    rdt = dt.datetime.fromisoformat(date_str[:10]).replace(tzinfo=dt.timezone.utc)
                    if (now - rdt).days <= 7:
                        weight = 2.5
                except Exception:
                    pass
            if a > f:
                release_delta += weight
                beats += 1
            else:
                release_delta -= weight
                misses += 1
        score += max(-12.0, min(12.0, release_delta))

        # Tier-1 news sentiment delta
        bull_news = sum(1 for s in stories if s.get("currency") == ccy and s.get("dir") == "BULLISH")
        bear_news = sum(1 for s in stories if s.get("currency") == ccy and s.get("dir") == "BEARISH")
        score += max(-6.0, min(6.0, (bull_news - bear_news) * 1.2))

        # CFTC COT positioning
        net_cot = (prof.get("cot") or {}).get("netContracts")
        if isinstance(net_cot, (int, float)):
            score += 5.0 if net_cot > 0 else -5.0 if net_cot < 0 else 0.0

        # Global Risk Regime & WTI Oil terms-of-trade
        if is_risk_off:
            score += 7.0 if ccy in ("USD", "CHF") else -5.0 if ccy in ("AUD", "NZD", "EUR") else 0.0
        else:
            score += 4.0 if ccy in ("AUD", "GBP", "CAD", "NZD") else -3.0 if ccy in ("JPY", "CHF") else 0.0
        if wti >= 78.0:
            score += 2.5 if ccy == "CAD" else -1.5 if ccy in ("EUR", "JPY") else 0.0

        final_score = int(max(10, min(95, round(score))))
        prof["score"] = final_score
        prof["bias"] = "BULLISH" if final_score >= 60 else "BEARISH" if final_score <= 40 else "NEUTRAL"
        prof["stance"] = (
            "Hawkish Hold" if final_score >= 70
            else "Gradual / Restrictive" if final_score >= 58
            else "Neutral Hold" if final_score >= 42
            else "Dovish Easing"
        )
        prof["scoreBreakdown"] = {
            "centralBankPolicy": int(max(10, min(95, round(50 + ((float(prof.get("policy") or 2.5) - 2.5) * 10))))),
            "yieldsAndCarry": int(max(10, min(95, round(50 + float(prof["real10y"]) * 18)))),
            "inflationDynamics": int(max(10, min(95, round(70 - abs(float(prof.get("cpi") or 2.5) - 2.0) * 12)))),
            "laborAndMacroReleases": int(max(10, min(95, round(50 + (4.5 - float(prof.get("unemp") or 4.5)) * 12 + release_delta * 3)))),
            "cftcInstitutionalFlows": int(max(10, min(95, 68 if (net_cot or 0) > 0 else 34 if (net_cot or 0) < 0 else 50))),
            "reerAndRiskRegime": int(max(10, min(95, 72 if (is_risk_off and ccy in ("USD", "CHF")) else 38 if (is_risk_off and ccy in ("AUD", "NZD", "EUR")) else 55))),
            "beatsCount": beats,
            "missesCount": misses,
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
