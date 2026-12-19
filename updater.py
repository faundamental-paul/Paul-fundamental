"""Autonomous G8 FX Macro & AI Feed Updater."""

from __future__ import annotations

import datetime as dt
import json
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
        "score": 84,
        "bias": "BULLISH",
        "stance": "Hawkish Hold",
        "policy": None,
        "y10": 4.96,
        "real10y": 1.28,
        "cpi": 3.68,
        "unemp": 4.0,
        "theRead": "FOMC maintains a data-dependent posture while monitoring core services inflation.",
        "thesisSummary": "US growth and real yields remain a central reference point across G8.",
    },
    "EUR": {
        "bank": "European Central Bank (ECB)",
        "score": 30,
        "bias": "BEARISH",
        "stance": "Dovish Easing",
        "policy": None,
        "y10": 2.74,
        "real10y": -0.96,
        "cpi": 3.70,
        "unemp": 6.6,
        "theRead": "ECB balances sluggish industrial momentum against services price stickiness.",
        "thesisSummary": "Eurozone rate differentials weigh on single-currency carry.",
    },
    "GBP": {
        "bank": "Bank of England (BoE)",
        "score": 64,
        "bias": "BULLISH",
        "stance": "Gradual Cut",
        "policy": None,
        "y10": 4.65,
        "real10y": 1.05,
        "cpi": 3.60,
        "unemp": 4.6,
        "theRead": "BoE MPC remains cautious on domestic wage persistence.",
        "thesisSummary": "Gilt yield support offsets periodic growth moderation.",
    },
    "JPY": {
        "bank": "Bank of Japan (BoJ)",
        "score": 26,
        "bias": "BEARISH",
        "stance": "Ultra-Gradual",
        "policy": None,
        "y10": 1.62,
        "real10y": -0.68,
        "cpi": 2.30,
        "unemp": 2.4,
        "theRead": "BoJ normalizes gradually while watching FX volatility and wage prints.",
        "thesisSummary": "Negative real yields keep funding dynamics in focus.",
    },
    "CHF": {
        "bank": "Swiss National Bank (SNB)",
        "score": 76,
        "bias": "BULLISH",
        "stance": "Defensive Floor",
        "policy": None,
        "y10": 0.52,
        "real10y": -0.88,
        "cpi": 1.40,
        "unemp": 2.6,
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
        "theRead": "RBA keeps policy restrictive until underlying inflation cools durably.",
        "thesisSummary": "Commodity beta and VIX sensitivity drive two-way flows.",
    },
    "NZD": {
        "bank": "Reserve Bank of New Zealand (RBNZ)",
        "score": 34,
        "bias": "BEARISH",
        "stance": "Dovish Easing",
        "policy": None,
        "y10": 4.55,
        "real10y": 0.85,
        "cpi": 3.70,
        "unemp": 5.7,
        "theRead": "RBNZ tracks domestic spare capacity and labor market slack.",
        "thesisSummary": "External terms of trade and risk appetite shape NZD.",
    },
    "CAD": {
        "bank": "Bank of Canada (BoC)",
        "score": 54,
        "bias": "NEUTRAL",
        "stance": "Neutral Hold",
        "policy": None,
        "y10": 3.48,
        "real10y": 0.38,
        "cpi": 3.10,
        "unemp": 6.4,
        "theRead": "BoC evaluates inflation and housing transmission meeting by meeting.",
        "thesisSummary": "Crude oil correlation anchors CAD relative to energy importers.",
    },
}


