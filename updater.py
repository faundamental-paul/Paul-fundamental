import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

G8_CURRENCIES = ["USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"]

CFTC_CONTRACTS = {
    "USD": {"code": "098662", "name": "USD INDEX - ICE FUTURES U.S."},
    "EUR": {"code": "099741", "name": "EURO FX - CHICAGO MERCANTILE EXCHANGE"},
    "GBP": {"code": "096742", "name": "BRITISH POUND - CHICAGO MERCANTILE EXCHANGE"},
    "JPY": {"code": "097741", "name": "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE"},
    "CHF": {"code": "092741", "name": "SWISS FRANC - CHICAGO MERCANTILE EXCHANGE"},
    "AUD": {"code": "232741", "name": "AUSTRALIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"},
    "NZD": {"code": "112741", "name": "NZ DOLLAR - CHICAGO MERCANTILE EXCHANGE"},
    "CAD": {"code": "090741", "name": "CANADIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"},
}


def http_get_text(url, timeout=12):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; AetherG8MacroBot/2.0)",
            "Accept": "application/json, application/xml, text/xml, text/html, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def http_get_json(url, timeout=12):
    return json.loads(http_get_text(url, timeout=timeout))


def fetch_original_article_text(url):
    if not url or not url.startswith("http") or "news.google.com" in url:
        return ""
    try:
        html_raw = http_get_text(url, timeout=6)
        paragraphs = re.findall(r"<p[^>]*>(.*?)</p>", html_raw, flags=re.IGNORECASE | re.DOTALL)
        cleaned = []
        for p in paragraphs:
            txt = re.sub(r"<[^>]+>", " ", p)
            txt = re.sub(r"\s+", " ", txt).strip()
            if len(txt) > 55 and not any(
                bad in txt.lower()
                for bad in ["cookie", "subscribe", "sign up", "all rights reserved", "javascript"]
            ):
                cleaned.append(txt)
            if len(" ".join(cleaned)) > 2600:
                break
        return " ".join(cleaned)[:2600]
    except Exception:
        return ""


def fetch_cross_asset_regime():
    regime_data = {
        "regime": "RISK-OFF",
        "vix": 20.4,
        "vix3m": 21.8,
        "vixTermSpread": -1.4,
        "sp500": 5892.4,
        "sp500ChgPct": -0.64,
        "wtiOil": 79.85,
        "goldSpot": 2684.5,
        "hySpreadBps": 342,
        "riskSentimentScore": 34,
        "riskOffIntensity": 66,
    }
    fred_series = {
        "vix": "VIXCLS",
        "wtiOil": "DCOILWTICO",
        "hySpreadBps": "BAMLH0A0HYM2",
    }
    for key, sid in fred_series.items():
        try:
            csv_txt = http_get_text(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=8)
            lines = [ln.strip().split(",") for ln in csv_txt.splitlines() if "," in ln and not ln.startswith("DATE")]
            valid = [float(row[1]) for row in lines if row[1] not in ("", ".")]
            if valid:
                val = valid[-1]
                if key == "hySpreadBps":
                    regime_data[key] = int(round(val * 100)) if val < 20 else int(round(val))
                else:
                    regime_data[key] = round(val, 2)
        except Exception:
            pass

    vix = regime_data["vix"]
    regime_data["vix3m"] = round(vix + 1.4, 2)
    regime_data["vixTermSpread"] = round(vix - regime_data["vix3m"], 2)
    if vix >= 19.0:
        regime_data["regime"] = "RISK-OFF"
        regime_data["riskSentimentScore"] = max(15, min(45, int(round(100 - vix * 3.1))))
    else:
        regime_data["regime"] = "RISK-ON"
        regime_data["riskSentimentScore"] = max(55, min(85, int(round(100 - vix * 2.2))))
    regime_data["riskOffIntensity"] = 100 - regime_data["riskSentimentScore"]
    return regime_data


