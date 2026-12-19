"""Autonomous G8 FX Macro & AI Feed Updater — Full Live Deep Institutional Edition."""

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
from email.utils import parsedate_to_datetime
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


def _classify_pillar(title: str) -> str:
    t = (title or "").lower()
    if any(k in t for k in ("cpi", "pce", "ppi", "inflation", "hicp", "price")):
        return "INFLATION"
    if any(k in t for k in ("payroll", "nfp", "unemployment", "jobless", "jolts", "adp", "earnings", "wage", "employment", "claimant")):
        return "LABOR"
    if any(k in t for k in ("rate decision", "interest rate", "fomc", "ecb deposit", "official bank rate", "cash rate", "overnight rate", "policy rate")):
        return "CENTRAL BANK"
    return "GROWTH"


def fetch_economic_calendar_90d(existing_calendar: dict[str, Any] | None = None) -> dict[str, Any]:
    """Fetch live G8 economic calendar from TradingView with ForexFactory XML backup and rolling 10-print scorecards."""
    now_utc = dt.datetime.now(dt.timezone.utc)
    prev_cal = existing_calendar if isinstance(existing_calendar, dict) else {}
    prev_scorecards = prev_cal.get("scorecards") if isinstance(prev_cal.get("scorecards"), dict) else {}

    country_to_ccy = {
        "US": "USD", "EU": "EUR", "DE": "EUR", "GB": "GBP",
        "JP": "JPY", "CH": "CHF", "AU": "AUD", "NZ": "NZD", "CA": "CAD",
    }
    start_dt = (now_utc - dt.timedelta(days=30)).strftime("%Y-%m-%dT00:00:00.000Z")
    end_dt = (now_utc + dt.timedelta(days=35)).strftime("%Y-%m-%dT23:59:59.000Z")

    events: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()

    def _fmt_val(val: Any, unit: Any, scale: Any) -> str:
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
            return f"{num:,.0f}" if abs(num) >= 1000 else (f"{num:.2f}" if num % 1 != 0 else f"{int(num)}")
        except Exception:
            return str(val).strip()

    for c_batch in ("US", "EU,DE", "GB", "JP", "CH", "AU", "NZ", "CA"):
        tv_url = (
            f"https://economic-calendar.tradingview.com/events"
            f"?from={urllib.parse.quote(start_dt)}&to={urllib.parse.quote(end_dt)}&countries={c_batch}"
        )
        try:
            req = urllib.request.Request(
                tv_url,
                headers={
                    "User-Agent": "Mozilla/5.0",
                    "Origin": "https://www.tradingview.com",
                    "Referer": "https://www.tradingview.com/economic-calendar/",
                    "Accept": "application/json",
                },
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                payload = json.loads(resp.read().decode("utf-8", errors="replace"))
            for item in payload.get("result", []) if isinstance(payload, dict) else []:
                ccy = country_to_ccy.get(str(item.get("country") or "").upper())
                title = str(item.get("title") or item.get("indicator") or "").strip()
                dt_raw = str(item.get("date") or "").strip()
                if not ccy or not title or not dt_raw:
                    continue
                try:
                    ev_dt = dt.datetime.fromisoformat(dt_raw.replace("Z", "+00:00")).astimezone(dt.timezone.utc)
                except Exception:
                    continue
                key = (ccy, title, ev_dt.strftime("%Y-%m-%d %H:%M"))
                if key in seen:
                    continue
                seen.add(key)
                imp_num = int(item.get("importance") or 0)
                impact = "HIGH" if imp_num >= 1 else ("MEDIUM" if imp_num == 0 else "LOW")
                events.append({
                    "date": ev_dt.strftime("%Y-%m-%d"),
                    "dayLabel": ev_dt.strftime("%a, %b %d"),
                    "time": ev_dt.strftime("%H:%M UTC"),
                    "timestampUtc": ev_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "currency": ccy,
                    "pillar": _classify_pillar(title),
                    "impact": impact,
                    "title": title,
                    "actual": _fmt_val(item.get("actual"), item.get("unit"), item.get("scale")),
                    "forecast": _fmt_val(item.get("forecast"), item.get("unit"), item.get("scale")),
                    "previous": _fmt_val(item.get("previous"), item.get("unit"), item.get("scale")),
                    "isPassed": ev_dt <= now_utc,
                    "source": "TradingView Live",
                })
        except Exception as exc:
            print(f"[WARN] TradingView calendar issue for {c_batch}: {exc}")

    # Backup: ForexFactory XML for missing actuals on this week / next week
    ff_actuals: dict[tuple[str, str], dict[str, str]] = {}
    for ff_url in (
        "https://nfs.faireconomy.media/ff_calendar_thisweek.xml",
        "https://nfs.faireconomy.media/ff_calendar_nextweek.xml",
    ):
        try:
            root = ET.fromstring(_http_get_text(ff_url, timeout=8))
            for ev_node in root.findall(".//event"):
                ccy = (ev_node.findtext("country") or "").strip().upper()
                title = (ev_node.findtext("title") or "").strip()
                actual = (ev_node.findtext("actual") or "").strip()
                date_str = (ev_node.findtext("date") or "").strip()
                if ccy in G8 and title and actual:
                    norm_t = re.sub(r"\s+", " ", title.lower().replace("m/m", "mom").replace("y/y", "yoy").replace("q/q", "qoq")).strip()
                    ff_actuals[(ccy, norm_t)] = {"actual": actual, "date": date_str}
        except Exception:
            pass

    events.sort(key=lambda e: e["timestampUtc"])

    # Update rolling 10-print scorecards
    scorecards: dict[str, list[dict[str, Any]]] = {c: [] for c in G8}
    for ccy in G8:
        old_rows = prev_scorecards.get(ccy) if isinstance(prev_scorecards.get(ccy), list) else []
        by_key: dict[str, dict[str, Any]] = {}
        for r in old_rows:
            if isinstance(r, dict) and r.get("title"):
                rk = re.sub(r"\s+", " ", str(r["title"]).lower()).strip()
                by_key[rk] = dict(r)

        for ev in [e for e in events if e["currency"] == ccy and e.get("impact") in ("HIGH", "MEDIUM")]:
            rk = re.sub(r"\s+", " ", ev["title"].lower()).strip()
            act = ev.get("actual") or (ff_actuals.get((ccy, rk)) or {}).get("actual") or ""
            if not act:
                continue
            existing_row = by_key.get(rk)
            if existing_row:
                old_act = str(existing_row.get("actual") or "").strip()
                if old_act and old_act != act:
                    existing_row["previous"] = old_act
                    hist = existing_row.get("history") if isinstance(existing_row.get("history"), list) else []
                    hist.insert(0, {
                        "date": ev["dayLabel"],
                        "actual": act,
                        "forecast": ev.get("forecast") or "—",
                        "previous": old_act,
                    })
                    existing_row["history"] = hist[:10]
                existing_row["actual"] = act
                existing_row["forecast"] = ev.get("forecast") or existing_row.get("forecast") or "—"
                existing_row["lastReleaseDate"] = ev["dayLabel"]
                existing_row["lastReleaseUtc"] = ev["timestampUtc"]
                existing_row["source"] = ev["source"]
            else:
                by_key[rk] = {
                    "pillar": ev["pillar"],
                    "impact": ev["impact"],
                    "isMain": True,
                    "title": ev["title"],
                    "actual": act,
                    "forecast": ev.get("forecast") or "—",
                    "previous": ev.get("previous") or "—",
                    "lastReleaseDate": ev["dayLabel"],
                    "lastReleaseUtc": ev["timestampUtc"],
                    "source": ev["source"],
                    "history": [{
                        "date": ev["dayLabel"],
                        "actual": act,
                        "forecast": ev.get("forecast") or "—",
                        "previous": ev.get("previous") or "—",
                    }],
                }
        rows_out = list(by_key.values())
        rows_out.sort(key=lambda r: (0 if r.get("impact") == "HIGH" else 1, str(r.get("pillar") or ""), str(r.get("title") or "")))
        scorecards[ccy] = rows_out

    print(f"[OK] Economic calendar synced: {len(events)} live G8 events (with FF backup & rolling scorecards).")
    return {
        "windowStart": (now_utc - dt.timedelta(days=30)).strftime("%Y-%m-%d"),
        "windowEnd": (now_utc + dt.timedelta(days=35)).strftime("%Y-%m-%d"),
        "events": events if events else (prev_cal.get("events") or []),
        "scorecards": scorecards,
    }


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


def fetch_central_bank_rss_updates() -> list[dict[str, Any]]:
    """Fetch fresh (<= 5 days) English-only Tier-1 G8 news wire from Google News RSS."""
    now_utc = dt.datetime.now(dt.timezone.utc)
    cutoff_dt = now_utc - dt.timedelta(days=5)
    allowed = ("reuters", "bloomberg", "financial times", "wall street journal", "wsj", "cnbc", "fxstreet", "marketwatch")
    queries = [
        ("USD", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:ft.com OR site:wsj.com) Federal Reserve FOMC interest rates when:5d"),
        ("USD", "INFLATION", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:wsj.com) US CPI PCE PPI inflation when:5d"),
        ("USD", "LABOR", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:marketwatch.com) US payrolls NFP unemployment jobs when:5d"),
        ("EUR", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:ft.com OR site:fxstreet.com) ECB Lagarde Eurozone inflation EUR when:5d"),
        ("GBP", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:ft.com OR site:fxstreet.com) Bank of England BoE Bailey UK inflation GBP when:5d"),
        ("JPY", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:fxstreet.com) Bank of Japan BoJ Ueda Yen JPY when:5d"),
        ("CHF", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:fxstreet.com) Swiss National Bank SNB Swiss Franc CHF when:5d"),
        ("AUD", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:fxstreet.com) Reserve Bank of Australia RBA AUD when:5d"),
        ("NZD", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:fxstreet.com) Reserve Bank of New Zealand RBNZ NZD when:5d"),
        ("CAD", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:fxstreet.com) Bank of Canada BoC CAD oil when:5d"),
    ]
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for ccy, cat, q in queries:
        try:
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=en-US&gl=US&ceid=US:en"
            root = ET.fromstring(_http_get_text(url, timeout=8))
            for item in root.findall(".//item"):
                raw_title = (item.findtext("title") or "").strip()
                clean_title = re.sub(r"\s+-\s+[^-]+$", "", raw_title).strip() or raw_title
                if not clean_title or clean_title in seen:
                    continue
                src_el = item.find("source")
                src_name = (src_el.text if src_el is not None and src_el.text else "").strip()
                if not any(ok in src_name.lower() for ok in allowed):
                    continue
                pub_raw = (item.findtext("pubDate") or "").strip()
                iso_pub = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
                if pub_raw:
                    try:
                        pub_dt = parsedate_to_datetime(pub_raw).astimezone(dt.timezone.utc)
                        if pub_dt < cutoff_dt:
                            continue
                        iso_pub = pub_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
                    except Exception:
                        pass
                t_low = clean_title.lower()
                direction = "BEARISH" if any(w in t_low for w in ("cut", "dovish", "drop", "fall", "weak", "slowdown", "recession", "miss", "pause")) else "BULLISH"
                seen.add(clean_title)
                items.append({
                    "title": clean_title,
                    "source": src_name,
                    "category": cat,
                    "currency": ccy,
                    "dir": direction,
                    "impact": "HIGH" if any(k in t_low for k in ("rate", "fomc", "ecb", "boe", "boj", "snb", "rba", "rbnz", "boc", "cpi", "pce", "nfp", "gdp", "tariff", "oil")) else "MEDIUM",
                    "publishedAt": iso_pub,
                    "currencyImpacts": [{"code": ccy, "dir": direction}],
                    "summaryEn": f"{clean_title}. Directly informs {ccy} central bank policy expectations, sovereign yield spreads, and G8 FX positioning.",
                    "keyTakeaways": [
                        f"{clean_title} ({src_name}).",
                        f"Reprices {ccy} front-end rate expectations and sovereign bond yields across G8.",
                        f"Shifts institutional FX bias for {ccy} ({direction}).",
                    ],
                    "url": (item.findtext("link") or "").strip(),
                })
        except Exception as exc:
            print(f"[WARN] News wire failed for {ccy}/{cat}: {exc}")
    items.sort(key=lambda x: x.get("publishedAt", ""), reverse=True)
    print(f"[OK] Tier-1 G8 news wire synced: {len(items)} fresh articles.")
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


def maybe_refresh_ai_profiles_with_gemini(
    profiles: dict[str, dict[str, Any]],
    cross_asset: dict[str, Any],
    cb_items: list[dict[str, Any]],
) -> None:
    """Update all narrative/qualitative profile fields with Smart Skip (only on new headline or >6h)."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-helium").strip() or "gemini-helium"
    if not api_key:
        print("[INFO] GEMINI_API_KEY not set; skipping AI profile refresh.")
        return

    now_dt = dt.datetime.now(dt.timezone.utc)
    now_iso = now_dt.isoformat()
    latest_global_title = cb_items[0]["title"] if cb_items else "No new RSS headline."

    for ccy in G8:
        prof = profiles[ccy]
        ccy_items = [s["title"] for s in cb_items if s.get("currency") == ccy]
        ccy_latest = ccy_items[0] if ccy_items else latest_global_title

        last_headline = str(prof.get("_lastAiHeadline") or "")
        last_ts_raw = str(prof.get("dossierUpdatedAt") or "")
        skip = False
        if last_headline == ccy_latest and last_ts_raw:
            try:
                age_hours = (now_dt - dt.datetime.fromisoformat(last_ts_raw.replace("Z", "+00:00"))).total_seconds() / 3600.0
                if age_hours < 12.0 and len(str(prof.get("thesisSummary") or "")) > 400:
                    skip = True
                    print(f"[AI SKIP] {ccy} unchanged ({age_hours:.1f}h old, 12h cache).")
            except Exception:
                pass
        if skip:
            continue

        policy_line = f"{prof['policy']}%" if isinstance(prof.get("policy"), (int, float)) else "unverified"
        ccy_headlines = " | ".join(ccy_items[:4]) or latest_global_title
        prompt = (
            f"You are a Senior Institutional FX Macro Strategist writing an exhaustive, deeply analytical dossier for {ccy} ({prof.get('bank')}).\n"
            f"Live metrics: Score={prof.get('score')}/100 ({prof.get('bias')}, {prof.get('stance')}), "
            f"Policy={policy_line}, 10Y={prof.get('y10')}%, Real10Y={prof.get('real10y')}%, "
            f"CPI={prof.get('cpi')}%, Unemp={prof.get('unemp')}%, "
            f"Regime={cross_asset.get('regime')} (VIX {cross_asset.get('vix')}, HY {cross_asset.get('hySpreadBps')} bps, Gold ${cross_asset.get('goldSpot')}).\n"
            f"Recent headlines: {ccy_headlines}\n"
            "CRITICAL: Write EXCEPTIONALLY thorough, long-form institutional prose explaining EVERY single fundamental, monetary, yield-curve, inflation, labor, fiscal, geopolitical, commodity, CFTC positioning, and cross-asset reason. Never write short summaries. Never invent unverified policy rates.\n"
            "Return strict JSON with these exact keys:\n"
            "- 'thesisHeadline': sharp 1-sentence institutional headline\n"
            "- 'thesisSummary': 5-6 rich, deeply detailed paragraphs separated by \\n\\n (28-34 sentences total) explaining ALL macro, yield, labor, inflation, fiscal, commodity, COT, and VIX drivers.\n"
            "- 'theRead': 3 rich paragraphs separated by \\n\\n (15-20 sentences total) giving a complete deconstruction of the latest policy statement and press conference.\n"
            "- 'whatChanged': 6-8 detailed sentences detailing exact wording shifts vs the prior meeting.\n"
            "- 'rateTriggerGuidance': 6-8 detailed sentences with exact quantitative HIKE / HOLD / CUT triggers.\n"
            "- 'committeeDynamics': 5-7 detailed sentences analyzing internal voting splits and hawk/dove factions.\n"
            "- 'voteSplit': short vote split string (e.g. '11-1 Hold')\n"
            "- 'reerValuation': 'OVERVALUED' | 'FAIR VALUE' | 'UNDERVALUED'\n"
            "- 'reerDeviationPct': number\n"
            "- 'views': object with 'inflation', 'growth', 'labour', 'risk' (EACH 6-7 detailed sentences).\n"
            "- 'mostImportantDrivers': array of 8 high-impact institutional drivers currently dictating price action.\n"
            "- 'reasons': array of 12 comprehensive, multi-sentence BULLISH bullet points.\n"
            "- 'bearishReasons': array of 8 comprehensive, multi-sentence BEARISH risk bullet points.\n"
            "- 'convictionNote': object with 'level' ('High'|'Moderate'|'Low'), 'persistencePct' (45-85), 'horizon', 'sizingNote' (4-5 detailed sentences), 'refuteTrigger' (4-5 detailed sentences).\n"
            "- 'flipRisk': 6-7 detailed sentences detailing exact invalidation triggers.\n"
            "- 'hawkDoveScore': number (-10 to +10)\n"
            "- 'hawkDoveRationale': 8-10 detailed sentences explaining the central bank communication tilt.\n"
            "- 'readabilityBrief': object with 'whatCentralBankIsDoing', 'whyItMovesCurrency', 'howDesksTradeIt' (EACH 6-7 detailed sentences)."
        )
        result = _call_gemini_compact(prompt, api_key=api_key, model=model, timeout=60)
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
                prof[list_key] = [str(x).strip() for x in arr if str(x).strip()][:12]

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


def recalculate_dynamic_g8_profiles(
    prev_profiles: dict[str, Any],
    live_policies: dict[str, float],
    live_cot: dict[str, dict[str, Any]],
    live_macro: dict[str, dict[str, float]],
    live_correlations: dict[str, dict[str, float]],
    next_meetings: dict[str, str],
    cross_asset: dict[str, Any],
    economic_calendar: dict[str, Any] | None = None,
    stories: list[dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    """Multi-factor institutional scoring engine (yields, policy, CPI, labor, recent <7d high-impact releases, COT, news, VIX/risk)."""
    profiles: dict[str, dict[str, Any]] = {}
    is_risk_off = cross_asset.get("regime") == "RISK-OFF"
    wti_oil = float(cross_asset.get("wtiOil") or 79.85)
    scorecards = (economic_calendar or {}).get("scorecards") if isinstance(economic_calendar, dict) else {}
    now_dt = dt.datetime.now(dt.timezone.utc)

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

        # Multi-factor score (1-100)
        score = 50.0
        # 1. Real & nominal yields
        score += max(-15.0, min(15.0, float(prof["real10y"]) * 8.5))
        score += max(-6.0, min(6.0, (float(prof.get("y10") or 3.0) - 3.0) * 2.5))
        # 2. Policy rate level
        if isinstance(prof.get("policy"), (int, float)):
            score += max(-10.0, min(10.0, (float(prof["policy"]) - 2.5) * 4.0))
        # 3. Labor market tightness
        score += max(-10.0, min(10.0, (4.5 - float(prof.get("unemp") or 4.5)) * 4.0))
        # 4. Recent macro releases (< 7 days HIGH-impact weighted 2.5x heavier)
        rel_delta = 0.0
        beats = 0
        misses = 0
        for row in (scorecards.get(ccy) or []) if isinstance(scorecards, dict) else []:
            a_m = re.search(r"(-?\d+(?:\.\d+)?)", str(row.get("actual") or ""))
            f_m = re.search(r"(-?\d+(?:\.\d+)?)", str(row.get("forecast") or ""))
            if not a_m or not f_m:
                continue
            a_v, f_v = float(a_m.group(1)), float(f_m.group(1))
            if a_v == f_v:
                continue
            is_high = str(row.get("impact") or "").upper() == "HIGH"
            is_recent = False
            ts_str = str(row.get("lastReleaseUtc") or "")
            if ts_str:
                try:
                    age_days = (now_dt - dt.datetime.fromisoformat(ts_str.replace("Z", "+00:00"))).total_seconds() / 86400.0
                    is_recent = 0 <= age_days <= 7.0
                except Exception:
                    pass
            weight = (2.5 if is_recent else 1.0) * (1.5 if is_high else 0.75)
            if a_v > f_v:
                rel_delta += weight
                beats += 1
            else:
                rel_delta -= weight
                misses += 1
        score += max(-12.0, min(12.0, rel_delta))
        # 5. Live news sentiment
        ccy_stories = [s for s in (stories or []) if str(s.get("currency") or "").upper() == ccy]
        bull_n = sum(1 for s in ccy_stories if str(s.get("dir") or "").upper() == "BULLISH")
        bear_n = sum(1 for s in ccy_stories if str(s.get("dir") or "").upper() == "BEARISH")
        score += max(-6.0, min(6.0, (bull_n - bear_n) * 1.2))
        # 6. CFTC COT positioning
        net_cot = (prof.get("cot") or {}).get("netContracts")
        if isinstance(net_cot, (int, float)):
            score += 5.0 if net_cot > 0 else -5.0 if net_cot < 0 else 0.0
        # 7. Risk regime & commodities
        if is_risk_off:
            score += 7.0 if ccy in ("USD", "CHF") else -5.0 if ccy in ("AUD", "NZD", "EUR") else 0.0
        else:
            score += 4.0 if ccy in ("AUD", "GBP", "CAD", "NZD") else -3.0 if ccy in ("JPY", "CHF") else 0.0
        if wti_oil >= 78.0:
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
            "centralBankPolicy": min(96, max(15, final_score)),
            "yieldsAndCarry": min(96, max(15, int(round(50 + float(prof["real10y"]) * 18)))),
            "inflationDynamics": min(96, max(15, int(round(50 + (float(prof.get("cpi") or 2.5) - 2.0) * 8)))),
            "laborAndMacroReleases": min(96, max(15, int(round(50 + rel_delta * 4)))),
            "cftcInstitutionalFlows": min(96, max(15, 55 if (net_cot or 0) > 0 else 42)),
            "reerAndRiskRegime": min(96, max(15, 58 if (is_risk_off and ccy in ("USD", "CHF")) else 44)),
            "beatsCount": beats,
            "missesCount": misses,
        }
        profiles[ccy] = prof

    return profiles


def main() -> None:
    existing = load_existing_feed("feed.json")
    prev_profiles = existing.get("profiles") if isinstance(existing.get("profiles"), dict) else {}
    cross_asset = existing.get("crossAsset") if isinstance(existing.get("crossAsset"), dict) else {
        "regime": "RISK-OFF",
        "vix": 20.4,
    }

    economic_calendar = fetch_economic_calendar_90d(existing.get("economicCalendar"))
    calendar_events = economic_calendar.get("events") or []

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
        economic_calendar,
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