def _http_get_text(url: str, timeout: int = 8) -> str:
    """Fetch plain text/JSON/CSV with browser-like headers and error handling."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; AetherG8Updater/1.0)",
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
    """Fetch spot FX rates from Frankfurter (ECB upstream) for G8 pairs."""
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


def fetch_live_policy_rates(calendar_events: list[dict[str, Any]] | None = None) -> dict[str, float]:
    """Extract official policy rates from calendar events when available, else empty."""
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
    print(f"[OK] Official policy rates synced: {found}")
    return found


def fetch_cftc_legacy_cot() -> dict[str, dict[str, Any]]:
    """Fetch latest CFTC Legacy Futures-Only COT positioning for G8."""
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
    """Fetch free public FRED CSV series for VIX, VIX3M, HY Spread, WTI & update regime."""
    out = dict(prev_cross_asset or {"regime": "RISK-OFF", "vix": 20.4, "vix3m": 21.8, "hySpreadBps": 342, "wtiOil": 79.85})
    series_map = {
        "vix": "VIXCLS",
        "vix3m": "VXVCLS",
        "hySpreadBps": "BAMLH0A0HYM2",
        "wtiOil": "DCOILWTICO",
    }
    for key, sid in series_map.items():
        try:
            csv_text = _http_get_text(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=8)
            lines = [ln.strip() for ln in csv_text.splitlines() if ln.strip() and not ln.startswith("DATE")]
            for ln in reversed(lines):
                parts = ln.split(",")
                if len(parts) == 2 and parts[1] not in ("", "."):
                    val = float(parts[1])
                    if key == "hySpreadBps":
                        val = round(val * 100) if val < 25 else round(val)
                    else:
                        val = round(val, 2)
                    out[key] = val
                    break
        except Exception as exc:
            print(f"[WARN] FRED {sid} sync failed: {exc}")

    vix = float(out.get("vix") or 20.0)
    hy = float(out.get("hySpreadBps") or 340)
    out["vixTermSpread"] = round(float(out.get("vix3m") or vix) - vix, 2)
    out["regime"] = "RISK-OFF" if (vix >= 19.0 or hy >= 360) else "RISK-ON"
    sentiment = max(5, min(95, round(100 - ((vix - 12) * 3.2 + (hy - 280) * 0.12))))
    out["riskSentimentScore"] = sentiment
    out["riskOffIntensity"] = 100 - sentiment
    print(f"[OK] Cross-asset synced: {out['regime']} (VIX {vix}, HY {hy} bps)")
    return out
        prompt = (
            f"Institutional G8 FX Strategist. Currency: {ccy}.\n"
            f"Metrics: Score={prof.get('score')}/100 ({prof.get('bias')}), Policy={policy_line}, "
            f"10Y={prof.get('y10')}%, Real10Y={prof.get('real10y')}%, CPI={prof.get('cpi')}%, "
            f"Unemp={prof.get('unemp')}%, Regime={cross_asset.get('regime')} (VIX {cross_asset.get('vix')}).\n"
            f"Headline context: {latest_title}\n"
            "RULE: Never invent or repeat stale rates (e.g. 5.75% USD, 4.25% CAD). If unverified, describe qualitatively.\n"
            'Return strict JSON: {"theRead":"...","thesisSummary":"...","hawkDoveScore":0.0,"hawkDoveRationale":"...","readabilityBrief":{"whatCentralBankIsDoing":"...","whyItMovesCurrency":"...","howDesksTradeIt":"..."}}'
        )
        result = _call_gemini_compact(prompt, api_key=api_key, model=model)
        if not result:
            continue
        new_read = str(result.get("theRead") or "").strip()
        new_thesis = str(result.get("thesisSummary") or "").strip()
        if new_read and new_read != prof.get("theRead"):
            prof["theRead"] = new_read
            prof["policyStatementUpdatedAt"] = dt.datetime.now(dt.timezone.utc).isoformat()
        if new_thesis and new_thesis != prof.get("thesisSummary"):
            prof["thesisSummary"] = new_thesis
            prof["dossierUpdatedAt"] = dt.datetime.now(dt.timezone.utc).isoformat()
        if isinstance(result.get("hawkDoveScore"), (int, float)):
            hd = dict(prof.get("hawkDove") or {})
            hd["score"] = round(max(-10.0, min(10.0, float(result["hawkDoveScore"]))), 1)
            if result.get("hawkDoveRationale"):
                hd["rationale"] = str(result["hawkDoveRationale"]).strip()
            prof["hawkDove"] = hd
        if isinstance(result.get("readabilityBrief"), dict):
            prof["readabilityBrief"] = {**(prof.get("readabilityBrief") or {}), **result["readabilityBrief"]}
    profiles: dict[str, dict[str, Any]] = {}
    for ccy in G8:
        base = dict(DEFAULT_PROFILES[ccy])
        prev = prev_profiles.get(ccy) if isinstance(prev_profiles.get(ccy), dict) else {}
        prof = {**base, **prev}

        live_policy = live_policies.get(ccy)
        if isinstance(live_policy, (int, float)):
            prof["policy"] = round(float(live_policy), 2)
        else:
            # Do not keep stale/blocked policy rates when no live source succeeds
            prof["policy"] = None

        if ccy in live_cot:
            prof["cot"] = {**(prof.get("cot") or {}), **live_cot[ccy]}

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
    fx_rates = fetch_fx_rates() or existing.get("fxRates") or {}
    live_policies = fetch_live_policy_rates(calendar_events)
    live_cot = fetch_cftc_legacy_cot()
    cb_items = fetch_central_bank_rss_updates()

    profiles = recalculate_dynamic_g8_profiles(prev_profiles, live_policies, live_cot)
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