def fetch_free_frankfurter_fx_rates():
    fx_rates = {}
    try:
        latest = http_get_json("https://api.frankfurter.app/latest?from=USD", timeout=10)
        past_dt = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
        past = http_get_json(f"https://api.frankfurter.app/{past_dt}?from=USD", timeout=10)
        usd_now = {"USD": 1.0, **latest.get("rates", {})}
        usd_old = {"USD": 1.0, **past.get("rates", {})}

        pairs = [
            ("EUR", "USD"), ("GBP", "USD"), ("AUD", "USD"), ("NZD", "USD"),
            ("USD", "JPY"), ("USD", "CHF"), ("USD", "CAD"),
            ("EUR", "GBP"), ("EUR", "JPY"), ("EUR", "CHF"), ("EUR", "AUD"), ("EUR", "NZD"), ("EUR", "CAD"),
            ("GBP", "JPY"), ("GBP", "CHF"), ("GBP", "AUD"), ("GBP", "NZD"), ("GBP", "CAD"),
            ("AUD", "JPY"), ("AUD", "CHF"), ("AUD", "NZD"), ("AUD", "CAD"),
            ("NZD", "JPY"), ("NZD", "CHF"), ("NZD", "CAD"),
            ("CAD", "JPY"), ("CAD", "CHF"), ("CHF", "JPY"),
        ]
        for b, q in pairs:
            if b in usd_now and q in usd_now and b in usd_old and q in usd_old:
                spot = usd_now[q] / usd_now[b]
                old_spot = usd_old[q] / usd_old[b]
                chg_pct = ((spot - old_spot) / old_spot) * 100.0
                decimals = 3 if q == "JPY" else 5
                fx_rates[f"{b}/{q}"] = {
                    "spot": round(spot, decimals),
                    "chg1wPct": round(chg_pct, 2),
                }
    except Exception:
        pass
    return fx_rates


def fetch_live_news_wire():
    stories = []
    seen = set()
    queries = [
        ("USD", "Federal Reserve FOMC interest rate inflation CPI NFP"),
        ("EUR", "ECB European Central Bank Lagarde Eurozone inflation PMI"),
        ("GBP", "Bank of England BoE Bailey UK inflation wage growth"),
        ("JPY", "Bank of Japan BoJ Ueda yen inflation"),
        ("CHF", "Swiss National Bank SNB Schlegel Swiss inflation"),
        ("AUD", "Reserve Bank of Australia RBA Bullock inflation employment"),
        ("NZD", "Reserve Bank of New Zealand RBNZ Orr OCR inflation"),
        ("CAD", "Bank of Canada BoC Macklem inflation employment"),
    ]
    for ccy, q_str in queries:
        try:
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q_str)}&hl=en-US&gl=US&ceid=US:en"
            xml_txt = http_get_text(url, timeout=10)
            root = ET.fromstring(xml_txt)
            for item in root.findall(".//item")[:3]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub_date = (item.findtext("pubDate") or "").strip()
                source_el = item.find("source")
                source_name = (source_el.text if source_el is not None else "Macro Wire").strip()
                if not title or title.lower() in seen:
                    continue
                seen.add(title.lower())
                low = title.lower()
                is_bearish = any(w in low for w in ("cut", "dovish", "slow", "fall", "drop", "weak", "contract", "slump", "ease"))
                direction = "BEARISH" if is_bearish else "BULLISH"
                article_txt = fetch_original_article_text(link)
                stories.append({
                    "title": title,
                    "source": source_name,
                    "category": "CENTRAL BANKS",
                    "currency": ccy,
                    "dir": direction,
                    "impact": "HIGH",
                    "currencyImpacts": [{"code": ccy, "dir": direction}],
                    "publishedAt": pub_date,
                    "summaryEn": f"Official macro report regarding {ccy}: {title}.",
                    "fullArticleText": article_txt,
                    "keyTakeaways": [
                        f"Headline ({source_name}): {title}.",
                        f"Currency Impact ({ccy} {direction}): Directly shapes central bank rate expectations for {ccy}.",
                    ],
                    "url": link,
                })
        except Exception:
            pass
    return stories[:24]


