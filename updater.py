"""Autonomous G8 FX Macro & AI Feed Updater — Full Live Edition."""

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
from typing import Any

G8 = ["USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"]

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


def _http_get_text(url: str, timeout: int = 8) -> str:
    """Fetch plain text/JSON/CSV with browser-like headers and error handling."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; AetherG8Updater/2.0)",
            "Accept": "application/json,text/csv,text/plain,*/*",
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
    factors = {
        "wti": "CL=F",
        "gold": "GC=F",
        "sp500": "^GSPC",
        "vix": "^VIX",
    }
    ccy_symbols = {
        "USD": "DX-Y.NYB",
        "EUR": "EURUSD=X",
        "GBP": "GBPUSD=X",
        "JPY": "JPY=X",
        "CHF": "CHF=X",
        "AUD": "AUDUSD=X",
        "NZD": "NZDUSD=X",
        "CAD": "CAD=X",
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
            xs = [c_rets[d] for d in common_dates]
            ys = [f_rets[d] for d in common_dates]
            val = _pearson(xs, ys)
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
        "USD INDEX": "USD",
        "EURO FX": "EUR",
        "BRITISH POUND": "GBP",
        "JAPANESE YEN": "JPY",
        "SWISS FRANC": "CHF",
        "AUSTRALIAN DOLLAR": "AUD",
        "NZ DOLLAR": "NZD",
        "CANADIAN DOLLAR": "CAD",
    }
    out: dict[str, dict[str, Any]] = {}
    try:
        rows = json.loads(_http_get_text(url, timeout=10))
        for row in rows:
            commodity = str(row.get("contract_market_name") or row.get("commodity_name") or "").upper()
            matched_ccy = next((ccy for key, ccy in name_to_ccy.items() if key in commodity), None)
            if not matched_ccy or matched_ccy in out:
                continue
            long_nc = int(float(row.get("noncomm_positions_long_all") or 0))
            short_nc = int(float(row.get("noncomm_positions_short_all") or 0))
            if long_nc == 0 and short_nc == 0:
                continue
            net_nc = long_nc - short_nc
            out[matched_ccy] = {
                "reportDate": row.get("report_date_as_yyyy_mm_dd"),
                "longContracts": long_nc,
                "shortContracts": short_nc,
                "netContracts": net_nc,
                "signal": "NET LONG" if net_nc > 0 else "NET SHORT" if net_nc < 0 else "NEUTRAL",
            }
        print(f"[OK] Live CFTC Legacy COT positioning synced: {len(out)}/8 G8 currencies.")
    except Exception as exc:
        print(f"[WARN] CFTC COT sync failed: {exc}")
    return out


def fetch_central_bank_rss_updates() -> list[dict[str, str]]:
    """Fetch recent central bank / macro headlines from public RSS feeds."""
    feeds = [
        ("Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml"),
        ("ECB", "https://www.ecb.europa.eu/rss/press.html"),
    ]
    items: list[dict[str, str]] = []
    for source, url in feeds:
        try:
            xml_text = _http_get_text(url, timeout=8)
            root = ET.fromstring(xml_text)
            for item in root.findall(".//item")[:5]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub = (item.findtext("pubDate") or "").strip()
                if title:
                    items.append({
                        "title": title,
                        "source": source,
                        "url": link,
                        "publishedAt": pub,
                        "category": "CENTRAL BANKS",
                        "impact": "HIGH",
                    })
        except Exception as exc:
            print(f"[WARN] RSS fetch failed for {source}: {exc}")
    print(f"[OK] Central bank RSS items synced: {len(items)}")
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
                    if key == "hySpreadBps":
                        val = round(val * 100) if val < 25 else round(val)
                    else:
                        val = round(val, 2)
                    out[key] = val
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


def _call_gemini_compact(prompt: str, api_key: str, model: str, timeout: int = 25) -> dict[str, Any] | None:
    """Call Gemini generateContent using the configured GEMINI_MODEL env var."""
    if not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(model)}:generateContent?key={urllib.parse.quote(api_key)}"
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.25, "responseMimeType": "application/json"},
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


def maybe_refresh_ai_profiles_with_gemini(
    profiles: dict[str, dict[str, Any]],
    cross_asset: dict[str, Any],
    cb_items: list[dict[str, str]],
) -> None:
    """Update all narrative/qualitative profile fields (incl. voteSplit & REER) in one JSON call per currency."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-helium").strip() or "gemini-helium"
    if not api_key:
        print("[INFO] GEMINI_API_KEY not set; skipping AI profile refresh.")
        return

    latest_title = cb_items[0]["title"] if cb_items else "No new RSS headline."
    now_iso = dt.datetime.now(dt.timezone.utc).isoformat()

    for ccy in G8:
        prof = profiles[ccy]
        policy_line = f"{prof['policy']}%" if isinstance(prof.get("policy"), (int, float)) else "unverified"
        prompt = (
            f"Institutional G8 FX Strategist. Currency: {ccy} ({prof.get('bank')}).\n"
            f"Live metrics: Score={prof.get('score')}/100 ({prof.get('bias')}, {prof.get('stance')}), "
            f"Policy={policy_line}, 10Y={prof.get('y10')}%, Real10Y={prof.get('real10y')}%, "
            f"CPI={prof.get('cpi')}%, Unemp={prof.get('unemp')}%, "
            f"Regime={cross_asset.get('regime')} (VIX {cross_asset.get('vix')}, HY {cross_asset.get('hySpreadBps')} bps, Gold ${cross_asset.get('goldSpot')}).\n"
            f"Headline context: {latest_title}\n"
            "RULE: Never invent unverified policy rates. Use the provided metrics.\n"
            "Return strict JSON with keys:\n"
            '{"theRead":"...","whatChanged":"...","rateTriggerGuidance":"...","committeeDynamics":"...",'
            '"voteSplit":"...","reerValuation":"OVERVALUED|FAIR VALUE|UNDERVALUED","reerDeviationPct":0.0,'
            '"views":{"inflation":"...","growth":"...","labour":"...","risk":"..."},'
            '"thesisHeadline":"...","thesisSummary":"...",'
            '"mostImportantDrivers":["...","...","..."],'
            '"reasons":["...","...","..."],"bearishReasons":["...","..."],'
            '"convictionNote":{"level":"High|Moderate|Low","persistencePct":70,"horizon":"...","sizingNote":"...","refuteTrigger":"..."},'
            '"flipRisk":"...","hawkDoveScore":0.0,"hawkDoveRationale":"...",'
            '"readabilityBrief":{"whatCentralBankIsDoing":"...","whyItMovesCurrency":"...","howDesksTradeIt":"..."}}'
        )
        result = _call_gemini_compact(prompt, api_key=api_key, model=model)
        if not result:
            continue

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
                prof[list_key] = [str(x).strip() for x in arr if str(x).strip()][:5]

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

        prof["policyStatementUpdatedAt"] = now_iso
        prof["dossierUpdatedAt"] = now_iso


