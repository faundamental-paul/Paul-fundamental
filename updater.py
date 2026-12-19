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
        if "T" in s:
            return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)
        if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
            return datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except Exception:
        pass
    m = re.search(r"([A-Za-z]{3})\s+(\d{1,2})", s)
    if m:
        now = datetime.now(timezone.utc)
        for yr in (now.year, now.year - 1):
            try:
                dt = datetime.strptime(f"{m.group(1)} {m.group(2)} {yr}", "%b %d %Y").replace(tzinfo=timezone.utc)
                if dt <= now + timedelta(days=30):
                    return dt
            except Exception:
                continue
    return None


def _http_get_text(url, timeout=10, headers=None):
    hdrs = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def fetch_fx_rates():
    """Fetches live G8 spot FX rates from Frankfurter (ECB)."""
    out = {}
    try:
        url = "https://api.frankfurter.app/latest?from=USD&to=EUR,GBP,JPY,CHF,AUD,NZD,CAD"
        raw = _http_get_text(url, timeout=8)
        data = json.loads(raw)
        rates = data.get("rates", {})
        rates["USD"] = 1.0
        for b, q in STANDARD_G8_PAIRS:
            if b in rates and q in rates and rates[b]:
                spot = rates[q] / rates[b]
                out[f"{b}/{q}"] = {
                    "spot": round(spot, 3 if q == "JPY" else 5),
                    "chg1wPct": 0.0,
                }
        print(f"[OK] ECB / Frankfurter FX rates synced: {len(out)} G8 pairs.")
    except Exception as e:
        print(f"[WARN] FX rates fetch failed: {e}")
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
    """Fetches latest valid value from FRED free CSV."""
    try:
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
        lines = [ln.strip() for ln in _http_get_text(url, timeout=8).splitlines() if ln.strip()]
        for ln in reversed(lines[1:]):
            parts = ln.split(",")
            if len(parts) >= 2 and parts[1] not in ("", "."):
                return round(float(parts[1]), 4), parts[0]
    except Exception:
        pass
    return None, None


def fetch_cross_asset_regime(existing_ca=None):
    """Fetches live VIX, VIX3M, S&P 500, WTI Oil, HY Spread (FRED) & Gold Spot (Stooq)."""
    prev = existing_ca if isinstance(existing_ca, dict) else {}
    vix, _ = fetch_fred_latest("VIXCLS")
    vix3m, _ = fetch_fred_latest("VXVCLS")
    sp500, _ = fetch_fred_latest("SP500")
    wti, _ = fetch_fred_latest("DCOILWTICO")
    hy_raw, _ = fetch_fred_latest("BAMLH0A0HYM2")
    gold = fetch_gold_spot_live()

    vix = vix if vix is not None else prev.get("vix", 18.0)
    vix3m = vix3m if vix3m is not None else prev.get("vix3m", vix)
    sp500 = sp500 if sp500 is not None else prev.get("sp500", 0.0)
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
        "sp500ChgPct": prev.get("sp500ChgPct", 0.0),
        "wtiOil": round(float(wti), 2),
        "goldSpot": round(float(gold), 2),
        "hySpreadBps": hy_bps,
        "riskSentimentScore": sentiment,
        "riskOffIntensity": risk_off_intensity,
    }