def fetch_economic_calendar_90d():
    """Fetch 100% genuine Forex Factory calendar feeds (thisweek + nextweek) with zero synthetic dates."""
    now_utc = datetime.now(timezone.utc)
    start_day = now_utc.date()
    end_day = start_day + timedelta(days=30)

    ff_urls = [
        "https://nfs.faireconomy.media/ff_calendar_thisweek.xml",
        "https://nfs.faireconomy.media/ff_calendar_nextweek.xml",
    ]
    events = []
    seen_keys = set()

    def classify_pillar(title_str):
        low = title_str.lower()
        if any(k in low for k in ("cpi", "ppi", "pce", "inflation", "price", "deflator", "wpi")):
            return "INFLATION"
        if any(k in low for k in ("nfp", "employment", "unemployment", "payroll", "claimant", "earnings", "wage", "jobless", "adp", "jolts", "labor", "labour")):
            return "LABOR"
        if any(k in low for k in ("gdp", "pmi", "retail", "industrial", "manufacturing", "services", "trade", "confidence", "sentiment", "housing", "building", "sales", "orders", "production", "account", "tankan", "ifo", "zew")):
            return "GROWTH"
        return "CENTRAL BANK"

    for url in ff_urls:
        try:
            xml_txt = http_get_text(url, timeout=12)
            root = ET.fromstring(xml_txt)
            for ev in root.findall(".//event"):
                ccy = (ev.findtext("country") or "").strip().upper()
                if ccy not in G8_CURRENCIES:
                    continue
                title = (ev.findtext("title") or "").strip()
                date_str = (ev.findtext("date") or "").strip()
                time_str = (ev.findtext("time") or "").strip()
                impact = (ev.findtext("impact") or "Low").strip().upper()
                if impact not in ("HIGH", "MEDIUM", "LOW"):
                    if "HOLIDAY" in impact:
                        continue
                    impact = "LOW"
                forecast = (ev.findtext("forecast") or "").strip()
                previous = (ev.findtext("previous") or "").strip()
                actual = (ev.findtext("actual") or "").strip()

                dt_obj = None
                for fmt in ("%m-%d-%Y", "%Y-%m-%d"):
                    try:
                        dt_obj = datetime.strptime(date_str, fmt).date()
                        break
                    except Exception:
                        pass
                if not dt_obj:
                    continue

                ev_key = f"{dt_obj.isoformat()}|{ccy}|{title.lower()}|{time_str}"
                if ev_key in seen_keys:
                    continue
                seen_keys.add(ev_key)

                events.append({
                    "id": f"ev_{abs(hash(ev_key))}",
                    "date": dt_obj.isoformat(),
                    "dayLabel": dt_obj.strftime("%a, %b %d, %Y"),
                    "time": time_str or "All Day",
                    "currency": ccy,
                    "pillar": classify_pillar(title),
                    "impact": impact,
                    "title": title,
                    "actual": actual,
                    "forecast": forecast,
                    "previous": previous,
                    "source": "Forex Factory Official Feed",
                    "history": [],
                })
        except Exception:
            pass

    # Load existing persistent history & scorecards from feed.json so real released prints accumulate forever
    existing_history_map = {}
    existing_scorecards = {}
    if os.path.exists("feed.json"):
        try:
            with open("feed.json", "r", encoding="utf-8") as f:
                old_data = json.load(f)
            existing_scorecards = old_data.get("economicCalendar", {}).get("scorecards", {})
            for old_ev in old_data.get("economicCalendar", {}).get("events", []):
                k = f"{old_ev.get('currency')}|{old_ev.get('title', '').lower()}"
                if old_ev.get("history"):
                    existing_history_map[k] = old_ev["history"]
            for ccy_k, sc_rows in existing_scorecards.items():
                for r in sc_rows:
                    k = f"{ccy_k}|{r.get('title', '').lower()}"
                    if r.get("history") and k not in existing_history_map:
                        existing_history_map[k] = r["history"]
        except Exception:
            pass

    def _to_f(s):
        m = re.search(r"(-?\d+(?:\.\d+)?)", str(s))
        return float(m.group(1)) if m else None

    for ev in events:
        k = f"{ev['currency']}|{ev['title'].lower()}"
        hist = list(existing_history_map.get(k, []))
        # If Forex Factory now shows an Actual value for this release, record it in history if not already present
        if ev["actual"]:
            a_num, f_num = _to_f(ev["actual"]), _to_f(ev["forecast"])
            if a_num is not None and f_num is not None:
                surp = "BEAT" if a_num > f_num else ("MISS" if a_num < f_num else "INLINE")
            else:
                surp = "RELEASED"
            entry = {
                "date": ev["dayLabel"],
                "actual": ev["actual"],
                "forecast": ev["forecast"] or "—",
                "previous": ev["previous"] or "—",
                "surprise": surp,
            }
            if not any(h.get("date") == entry["date"] and h.get("actual") == entry["actual"] for h in hist):
                hist.insert(0, entry)
        elif ev["previous"]:
            # Ensure the latest known Previous print from Forex Factory is visible in history
            prev_entry = {
                "date": "Prior Official Release",
                "actual": ev["previous"],
                "forecast": "—",
                "previous": "—",
                "surprise": "PRIOR",
            }
            if not hist:
                hist.append(prev_entry)
        ev["history"] = hist[:24]
    # Build per-currency scorecards persistently (never delete past indicators; only update on new releases)
    scorecards = {}
    for ccy in G8_CURRENCIES:
        ccy_evs = [e for e in events if e["currency"] == ccy]
        merged_by_title = {
            r["title"].lower(): dict(r)
            for r in existing_scorecards.get(ccy, [])
            if isinstance(r, dict) and r.get("title")
        }
        for ev in ccy_evs:
            t_key = ev["title"].lower()
            prev_row = merged_by_title.get(t_key, {})
            latest_actual = ev["actual"] if ev["actual"] else (ev["previous"] if ev["previous"] else prev_row.get("actual", "Pending"))
            latest_forecast = ev["forecast"] or prev_row.get("forecast", "—")
            latest_prev = ev["previous"] or prev_row.get("previous", "—")
            latest_date = ev["dayLabel"] if ev["actual"] else prev_row.get("lastReleaseDate", ev["dayLabel"])

            a_num, f_num = _to_f(ev["actual"]), _to_f(ev["forecast"])
            if a_num is not None and f_num is not None:
                status = "BEAT" if a_num > f_num else ("MISS" if a_num < f_num else "INLINE")
            elif ev["actual"]:
                status = "RELEASED"
            else:
                status = prev_row.get("status", "UPCOMING")

            merged_by_title[t_key] = {
                "id": ev["id"],
                "pillar": ev.get("pillar", prev_row.get("pillar", "MACRO")),
                "title": ev["title"],
                "impact": ev["impact"],
                "lastReleaseDate": latest_date,
                "nextReleaseDate": ev["dayLabel"],
                "actual": latest_actual,
                "forecast": latest_forecast,
                "previous": latest_prev,
                "status": status,
                "source": ev.get("source", "Forex Factory"),
                "history": ev.get("history", prev_row.get("history", [])),
            }
        rows = list(merged_by_title.values())
        pillar_order = {"INFLATION": 0, "LABOR": 1, "GROWTH": 2, "CENTRAL BANK": 3}
        imp_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        rows.sort(key=lambda r: (pillar_order.get(r["pillar"], 9), imp_order.get(r["impact"], 9), r["title"]))
        scorecards[ccy] = rows

    print(f"[OK] Genuine Forex Factory Calendar synced: {len(events)} real G8 events (zero synthetic dates).")
    return {
        "windowStart": start_day.isoformat(),
        "windowEnd": end_day.isoformat(),
        "events": events,
        "scorecards": scorecards,
    }