def recalculate_dynamic_g8_profiles(
    prev_profiles: dict[str, Any],
    live_policies: dict[str, float],
    live_cot: dict[str, dict[str, Any]],
    live_macro: dict[str, dict[str, float]],
    live_correlations: dict[str, dict[str, float]],
    next_meetings: dict[str, str],
    cross_asset: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Merge live FRED macro, policy, CFTC COT, correlations & next meetings into G8 profiles and recompute scores."""
    profiles: dict[str, dict[str, Any]] = {}
    is_risk_off = cross_asset.get("regime") == "RISK-OFF"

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

        score = 50.0
        score += max(-18.0, min(18.0, float(prof["real10y"]) * 10.0))
        if isinstance(prof.get("policy"), (int, float)):
            score += max(-10.0, min(10.0, (float(prof["policy"]) - 2.5) * 4.0))
        score += max(-10.0, min(10.0, (4.5 - float(prof.get("unemp") or 4.5)) * 4.0))
        net_cot = (prof.get("cot") or {}).get("netContracts")
        if isinstance(net_cot, (int, float)):
            score += 5.0 if net_cot > 0 else -5.0 if net_cot < 0 else 0.0
        if is_risk_off:
            score += 8.0 if ccy in ("USD", "CHF") else -5.0 if ccy in ("AUD", "NZD", "EUR") else 0.0

        final_score = int(max(10, min(95, round(score))))
        prof["score"] = final_score
        prof["bias"] = "BULLISH" if final_score >= 60 else "BEARISH" if final_score <= 40 else "NEUTRAL"
        prof["stance"] = (
            "Hawkish Hold" if final_score >= 70
            else "Gradual / Restrictive" if final_score >= 58
            else "Neutral Hold" if final_score >= 42
            else "Dovish Easing"
        )
        profiles[ccy] = prof

    return profiles


def main() -> None:
    existing = load_existing_feed("feed.json")
    prev_profiles = existing.get("profiles") if isinstance(existing.get("profiles"), dict) else {}
    calendar_events = (
        existing.get("economicCalendar", {}).get("events")
        if isinstance(existing.get("economicCalendar"), dict)
        else []
    )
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
    )
    maybe_refresh_ai_profiles_with_gemini(profiles, cross_asset, cb_items)

    feed = {
        **existing,
        "updatedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
        "crossAsset": cross_asset,
        "stories": cb_items or existing.get("stories") or [],
        "fxRates": fx_rates,
        "profiles": profiles,
    }
    with open("feed.json", "w", encoding="utf-8") as f:
        json.dump(feed, f, indent=2, ensure_ascii=False)
    print("[OK] feed.json updated successfully.")


if __name__ == "__main__":
    main()