def fetch_cftc_cot_all_g8(existing_profiles=None):
    """Fetches live weekly CFTC COT / TFF positioning for all G8 currencies."""
    out = {}
    prev_profiles = existing_profiles if isinstance(existing_profiles, dict) else {}

    def _fetch_one(item):
        ccy, (code, name) = item
        try:
            url = (
                "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
                f"?cftc_contract_market_code={code}&$order=report_date_as_yyyy_mm_dd%20DESC&$limit=52"
            )
            rows = json.loads(_http_get_text(url, timeout=10))
            if not rows:
                return ccy, None
            latest = rows[0]
            prev = rows[1] if len(rows) > 1 else latest

            lev_l = int(float(latest.get("lev_money_positions_long_all") or 0))
            lev_s = int(float(latest.get("lev_money_positions_short_all") or 0))
            am_l = int(float(latest.get("asset_mgr_positions_long_all") or 0))
            am_s = int(float(latest.get("asset_mgr_positions_short_all") or 0))
            lev_net = lev_l - lev_s
            am_net = am_l - am_s
            net_now = lev_net + am_net

            prev_lev_net = int(float(prev.get("lev_money_positions_long_all") or 0)) - int(float(prev.get("lev_money_positions_short_all") or 0))
            prev_am_net = int(float(prev.get("asset_mgr_positions_long_all") or 0)) - int(float(prev.get("asset_mgr_positions_short_all") or 0))
            weekly_chg = net_now - (prev_lev_net + prev_am_net)

            nets = []
            for r in rows:
                nl = int(float(r.get("lev_money_positions_long_all") or 0)) - int(float(r.get("lev_money_positions_short_all") or 0))
                na = int(float(r.get("asset_mgr_positions_long_all") or 0)) - int(float(r.get("asset_mgr_positions_short_all") or 0))
                nets.append(nl + na)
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
                "longContracts": lev_l + am_l,
                "shortContracts": lev_s + am_s,
                "leveragedFundsNet": lev_net,
                "assetManagersNet": am_net,
                "weeklyChange": weekly_chg,
                "percentile52w": pct52,
                "signal": signal,
                "summary": (
                    f"Live CFTC TFF report ({latest.get('report_date_as_yyyy_mm_dd', '')[:10]}): "
                    f"combined leveraged funds & asset managers stand at {net_now:+,} net contracts "
                    f"({pct52}th 52-week percentile), weekly change {weekly_chg:+,}."
                ),
            }
        except Exception:
            return ccy, None

    with ThreadPoolExecutor(max_workers=8) as ex:
        for ccy, data in ex.map(_fetch_one, CFTC_CODES.items()):
            if data:
                out[ccy] = data
            elif isinstance(prev_profiles.get(ccy), dict) and prev_profiles[ccy].get("cot"):
                out[ccy] = prev_profiles[ccy]["cot"]
    print(f"[OK] Live CFTC COT/TFF positioning synced: {len(out)}/8 G8 currencies.")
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


def _normalize_title_key(title):
    t = (title or "").lower()
    t = t.replace("m/m", "mom").replace("y/y", "yoy").replace("q/q", "qoq")
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    return t


def _classify_pillar(title):
    t = (title or "").lower()
    if any(k in t for k in ("cpi", "ppi", "pce", "inflation", "price", "wage", "earnings", "eci")):
        return "INFLATION"
    if any(k in t for k in ("payroll", "nfp", "unemployment", "employment", "jobless", "claimant", "jolts", "adp")):
        return "LABOR"
    return "GROWTH"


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
                if title:
                    items.append({"title": title, "url": link, "publishedAt": pub})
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
        if row.get("actual"):
            scorecards[ccy].append(row)

    for ccy in G8_CURRENCIES:
        scorecards[ccy].sort(key=lambda r: r.get("lastReleaseUtc") or "", reverse=True)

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


def recalculate_dynamic_g8_profiles(existing_profiles, cross_asset, economic_calendar, cot_map):
    """Recalculates live policy, cpi, unemp, y10, real10y and COT for all G8 currencies."""
    profiles_out = {}
    scorecards = economic_calendar.get("scorecards", {})
    live_y10 = fetch_live_y10_yields()

    for ccy in G8_CURRENCIES:
        prof = dict(existing_profiles.get(ccy) or {})
        rows = scorecards.get(ccy, [])

        live_policy = _extract_metric_from_scorecard(
            rows, ("rate decision", "bank rate", "cash rate", "deposit facility", "overnight call", "overnight rate", "policy rate", "ocr")
        )
        live_cpi = _extract_metric_from_scorecard(
            rows, ("headline cpi yoy", "hicp headline cpi yoy", "quarterly cpi yoy", "national core cpi yoy", "inflation rate yoy")
        )
        live_unemp = _extract_metric_from_scorecard(rows, ("unemployment rate",))

        if live_policy is not None:
            prof["policy"] = live_policy
        if live_cpi is not None:
            prof["cpi"] = live_cpi
        if live_unemp is not None:
            prof["unemp"] = live_unemp
        if ccy in live_y10:
            prof["y10"] = live_y10[ccy]
        prof["real10y"] = round(float(prof.get("y10") or 0) - float(prof.get("cpi") or 0), 2)

        if ccy in cot_map:
            prof["cot"] = cot_map[ccy]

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


def main():
    existing = load_existing_feed()
    fx_rates = fetch_fx_rates()
    cross_asset = fetch_cross_asset_regime(existing.get("crossAsset"))
    economic_calendar = fetch_economic_calendar_90d((existing.get("economicCalendar") or {}).get("scorecards"))
    apply_overrides(economic_calendar)
    cot_map = fetch_cftc_cot_all_g8(existing.get("profiles"))
    profiles = recalculate_dynamic_g8_profiles(existing.get("profiles") or {}, cross_asset, economic_calendar, cot_map)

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
                    "summaryEn": it["title"],
                })
        stories = stories[:150]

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