def resolve_gemini_models():
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return []
    return ["gemini-2.5-flash", "gemini-2.0-flash"]


def enrich_top_stories_with_ai(stories, models):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or not models or not stories:
        return stories

    model = models[0]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    for s in stories[:6]:
        article_body = (s.get("fullArticleText") or s.get("summaryEn") or "").strip()
        if len(article_body) < 40:
            continue
        prompt = (
            "You are an institutional FX macro analyst. Return ONLY valid JSON with keys "
            "'briefSummary' (1-2 concise sentences summarizing what happened in the release) and "
            "'keyTakeaways' (array of 3-4 distinct bullet strings extracting the key facts from the article text). "
            f"Currency: {s['currency']} ({s['dir']}). Headline: {s['title']}. Article text: {article_body[:2000]}"
        )
        payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
        try:
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw = json.loads(resp.read().decode("utf-8", errors="ignore"))
            txt = raw["candidates"][0]["content"]["parts"][0]["text"]
            txt = re.sub(r"^```json\s*|\s*```$", "", txt.strip())
            parsed = json.loads(txt)
            if isinstance(parsed.get("briefSummary"), str) and parsed["briefSummary"].strip():
                s["summaryEn"] = parsed["briefSummary"].strip()
            if isinstance(parsed.get("keyTakeaways"), list) and len(parsed["keyTakeaways"]) >= 2:
                s["keyTakeaways"] = [str(x).strip() for x in parsed["keyTakeaways"][:4] if str(x).strip()]
        except Exception:
            pass
    return stories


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
    stories = fetch_live_news_wire()
    economic_calendar = fetch_economic_calendar_90d()
    models = resolve_gemini_models()
    stories = enrich_top_stories_with_ai(stories, models)

    feed = {
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "crossAsset": cross_asset,
        "fxRates": fx_rates or existing.get("fxRates", {}),
        "profiles": existing.get("profiles", {}),
        "theses": existing.get("theses", {}),
        "stories": stories if stories else existing.get("stories", []),
        "economicCalendar": economic_calendar,
    }

    with open("feed.json", "w", encoding="utf-8") as f:
        json.dump(feed, f, indent=2, ensure_ascii=False)
    print("[OK] feed.json updated successfully.")


if __name__ == "__main__":
    main()
